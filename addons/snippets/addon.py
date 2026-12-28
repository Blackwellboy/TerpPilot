"""Whole pieces of code by voice: "new function parse config with path and strict default true returning a dict".

The planner says what is wanted, in his words. What it looks like in the language of the open file is decided here, by rules and not by a model:
render.py knows the constructs, names.py how each language writes names, values and types.

Why it is pasted and not typed. An editor helps while somebody types: it closes brackets, indents the next line, takes the first suggestion at a dot,
and in VS Code the key that TerpPilot uses for a new line, shift+enter, runs the line in a Python file. Pasted text goes in as it is, in one piece, and one
undo takes it out. What he had copied is put back afterwards. The limits: an editor that indents again while pasting does so here as well, and in one with
Vim keys ctrl+v is something else unless it is in insert mode.
"""
import json
import re
import time

from . import clipboard, names, render

HERE, KEEP, LONG = {"save", "put", "list", "drop"}, 200, 20_000
SHELL = re.compile(r"windowsterminal|wezterm|alacritty|putty|mintty|powershell_ise|regedit|\bcmd(?:\.exe)?$|conhost|conemu|mobaxterm|^(?:hyper|tabby|kitty|warp|termius)(?:\.exe)?$", re.I)
SHELL_BOX = re.compile(r"\bterminal\b|powershell|\bpwsh\b|command prompt|\bconsole\b|\brepl\b", re.I)
OTHER_BOX = re.compile(r"^(?:chat\b|chat input|ask\b|search\b|find\b|replace\b|filter\b|message\b|source control|commit\b|address and search|type (?:a |the )?(?:command|message|to search)|input$)", re.I)
SECRET = re.compile(r"\b(?:pass ?(?:word|code|phrase)|pin|secret|seed|private key|api key|token|cvv)\b", re.I)
KEY = re.compile(r"\bsk-[\w-]{16,}|\bgh[pousr]_\w{20,}|\bgithub_pat_\w{20,}|\bAKIA[0-9A-Z]{16}|\bAIza[\w-]{30,}|\bxox[a-z]-[\w-]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY")
PRESSED = {"Button", "TreeItem", "ListItem", "TabItem", "MenuItem", "CheckBox", "RadioButton", "Hyperlink", "Slider"}
FILE = re.compile(r"[^\s\\/:*?\"<>|\[\](){}●•]+\.([A-Za-z][A-Za-z0-9]{0,9})(?![\w.])")
PLACE = re.compile(r"\bLn\s*:?\s*([\d,.]+)\s*,?\s+Col\s*:?\s*(\d+)")
# VS Code in any language, Notepad++, Sublime, JetBrains, and Notepad
MARKED = re.compile(r"\(([\d,.]+) (?:characters? )?selected\)|^\D+\d+\D+\d+ \(([\d,.]+) [^()\d]+\)$|\bSel\s*:\s*([\d,.]+)|\b([\d,.]+) characters? selected|\b([\d,.]+) chars?\b|^([\d,.]+) of [\d,.]+ characters")
SPACES = re.compile(r"\b(?:Spaces: ([1-8])|(Tab) Size: ([1-8]))\b")

# ---- what is certain without a model: only in a code file, and only when every word of it is understood
LEAD = r"(?:(?:add|insert|write|make|create|put in|give me|type) )?(?:me )?(?:an? |the )?"
WORD = r"(?!(?:that|which|to|from|for|with|and|or|in|on|of|so|if|it|this|these|those|the|a|an|my|as|by|at|into|after|underscore|where|when|is|are|using|call|body|named|called|taking|takes|returning|returns|default|please)\b)[^\W\d]\w*"
NAME = rf"(?!name ){WORD}(?: {WORD}){{0,3}}"
ONE = rf"{WORD}(?: default(?:s to| to| of)? \w+)?"
MANY = rf"{ONE}(?: and {ONE}){{0,5}}"
KIND = r"string|str|int|integer|number|float|bool|boolean|dict|dictionary|map|list|array|nothing|none|(?:list|array) of (?:strings|numbers|ints|integers|dicts)"
FUNCTION = re.compile(rf"{LEAD}(?:new )?(?P<async>async )?(?P<arrow>arrow )?(?:(?:(?<=new )|(?<=async )|(?<=arrow ))function (?:called |named )?|function (?:called |named ))(?P<name>{NAME})(?: (?:with|taking|that takes)(?: the)?(?: arguments?| parameters?)? (?P<args>{MANY}))?(?: (?:and )?returning (?:an? )?(?P<back>{KIND}))?")
CLASS = re.compile(rf"(?!the ){LEAD}(?:new )?class (?:called |named )?(?!(?:trip|action|notes?|party|photos?|schedule|starts?|begins?|dinner|lunch|reunion|project|meeting|room)\b)(?P<name>{NAME}) with (?:the )?(?:fields? )?(?P<args>{MANY})")
FOR = re.compile(rf"{LEAD}(?:new )?for (?:each )?loop (?:over|through) (?:the |all the |all )?(?!range\b)(?P<over>{NAME})")
TRY = re.compile(rf"{LEAD}(?:new )?try (?:and )?(?:catch|except)(?: finally)?(?: block| statement)?")
SWITCH = re.compile(rf"{LEAD}(?:new )?switch statement on (?:the )?(?P<on>{NAME})")
PRINT = re.compile(rf"{LEAD}(?:debug print(?: line)?|print debug line) for (?:the )?(?P<value>{NAME})")
TODO = re.compile(rf"{LEAD}(?:todo|to do) comment (?:saying |that says |to )?(?P<text>\w[\w' ]{{2,150}})")
IMPORT = re.compile(r"(?:add an? )?import (?P<what>\w+(?: \w+){0,2}) from (?P<where>\w+(?: dot \w+)?)")
LIST = re.compile(r"(?:list|show(?: me)?|what are|read(?: me)?) (?:all )?my (?:saved |code )*snippets|(?:what|which) (?:saved |code )*snippets (?:do i have|have i got|are saved)")
PUT = re.compile(r"(?:insert|put in|paste|add) (?:my|the) (?:saved |code )*snippet (?:called |named )?(?P<name>[\w' ]{1,60})")
KEYS = re.compile(r"\b(?:function|class|loop|try|switch|print|comment|import|snippets?)\b")
squash = lambda x: re.sub(r"\s+", "", str(x or ""))
flat = lambda x: " ".join(str(x or "").split())


class Addon:
    DO = {"snippets"}
    PROMPT = """
    Whole code constructs typed at the cursor of a code editor, in the open file's language. Names as spoken; imports as spelled in code.
    {"do":"snippets","act":"function","name":"parse config","args":["path",{"name":"strict","default":true}],"returns":"dict"}
    Also method ("of":"user"), arrow; "async":true. Types only if said: {"name":"id","type":"int"}
    {"do":"snippets","act":"class","name":"user","fields":["name","email"]}  also interface, form, table; enum with "values"
    {"do":"snippets","act":"for","over":"items"}  or "count":10
    {"do":"snippets","act":"if","cond":"count is less than 5"}  also while, try, main, docstring
    {"do":"snippets","act":"switch","on":"status","cases":["active"]}
    {"do":"snippets","act":"import","what":"Path","from":"pathlib"}
    {"do":"snippets","act":"print","value":"user id"}
    {"do":"snippets","act":"test","name":"parse config"}
    {"do":"snippets","act":"comment","text":"fix the timeout","todo":true}
    {"do":"snippets","act":"element","tag":"ul","count":3}  HTML; page. CSS: rule. SQL: select with "what","from","where"
    {"do":"snippets","act":"put","name":"header"}  his saved code snippet; list, drop, save with "text"
    Optional: "lang" only if he names one, "body" with code he dictated, "indent" levels only if he says so. End with done, no expect.
    """

    def __init__(self, host):
        self.host, self.file, self.broken, self.saved, self.wait = host, host.data / "saved.json", False, {}, 1.5
        try:
            if self.file.is_file():
                saved = json.loads(self.file.read_text("utf-8"))
                self.saved = {k: v for k, v in saved.items() if isinstance(k, str) and isinstance(v, str)}
                self.broken = len(self.saved) < len(saved)
        except (OSError, ValueError, AttributeError):
            self.broken = True                  # it stays as it is, so nothing in it is lost by writing over it

    def serve(self, step, window):
        act = str(step.get("act") or "")
        if act in HERE:
            return getattr(self, act)(step, window)
        if act not in render.ACTS:
            raise RuntimeError(f"snippets cannot do {flat(act)[:40] or 'nothing'}")
        self.fits(window)
        lang = self.language(step, window)
        unit, deep = self.place(step, window, lang)
        text, called, notes = render.write(step, lang, unit, deep)
        what = {"function": "the function", "method": "the method", "arrow": "the function", "class": "the class", "for": "a loop", "while": "a while loop", "if": "an if", "try": "a try block", "switch": "a switch", "test": "a test for", "import": "the import of", "print": "a print line",
                "docstring": "a description", "comment": "a comment", "main": "the main part", "table": "the table", "select": "a query", "rule": "a rule for", "media": "a rule", "element": "the element", "form": "a form", "page": "an empty page"}.get(act, f"the {act}")
        what = f"{what} {called}".strip() if act != "comment" else "a to-do comment" if called else what
        done = self.insert(text, f"{what} in {names.SPOKEN[lang]}", window)
        return " ".join([done, *[x[0].upper() + x[1:] + "." for x in notes[:3]]]) if done else "Left as it was."

    # ---- where it goes ----
    @staticmethod
    def focus(window, fast=False):
        """The box with the cursor. fast: only if the window can say so by itself, without going through all that is in it."""
        if callable(ask := getattr(window, "cursor", None)):
            return ask() or {}
        return {} if fast else next((r for r in window.rows.values() if r.get("focused")), None) or {}

    def fits(self, window, fast=False):
        """Only where code can stand. In a terminal a new line runs what is before it."""
        if window is None:
            raise RuntimeError("there is no window in front to write into")
        box = str(self.focus(window, fast).get("label") or "")
        file = bool((m := FILE.match(box)) and m[1].casefold() in names.ENDS)        # "search.py, Editor Group 1" and "terminal.py, ..." are files
        if getattr(window, "term", None) or SHELL.search(str(getattr(window, "app", "") or "")) or SHELL_BOX.search(box) and not file:
            raise RuntimeError("the cursor is in a terminal, where code would run at once. Click into the file first")
        if self.focus(window, fast).get("role") in PRESSED:
            raise RuntimeError("the cursor is not in the file. Click into the file first")
        if OTHER_BOX.search(box) and not file:
            raise RuntimeError(f"the cursor is in {flat(box)[:40]} and not in the file. Click into the file first")

    @staticmethod
    def by_title(title):
        """The file in a window's title, as (language or None, its name). "● main.py - shop - Visual Studio Code"; JetBrains has the project first: "shop – main.py"."""
        bits = str(title or "")[:500].split(" \u2013 ")
        for bit in reversed(bits):
            if m := FILE.search(bit):
                return names.ENDS.get(m[1].casefold()), m[0]
        return None, ""

    def language(self, step, window):
        if step.get("lang"):
            lang = names.language(step["lang"])
            if not lang:
                raise RuntimeError(f"I cannot write {flat(step['lang'])[:30]}. I know {', '.join(names.SPOKEN.values())}")
            return lang
        lang, file = self.by_title(getattr(window, "title", ""))
        if lang:
            return lang
        if not file:                            # some editors name only the project up there, but the open tab says the file
            tabs = [self.by_title(r.get("label")) for r in window.rows.values() if r.get("role") == "TabItem" and r.get("selected")]
            found = {x for x, _ in tabs if x}
            if len(found) == 1:
                return found.pop()
            bar = self.bar(window)              # and for a file without a name the bar below says the language
            if PLACE.search(" ".join(bar)):
                found = {k for k, v in names.SPOKEN.items() if v in bar}
                if len(found) == 1:
                    return found.pop()
        raise RuntimeError((f"I do not know which language {flat(file)[:40]} is" if file else "I cannot see which language this file is in") + ". Say it as well, such as: in Python")

    @staticmethod
    def bar(window):
        """The short texts around the code: what stands in the file itself says nothing about where the cursor is."""
        return [str(r.get("label") or "").strip() for r in window.rows.values() if r.get("role") not in ("Edit", "Document") and len(str(r.get("label") or "")) < 80]

    def place(self, step, window, lang):
        """How this file indents, and how far in the cursor stands. VS Code and some others say both in the bar below."""
        said, unit, wide = "\n".join(self.bar(window)), names.UNIT.get(lang, "    "), 4
        if m := SPACES.search(said):
            unit, wide = (" " * int(m[1]), int(m[1])) if m[1] else ("\t", int(m[3]))
        elif unit != "\t":
            wide = len(unit)
        if step.get("indent") is not None:
            deep = step["indent"]
            if isinstance(deep, bool) or not isinstance(deep, int) or not 0 <= deep <= 20:
                raise RuntimeError("the indentation has to be a number from 0 to 20")
            return unit, deep
        at = PLACE.search(said)
        deep, rest = divmod(int(at[2][:4]) - 1, wide) if at else (0, 0)
        return unit, deep if not rest and 0 <= deep <= 8 else 0         # anywhere else it stands behind some text, and that is no indentation

    def marked(self, window):
        """How many characters are selected, as the editor writes it, or "". """
        return next((x for r in self.bar(window) for m in MARKED.finditer(r) for x in m.groups() if x and x.strip("0,.")), "")

    def unsure(self, window, text=""):
        """Nobody can say where the cursor is, and there is a terminal it could be in. Not every editor tells of its terminal, so with more than one line that is enough: there each would run."""
        if self.focus(window):
            return False
        return "\n" in text or callable(getattr(window, "cursor", None)) or any(SHELL_BOX.search(str(r.get("label") or "")) and (r.get("selected") if r.get("role") == "TabItem" else r.get("role") not in PRESSED) for r in window.rows.values())

    def insert(self, text, what, window):
        """Paste it, and look whether it stands there. Says so only when it was seen."""
        file = lambda: self.by_title(getattr(window, "title", ""))[1]
        was = file()                            # what it was written for
        window.read()
        if was and file() != was:
            raise RuntimeError("another file is open now, so I wrote nothing")
        self.fits(window)                       # he may have clicked somewhere else in the meantime
        count, unsure = self.marked(window), self.unsure(window, text)
        if count or unsure:
            state = lambda: (self.marked(window), PLACE.findall("\n".join(self.bar(window))), file(), self.unsure(window, text))
            seen = state()
            if not self.host.approve("I cannot see whether the cursor is in the file or in a terminal, where it would run. " * unsure + (f"Replace the {count} selected characters with {what}" if count else f"Put in {what}"), text):
                return ""
            window.read()
            self.fits(window)
            if state() != seen:
                raise RuntimeError("the selection changed while you were asked, so I wrote nothing")
        want, had = squash(text), self.seen(window, text)
        with clipboard.Lent(text, (getattr(window, "at", None) or {}).get("window_id")) as lent:
            lent.press(lambda: self.host.step({"do": "key", "keys": "ctrl+v"}, window))
            there, end = False, time.monotonic() + self.wait
            while want and not there and time.monotonic() < end:
                time.sleep(.05)
                window.read()
                lent.seen = there = self.seen(window, text) > had
        if lent.late:                           # the code stays there until it is taken: his old copy would land in the file instead
            return f"I pasted {what}, but the editor has not taken it yet. What you had copied before comes back as soon as it has, or in {lent.TAKES} seconds. Have a look."
        return (f"Wrote {what}." if there else f"I pasted {what}, but this editor does not let me read it back. Have a look.") + " What you had copied before is gone, because another program was holding the clipboard." * lent.lost

    @staticmethod
    def seen(window, text):
        """How often it stands in the window."""
        return max(squash(x).count(squash(text)) for x in ["", getattr(window, "text", ""), *[r.get("value") for r in window.rows.values()]])

    # ---- his own ----
    def whole(self):
        if self.broken:
            raise RuntimeError("the file with your snippets is damaged. I leave it as it is, so nothing more is lost")

    def known(self, name):
        self.whole()
        name = flat(name).casefold()
        if not name:
            raise RuntimeError("say which snippet")
        near = [name] if name in self.saved else [x for x in self.saved if name in x]
        if len(near) != 1:
            raise RuntimeError(f"more than one snippet fits: {', '.join(near[:5])}" if near else f"there is no snippet called {name[:60]}")
        return near[0]

    def save(self, step, window):
        self.whole()
        name, text = flat(names.clean(step.get("name") or "")).casefold(), step.get("text")
        if not name or len(name) > 60:
            raise RuntimeError("it needs a short name to save it under")
        if not isinstance(text, str) or not text.strip():
            raise RuntimeError("I need the text of the snippet itself. Copy it or read it to me, and say it again")
        if SECRET.search(name) or KEY.search(text):
            raise RuntimeError("that belongs in a password manager; snippets lie in a plain file")
        text = names.clean(text, lines=True).strip("\n")
        if len(text) > LONG or len(self.saved) >= KEEP and name not in self.saved:
            raise RuntimeError(f"a snippet can have {LONG:,} characters" if len(text) > LONG else f"there are {KEEP} snippets already. Delete one first")
        if self.saved.get(name) == text:
            return f"The snippet {name} is saved like that already."
        if name in self.saved and not self.host.approve(f"Replace the snippet {name}. The old text cannot be brought back", self.saved[name]):
            return "Left as it was."
        self.keep({**self.saved, name: text})
        return f"Saved as {name}, {len(text.splitlines())} line{'s' * (len(text.splitlines()) != 1)}."

    def put(self, step, window):
        name = self.known(step.get("name"))
        self.fits(window)
        lang = next((x for x in [names.language(step.get("lang")), self.by_title(getattr(window, "title", ""))[0]] if x), "")
        unit, deep = self.place(step, window, lang)
        first, *more = self.saved[name].split("\n")
        return self.insert("\n".join([first, *[unit * deep + x if x.strip() else "" for x in more]]), f"the snippet {name}", window) or "Left as it was."

    def list(self, step, window):
        self.whole()
        them = sorted(self.saved)
        return f"{len(them)} snippet{'s' * (len(them) != 1)}: {', '.join(them[:15])}" + f", and {len(them) - 15} more" * (len(them) > 15) + "." if them else "No snippets are saved yet."

    def drop(self, step, window):
        name = self.known(step.get("name"))
        was = self.saved[name]
        if not self.host.approve(f"Delete the snippet {name}. It cannot be brought back", was):
            return "Still there."
        if self.saved.get(name) != was:
            raise RuntimeError("that snippet changed while you were asked, so I deleted nothing")
        self.keep({k: v for k, v in self.saved.items() if k != name})
        return f"Deleted the snippet {name}."

    def keep(self, them):
        """Written beside it first, so a crash never leaves half a file, and then read back."""
        new = self.file.with_suffix(".new")
        try:
            new.write_text(json.dumps(them, ensure_ascii=False, indent=1), "utf-8")
            new.replace(self.file)
            now = json.loads(self.file.read_text("utf-8"))
        except (OSError, ValueError):
            raise RuntimeError("the file with your snippets could not be written")
        if now != them:
            raise RuntimeError("the file with your snippets does not say what I wrote")
        self.saved = now

    # ---- without a model ----
    def quick(self, text, window):
        """Everything but his own list needs a code file in front: "import tax from china" is no code anywhere else. "more": he may still go on, so nobody hurries."""
        if len(text) > 250 or not KEYS.search(text):
            return None
        if LIST.fullmatch(text):
            return dict(do="snippets", act="list")
        if window is None or str(getattr(window, "url", "") or "").startswith("http"):        # "Learn Node.js" is a page and no file
            return None
        step = self.certain(text)
        if not step:
            return None
        lang = self.by_title(getattr(window, "title", ""))[0]
        if step["act"] == "import" and (lang != "python" or step.pop("ours") is None):
            return None
        if step["act"] != "put" and (not lang or step["act"] not in render.CAN[lang]):
            return None
        try:
            self.fits(window, fast=True)
        except RuntimeError:
            return None
        return dict(step, do="snippets", more=True)

    def certain(self, text):
        if m := FUNCTION.fullmatch(text):
            step = dict(act="arrow" if m["arrow"] else "function", name=m["name"], args=self.given(m["args"]))
            return dict(step, **{"async": True} if m["async"] else {}, **dict(returns=m["back"]) if m["back"] else {})
        if m := CLASS.fullmatch(text):
            return dict(act="class", name=m["name"], fields=self.given(m["args"]))
        if m := FOR.fullmatch(text):
            return dict(act="for", over=m["over"])
        if TRY.fullmatch(text):
            return dict(act="try", **{"finally": True} if " finally" in text else {})
        if m := SWITCH.fullmatch(text):
            return dict(act="switch", on=m["on"])
        if m := PRINT.fullmatch(text):
            return dict(act="print", value=m["value"])
        if m := TODO.fullmatch(text):
            return dict(act="comment", text=m["text"], todo=True)
        if m := IMPORT.fullmatch(text):
            where = m["where"].replace(" dot ", ".")
            what = render.KNOWN.get(where, {}).get(m["what"].replace(" ", ""))
            return dict(act="import", what=what, **{"from": where}, ours=what)
        if m := PUT.fullmatch(text):
            name = flat(m["name"])
            return dict(act="put", name=name) if name in self.saved else None
        return None

    @staticmethod
    def given(said):
        """ "path and strict default true" """
        out = []
        for one in re.split(r" and ", said) if said else []:
            name, _, value = re.sub(r" default(?:s to| to| of)? ", "=", one).partition("=")
            out.append(dict(name=name, default=value) if value else name)
        return out

    def around(self):
        return f"His saved snippets: {', '.join(sorted(self.saved)[:20])}" if self.saved else ""

    def close(self):
        clipboard.close()

    def told(self, step):
        act, name = step.get("act"), flat(step.get("name"))[:60]
        return dict(save=f"Saved the snippet {name}", put=f"Wrote the snippet {name}", list="Looked at your snippets", drop=f"Snippet {name}").get(act) or f"Wrote code: {act} {name}".strip()

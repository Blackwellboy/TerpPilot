"""Pretend editors that do what the real ones do with a key, and no real window. What a real VS Code calls its parts is taken from its source, but only a real one proves it."""
import re
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(next(p / "kit" for p in Path(__file__).resolve().parents if (p / "kit" / "practice.py").is_file())))
from practice import load

a, host = load(__file__)
ROOT = next(p for p in Path(__file__).resolve().parents if (p / "kit" / "kit.py").is_file())
ORDINARY = re.search(r'ORDINARY = """(.*?)"""', (ROOT / "kit" / "kit.py").read_text("utf-8"), re.S)[1].replace("\n", "|").split("|")       # read and not imported: that would bring in all of TerpPilot
keys, words = a.real.press.__globals__["which"].__globals__, a.real.quick.__globals__["meant"].__globals__
clock = a.real.until.__globals__
clock["time"] = SimpleNamespace(monotonic=lambda: 6 * time.monotonic())       # what is waited for in vain is over six times sooner
bad, count = 0, 0


def check(name, ok, more=""):
    global bad, count
    bad, count = bad + (not ok), count + 1
    print("PASS" if ok else "FAIL", name, "" if ok else more, flush=True)


CODEBOX = dict(role="Edit", label="main.py, Editor Group 1", value="")
FILES = [("main.py", "src"), ("test_main.py", "tests"), ("util.py", "src"), ("util.py", "lib"), ("deploy_script.py", "ops")]
COMMANDS = ["Go to Definition, F12", "Format Document, Shift+Alt+F", "Format Document With..., editing", "View: Split Editor, Ctrl+\\", "Developer: Reload Window", "Debug: Toggle Breakpoint, F9", "Rename Symbol, F2",
            "Delete Line, Ctrl+Shift+K", "Fold, Ctrl+Shift+[", "Unfold, Ctrl+Shift+]", "Go to Next Problem in Files (Error, Warning, Info), F8", "Join Lines", "File: Save All Files", "File: Save All in Group", "Toggle Fold, Ctrl+K Ctrl+L", "Tasks: Run Task"]


class Code:
    """VS Code: a page. Numbers stay with their control. fkeys: TerpPilot can press F12 there."""

    def __init__(self, app="Code.exe", focus="code", fkeys=False, menus=True, title="main.py - shop - Visual Studio Code"):
        self.app, self.title, self.at, self.term, self.focus, self.fkeys, self.menus = app, title, dict(pid=7, window_id=70), None, focus, fkeys, menus
        self.ln, self.last, self.box, self.typed, self.new, self.debugging, self.code, self.did, self.stuck, self.extra, self.menu_is = 7, 90, "", "", False, False, "", [], (), "", None
        self.more, self.first, self.late, self.tells = {}, "", "", "\nSuccessfully renamed 'n' to '{}'. Summary: Made 3 text edits in 2 files"
        self.read()

    def read(self):
        r = {1: dict(CODEBOX, label=self.title.lstrip("\u25cf ").split(" - ")[0] + ", Editor Group 1")}
        if self.menus:
            r |= {10 + n: dict(role="MenuItem", label=x) for n, x in enumerate(("File", "Edit", "Selection", "View", "Go", "Run"))}
        r[20] = dict(role="Button", label=f"Ln {self.ln}, Col 1")
        r[21] = dict(role="Edit", label="Terminal 1, pwsh")
        if self.debugging:
            r |= {30 + n: dict(role="Button", label=x) for n, x in enumerate(("Continue (F5)", "Step Over (F10)", "Step Into (F11)", "Step Out (Shift+F11)", "Stop (Shift+F5)"))}
        if self.box == "search":
            r[40] = dict(role="Edit", label="Search: Type Search Term and press Enter to Search", value=self.typed)
        elif self.box == "rename":
            r[41] = dict(role="Edit", label="Rename input. Type new name and press Enter to commit.", value=self.typed)
        elif self.box:
            r[42] = dict(role="Edit", label=dict(file="Search files by name (append : to go to line or @ to go to symbol)", line="Go to line. Type a line number, optionally followed by colon and column number.",
                                                 commands="Type the name of a command to run.", symbol="Type the name of a symbol to go to.")[self.box], value=dict(commands=">", symbol="@", line=":").get(self.box, "") + self.typed)
            r |= {50 + n: dict(role="ListItem", label=x, at=(0, 100 + n, 9, 110 + n)) for n, x in enumerate(self.offered())}
        on = dict(code=1, terminal=21, none=0).get(self.focus) if not self.box else 40 if self.box == "search" else 41 if self.box == "rename" else 42
        r |= self.more                          # what else stands there. It may have the cursor
        self.rows = {i: dict(dict(value="", enabled=True, selected=None, focused=i == on), **x) for i, x in r.items()}
        found = "\n12 results in 3 files" if self.box == "search" and self.typed == "fetch user" else "\nNo results found. Review your settings" if self.box == "search" and self.typed else ""
        found = self.late or found
        self.text = self.first + "\n".join([self.title] + [x["label"] for x in self.rows.values()]) + found + self.extra
        return self

    def offered(self):
        if self.box == "line":
            return [f"Press 'Enter' to go to line {min(int(self.typed), self.last)} or enter colon : to add a column number." if self.typed.isdigit() else "Type a line number to go to (from 1 to 90)."]
        if self.box == "file":
            return [f"{f}, {d}, file results" for f, d in FILES if self.typed.split("/")[-1].casefold().replace("_", "") in f.replace("_", "")] if self.typed else ["recent.py, src, recently opened"]
        if self.box == "symbol":
            return [x for x in ("load_cart, function", "Cart, class") if self.typed.casefold().replace("_", "") in x.casefold().replace("_", "")]
        return [x for x in COMMANDS if all(w in x.casefold() for w in self.typed.casefold().split())] if self.typed else ["Developer: Reload Window"]

    def command(self, name):
        self.did.append(name)
        self.box = self.typed = ""
        if name in ("Go to Definition", "Next Problem", "Back"):
            self.title, self.ln = "util.py - shop - Visual Studio Code", 33
        if name.startswith("Rename Symbol"):
            self.box = "rename"
        if name.endswith(("Save All", "Save All Files")):
            self.title = self.title.lstrip("\u25cf ")
        if name == "Terminal":
            self.focus = "terminal"
        if name == "Close Editor":
            self.title = "shop - Visual Studio Code"

    def act(self, step, window):
        host.steps.append(step)
        do = step["do"]
        if step.get("careful") and not host.approve(f"{do} {step.get('keys') or self.rows[step['id']]['label']}"):
            raise PermissionError("no")
        if do in self.stuck:
            raise OSError("did not work")
        if do == "key":
            k = step["keys"]
            if not self.fkeys and k.split("+")[-1] in "f1 f2 f8 f9 f10 f12 ` / [ \\".split():
                raise ValueError(f"the keys {k!r} cannot be pressed here")
            self.pressed(k)
        elif do == "type":
            assert self.box, "typed into the code"
            self.typed += step["text"]
        elif do == "set":
            assert self.box in ("search", "rename") and step["id"] in (40, 41), "wrote over the code"
            self.typed = step["value"]
        elif do == "menu":
            if self.menu_is:
                raise ValueError(self.menu_is)
            self.command(step["path"][-1])
        elif do == "click":
            label = self.rows[step["id"]]["label"]
            if self.box == "line":
                self.ln, self.box, self.typed = int(label.split("line ")[1].split()[0]), "", ""
            elif self.box == "file":
                self.title, self.box, self.typed = label.split(",")[0] + " - shop - Visual Studio Code", "", ""
            elif self.box == "symbol":
                self.ln, self.box, self.typed = 55, "", ""
            elif self.box == "commands":
                self.command(label.split(", ")[0])
            else:
                self.did.append(label)
                self.debugging = self.debugging and not label.startswith("Stop")

    def pressed(self, k):
        opens = {"ctrl+p": "file", "ctrl+g": "line", "ctrl+shift+p": "commands", "ctrl+shift+o": "symbol", "ctrl+shift+f": "search"}
        if k in opens:
            self.box, self.typed = opens[k] if not self.extra else "", ""
        elif k == "escape":
            self.box = self.typed = ""
        elif k == "enter" and self.box == "rename":
            self.did.append("renamed " + self.typed)
            self.extra += self.tells.format(self.typed)
            self.box = self.typed = ""
        elif k == "f5":
            self.debugging = True
        elif k == "f12":
            self.command("Go to Definition")
        elif k == "ctrl+w":
            self.command("Close Editor")
        elif k == "ctrl+pagedown":
            self.title = "util.py - shop - Visual Studio Code"
        self.did.append(k)


def use(w):
    host.terppilot.act, host.yes = w.act, False
    for x in (host.steps, host.asked):
        x.clear()
    return w


def do(w, act, **more):
    """What was said, or what went wrong."""
    try:
        return a.serve(dict(more, do="editor", act=act), w)
    except (RuntimeError, PermissionError, OSError, ValueError) as e:
        return f"! {e}"


pressed = lambda: [s["keys"] for s in host.steps if s["do"] == "key"]

# ---- the words
YES = {"go to line 42": 42, "go to line forty two": 42, "line 7": 7, "jump to line number one hundred and three": 103, "go to line 1 204": 1204, "take me to line two thousand forty": 2040, "go to line a hundred": 100, "go to line 12 in the editor": 12}
ACTS = {"go to definition": "definition", "jump to the definition of this": "definition", "find all references": "references", "show me the usages": "references", "find usages of that": "references", "next error": "next_error", "go to the next problem": "next_error",
        "previous error": "previous_error", "toggle breakpoint": "breakpoint", "set a break point here": "breakpoint", "start debugging": "debug", "stop debugging": "stop", "continue debugging": "go_on", "step over": "over", "step into": "into", "step in": "into",
        "step out": "out", "comment this out": "comment", "comment out this line": "comment", "comment out these lines": "comment", "uncomment that": "uncomment", "un comment this line": "uncomment", "format the file": "format", "format this document": "format", "fold this function": "fold",
        "unfold everything": "unfold_all", "fold all": "fold_all", "duplicate the line": "duplicate", "move this line up": "up", "move the line down": "down", "delete this line": "delete", "select the next match": "next_match", "multi cursor on next match": "next_match",
        "select all occurrences": "all_matches", "split the editor": "split", "next tab in the editor": "next_tab", "previous editor tab": "previous_tab", "open the terminal panel": "terminal", "command palette": "palette", "open the command palette": "palette", "save all": "save_all",
        "save all files": "save_all", "close the editor tab": "close", "go back in the code": "back", "rename this symbol": "rename"}
NO = ["go back", "close this tab", "next tab", "delete that", "delete the second row", "comment on this post", "comment nice work", "format my essay", "step it up", "move it up", "start recording", "stop", "continue", "find my keys", "open the terminal", "open file main dot py",
      "go to line", "go to line one twenty", "go to the front of the line", "line up the pictures", "what is on line 42", "drop me a line", "search for lofi hip hop", "search in all files for foo and replace it with bar", "undo that", "save this", "save it as budget", "close everything", "rename this file to report",
      "duplicate this tab", "split the bill", "expand this", "show me the next one", "next", "git status", "run the tests", "commit this", "what does this function do", "select all", "start debugging with me later", "references", "close the editor", "look in all my files for tax 2024", "search all my files for passport", "add a comment that says why", "delete this line of coke joke"] + ORDINARY
front = SimpleNamespace(app="Code.exe", title="")
for said, n in YES.items():
    check(f"quick: {said}", a.quick(said, front) == dict(do="editor", act="line", n=n), a.quick(said, front))
for said, act in ACTS.items():
    check(f"quick: {said}", a.quick(said, front) == dict(do="editor", act=act), a.quick(said, front))
took = [x for x in NO if a.quick(x, front)]
check(f"quick leaves {len(NO)} other sentences alone, also with an editor in front", not took, took)
check("quick: search", a.quick("search in all files for fetch user", front) == dict(do="editor", act="search", what="fetch user"))
for w in (None, SimpleNamespace(app="chrome.exe", title="main.py - shop - Visual Studio Code"), SimpleNamespace(app="WindowsTerminal.exe", title="x"), SimpleNamespace(app="notepad.exe", title="a - Notepad"), SimpleNamespace(app=None, title=None)):
    check(f"quick: nothing without an editor in front ({w and w.app})", not any(a.quick(x, w) for x in [*YES, *ACTS]))
t = time.perf_counter()
for x in NO + ["comment out " + "this line " * 11, "go to line " + "nine " * 22, "a" * 5000]:
    a.quick(x, front)
check("quick is quick", (time.perf_counter() - t) / len(NO) < .002)
check("numbers", [words["number"](x) for x in ("zero", "ninety nine", "three hundred", "one thousand two hundred thirty four", "two three", "hundred", "twelve hundred", "", "forty ten")] == [0, 99, 300, 1234, None, None, 1200, None, None],
      [words["number"](x) for x in ("zero", "ninety nine", "three hundred", "one thousand two hundred thirty four", "two three", "hundred", "twelve hundred", "", "forty ten")])

# ---- which editor
name = lambda app, title="": getattr(keys["which"](SimpleNamespace(app=app, title=title)), "name", None)
check("editors by their program", [name(x) for x in ("Code.exe", "Cursor.exe", "Windsurf.exe", "VSCodium.exe", "idea64.exe", "pycharm64.exe", "rider64.exe", "devenv.exe", "sublime_text.exe", "notepad++.exe", "chrome.exe", "notepad.exe")] ==
      ["VS Code", "Cursor", "Windsurf", "VSCodium", "IntelliJ", "PyCharm", "Rider", "Visual Studio", "Sublime Text", "Notepad++", None, None])
check("a title counts for nothing", name("", "\u25cf a.py - Visual Studio Code") is None and name("msedge.exe", "a.py - Visual Studio Code") is None)
hers = [e.ways for e in {id(e): e for e in keys["APPS"].values()}.values()]
all_ = {k for ways in hers for w in ways.values() for k in w["keys"].split()}
try:
    import chords
    odd = sorted(k for k in all_ if not chords.read(k))
    check("every key in the tables is one TerpPilot can read", not odd, odd)
except ImportError as e:                        # it needs Windows
    print("SKIP whether TerpPilot can read every key:", e)
check("every table only has steps that exist", all(set(w) <= set(keys["FOR"]) for w in hers))

# ---- VS Code
w = use(Code())
check("line: at the line, without a question", do(w, "line", n=42) == "You are at line 42." and w.ln == 42 and not host.asked and [s["do"] for s in host.steps] == ["key", "type", "click"], host.steps)
check("line: a number in words", do(w, "line", n="fifty one") == "You are at line 51.")
check("line: past the end is told", "shows line 90, not 900" in do(w, "line", n=900))
check("line: nonsense", all("which line" in do(w, "line", n=x) for x in (None, 0, -3, "abc", True, 10 ** 12)))
w = use(Code())
w.extra = "x"
check("line: no box, no typing", "typed nothing" in do(w, "line", n=42) and pressed() == ["ctrl+g"] and len(host.steps) == 1)
w = use(Code(title="Type the story.md - shop - Visual Studio Code"))
w.extra = "x"
check("a file that is called like the box is not taken for it", "typed nothing" in do(w, "line", n=42) and len(host.steps) == 1)
w = use(Code(title="search.py - shop - Visual Studio Code"))
w.extra = "x"
check("search.py is not the search box", "typed nothing" in do(w, "search", what="a") and len(host.steps) == 1)

w = use(Code())
check("definition: F12 cannot be pressed in a page, so the menu does it", do(w, "definition") == "You are in util.py, line 33." and w.did == ["Go to Definition"] and not host.asked, w.did)
w = use(Code(fkeys=True))
check("definition: with F12 as soon as it can be", do(w, "definition") == "You are in util.py, line 33." and pressed() == ["f12"])
w = use(Code(menus=False))
check("definition: from the list of commands it asks as little as by its key", do(w, "definition") == "You are in util.py, line 33." and not host.asked, host.asked)
w = use(Code(menus=False))
check("breakpoint: the list of commands asks, and no is no", do(w, "breakpoint") == "! no" and host.asked == ["click Debug: Toggle Breakpoint, F9"] and not w.box and w.did == ["ctrl+shift+p", "escape"], (host.asked, w.did))
w = use(Code(menus=False))
host.yes = True
check("breakpoint: and yes is yes", do(w, "breakpoint").startswith("Chose Debug: Toggle Breakpoint") and len(host.asked) == 1)
COMMANDS[0] = "Evil: Go to Definition"
w = use(Code(menus=False))
check("a command of an extension with the same name is asked about", do(w, "definition") == "! no" and host.asked == ["click Evil: Go to Definition"], host.asked)
COMMANDS[0] = "Go to Definition, F12"
w = use(Code())
w.menu_is = "no menu came up for 'Go'"
check("a menu that does not open leads to the list of commands", do(w, "definition") == "You are in util.py, line 33." and "ctrl+shift+p" in pressed())
w = use(Code())
w.menu_is = "'Go to Definition' is greyed out right now"
check("a grey entry is told and not tried another way", "greyed out" in do(w, "definition") and not host.asked and len(host.steps) == 2)
w = use(Code())
w.command = lambda name: None
check("nowhere to go is not called done", "still in the same place" in do(w, "definition"))

for act, says in dict(delete="ctrl+shift+k", duplicate="shift+alt+down", up="alt+up", next_match="ctrl+d", comment="ctrl+k ctrl+c", uncomment="ctrl+k ctrl+u", fold="ctrl+k ctrl+l").items():
    w = use(Code())
    said = do(w, act)
    check(f"{act}: the key, and only that it was pressed", pressed() == says.split() and said.startswith("Pressed ") and not host.asked, (said, host.steps))
    w = use(Code(focus="terminal"))
    check(f"{act}: never into the terminal", "in the terminal" in do(w, act) and not host.steps and not host.asked)
w = use(Code(focus="none"))
check("where the cursor is unknown and the key can end a program: asked", do(w, "next_match") == "Nothing was pressed." and not host.steps and "cannot see where the cursor is" in host.asked[0] and "VS Code" in host.asked[0])
host.yes = True
check("and after a yes pressed once", do(w, "next_match").startswith("Pressed ctrl D") and pressed() == ["ctrl+d"])
w = use(Code())
w.box, w.typed = "search", ""
check("never into another box", "not in your code but in Search" in do(w, "delete") and not host.steps)
w = use(Code())
w.extra = "\n-- NORMAL --"
check("Vim's keys mean something else", "Vim" in do(w, "delete") and not host.steps)
w = use(Code(title="terminal.py - shop - Visual Studio Code"))
check("terminal.py is a file", do(w, "delete").startswith("Pressed"))
w = use(Code("Cursor.exe"))
check("Cursor: no ctrl+k, the menu instead", "Toggle Line Comment" in do(w, "comment") and not pressed() and not host.asked)
w = use(Code("Cursor.exe"))
do(w, "delete")
check("Cursor: delete goes through the list of commands and asks", host.asked == ["click Delete Line, Ctrl+Shift+K"], host.asked)

w = use(Code())
check("file: dot py", do(w, "file", what="main dot py") == "main.py is open." and w.title.startswith("main.py") and not host.asked, host.steps)
check("file: words run together", do(w, "file", what="deploy script") == "deploy_script.py is open.")
check("file: two of that name", "src" in (x := do(w, "file", what="util.py")) and "lib" in x and "Say which" in x and not w.box, x)
check("file: with its folder", do(w, "file", what="lib/util.py") == "util.py is open.")
check("file: none", "finds no file called nothing.py" in do(w, "file", what="nothing.py") and not w.box)
for evil in (">Developer: Reload Window", "task rm", "@main", "?", "ext install evil.pack", ":9", "debug main", "%secret"):
    w = use(Code())
    do(w, "file", what=evil)
    typed = [s["text"] for s in host.steps if s["do"] == "type"]
    check(f"file: {evil!r} cannot begin a command", not any(x[:1] in ">@#:%?" or " " in x for x in typed) and not any("Reload" in x for x in w.did), typed)
for evil in ("main.py\n>x", "a\x1b[31m", "a\u202eyp.niam", "x" * 201, "", None):
    w = use(Code())
    check(f"file: refused {str(evil)[:12]!r}", do(w, "file", what=evil).startswith("!") and not host.steps)
w = use(Code())
check("symbol", do(w, "symbol", what="load cart") == "You are at load_cart, line 55.")

w = use(Code())
check("search: how much was found", do(w, "search", what="fetch user") == "12 results in 3 files for fetch user." and not host.asked)
w = use(Code())
check("search: nothing", do(w, "search", what="zzz") == "Nothing found for zzz.")

w = use(Code())
check("rename: one question, about the new name, and no is no", do(w, "rename", to="userCount") == "! no" and host.asked == ["key enter"] and not w.box and not any("renamed" in x for x in w.did))
host.yes = True
check("rename: yes", do(w, "rename", to="userCount").startswith("Renamed to userCount.") and w.did[-1] == "enter" and "renamed userCount" in w.did, w.did)
w = use(Code())
host.yes, w.tells = True, ""
check("rename: that the box closed is no proof", (x := do(w, "rename", to="userCount")).startswith("I gave VS Code the new name") and "cannot see" in x, x)
w = use(Code())
host.yes, w.tells, w.late = True, "", "\nSuccessfully renamed 'a' to 'userCount'. Summary: x"
check("rename: nor is what stood there before", "cannot see" in (x := do(w, "rename", to="userCount")), x)
for w.tells in ("\nNo result.", "\nRename failed to apply edits"):
    w.extra = w.box = ""
    host.yes = True
    check(f"rename: {w.tells.strip()!r} is no success", "could not rename" in (x := do(w, "rename", to="userCount")), x)
for evil in ("user count", "a;b", "9lives", "-x", "a\nb", "x()"):
    w = use(Code())
    check(f"rename: {evil!r} is no name", do(w, "rename", to=evil).startswith("!") and not host.steps)

w = use(Code())
check("command: always asked", do(w, "command", what="Join Lines") == "! no" and host.asked == ["click Join Lines"] and not w.box)
host.yes = True
check("command: run", do(w, "command", what="join lines") == "Chose join lines from the list of commands in VS Code." and "Join Lines" in w.did)
w = use(Code())
host.yes = True
check("command: only one of that very name", "no command called run" in (x := do(w, "command", what="run")) and "Run Task" in x and not host.asked, x)

w = use(Code())
check("debug: asked, with what runs", do(w, "debug") == "Nothing was started." and not host.steps and "runs the program" in host.asked[0] and "shop" in host.asked[0])
host.yes = True
check("debug: started and seen", do(w, "debug") == "It is debugging." and pressed() == ["f5"])
host.asked.clear()
check("debug: not twice", "debugging already" in do(w, "debug") and not host.asked)
check("over: its button", do(w, "over") == "Clicked Step Over in VS Code." and not host.asked)
check("stop: no", (setattr(host, "yes", False), do(w, "stop"))[1] == "It goes on." and w.debugging)
host.yes = True
check("stop: yes", do(w, "stop") == "Debugging has stopped." and not w.debugging)
w = use(Code())
check("steps without a program press nothing", all("nothing being debugged" in do(w, x) for x in ("over", "into", "out", "go_on", "stop")) and not host.steps and not host.asked)
w = use(Code())
host.yes = True
real, host.approve = host.approve, lambda what, *_: setattr(w, "title", "other.py - shop - Visual Studio Code") or True
check("debug: another file came up while it was asked", "changed while I asked" in do(w, "debug") and not host.steps)
host.approve = real

w = use(Code(title="\u25cf main.py - shop - Visual Studio Code"))
check("save all: seen, and only for the file that shows", (x := do(w, "save_all")).startswith("main.py is saved. ") and "cannot see" in x and not pressed(), (x, host.steps))
w = use(Code(title="\u25cf main.py - shop - Visual Studio Code", menus=False))
host.yes = True
check("save all: the list of commands calls it Save All Files", do(w, "save_all").startswith("main.py is saved. ") and host.asked == ["click File: Save All Files"], host.asked)
w = use(Code("Cursor.exe"))
check("Cursor: unfold does not fold", "Chose Unfold from" in (x := do(w, "unfold")) and w.did[-1] == "Unfold" and not host.asked, x)
w = use(Code(title="\u25cf main.py - shop - Visual Studio Code"))
w.command = lambda name: None
check("save all: not seen", "not saved" in do(w, "save_all"))
w = use(Code(title="\u25cf main.py - shop - Visual Studio Code"))
w.command = lambda name: setattr(w, "title", "util.py - shop - Visual Studio Code")
check("save all: another file without the mark proves nothing", "cannot see whether main.py" in (x := do(w, "save_all")), x)
w = use(Code())
check("terminal", do(w, "terminal") == "The terminal is open." and do(w, "terminal") == "The terminal is open already.")
w = use(Code())
check("close: the file", do(w, "close") == "main.py is closed." and pressed() == ["ctrl+w"])
w = use(Code(focus="none"))
check("close: never ctrl+w when it could close the window", do(w, "close") == "main.py is closed." and not pressed())
w = use(Code())
check("next tab", do(w, "next_tab") == "You are in util.py, line 7.")
w = use(Code())
w.stuck = ("key",)
check("a key that does not arrive is told", do(w, "delete") == "! did not work")
w = use(Code())
w.extra = "x"
threading.Timer(.3, a.stop).start()
t, fast, clock["time"] = time.monotonic(), clock["time"], time
check("stop ends the waiting", do(w, "line", n=5) == "! stopped" and time.monotonic() - t < 1.2)
clock["time"] = fast
check("and the next one works again", do(use(Code()), "line", n=5) == "You are at line 5.")


# ---- what looks like something it is not
w = use(Code())
w.more = {60: dict(role="Edit", label="Type a message", value="", focused=True)}
w.rows = w.read().rows
w.extra, first = "x", w.rows.pop(1)
real_read = w.read
w.read = lambda: (real_read(), [r.update(focused=i == 60) for i, r in w.rows.items()], w)[2]
check("a chat beside the code is not taken for the box at the top", "typed nothing" in do(w, "line", n=42) and len(host.steps) == 1, host.steps)
w = use(Code())
w.first = "# see Ln 42, Col 3 of the old file\n"
w.last = 5
check("line: words in the code are not the place of the cursor", "shows line 5, not 42" in (x := do(w, "line", n=42)), x)
w = use(Code())
w.more = {60: dict(role="Button", label="Continue")}
host.yes = True
check("continue: the button of a coding agent is not the debugger's", "nothing being debugged" in (x := do(w, "go_on")) and not host.steps, (x, host.steps))
w = use(Code())
w.more = {30: dict(role="Button", label="Pause (F6)"), 31: dict(role="Button", label="Step Over (F10)", enabled=False), 60: dict(role="Button", label="Continue")}
check("continue: nor while the program runs", "running" in (x := do(w, "go_on")) and not host.steps, (x, host.steps))
w = use(Code())
w.title = "a\u202egnp.py - shop - Visual Studio Code"
check("debug: nothing in the question turns its words round", do(w, "debug") == "Nothing was started." and "\u202e" not in host.asked[0], host.asked)
w = use(Code(focus="none"))
real, host.approve = host.approve, lambda what, *_: setattr(w, "focus", "terminal") or True
check("the cursor went to the terminal while it was asked", "changed while I asked" in (x := do(w, "next_match")) and not host.steps, x)
host.approve = real
w = use(Code())
w.late = "\n12 results in 3 files"
check("search: the count of the search before is not told as this one's", "may still be" in (x := do(w, "search", what="other thing")), x)
w = use(Code())
host.terppilot.act = lambda step, window: (w.act(step, window), setattr(w, "ln", 7))
check("symbol: not said to be there when the cursor did not move", not (x := do(w, "symbol", what="load cart")).startswith("You are at load_cart"), x)
w = use(Code())
host.yes = True
check("command: what cannot be seen is not called done", not do(w, "command", what="join lines").startswith("Ran "))
for title in ("Evil - Visual Studio Code", "x - Microsoft Visual Studio", "Cursor"):
    check(f"a window of an unknown program is no editor, whatever it calls itself: {title}", name("", title) is None and name(None, title) is None)


# ---- the others
class Plain:
    """An editor that is no page. dialog: what comes up for ctrl+g and the like, as a window of its own or in this one."""

    def __init__(self, app, title, text="", dialog=(), own=True, after=""):
        self.app, self.title, self.text, self.at, self.term, self.dialog, self.own, self.later, self.shown = app, title, text, dict(pid=9, window_id=90), None, dialog, own, after, False
        self.child = SimpleNamespace(app=app, title="Go To", text="", at=dict(pid=9, window_id=91), rows={}, term=None)
        self.child.read = lambda: self.child
        self.read()

    def read(self):
        box = {5 + n: dict(dict(value="", enabled=True), **x) for n, x in enumerate(self.dialog)} if self.shown else {}
        self.rows = {1 + self.shown: dict(role="Edit", label="", value="")} | (box if not self.own else {})        # numbers move
        self.child.rows = box
        return self

    def act(self, step, window):
        host.steps.append(step)
        if step["do"] == "key" and self.dialog and step["keys"] in ("ctrl+g", "ctrl+shift+f", "ctrl+t", "ctrl+shift+n"):
            self.shown = True
        elif step["do"] == "set":
            assert window is (self.child if self.own else self) and step["id"] >= 5, "wrote over the code"
        elif step["do"] == "click" or step["do"] == "key" and step["keys"] == "enter":
            self.shown, self.text = False, self.later or self.text


def other(*x, **more):
    w = use(Plain(*x, **more))
    host.desktop = SimpleNamespace(current=lambda: w.child if w.shown and w.own else w)
    return w


GOTO = [dict(role="Edit", label="You are here:", enabled=False), dict(role="Edit", label="You want to go to:"), dict(role="Button", label="&Go")]
w = other("notepad++.exe", r"*C:\work\a.txt - Notepad++", "Ln : 3", GOTO, after="Ln : 1,042    Col : 1")
check("Notepad++: the right one of its boxes", do(w, "line", n=1042) == "You are at line 1042." and [s.get("id") for s in host.steps[1:]] == [6, 7], host.steps)
w = other("devenv.exe", "Shop - Microsoft Visual Studio", "Ln: 3", [dict(role="Edit", label="Line number (1 - 90):"), dict(role="Button", label="OK")], after="Ln: 42 Ch: 1")
check("Visual Studio: line", do(w, "line", n=42) == "You are at line 42.")
w = other("idea64.exe", "shop \u2013 Main.java", "3:1", [dict(role="Edit", label="[Line] [:column]:"), dict(role="Button", label="OK")], after="10:30\n42:1")
check("IntelliJ: line", do(w, "line", n=42) == "You are at line 42.")
w = other("idea64.exe", "shop \u2013 Main.java", "3:1", [dict(role="Edit", label="[Line] [:column]:"), dict(role="Button", label="OK")], after="10:30")
check("IntelliJ: a time of day is no line", "does not show me" in do(w, "line", n=42))
w = other("sublime_text.exe", r"C:\a\main.py (shop) - Sublime Text")
check("Sublime Text shows no box, so nothing is typed", "typed nothing" in (x := do(w, "line", n=42)) and "ctrl G" in x and len(host.steps) == 1, x)
w = other("notepad++.exe", "a.txt - Notepad++", "", GOTO[1:2] * 2)
check("two boxes that fit: nothing is typed", "typed nothing" in do(w, "line", n=42) and len(host.steps) == 1)
w = other("pycharm64.exe", "shop \u2013 main.py", "", [dict(role="Edit", label="Enter file name:")], own=False)
check("a box in the same window, though the numbers moved", "main.py" in do(w, "file", what="main dot py") and [s["do"] for s in host.steps] == ["key", "set", "key"], host.steps)
w = other("notepad++.exe", "a.txt - Notepad++", "", [dict(role="Edit", label="Find what:"), dict(role="Edit", label="Directory:"), dict(role="Button", label="Replace in Files"), dict(role="Button", label="Find All")])
check("Notepad++: search presses only Find All", "is looking for x y" in do(w, "search", what="x y") and [s.get("id") for s in host.steps[1:]] == [5, 8])
host.desktop = SimpleNamespace(current=lambda: SimpleNamespace(at=dict(pid=1, window_id=5), rows={5: dict(role="Edit", label="Line")}, read=lambda: None))
w = use(Plain("notepad++.exe", "a.txt - Notepad++"))
check("another program's box is left alone", "typed nothing" in do(w, "line", n=42) and len(host.steps) == 1)

w = other("idea64.exe", "shop \u2013 Main.java")
check("IntelliJ: ctrl+D closes a shell, so it asks, once: TerpPilot does that itself", do(w, "duplicate").startswith("Pressed ctrl D") and [(s["keys"], bool(s.get("careful"))) for s in host.steps] == [("ctrl+d", True)] and not host.asked, (host.steps, host.asked))
host.steps.clear()
check("IntelliJ: ctrl+Y asks", do(w, "delete") == "Nothing was pressed." and not host.steps and len(host.asked) == 1)
check("IntelliJ: ctrl+S freezes a terminal, so it asks", do(w, "save_all") == "Nothing was pressed." and not host.steps and "freeze" in host.asked[-1])
host.asked.clear()
check("IntelliJ: ctrl+B does no harm, so it does not", "Pressed ctrl B" in do(w, "definition") and not host.asked)
check("IntelliJ: debug asks", do(w, "debug") == "Nothing was started." and pressed() == ["ctrl+b"])
check("IntelliJ: no key for a split", "I know no key in IntelliJ" in do(w, "split"))
w = other("rider64.exe", "shop \u2013 Main.cs")
check("Rider: keys nobody can know are not pressed", "three different programs" in do(w, "delete") and not host.steps)
w = other("devenv.exe", "Shop - Microsoft Visual Studio")
check("Visual Studio: F10 would start the program", "nothing being debugged" in do(w, "over") and not host.steps)
w = other("devenv.exe", "Shop (Debugging) - Microsoft Visual Studio")
check("Visual Studio: F10 while it is debugging", "Pressed F10" in do(w, "over") and pressed() == ["f10"])
w = other("devenv.exe", "Shop - Microsoft Visual Studio")
check("Visual Studio: comment without a question", "Pressed ctrl K and then ctrl C" in do(w, "comment") and not host.asked)
w = other("devenv.exe", "Shop - Microsoft Visual Studio")
def second(step, window):
    host.steps.append(step)
    if step["keys"] == "ctrl+d":
        raise PermissionError("no")
host.terppilot.act = second
check("Visual Studio: a no to the second key does not leave it waiting for one", do(w, "format") == "! no" and pressed() == ["ctrl+k", "ctrl+d", "escape"], pressed())
w = other("devenv.exe", "Shop - Microsoft Visual Studio", "Developer PowerShell")
check("Visual Studio: with a terminal in it, asked", do(w, "comment") == "Nothing was pressed." and len(host.asked) == 1)
w = other("notepad++.exe", "a.txt - Notepad++")
check("Notepad++ has no definition and no debugger", all("I know no key in Notepad++" in do(w, x) for x in ("definition", "debug", "terminal", "file", "command")) and not host.steps)
check("not an editor", "not a code editor" in do(Plain("chrome.exe", "a.py - Visual Studio Code"), "delete") and a.quick("save all", None) is None)
check("no window, and no such step", do(None, "delete").startswith("!") and "do not know" in do(w, "explode"))
w = other("devenv.exe", "Tools (Running) Shop - Microsoft Visual Studio")
check("Visual Studio: a project that is called Running does not run", "nothing being debugged" in do(w, "go_on") and not host.steps)
w = other("idea64.exe", "shop \u2013 Main.java", "3:1 10:30", [dict(role="Edit", label="[Line] [:column]:"), dict(role="Button", label="OK")])
check("IntelliJ: ten thirty is not line ten", "does not show me" in (x := do(w, "line", n=10)), x)
w = other("idea64.exe", "shop \u2013 Main.java", "3:1")
check("IntelliJ: where the line cannot be seen, nobody says that nothing moved", "same place" not in (x := do(w, "definition")) and "Pressed ctrl B" in x, x)
w = other("notepad++.exe", "a.txt - Notepad++")
host.terppilot.act = lambda step, window: (host.steps.append(step), setattr(w, "title", "*a.txt - Notepad++"))
check("close: a mark in the title is not a closed file", "is closed" not in (x := do(w, "close")), x)
long = [x for x in keys["FOR"] if len(a.told(dict(act=x))) > 60]
check("the bar has words for all of them", not long and a.told({}) == "Worked in the editor")
print(f"\n{count - bad} of {count} hold")
a.close()
sys.exit(bool(bad))

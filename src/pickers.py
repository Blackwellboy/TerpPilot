"""File windows: choosing a file for an upload, saving under a name in a folder, and what to do with a download once it is there.

The Open and Save windows belong to Windows, not to the app, and their controls have the same numbers everywhere. So they are filled in
directly: no model, no mouse, no keyboard, and the app may stay in the background. What came of it is read back from the disk.
"""
import ctypes as c
import os
import re
import time
import unicodedata
from ctypes import wintypes as w
from pathlib import Path
from types import SimpleNamespace

import effects
import knobs
import native
import page
import privacy
import reflex
import system
import undo
import words
from habits import PARTIAL, wanted, written_to
from pc import Declined, Trouble
from system import CALLED, KINDS, listed, until

u = c.WinDLL("user32")                      # handles of its own, so the types set here change nothing for the other parts
H, P = w.HWND, c.c_void_p
for f, args, back in ((u.GetDlgItem, [H, c.c_int], H), (u.GetDlgCtrlID, [H], c.c_int), (u.GetWindow, [H, w.UINT], H), (u.PostMessageW, [H, w.UINT, w.WPARAM, w.LPARAM], w.BOOL), (u.IsWindow, [H], w.BOOL), (u.IsWindowVisible, [H], w.BOOL),
                      (u.IsWindowEnabled, [H], w.BOOL), (u.GetWindowThreadProcessId, [H, P], w.DWORD), (u.EnumWindows, [native.PROC, w.LPARAM], w.BOOL), (u.EnumChildWindows, [H, native.PROC, w.LPARAM], w.BOOL),
                      (u.SendMessageTimeoutW, [H, w.UINT, w.WPARAM, w.LPARAM, w.UINT, w.UINT, P], w.LPARAM), (u.GetMenu, [H], P), (u.GetSubMenu, [P, c.c_int], P), (u.GetMenuItemCount, [P], c.c_int), (u.GetMenuItemID, [P, c.c_int], w.UINT),
                      (u.GetMenuStringW, [P, w.UINT, w.LPWSTR, c.c_int, w.UINT], c.c_int), (u.GetMenuState, [P, w.UINT, w.UINT], w.UINT)):
    f.argtypes, f.restype = args, back

NAME, SAVE_NAME, FOLDER, TYPE, ADDRESS = 1148, 1001, 1152, 1136, 1001       # the box for the name: when opening, when saving, when choosing a folder. The list of file types. The bar that says which folder is showing
OK, CANCEL, YES, NO = 1, 2, 6, 7
FOR = dict(file="choosing a file", save="saving", folder="choosing a folder")
ENDING = re.compile(r"\.(?=\w*[a-z])\w{1,8}$", re.I)            # "notes.txt" has one, "version 1.2" has not
SAVES, ATTACHES = re.compile(r"save (?:a copy )?as\b", re.I), re.compile(r"(?:attach|insert|upload|import)\b.*\b(?:files?|pictures?|images?|documents?)\b|attach\b", re.I)
THING = r"(?:files?|photos?|pictures?|images?|videos?|media|documents?|attachments?|resume|cv)"
# The button a page has for it, the surest first. A bare "Upload" is left out: often that is the one that sends off what was chosen.
CHOOSE = [re.compile(p, re.I) for p in (r"(?:choose|select|browse for) (?:a )?files?\b", rf"attach(?: (?:a |your )?{THING})?\b", rf"(?:add|upload|insert)\b.*\b{THING}\b", r"browse(?: (?:files?|(?:my|your|this) (?:computer|device|pc)))?$")]
HANDS_IN = re.compile(r"\b(?:attach|upload|add|choose|pick|select|use|insert|import|open|load|put|send|share|submit|drop|include|give)(?:s|ed|ing)?\b", re.I)
RECENT = re.compile(r"\b(?:last(?! (?:year|month|week|night)\b)|latest|newest|(?:most )?recent|just (?:now|took|made|saved|wrote|recorded|downloaded|exported|finished))\b", re.I)       # not "just attach the letter"
DAY = re.compile(rf"\b(?:{system.WHEN})\b", re.I)
ENDS = set().union(*KINDS.values())
FORMAT = ENDS | set(KINDS) | set(CALLED) | set("draft template default copy text word excel jpeg".split())      # "save it as a draft", "as word": how to save it, not what to call it
REFUSES = re.compile(r"^\W*(?:no|don't|do not|cancel|close|nein|abbrechen|non|annuler|cancelar)\b", re.I)
THERE = r"downloads|documents|desktop|pictures|videos|music"
HERE = r"(?: (?:here|to (?:this|it|that|the (?:mail|email|message|post|chat|page|form))))?"
READY = r"(?:when|once|as soon as|after) (?:it|that|this|(?:the|my) (?:download|file))(?:'s| is| has)? (?:been )?(?:done|finished|ready|there|complete|completed|downloaded|finishes|completes)(?: downloading)?"
THEN = re.compile(rf"(?:({READY}) )?(open|show|move|put|copy) (?:me )?(it|that|the file|(?:the|my) download)(?: (?:in|into|to) (?:the |my )?(.+?)(?: folder)?)?(?: ({READY}))?")
NEWEST = re.compile(rf"(?:attach|upload|choose|pick|select|use|insert|add) (?:the |my )?(?:last|latest|newest|most recent) (?:(two|three|four|five|\d) )?({system.THINGS})s?(?: i (?:just )?(?:took|made|recorded|downloaded|saved))?{HERE}")
FOUND = re.compile(rf"(?:attach|upload|choose|pick|select|use|insert) (?:it|that|that one|(?:the )?(first|second|third|fourth)(?: one)?){HERE}")
KEEP = re.compile(rf"save (?:it|this|that|the file|this file|the document|this document)(?: (?:as|under(?: the name)?) (?!(?:an?|the|my) )(.+?))?(?: (?:on|in|to|into) (?:the |my )?(?:({THERE})(?: folder)?|(.+?) folder))?")


def named(path, want):
    """A stated extension is part of the name. Keep punctuation and digits in file names."""
    name = os.path.basename(path)
    plain = lambda s: unicodedata.normalize("NFC", s.casefold())
    return plain(want) == plain(name) or not ENDING.search(want) and plain(want) == plain(ENDING.sub("", name))


def send(h, message, a=0, b=0):
    out = c.c_size_t()
    return out.value if u.SendMessageTimeoutW(h, message, a, b, 2, 1000, c.byref(out)) else -1


def text(h):
    b = c.create_unicode_buffer(4000)
    send(h, 0x0D, 4000, c.addressof(b))
    return b.value


def tops():
    """Every visible window of the plain dialog kind, the front one first."""
    out = []
    u.EnumWindows(native.PROC(lambda h, _: out.append(h) or True if u.IsWindowVisible(h) and native.kind(h) == "#32770" else True), 0)
    return out


def file_window(h):
    """What this dialog asks for, if it is one of the file windows of Windows.
    The windows for Find, Replace, Print, Font and Run have boxes with the same numbers, but not the frame that shows the files."""
    found, frame, ok = {}, [], u.GetDlgItem(h, OK)

    def one(x, _):
        n, kind = u.GetDlgCtrlID(x), native.kind(x)
        if kind == "DUIViewWndClassName":
            frame.append(x)
        if n in (NAME, SAVE_NAME, FOLDER, TYPE):
            if kind == "Edit":
                found[n] = x
            elif kind == "ComboBox" and n == TYPE:
                found[TYPE] = x
            elif kind == "ToolbarWindow32" and n == ADDRESS:
                found["address"] = x
        return True
    if ok:
        u.EnumChildWindows(h, native.PROC(one), 0)
    box = found.get(NAME) or (found.get(SAVE_NAME) or found.get(FOLDER) if frame else None)
    if box:
        older = "save" if re.search("save|speicher|enregistr|guardar|salva|opslaan|zapisz|spara|lagre|gem som|kaydet|uložit|mentés|tallenna|сохран|зберег|保存|儲存|另存|저장", (text(ok) + " " + text(h)).replace("&", ""), re.I) else "file"          # an older window for saving has the same boxes as one for opening
        kind = "save" if box == found.get(SAVE_NAME) else "folder" if box == found.get(FOLDER) and TYPE not in found else older
        return SimpleNamespace(at=h, kind=kind, box=box, ok=ok, title=text(h), address=found.get("address"), type=found.get(TYPE))


def all_files(hwnd):
    """Opera shows a small window of its own first, with his last files. The button in it that leads to all files, or nothing."""
    mine, a = [], page.client()
    u.EnumWindows(native.PROC(lambda h, _: mine.append(h) or True if h != hwnd and u.GetWindow(h, 4) == hwnd and u.IsWindowVisible(h) and native.kind(h) == "Chrome_WidgetWin_1" else True), 0)
    for h in mine:
        try:
            found = a.ElementFromHandle(h).FindAll(4, a.CreateTrueCondition())
            parts = [(found.GetElement(i).CurrentClassName or "", found.GetElement(i)) for i in range(min(found.Length, 200))]
        except (page.comtypes.COMError, ValueError):            # it is just coming up
            continue
        if any(k.startswith("EasyFiles") for k, _ in parts):
            return next((e for k, e in parts if "showAllTile" in k or k == "GxButton"), None)          # GX has two more of these behind it: settings and close
    return None


def owners(h):
    """The window itself and those it belongs to: the last one is the app's own."""
    out = [h]
    while (h := u.GetWindow(h, 4)) and h not in out:
        out.append(h)
    return out


def question(h):
    """The words of a small box, and the numbers of its buttons. New ones are drawn as one picture and only described, older ones have real buttons."""
    a, said, buttons = page.client(), [], {n for n in (OK, CANCEL, YES, NO) if u.GetDlgItem(h, n)}
    try:
        found = a.ElementFromHandle(h).FindAll(4, a.CreateTrueCondition())
        for e in (found.GetElement(i) for i in range(min(found.Length, 60))):
            if e.CurrentControlType == 50020 and e.CurrentName:
                said.append(e.CurrentName)
            elif m := re.fullmatch(r"CommandButton_(\d+)", e.CurrentAutomationId or ""):
                buttons.add(int(m[1]))
    except (page.comtypes.COMError, ValueError):
        pass
    return " ".join(" ".join(said).split()), buttons


def press(h, n):
    b = u.GetDlgItem(h, n)
    u.PostMessageW(h, *((0x111, n, b) if b else (0x466, n, 0)))


def bare(label):
    return re.sub(r"\s*(?:\t.*|\.{3}|\u2026)$", "", str(label).replace("&", "")).strip().casefold()


def commands(menu, path=()):
    """The entries of a classic menu, as (path, number), without opening it."""
    name = c.create_unicode_buffer(200)
    for i in range(max(0, u.GetMenuItemCount(menu))):
        u.GetMenuStringW(menu, i, name, 200, 0x400)
        here, sub = path + (bare(name.value),), u.GetSubMenu(menu, i)
        if sub and len(path) < 3:
            yield from commands(sub, here)
        elif not sub and not u.GetMenuState(menu, i, 0x400) & 3:        # not a grey one
            yield here, u.GetMenuItemID(menu, i)


class Pickers:
    DO, SLOW = {"pick"}, 15                     # SLOW: so many seconds a site gets to send the file after a press
    SHORT = '''pick: "save it as", "attach my", "upload": opens the file window itself, so no menu or find first. {"do":"pick","act":"file","kind":"picture","words":"passport","with":5} his file; "with" opens the window: id, menu path or keys. {"do":"pick","act":"save","name":"budget","in":"desktop","with":["File","Save As..."]} {"do":"pick","act":"download","then":"open"}
More: a folder, several or found files, move a download.'''
    WHEN = re.compile(r"(?i)\b(?:(?:attach|upload|add)\b.*\b(?:last|these|those|both|all|two|three|four)|download\w*\b.*\b(?:move|put)\b.*)\b")          # his words that need all of PROMPT at once
    PROMPT = '''
    Never click or type in a file window (Open, Save as, upload), use pick. "with" opens it: a control's id, a menu path, or keys ("f12" in Office).
    {"do":"pick","act":"file","kind":"screenshot","with":5}     his file. kind, words, in, when as for sys find; "count":3 for the last three; or "n":2 or [1,2] of the found files
    {"do":"pick","act":"save","name":"budget","in":"desktop","with":["File","Save As..."]}     name and in only if he said them
    {"do":"pick","act":"folder","in":"documents/taxes"}
    {"do":"pick","act":"download","then":"open"}     once the download is there: open, show, or move with "to":"documents". Without then it is found file 1
    When one of these is last, end with done and no expect.'''

    def __init__(self, host):
        self.host, self.halt, self.did = host, False, ""

    def serve(self, step, window):
        do = dict(file=self.file, save=self.save, folder=self.folder, download=self.download).get(str(step.get("act") or "file"))
        if do is None:
            raise Trouble(f"there is no {step.get('act')!r} for pick")
        self.halt, self.did = False, ""
        back = do(step, window)
        if step.get("act") != "download" and self.did:
            undo.note(self.host, "other", f"I {self.did[0].lower()}{self.did[1:]}")
        return back

    def told(self, step):
        return self.did or dict(save="Saving it", folder="Choosing the folder", download="Waiting for the download").get(step.get("act"), "Choosing the file")

    def stop(self):
        self.halt = True

    def close(self):
        self.halt = True

    def around(self):
        b = self.find(None)
        return f'A file window is open in front: "{b.title}", for {FOR[b.kind]}. Use pick.' if b else ""

    @property
    def files(self):
        s = getattr(self.host, "system", None)
        if s is None:
            raise Trouble("the part that knows his files is switched off")
        return s

    # ---- the file window ----------------------------------------------------
    def find(self, window):
        """The file window that belongs to this window, or to the one in front."""
        mine = window.at["window_id"] if window else self.host.desktop.front
        for h in tops() if mine else []:
            line, pid = owners(h), w.DWORD()
            if mine not in line or not u.IsWindowEnabled(h):
                continue
            u.GetWindowThreadProcessId(line[-1], c.byref(pid))
            if self.host.desktop.allowed(pid.value) and (b := file_window(h)):
                return b

    def way(self, window, act):
        """What opens the file window here, if there is no doubt about it: an entry of a classic menu, or the one button a page has for it."""
        if window is None:
            return None
        if not hasattr(window, "tap"):
            hits = [n for path, n in commands(u.GetMenu(window.at["window_id"])) if (SAVES if act == "save" else ATTACHES).match(path[-1])] if act in ("save", "file") else []
            return ("command", hits[0]) if len(hits) == 1 else None
        rows = [r for r in window.read().body if r["role"] in ("Button", "MenuItem") and r.get("enabled") is not False] if act == "file" else []
        for name in CHOOSE:
            if hits := [r for r in rows if name.match(r["label"] or "")]:
                return hits[0]["id"] if len(hits) == 1 else None

    def open(self, step, window, kind):
        """The file window, opened first if it is not there yet."""
        b = self.find(window)
        if not b and (way := step.get("with") or self.way(window, kind)):
            self.press(way, window)
            opera, pressed = window is not None and native.kind(window.at["window_id"]) == "Chrome_WidgetWin_1" and privacy.program(window.at["pid"]).casefold() == "opera.exe", []

            def there():
                if opera and not pressed and (more := all_files(window.at["window_id"])):
                    pressed.append(more)
                    knobs.invoke(more)
                return self.halt or self.find(window)
            until(there, 12, .02)               # the first one after Windows was started took more than five
            b = self.find(window)
        if self.halt:
            raise Trouble("stopped")
        if not b:
            raise Trouble('no file window is open. Give "with": the button, menu path or keys that open it here')
        if b.kind != kind:
            raise Trouble(f'the window that is open, "{b.title}", is for {FOR[b.kind]}')
        return b

    def press(self, way, window):
        """Open it the way he would. What needs a yes on a button or in a menu needs it here, too."""
        import effects, pilot
        if window is None:
            raise Trouble("there is no window in front")
        if isinstance(way, str) and ">" in way:
            way = way.split(">")
        if isinstance(way, list):
            path = tuple(bare(x) for x in way)
            hits = [n for p, n in commands(u.GetMenu(window.at["window_id"])) if p == path] if not (pilot.RISK.search(" ".join(path)) or pilot.risky(path[-1]) or effects.ends(path[-1])) else []
            way = ("command", hits[0]) if len(hits) == 1 else dict(do="menu", path=[str(x).strip() for x in way])
        if isinstance(way, tuple):
            return u.PostMessageW(window.at["window_id"], 0x111, way[1], 0)
        if not isinstance(way, dict):
            way = dict(do="click", id=int(way)) if str(way).isdigit() else dict(do="key", keys=str(way))
        brain, count = self.host.terppilot, self.host.terppilot.past.count
        try:
            brain.act(way, window)
            brain.steps.pop()                   # part of this step, not one of its own
            if brain.past.count > count:
                brain.past.drop(brain.past.done[-1])
        except pilot.Stop as e:
            raise Trouble(str(e))
        except PermissionError:
            raise Declined("the user said no, so it was not opened")

    def fill(self, b, name):
        """Put a name in its box the way typing does. Set any other way, the Save window shows the new name and then saves under the old one."""
        s = c.create_unicode_buffer(name)
        for _ in range(3):                      # a window that is still coming up can put its own name back in
            send(b.box, 0xB1, 0, -1)
            send(b.box, 0xC2, 1, c.addressof(s))
            time.sleep(.03)
            if text(b.box) == name:
                return
        raise Trouble("the file window does not take the name")

    def confirm(self, b, name, sure=(), unchanged=None):
        """Press its button and see what comes. sure: names he agreed to replace."""
        app = owners(b.at)[-1]
        self.fill(b, name)
        if unchanged and not unchanged():
            raise Trouble("the file changed before saving. Check it again before replacing it")
        self.host.terppilot.check()                # "stop" was heard meanwhile: nothing is pressed any more
        u.PostMessageW(b.at, 0x111, OK, b.ok)
        at = time.perf_counter()
        end, pressed = at + 20, 1
        while u.IsWindow(b.at) and u.IsWindowVisible(b.at):
            if self.halt:
                raise Trouble("stopped; the file window is still open")
            box = next((h for h in tops() if h != b.at and u.GetWindow(h, 4) == b.at), None)
            if box:
                self.settle(b, box, name, sure, unchanged)
                end = time.perf_counter() + 20
            elif b.kind == "folder" and pressed < 4 and time.perf_counter() - at > .35:       # the first press only goes there
                if self.showing(b) == Path(name):
                    self.fill(b, "")            # inside it already: with no name it takes the folder that is showing
                u.PostMessageW(b.at, 0x111, OK, b.ok)
                pressed, at = pressed + 1, time.perf_counter()
            elif b.kind != "folder" and pressed < 3 and time.perf_counter() - at > 1.5 and u.IsWindowEnabled(b.at) and send(b.at, 0) == 0 and text(b.box) == name:     # a window that is still coming up can lose the first press. It still waits, with the same name in it
                if unchanged and not unchanged():
                    raise Trouble("the file changed after pressing Save. Check it before trying again")
                u.PostMessageW(b.at, 0x111, OK, b.ok)
                pressed, at = pressed + 1, time.perf_counter()
            elif time.perf_counter() > end:
                raise Trouble("the file window did not close")
            time.sleep(.01)
        if app != b.at and not u.IsWindow(app):
            raise Trouble("the app closed before it was done")

    def settle(self, b, box, name, sure, unchanged=None):
        """A box came up over the file window. A question is his to answer; anything else says why it did not work."""
        said, buttons = question(box)
        end = time.perf_counter() + 1.5
        while u.IsWindow(box) and not (said and buttons) and time.perf_counter() < end:
            time.sleep(.03)
            said, buttons = question(box)
        if not u.IsWindow(box):
            return
        if YES not in buttons:
            press(box, CANCEL if CANCEL in buttons else OK)        # with both it is a question, and OK would answer it for him
            raise Trouble(f"Windows says: {said or 'no'}")
        if ENDING.sub("", os.path.basename(name)).casefold() not in said.casefold():        # it is about some other file, so nothing is confirmed
            press(box, NO)
            raise Trouble(f"it asked about something else, so I said no: {said}")
        known = sure and len(sure) == 1 and said == f"{sure[0]} already exists. Do you want to replace it?"
        if not known and not self.host.approve(f"Replace {os.path.basename(name)}" if b.kind == "save" and not sure else f"Answer yes in {b.title}", said):
            press(box, NO)
            raise Declined("the user said no, so nothing was replaced. The file window is still open for another name")
        if unchanged and not unchanged():
            press(box, NO)
            raise Trouble("the file changed while the question was open, so I said no")
        if self.halt or question(box)[0] != said:
            raise Trouble("the question changed before it was answered, so I left it")
        press(box, YES)
        until(lambda: not u.IsWindow(box), 3, .01)

    def asks(self, step, window):
        """What he has to be asked before the brain itself answers a box such as "it already exists, replace it?". Empty text: nothing, because that answer leaves the file as it is."""
        h = window.at["window_id"]
        if native.kind(h) != "#32770" or not (over := u.GetWindow(h, 4)) or native.kind(over) != "#32770" or not file_window(over):
            return None
        name = (window.rows.get(step.get("id")) or {}).get("label") or step.get("target") or step.get("keys") or ""
        said, buttons = question(h)
        if step["do"] == "click" and REFUSES.match(name) or step["do"] == "key" and str(step["keys"]).casefold() in ("esc", "escape", "n"):      # "y" typed with the number of No is still a yes
            return "" if YES in buttons and effects.ASKS["overwrite"].search(said) else None        # its title says "Confirm Save As", and that made "No" look like a loss
        return f"Answer {name}: {said}" if YES in buttons else None

    # ---- choosing -------------------------------------------------------------
    def newest(self, kind="", words_="", where=None, when=None):
        """His files, the best and newest first, without halves of downloads."""
        files = self.files.files
        where = where or next((x for x, y in (("screenshots", "screenshot"), ("recordings", "recording")) if y in kind and files.places.get(x)), None)
        hits, total, behind = files.find(words_, kind, where, when, names_only=True)
        if behind:                              # the newest one may be where I have not looked yet
            raise Trouble(f"I am still looking through {listed(os.path.basename(x) for x in behind)}; try again in a moment")
        if words_ and total > len(hits):
            raise Trouble("too many files fit. Ask him for the folder or a more specific name")
        return [p for p, *_ in hits if not p.casefold().endswith(PARTIAL)]

    def which(self, step):
        """The files he means."""
        s, n, kind, want = self.files, step.get("n"), str(step.get("kind") or ""), str(step.get("words") or "")
        if n is not None:
            try:
                paths = s.found[:] if n == "all" else [s.found[int(i) - 1] for i in (n if isinstance(n, list) else [n]) if int(i) > 0]
            except IndexError:
                paths = []
            if not paths:
                raise Trouble("there is no such file in what I found; use words or kind")
        else:
            paths, many = self.newest(kind, want, step.get("in"), step.get("when")), max(1, int(step.get("count") or 1))
            if not paths:
                raise Trouble(f"I found no {kind or 'file'} like that in {step.get('in') or 'the usual folders'}")
            s.found, s.fresh = paths, time.time()
            if want and (many == 1 or ENDING.search(want)):
                exact = [p for p in paths if named(p, want)]
                if not exact and ENDING.search(want):
                    raise Trouble(f"I found no file named {want}. Ask him for the folder or another name")
                if len(exact) > 1 or not exact and len(paths) > 1 and not RECENT.search(self.host.said or ""):
                    raise Trouble(f"{len(paths)} files fit: {listed(os.path.basename(p) + ' in ' + os.path.basename(os.path.dirname(p)) for p in paths[:4])}. Ask him which one, then use its n")
                paths = exact or paths
            paths = paths[:many]
        if gone := [p for p in paths if not os.path.isfile(p)]:
            raise Trouble(f"{os.path.basename(gone[0])} is {'a folder' if os.path.isdir(gone[0]) else 'not there any more'}")
        return paths

    def his(self, step, path):
        """Did he ask for this very file: by its name, or as the newest of a kind he named? A page or a mail may have talked the brain into another one."""
        speech, want = self.host.said or "", str(step.get("words") or "")
        # said includes earlier requests. Match this one alone, and only when
        # it is his own order in full, not a guest's or a superseded request.
        if goal := getattr(self.host, "goal", ""):
            if goal != self.host.order or getattr(self.host, "by_phone", False):
                return False
            speech = goal
        if not HANDS_IN.search(speech):
            return False
        # A date limits the search. It does not authorize an arbitrary match, nor can
        # the planner silently drop the date or an extension that the user supplied.
        date = DAY.search(speech)
        if (date[0].casefold() if date else "") != str(step.get("when") or "").casefold():
            return False
        if step.get("n") is not None:
            return False                         # the saved list may come from a different search
        command = speech.strip().rstrip(".!?")
        if want:
            if not named(path, want) or not set(words.clean(want)) - words.SMALL:
                return False
            if date:
                command = re.sub(rf" (?:from |on )?{re.escape(date[0])}(?:['’]s)?(?= |$)", "", command, count=1, flags=re.I)
            # "invoice" in "attach invoice 2026" is not permission to send invoice.pdf.
            match = re.fullmatch(rf"{HANDS_IN.pattern} (?:the |my )?{re.escape(want)}(?: ({system.THINGS}))?", command, re.I)
            if not match or not match[1]:
                return bool(match)
            kind = match[1].casefold()
            return Path(path).suffix[1:].casefold() in KINDS.get(CALLED.get(kind, kind), ())
        # Compare the whole request, including the count. A date or the word
        # "newest" alone cannot justify dropping the name of a particular file.
        latest = NEWEST.fullmatch(command.casefold()) or re.fullmatch(rf"{HANDS_IN.pattern} ()(?:the |my )?(screenshot|recording)", command, re.I)
        if not latest or latest[2] in ("file", "folder", "download") or step.get("in") or date:
            return False
        count = reflex.number(latest[1]) if latest[1] else 1
        return count == int(step.get("count") or 1) and path in self.newest(latest[2].casefold(), "")[:count]

    def file(self, step, window):
        paths = self.which(step)                # before anything is opened
        b = self.open(step, window, "file")
        names = listed(os.path.basename(p) for p in paths)
        if not all(self.his(step, p) for p in paths) and not self.host.approve(f"Choose {names[:200]} for {self.place(b)}", "; ".join(paths)[:500]):
            press(b.at, CANCEL)
            raise Declined("the user said no, so no file was chosen")
        self.confirm(b, paths[0] if len(paths) == 1 else " ".join(f'"{p}"' for p in paths))
        self.did = f"Chose {names[:200]}"

    def place(self, b):
        """Whose file window it is, for him."""
        pid = w.DWORD()
        u.GetWindowThreadProcessId(owners(b.at)[-1], c.byref(pid))
        return system.nice(system.program(pid.value)) or b.title

    def where(self, name):
        to = self.files.files.where(name)[0]
        if not to.is_dir():
            raise Trouble(f"there is no folder {name!r}")
        return to

    def folder(self, step, window):
        to = self.where(step.get("in") or "")
        b, said = self.open(step, window, "folder"), set(words.clean(getattr(self.host, "order", "") or self.host.said or ""))       # not a folder he opened a minute ago
        if not any(x and said.issuperset(x) for x in (words.clean(to.name), words.clean(str(step.get("in"))))) and not self.host.approve(f"Choose the folder {to.name} for {self.place(b)}", str(to)):
            press(b.at, CANCEL)                 # some pages take everything that is in it
            raise Declined("the user said no, so no folder was chosen")
        self.confirm(b, str(to))
        self.did = f"Chose the folder {to.name}"

    # ---- saving ---------------------------------------------------------------
    def spelled(self, name):
        """The name as he wrote or said it, with its capitals and its dot. Commands arrive here in small letters only."""
        m = re.search(r"(?<!\w)" + r"[^\w']+".join(map(re.escape, name.split())) + r"(?!\w)", self.host.said or "", re.I)
        return m[0] if m else name

    def showing(self, b):
        """The folder the file window shows, if it says so without doubt: a full path, or one of the usual ones."""
        at = text(b.address).partition(": ")[2] if b.address else ""
        try:
            return self.where(at) if re.match(r"\w:\\", at) or at.casefold() in self.files.files.places else None
        except Trouble:
            return None

    def replacement(self, path):
        """Windows creation and write times can both stay unchanged after a same-size edit."""
        with system.copy_handle(path, stable=True) as h:
            if h and system.copy_stamp(h, source=True):
                try:
                    return undo.file_digest(path, lambda: self.halt)
                except OSError:
                    pass
        raise Trouble("I could not verify the file to replace, so I left it alone")

    def save(self, step, window):
        to = self.where(step["in"]) if step.get("in") else None
        b = self.open(step, window, "save")
        was, name = os.path.basename(text(b.box)), " ".join(str(step.get("name") or "").split()).strip(" .")
        if re.search(r"\\|^\w:", name):
            raise Trouble('the name is only the name; the folder goes in "in"')
        name = re.sub(r'[<>:"/|?*]', "-", name) or was
        if not name:
            raise Trouble("it needs a name")
        if ENDING.search(was) and not ENDING.search(name):
            name += ENDING.search(was)[0]
        at = to or self.showing(b)
        ends = {x.casefold() for x in re.findall(r"\*(\.\w+)", text(b.type))} if b.type else set()
        if not ENDING.search(name) and len(ends) == 1:
            name += next(iter(ends))
        end, low = ENDING.search(name), name.casefold()

        def versions():
            # IFileDialog may show only a label ("Text files"), with its default
            # extension set separately. Allow one ending on the exact stem.
            out = {}
            for f in os.scandir(at):
                candidate = f.name.casefold()
                if not candidate.startswith(low) or not f.is_file():
                    continue
                extra = candidate[len(low):]
                if extra:
                    if end:
                        if end[0].casefold() not in ends and extra in ends:
                            raise Trouble("the window may add another ending and replace a different file. Check the selected file type")
                        continue
                    if not ENDING.fullmatch(extra) or ends and extra not in ends:
                        continue
                s = os.stat(f.path)
                out[f.name] = s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns
            return out
        before = versions() if at else {}
        old = list(before)
        if len(old) > 1:
            raise Trouble("more than one file fits. Give the full name including its extension")
        digest = self.replacement(at / old[0]) if old else None

        def unchanged():
            try:
                return versions() == before and (not old or self.replacement(at / old[0]) == digest)
            except (OSError, Trouble):
                return False

        if old and not self.host.approve(f"Replace {old[0]} in {at.name}" if end else f"Save it as {name} in {at.name}", f"{at / old[0]} is already there and may be replaced"):
            raise Declined("the user said no, so nothing was replaced. The file window is still open for another name")
        if not at and not self.host.approve(f"Save it as {name}", "I cannot see which folder this is, so an older file of that name could be replaced"):
            raise Declined("the user said no, so nothing was saved. Ask him for the folder")
        if end and (end[0].casefold() in system.RUNS or c.WinDLL("shlwapi").AssocIsDangerous(w.LPCWSTR(end[0]))) and not self.host.approve(f"Save {name}", "A file of this kind is a program"):
            raise Declined("the user said no, so it was not saved")
        self.confirm(b, str(at / name) if at else name, old, unchanged if at else None)
        if not at:
            return f"The window took the name {name}, but I could not verify where it was saved."
        saved = None
        def new():
            nonlocal saved
            changed = [n for n, stamp in versions().items() if before.get(n) != stamp and (end or not n.casefold().endswith(PARTIAL + (".tmp",)))]
            saved = changed[0] if len(changed) == 1 else None
            return saved
        if not until(new, 3, .02):
            return f"The window took the name {name}, but I could not verify a save in {at.name}."
        self.did = f"Saved {saved} in {at.name}"

    # ---- downloads --------------------------------------------------------------
    def download(self, step, window):
        """Waits for the file that is coming, or takes the one that has just arrived."""
        s, then, to = self.files, str(step.get("then") or ""), str(step.get("to") or "")
        if then not in ("", "open", "show", "move", "copy") or then in ("move", "copy") and not to:
            raise Trouble('then can be open, show, or move with "to"')
        folder, watch = s.files.places["downloads"][0], getattr(self.host, "habits", None) if wanted("watch", self.host.said or "") else None
        half = lambda n: n.casefold().endswith(PARTIAL + (".tmp",))
        def look():
            out = {}
            with os.scandir(folder) as entries:
                for f in entries:
                    if f.is_file() and f.name.casefold() != "desktop.ini":
                        info = f.stat()
                        out[f.name] = (max(info.st_mtime, 0 if half(f.name) else info.st_ctime), info.st_size, info.st_mtime_ns, info.st_ctime_ns)
            return out
        running = lambda: [n for n, t in now.items() if half(n) and (time.time() - t[0] < 60 or written_to(folder / n))]       # one that was given up last week is not running
        last = lambda since: max((n for n, t in now.items() if not half(n) and t[1] and t[0] > since), key=lambda n: now[n][0], default=None)
        now = had = look()
        began = moved = time.time()
        size, coming = None, running()
        pressed = any(x.get("do") in ("click", "point", "key", "menu", "go") for x in getattr(self.host.terppilot, "steps", None) or ())       # for this request, and that can have started it
        # "Open the download" supplies now=True even immediately after
        # "click download". Only an explicit dismissal implies an older file.
        dismiss = re.fullmatch(r"(?i)\s*(?:please )?(?:close|dismiss) (?:this|that|it),? (?:and |then )+(?:open|show) (?:the|my) download[.! ]*", self.host.said or "")
        waiting = re.search(rf"\b{READY}\b", self.host.said or "", re.I)
        older = not waiting and (not pressed or bool(step.get("now") and dismiss))
        # What came since this request began is the one. An older one only counts at once if he spoke of a download that is there; else the click before this may still be starting it.
        asked = began - (time.perf_counter() - getattr(self.host.terppilot, "began", time.perf_counter()))
        def arrived():
            candidates = [n for n, t in now.items() if not half(n) and t[1] and (t[0] > asked or had.get(n) != t)]
            if len(candidates) > 1:
                raise Trouble("more than one file arrived. Say which one to use")
            return candidates[0] if candidates else None

        name = None
        if not coming:
            name = last(began - 600 if step.get("now") else asked) if older else arrived()
        while not name:
            waited, coming = time.time() - began, running()
            if self.halt:
                raise Trouble("stopped waiting; the download goes on")
            if coming:
                if (total := sum(now[n][1] for n in coming)) != size:
                    size, moved = total, time.time()
                if then and watch and waited > 5:       # it can take long, so it is watched for and he gets his voice back
                    watch.serve(dict(do="habit", act="watch", what="the download is done", file="downloads", then=f"{then} the download" + (f" to {to}" if to else "")), window)
                    self.did = f"It is still coming. I will {then} it when it is there"
                    return self.did + "."
                if time.time() - moved > 15 and not any(written_to(folder / n) for n in coming):
                    raise Trouble("the download does not go on. The browser may be asking whether to keep the file; that is for him to say")
                if waited > 240:
                    raise Trouble("it is still downloading after four minutes")
            else:
                name = arrived() or older and waited > 3 and last(began - 600)
                if not name and waited > (3 if older else self.SLOW):
                    if older:
                        raise Trouble("nothing is downloading, and nothing arrived in the last ten minutes")
                    raise Trouble("no file has come since " + ("that press" if pressed else "you asked") + ", and none is on its way. What lies in the downloads folder is older")
            if not name:
                time.sleep(.1)
                now = look()
        path = str(folder / name)
        selected = now[name]
        # Only query the file ID for the chosen file, not the entire folder on every poll.
        def identity():
            try:
                return os.stat(path).st_ino
            except OSError:
                raise Trouble("the download is no longer available")
        chosen = identity()
        if not until(lambda: self.halt or not written_to(path), 5, .05):
            raise Trouble("the file is still being written. Try again when it is complete")
        if self.halt:
            raise Trouble("stopped waiting; the download goes on")
        now = look()
        if now.get(name) != selected or identity() != chosen or (not older and (running() or arrived() != name)):
            raise Trouble("the download changed while I waited. Say which file to use")
        if self.halt:
            raise Trouble("stopped waiting; the download goes on")
        s.found, s.fresh = [path], time.time()
        if then == "open":
            self.did = f"Opened {name}"
            return s.open(path)
        if then == "show":
            self.did = f"Showed {name} in its folder"
            return s.show(path)
        if then:
            s.do_file(dict(how=then, to=to), window)
            self.did = f"{'Moved' if then == 'move' else 'Copied'} {name} to {to}"
            return None
        self.did = f"{name} is downloaded"
        return self.did + "."

    # ---- certain words ----------------------------------------------------------
    def quick(self, said, window):
        t = " ".join(said.split())
        if not t or len(t) > 140:
            return None
        ready = lambda act: b.kind == act if (b := self.find(window)) else self.way(window, act)
        if m := NEWEST.fullmatch(t):
            if ready("file"):
                return dict(dict(do="pick", act="file", kind=m[2]), **(dict(count=reflex.number(m[1])) if m[1] else {}))
        elif m := FOUND.fullmatch(t):
            s, n = getattr(self.host, "system", None), reflex.FIRSTS.get(m[1], 0)
            if s and n < len(s.found) and time.time() - s.fresh < 120 and (m[1] or not s.newer()) and ready("file"):
                return dict(do="pick", act="file", n=n + 1)
        elif (m := KEEP.fullmatch(t)) and any(m.groups()) and not re.search(r" (?:in|on|to|into) (?:my|the) ", m[1] or "") and ready("save"):
            try:
                to = m[2] or m[3] and str(self.where(m[3]))
            except Trouble:
                return None                     # a folder only the brain can make sense of
            name = self.spelled(m[1]) if m[1] else ""
            if name and not ENDING.search(name) and (m[1].split()[-1] in ENDS or FORMAT.issuperset(m[1].split())):
                return None
            return dict(dict(do="pick", act="save"), **(dict(name=name) if name else {}), **({"in": to} if to else dict(more=True)))
        elif "download" in t and (m := THEN.fullmatch(t)) and bool(m[4]) == (m[2] in ("move", "put", "copy")):
            return dict(dict(do="pick", act="download", then=dict(put="move").get(m[2], m[2])), **(dict(to=m[4]) if m[4] else {}), **({} if m[1] or m[5] else dict(now=True)))
        return None

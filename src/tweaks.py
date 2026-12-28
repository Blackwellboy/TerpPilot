"""What people switch off or on in Windows itself: ads in Start, tips, file endings, the old right-click menu.

A fixed list, checked one by one, all of it under this user's own settings: nothing for the whole PC, nothing that needs an administrator, and nothing
Windows guards for its own Settings page (the widgets button, the default browser). He sees each one as it is and as it will be before his yes.
What was there before is kept exactly, also that nothing was there, so "undo that" leaves no trace, and "put my Windows settings back" works weeks later.
"""
import contextlib
import ctypes as c
import json
import re
import sys
import threading
import winreg
from ctypes import wintypes as w
from pathlib import Path

import pc
import reflex
import undo
from pc import Declined, Trouble

BRANCH = ""                                 # the tests put a branch of their own in front of every path, so that nothing of his is touched
NOW = "Software\\Microsoft\\Windows\\CurrentVersion\\"
MORE, OFFERS, MENU, TOAST = NOW + "Explorer\\Advanced", NOW + "ContentDeliveryManager", "Software\\Classes\\CLSID\\", NOW + "Notifications\\Settings\\Windows.SystemToast."
F5, LATER = "A folder that is open shows it after F5.", "It shows once you have signed out of Windows and in again."


def offers(*names):
    return [(OFFERS, n, 0, 1, 1) for n in names]


def set_(title, *rows, off="off", on="on", when="", since=0):
    return dict(title=title, rows=rows, words=(off, on), when=when, since=since)


# Each: what it is called on the card, then where it stands: (key, name, value for off, value for on, what Windows takes when nothing is there). None: nothing there.
# since: the first build of Windows that has it. "bit": one bit of a number that holds others as well.
SET = dict(
    start=set_("tips and suggested apps in Start", (MORE, "Start_IrisRecommendations", 0, 1, 1), *offers("SubscribedContent-338388Enabled", "SystemPaneSuggestionsEnabled")),
    account=set_("Microsoft account reminders in Start", (MORE, "Start_AccountNotifications", 0, 1, 1), since=22621),
    silent=set_("suggested apps that install themselves", *offers("SilentInstalledAppsEnabled")),
    settings=set_("suggestions in Windows' Settings", *offers("SubscribedContent-338393Enabled", "SubscribedContent-353694Enabled", "SubscribedContent-353696Enabled")),
    explorer=set_("offers in File Explorer", (MORE, "ShowSyncProviderNotifications", 0, 1, 1)),
    share=set_("suggested apps when you share", (NOW + "CDP", "EnablePromotionalAppsForShare", 0, 1, 1), since=22621),
    personal=set_("ads picked by what you do", (NOW + "AdvertisingInfo", "Enabled", 0, 1, 1), (NOW + "Privacy", "TailoredExperiencesWithDiagnosticDataEnabled", 0, 1, 1)),
    toasts=set_("notifications with suggestions from Windows", (TOAST + "Suggested", "Enabled", 0, 1, 1)),
    backup=set_("reminders to use Windows Backup", (TOAST + "BackupReminder", "Enabled", 0, 1, 1), since=22621),
    tips=set_("Windows tips and suggestions", *offers("SubscribedContent-338389Enabled", "SoftLandingEnabled")),
    welcome=set_("the welcome page after updates", *offers("SubscribedContent-310093Enabled")),
    setup=set_("the \"finish setting up this PC\" page", (NOW + "UserProfileEngagement", "ScoobeSystemSettingEnabled", 0, 1, 1)),
    lock=set_("fun facts and tips on the lock screen", *offers("RotatingLockScreenOverlayEnabled", "SubscribedContent-338387Enabled")),
    news=set_("pictures and news in the search box", (NOW + "SearchSettings", "IsDynamicSearchBoxEnabled", 0, 1, 1)),
    endings=set_("file endings such as .pdf", (MORE, "HideFileExt", 1, 0, 1), off="hidden", on="shown", when=F5),
    hidden=set_("hidden files and folders", (MORE, "Hidden", 2, 1, 2), off="hidden", on="shown", when=F5),
    # The first is the menu of Windows 11, the second the one it was replaced with in November 2026 (KB5132061). Without the second the old menu does not come back there
    menu=set_("the right-click menu", *((MENU + x + "\\InprocServer32", "", None, "", None) for x in ("{86ca1aa0-34aa-4e8b-a509-50c905bae2a2}", "{51668040-5e31-4023-bbe3-149163bd80f1}")), off="new", on="old", when=LATER, since=22000),
    left=set_("the Start button and the taskbar's apps", (MORE, "TaskbarAl", 1, 0, 1), off="in the middle", on="on the left", since=22000),
    views=set_("the Task View button", (MORE, "ShowTaskViewButton", 0, 1, 1), off="hidden", on="shown"),
    search=set_("search on the taskbar", (NOW + "Search", "SearchboxTaskbarMode", 0, 2, 2), off="hidden", on="shown"),
    seconds=set_("seconds in the taskbar's clock", (MORE, "ShowSecondsInSystemClock", 0, 1, 0), off="hidden", on="shown", since=22621),
    end=set_("\"End task\" when you right-click an app on the taskbar", (MORE + "\\TaskbarDeveloperSettings", "TaskbarEndTask", 0, 1, 0), since=22631),
    recent=set_("recent files in Start and File Explorer", (MORE, "Start_TrackDocs", 0, 1, 1), off="hidden", on="shown"),
    this=set_("where File Explorer opens", (MORE, "LaunchTo", 2, 1, 2), off="on Home", on="on This PC"),
    sticky=set_("the Sticky Keys question after five times Shift", (r"Control Panel\Accessibility\StickyKeys", "Flags", "bit", 4, "510"), when=LATER))
ADS, TIPS = "start account silent settings explorer share personal toasts backup", "tips welcome setup lock"

AD = r"(?:ads?|adverts?|advertisements?|advertising|promotions?|offers|suggested apps|app suggestions|suggestions|recommendations|recommended apps)"
HERE = r"(?:windows(?: 1[01])?|microsoft|this (?:pc|computer|laptop)|my (?:pc|computer|laptop))"
CLICK = r"(?:right click|context|right click context)(?: menus?)"
WANT, SHIFT, LET = r"|show me|give me|i want|get(?: me)?|use|go back to|switch(?: back)? to|have", "|put|move|align", "|make|have|let"
# What he calls them, the narrow ones first. True: his "on" is our "off". Last, what else he may say for "on": "show me tips" asks for tips, and is no wish about Windows
CALLED = [(re.compile(rf"(?:(?:the|my|all|all the|all of the|those|these|any) )?(?:{words})"), ids.split(), other, "".join(verbs)) for words, ids, other, *verbs in (
    (rf"(?:{AD}|tips)(?: and (?:{AD}|tips))? (?:in|from|on|off|out of) (?:the |my )?start(?: menu| page)?|start(?: menu)? {AD}", "start account silent", False),
    (rf"(?:tips|fun facts|{AD}|facts)(?: and (?:tips|tricks|fun facts|facts|{AD}))* (?:on|from|off) (?:the |my )?lock ?screen|lock ?screen (?:tips|facts|{AD})", "lock", False),
    (rf"{AD} (?:in|from) (?:the |my )?(?:file )?explorer", "explorer", False), (rf"{AD} (?:in|from) (?:the )?(?:windows )?settings(?: app)?", "settings", False),
    (r"personali[sz]ed ads|targeted ads", "personal", False), (r"(?:windows )?backup reminders?|reminders? to back up", "backup", False),
    (rf"(?:windows(?: 1[01])?|microsoft) {AD}|{AD}(?: and (?:tips|{AD}))? (?:in|from|on|off) {HERE}", ADS, False),
    (r"(?:windows )?welcome (?:page|screen|experience)(?: after (?:an )?updates?)?", "welcome", False), (r"finish setting up (?:(?:your|my|this) )?(?:pc|device|computer)(?: (?:page|screen|message|reminder|question)s?)?", "setup", False),
    (r"(?:windows )?search highlights|(?:news|pictures|pictures and news|news and pictures) in (?:the |windows )?search(?: ?box| ?bar)?", "news", False),
    (rf"(?:windows(?: 1[01])? )?tips(?: and (?:tricks|suggestions))?(?: (?:in|from|on|about) {HERE})?", TIPS, False),
    (rf"windows(?: 1[01])? (?:nagging|nags|annoyances)|(?:nagging|nags) (?:in|from|of|by) {HERE}", f"{ADS} {TIPS} news", False),
    (r"file(?:name| name)? (?:endings?|extensions?)|(?:endings?|extensions?) (?:of|on|for) (?:the |my )?(?:files|file names)", "endings", False, WANT),
    (r"hidden (?:files|folders|files and folders|items)", "hidden", False, WANT),
    (rf"(?:old|older|classic|windows 10|previous) (?:windows )?{CLICK}", "menu", False, WANT), (rf"(?:new|modern|windows 11|short) (?:windows )?{CLICK}", "menu", True, WANT),
    (r"(?:start|start button|start menu|taskbar (?:icons|apps|buttons))(?: and (?:the )?taskbar (?:icons|apps|buttons))? (?:(?:back )?(?:to|on|in) (?:the )?)?left(?: side)?", "left", False, SHIFT),
    (r"(?:start|start button|start menu|taskbar (?:icons|apps|buttons))(?: and (?:the )?taskbar (?:icons|apps|buttons))? (?:(?:back )?(?:to|on|in) (?:the )?)?(?:middle|cent(?:er|re))", "left", True, SHIFT),
    (r"task ?view(?: button| icon)?(?: (?:on|from|in) the taskbar)?", "views", False, WANT), (r"search(?: ?box| ?bar| button| icon)? (?:on|from|in) the taskbar|taskbar search(?: ?box| ?bar| button| icon)?", "search", False, WANT),
    (r"seconds (?:in|on) (?:the |my )?(?:taskbar |windows )?(?:clock|taskbar)|(?:clock|taskbar) seconds", "seconds", False, WANT), (r"end task (?:in|on|for|button on) (?:the )?taskbar(?: menu)?", "end", False, WANT),
    (r"recent(?:ly used)? files (?:in|from) (?:the )?(?:start(?: menu)?|(?:file )?explorer|windows)(?: and (?:the )?(?:start(?: menu)?|(?:file )?explorer))?", "recent", False),
    (r"(?:file )?explorer (?:always )?(?:open|opens|opening|start|starts)(?: up)? (?:on|at|in|to|with) this pc", "this", False, LET), (r"(?:file )?explorer (?:always )?(?:open|opens|opening|start|starts)(?: up)? (?:on|at|in|to|with) home", "this", True, LET),
    (r"sticky ?keys? (?:question|pop ?up|message|window|shortcut|warning|thing)s?", "sticky", False))]
OFF = r"(?:stop(?: showing(?: me)?| giving me| getting)?|turn off|switch off|shut off|disable|remove|get rid of|hide|kill|block|don't show(?: me)?|i don't want(?: to see)?(?: any)?(?: more)?)"
ON = "show|turn on|switch on|enable|bring back|give me back|put back|restore"
END = r"(?: (?:again|back|any ?more|for good|now|always|all the time|too|in windows(?: 1[01])?|on (?:my|this) (?:pc|computer)))*"
ASKED = [(re.compile(f"{OFF} {rule.pattern}{END}"), re.compile(f"(?:{ON}{verbs}) {rule.pattern}{END}"), re.compile(f"(?:turn|switch) {rule.pattern} (on|off)"), rule) for rule, _, _, verbs in CALLED]
# What the planner is told when it named something else. No longer than an error may be, and each of them is understood
SHORT = {"ads": ADS, "tips": TIPS, "file endings": "endings", "hidden files": "hidden", "old right-click menu": "menu", "Start on the left": "left", "Task View": "views", "taskbar search": "search", "clock seconds": "seconds",
         "taskbar End task": "end", "recent files": "recent", "This PC": "this", "Sticky Keys question": "sticky"}          # Sticky Keys itself is in ease.py
TIPS_RULE = next(rule for rule, ids, *_ in CALLED if ids == TIPS.split())
ABOUT = re.compile(r"\b(?:ads?|adverts?|advert\w+|promotions?|offers|suggest\w+|recommend\w+|tips|facts|remind\w+|nag\w*|annoyances|endings?|extensions?|hidden|click|context|start|task ?view|taskbar|seconds|recent\w*|explorer|sticky ?keys?|welcome|highlights|search|setting up)\b")
NAG = re.compile(rf"(?:make|tell|get) windows(?: 1[01])? (?:to )?stop (?:nagging|annoying|bugging|bothering)(?: me)?|stop windows(?: 1[01])? (?:from )?(?:nagging|annoying|bugging|bothering)(?: me)?{END}")
BACK = re.compile(r"(?:put|set|change|turn) (?:all )?(?:of )?(?:my |the )?(windows )?settings back(?: (?:how|to how|the way|to what) (?:they|it) (?:was|were))?|(?:undo|revert) (?:all )?(?:the |your )?windows (?:settings|changes)(?: you (?:made|changed))?")
LIST = re.compile(r"(?:what|which) (?:settings |things )?(?:did|have) you (?:change|changed) in (?:my )?windows(?: settings)?|(?:what|which) windows (?:settings |annoyances |things )(?:can|could) you (?:change|turn off|switch off|fix|stop)")
ENOUGH = re.compile(r"stop\b|don't show|i don't want")
PLACE = re.compile(r"(?i)\b(?:page|site|website|tab|chrome|edge|browser)\b")          # then it is about that, not about Windows
OURS = re.compile(r"(?:stop|turn off|don't show(?: me)?|no) (?:the |any |those )?tips")


# ---- the registry -------------------------------------------------------------
def look(path, name):
    """(value, kind), or nothing."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, BRANCH + path) as key:
            return winreg.QueryValueEx(key, name)
    except FileNotFoundError:
        return None


def depth(path):
    """How many steps of the way to this key are there."""
    parts = path.split("\\")
    for n in range(len(parts), 0, -1):
        try:
            winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CURRENT_USER, BRANCH + "\\".join(parts[:n])))
            return n
        except FileNotFoundError:
            pass
    return 0


def put(path, name, was, had):
    """The value, or none at all. Keys below had that are empty then go as well, because nobody needs them, or they were not there before."""
    if was is not None:
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, BRANCH + path, 0, winreg.KEY_SET_VALUE) as key:
            return winreg.SetValueEx(key, name, 0, was[1], was[0])
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, BRANCH + path, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, name)
    except FileNotFoundError:
        pass
    parts = path.split("\\")
    for n in range(len(parts), had, -1):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, BRANCH + "\\".join(parts[:n])) as key:
                if any(winreg.QueryInfoKey(key)[:2]):
                    return
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, BRANCH + "\\".join(parts[:n]))
        except FileNotFoundError:
            pass


def tell_windows():
    """Its windows look at the settings again. A program that hangs must not hold us up."""
    def send():
        c.WinDLL("user32").SendMessageTimeoutW(w.HWND(0xFFFF), 0x1A, w.WPARAM(0), c.c_wchar_p("TraySettings"), 2, 200, c.byref(c.c_size_t()))
        c.WinDLL("shell32").SHChangeNotify(0x08000000, 0, None, None)
    threading.Thread(target=send, daemon=True).start()


# ---- one setting --------------------------------------------------------------
def state(id):
    """How it is now: every value as it stands, and how much of the way to it is there."""
    return [(look(p, n), depth(p)) for p, n, *_ in SET[id]["rows"]]


def values(now):
    return [x and tuple(x) for x, _ in now]


def aim(row, now, on):
    """The value that makes it on or off, from what stands there now."""
    _, _, off, yes, usual = row
    if off == "bit":
        n = int(now[0] if now else usual)
        return str(n | yes if on else n & ~yes)
    return yes if on else off


def side(id, now):
    """0 off, 1 on, None: some of each, or a third way. Raises when something of another kind stands there."""
    out = set()
    for row, (x, _) in zip(SET[id]["rows"], now):
        value, off, on = x[0] if x else row[4], aim(row, x, 0), aim(row, x, 1)
        if value is not None and type(value) is not type(on) or off is None and value not in (None, ""):
            raise ValueError(id)
        out.add(0 if value == off else 1 if value == on else None)
    return out.pop() if len(out) == 1 else None


def word(id, on):
    off, yes = SET[id]["words"]
    return yes if on else off if on is not None else f"partly {yes}" if len(SET[id]["rows"]) > 1 else "set another way"


def turned(row, x, had, on):
    """The same value and place, on or off."""
    path, value = row[0], aim(row, x, on)
    return (None, path.count("\\") - 1) if value is None else ((value, x[1] if x else winreg.REG_SZ if isinstance(value, str) else winreg.REG_DWORD), had)


def names(ids):
    every = [SET[i]["title"] for i in ids]
    return every[0] if len(every) == 1 else ", ".join(every[:-1]) + " and " + every[-1]


class Tweaks:
    DO, WHOLE = {"tweak"}, True             # his words as they are: "no more tips" must not lose its "no"
    PROMPT = '''{"do":"tweak","what":"ads in Start","to":"off"}  or tips, file endings, right-click menu, Start on the left; on, back'''

    def __init__(self, host):
        self.host, self.file = host, Path(host.data) / "windows.json"          # how each was before the first change
        self.load()

    def load(self):
        self.kept, self.shut = {}, False
        try:
            self.kept = {k: v for k, v in json.loads(self.file.read_text("utf-8")).items() if k in SET and len(v) == len(SET[k]["rows"]) and all(len(x) == 2 for x in v)}
        except (ValueError, TypeError, AttributeError, FileNotFoundError):
            pass
        except OSError:
            self.shut = True                    # another program holds it: written over now, the way back would be lost

    def around(self):
        return ""

    def told(self, step):
        return "Looked at your Windows settings" if step.get("to") == "list" else "Changed your Windows settings"

    def stop(self):
        pass

    def close(self):
        pass

    # ---- his words --------------------------------------------------------
    def quick(self, text, window):
        t = reflex.plain(re.sub(r"(?i)\b(?:no more|enough of|enough)\b", "stop", text))
        if len(t) > 90 or PLACE.search(text):
            return None
        if (m := BACK.fullmatch(t)) and (m[1] or self.kept or "windows" in t):
            return dict(do="tweak", to="back")
        if LIST.fullmatch(t):
            return dict(do="tweak", to="list")
        if NAG.fullmatch(t):
            return dict(do="tweak", what="windows nagging", to="off")
        if not ABOUT.search(t):
            return None
        if OURS.fullmatch(t) and getattr((getattr(self.host, "addons", None) or {}).get("hello"), "teaching", False):
            return dict(do="hello", act="skip")         # then it is ours he has had enough of
        for off, on, turn, rule in ASKED:
            m = turn.fullmatch(t)
            to = m[1] if m else "off" if off.fullmatch(t) else "on" if on.fullmatch(t) or "menu" in t and rule.fullmatch(t) else None
            if to and rule is TIPS_RULE and not re.search(r"\b(?:windows|pc|computer|laptop)\b", t) and not ENOUGH.match(t):
                return None                     # "hide tips" can be a button in the window in front: the planner sees it
            if to:
                return dict(do="tweak", what=(rule.search(t) or m)[0], to=to)
        return None

    @staticmethod
    def find(what):
        """Which ones he means, and whether his "on" is our "off"."""
        t = reflex.plain(what)
        titles = {}
        for name, ids in [*((s["title"], i) for i, s in SET.items()), *SHORT.items()]:
            titles.setdefault(reflex.plain(name).removeprefix("the "), ids.split())

        def exact(text):
            if ids := titles.get(text.removeprefix("the ")):
                return ids, False
            return next(((ids, other) for rule, ids, other, _ in CALLED if rule.fullmatch(text)), None)

        def loose(text):
            return next(((ids, other) for rule, ids, other, _ in CALLED if rule.search(text)), ([], False))

        if "," not in what and (hit := exact(t)):
            return hit
        parts = []
        for group in what.split(","):
            names = [reflex.plain(x) for x in re.split(r"(?i)\band\b", group) if x.strip()]
            while names:
                # Take the longest complete name. "Fun facts and tips" alone need not be a setting.
                for n in range(len(names), 0, -1):
                    if hit := exact(" and ".join(names[:n])):
                        break
                parts.append(hit or loose(names[0]))
                del names[:n]
        if parts and all(ids for ids, _ in parts) and len({other for _, other in parts}) == 1:
            return list(dict.fromkeys(i for ids, _ in parts for i in ids)), parts[0][1]         # "file endings and hidden files"
        return loose(t)

    # ---- doing it ---------------------------------------------------------
    def serve(self, step, window):
        what, to = str(step.get("what") or ""), str(step.get("to") or "off").casefold()
        if to in ("old", "new"):
            what = "right-click menu"           # "new right-click menu" to "new" is no double turn
        to = dict(show="on", old="on", hide="off", new="off").get(to, to)
        if self.shut:
            self.load()
        if self.shut:
            raise Trouble("another program holds windows.json, where I keep how your settings were. Try again in a moment")
        if to == "list":
            return self.listed()
        ids, other = self.find(what)
        if to == "back":
            ids = [i for i in ids if i in self.kept] if what else list(self.kept)
            if not ids and what:
                raise Trouble("I have not changed that, so it is on or off here")
            if not ids:
                return "I have not changed anything there that I could put back."
        elif not ids or to not in ("on", "off"):
            raise Trouble("tweak has only: " + ", ".join(SHORT))
        ids, on = [i for i in ids if self.build() >= SET[i]["since"]], (to == "on") != other
        if not ids:
            raise Trouble("this version of Windows does not have that")
        plan, odd = {}, []
        for i in ids:
            now = state(i)
            try:
                here = side(i, now)
                then = self.before(i) if to == "back" else [turned(r, x, had, on) for r, (x, had) in zip(SET[i]["rows"], now)]
                there = side(i, then)
            except (ValueError, TypeError):
                odd.append(i)                       # something else stands there: not ours to write over
                continue
            if values(now) != values(then) if to == "back" else here != there:
                plan[i] = now, then, here, there
        left = f"{undo.big(names(odd))}: set in a way I do not know, so I left it" if odd else ""
        if not plan:
            if odd:
                raise Trouble(left)
            return "They are as they were before me already." if to == "back" else f"Nothing to change. {self.are(ids)} already." if len(ids) < 4 else "Nothing to change: all of that is like that already."
        show = [f"{undo.big(SET[i]['title'])}: {word(i, a)} now, then {word(i, b)}" + (" (after signing out and in)" if SET[i]["when"] == LATER else "") for i, (_, _, a, b) in plan.items()]
        what = "Change this Windows setting" if len(show) == 1 else f"Change {len(show)} Windows settings"
        if not (self.host.approve(what, many=show) if len(show) > 3 else self.host.approve(what, "\n".join(show))):
            raise Declined("the user said no, so nothing was changed")
        if any(values(state(i)) != values(now) for i, (now, *_) in plan.items()):
            raise Trouble("something else changed those settings while I asked, so I left them")
        first = {i: now for i, (now, *_) in plan.items() if i not in self.kept}
        self.kept.update(first)
        try:
            self.save()                             # written down before anything changes, so it is never lost
        except Trouble:
            self.kept = {i: x for i, x in self.kept.items() if i not in first}
            raise
        done, no, past = [], [], undo.past(self.host)
        again = past and any(d.job == past.job and d.kind == "setting" for d in past.done)      # said once for one request
        for i, (now, then, *_) in plan.items():
            (done if self.write(i, now, then) else no).append(i)
        done and tell_windows()
        if not done:
            raise Trouble(f"Windows did not let me change {names(no) if len(no) < 3 else 'any of them'}. Its own Settings page can")
        said = f"Done. {self.are(done)} now." if len(done) < 4 else f"Done, {len(done)} settings changed."
        return " ".join([said, *dict.fromkeys(SET[i]["when"] for i in done if SET[i]["when"])] + ([f"Windows did not let me change {names(no)}."] if no else []) + [left + "."] * bool(odd) + ["Say undo that to put it back."] * (not again))

    @staticmethod
    def build():
        return sys.getwindowsversion().build

    def are(self, ids):
        def one(i):
            try:
                return word(i, side(i, state(i)))
            except ValueError:
                return "set another way"
        return ". ".join(f"{undo.big(SET[i]['title'])}: {one(i)}" for i in ids)

    def before(self, id):
        return [(x and tuple(x), had) for x, had in self.kept[id]]

    def write(self, id, now, then):
        """All of its values or none, and read back."""
        try:
            self.fill(id, then)
            if values(state(id)) != values(then):
                raise OSError("it did not stay")
        except OSError as e:
            self.host.log("note", text=f"tweak {id}: {e!r}"[:200])
            try:
                self.fill(id, now)
            except OSError:
                pass
            self.same(id)
            return False
        self.same(id)
        undo.note(self.host, "setting", SET[id]["title"], lambda: self.undone(id, now, then))
        return True

    @staticmethod
    def fill(id, then):
        for (path, name, *_), (x, had) in zip(SET[id]["rows"], then):
            put(path, name, x, had)

    def undone(self, id, was, left):
        name = undo.big(SET[id]["title"])
        now = values(state(id))
        if now == values(was):
            raise undo.Gone(f"{name}: that is as it was already.")
        if now != values(left):
            raise undo.Left(f"{name}: you changed that since, so I left it.")
        try:
            self.fill(id, was)
        except OSError:
            pass                                    # read back below; a refusal of Windows must not sound like a no of his
        if values(state(id)) != values(was):
            raise Trouble("Windows did not take it")
        self.same(id)
        tell_windows()
        return [SET[id]["when"]] if SET[id]["when"] else None

    def same(self, id):
        """Back to how it was before the first change: then there is nothing to remember."""
        if id in self.kept and values(state(id)) == values(self.before(id)):
            del self.kept[id]
            with contextlib.suppress(Trouble):      # the file knows one too many then, and that one is as it was
                self.save()

    def save(self):
        pc.keep(self.file, json.dumps(self.kept))

    def listed(self):
        changed = [i for i in self.kept if values(state(i)) != values(self.before(i))]
        now = f"I changed {self.are(changed)}. Say put my Windows settings back to undo all of it." if changed else "I have not changed any of your Windows settings."
        return now + " I can stop Windows' ads and tips, show file endings and hidden files, bring back the old right-click menu, and tidy the taskbar: Task View, search, seconds, Start on the left."

"""Browsers and the many apps built like one (Discord, ChatGPT, VS Code and so on).

The driver walks a page piece by piece and gives up after a second, so on a long
page it never reached the tabs. Here Windows is asked once, for the tabs and for
what is visible, and answers in 50 to 350 ms however long the page is.

Clicks and typing are posted to the window itself. It stays in the background:
the keyboard, the pointer and the window in front are left alone.
"""
import bisect
import contextlib
import ctypes as c
import functools
import itertools
import json
import re
import sys
import threading
import time
import unicodedata
from collections import Counter, deque
from urllib.parse import urlsplit

sys.coinit_flags = 0        # one shared COM apartment, so any thread may use what another one found
import comtypes                                                         # noqa: E402
import comtypes.client                                                  # noqa: E402

import effects                                                          # noqa: E402
import gecko                                                            # noqa: E402
import oneof                                                            # noqa: E402
import handover                                                         # noqa: E402
import knobs                                                            # noqa: E402
import gaming                                                           # noqa: E402
import native                                                           # noqa: E402
import overlay                                                          # noqa: E402
import pc
import privacy                                                          # noqa: E402
import reflex                                                           # noqa: E402
import webstate                                                         # noqa: E402
import words                                                            # noqa: E402
from fresh import Kept, changes, frame_of                               # noqa: E402
from pilot import FIRST, SEARCHY, STRONG, WRITTEN, Private, Stop, Window, reshaped, risky, room, wording        # noqa: E402
from native import u, w                                                 # noqa: E402

comtypes.client.GetModule("UIAutomationCore.dll")
from comtypes.gen import UIAutomationClient as U                        # noqa: E402

ROLES = {50000: "Button", 50002: "CheckBox", 50003: "ComboBox", 50004: "Edit", 50005: "Hyperlink", 50006: "Image", 50007: "ListItem",
         50011: "MenuItem", 50013: "RadioButton", 50015: "Slider", 50016: "Spinner", 50019: "TabItem", 50020: "Text", 50024: "TreeItem",
         50026: "Group", 50029: "DataItem", 50031: "SplitButton"}
WRAP = {"ListItem", "Group", "DataItem", "TreeItem"}                    # often just boxes around the real controls
PRESSES = {"Button", "Hyperlink", "MenuItem", "TabItem"}        # what gets a press as a whole. A list with a box in it, or a tick box and its picture, is made of parts, and a line of a list often works only through the link in it
ANSWERS = {12, 30, 43, 44, 45, 46, 62}          # and what takes one for itself, as the older interface counts them: menu item, link, button, tick box, choice, list, button with a list
RUNTIME, RECT, KIND, NAME, FOCUS, ENABLED, AUTO, PASSWORD, OFF, VALUE, PICKED, TOGGLE = \
    30000, 30001, 30003, 30005, 30008, 30010, 30011, 30019, 30022, 30045, 30079, 30086
SCROLLS, UNFOLDED, READONLY, CLASS, ABOUT, DEEP, SHARE, LISTS = 30058, 30070, 30046, 30012, 30159, 30055, 30056, 30104
ERRORS = ("chrome-error", "about:neterror", "about:certerror")          # where a browser is when a page did not load
CANSELECT, CANINVOKE, CANTYPE, CANFOCUS, VALID, HASTEXT, CANUNFOLD = 30036, 30031, 30149, 30009, 30103, 30040, 30028
BITS = re.compile(r"[^\n@]{1,8}|\B@[\w.-]{0,31}|@|\n")        # what is typed at once, before it is looked whether the cursor is still there: a name is not cut in two
LOOSE = {50020, 50026, 50029}           # what a box for writing may be called if the page only made it one and did not say so
WANTED = (RUNTIME, RECT, KIND, NAME, FOCUS, ENABLED, AUTO, PASSWORD, VALUE, PICKED, TOGGLE, CANSELECT, CANINVOKE, CANTYPE, CANFOCUS, UNFOLDED, VALID, READONLY)
MODERN = "Chrome_WidgetWin_"
VIVALDI = "chrome-extension://mpognobbkildjkofajifpdfhcoklimli/"        # its own window is a page as well, with the name of the page in it
BARS = re.compile(r"Omnibox|^AddressTextfieldView$|^UrlBar-UrlField\b|^urlbar-input\b")
# What Chrome's and Edge's reload button calls itself while a page loads, in the languages they speak. None of it is in what it says at rest
STOPS = re.compile(r"stop|nicht weiter|abbrechen|beenden|anhalten|interr[ou]mp|\barrêter|\bdetener|\bparar\b|zatrzymaj|přerušit|zastavi|\bsluta\b|avbryt|afbryd|pysäytä|durdur|останов|припинити|"
                   r"oprește|leállít|διακοπή|停止|中止|중지|وقف|\bdừng|\bberhenti|रोकें|หยุด|\bспира|\batura|\bpeata|\bihinto|prekini|nutraukti|pārtraukt|ustavi|прекин", re.I)
TABS = re.compile(r"Tab|^tab-wrapper|^tabbrowser-tab\b")
GONE = "0x80040201"                             # Windows: that part of the window is not there any more
LIVELY = 20                              # seconds a page counts as one that changes by itself, after it was seen to
THIN = 6                                # fewer things than this on a web page: probably not described yet
KEYS = dict(enter=13, tab=9, escape=27, esc=27, space=32, backspace=8, delete=46, up=38, down=40, left=37, right=39,
            pageup=33, pagedown=34, home=36, end=35, plus=187, minus=189, **{f"f{i}": 111 + i for i in range(1, 13)})
u.PostMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
u.SendNotifyMessageW.argtypes = u.PostMessageW.argtypes
at_once = c.PyDLL("user32").PostMessageW         # the same, but Python does not switch to another thread meanwhile
at_once.argtypes = u.PostMessageW.argtypes
native.k.GetCurrentThread.restype, native.k.GetThreadPriority.argtypes, native.k.SetThreadPriority.argtypes = w.HANDLE, [w.HANDLE], [w.HANDLE, c.c_int]
u.ScreenToClient.argtypes = [w.HWND, c.POINTER(w.POINT)]
u.GetWindow.argtypes, u.GetWindow.restype = [w.HWND, w.UINT], w.HWND
u.FindWindowExW.argtypes, u.FindWindowExW.restype = [w.HWND, w.HWND, w.LPCWSTR, w.LPCWSTR], w.HWND
u.GetWindowThreadProcessId.argtypes, u.GetWindowThreadProcessId.restype = [w.HWND, c.POINTER(w.DWORD)], w.DWORD
u.SendMessageTimeoutW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM, w.UINT, w.UINT, c.POINTER(c.c_size_t)]

here = threading.local()
_client, _lock = None, threading.Lock()


def client():
    global _client
    if not getattr(here, "ready", False):
        comtypes.CoInitializeEx(0)
        here.ready = True
    with _lock:
        if _client is None:
            _client = comtypes.client.CreateObject("{e22ad333-b25f-460c-83d0-0581107395c9}", interface=U.IUIAutomation2)
            _client.ConnectionTimeout, _client.TransactionTimeout = 1500, 4000
            _client.AutoSetFocus = False            # on by default: every action would pull its window to the front
            a = _client
            _client.wanted = a.CreateCacheRequest()
            for p in WANTED:
                _client.wanted.AddProperty(p)
            kinds = None
            for k in ROLES:
                one = a.CreatePropertyCondition(KIND, k)
                kinds = a.CreateOrCondition(kinds, one) if kinds else one
            kinds = a.CreateOrCondition(kinds, a.CreateAndCondition(a.CreatePropertyCondition(CANTYPE, True), a.CreatePropertyCondition(CANFOCUS, True)))      # editors that do not say they are one
            _client.kinds = kinds
            _client.visible = a.CreateAndCondition(kinds, a.CreatePropertyCondition(OFF, False))
            # Everything in view, and tabs that do not fit. Asking for the kinds as well takes the window half as long again, so rows_of sorts those out
            _client.showing = a.CreateOrCondition(a.CreatePropertyCondition(OFF, False), a.CreatePropertyCondition(KIND, 50019))
            _client.scrolls = a.CreateAndCondition(a.CreatePropertyCondition(SCROLLS, True), a.CreatePropertyCondition(OFF, False))
            _client.raw = _client.wanted.Clone()            # the usual view leaves out plain boxes, and the words of a line in a list, since its name has them already
            _client.raw.TreeFilter = a.RawViewCondition
            _client.glimpse = a.CreateCacheRequest()        # enough to know what a row says and where it is
            for p in (RECT, KIND, NAME):
                _client.glimpse.AddProperty(p)
            _client.scrolled = a.CreateCacheRequest()       # how far down a list is, and how long
            for p in (DEEP, SHARE):
                _client.scrolled.AddProperty(p)
            _client.lists = a.CreateAndCondition(a.CreateOrCondition(a.CreatePropertyCondition(KIND, 50008), a.CreatePropertyCondition(KIND, 50023)), a.CreatePropertyCondition(OFF, False))
            _client.holders = a.CreateAndCondition(a.CreatePropertyCondition(OFF, False), a.CreateOrCondition(_client.lists, a.CreateAndCondition(a.CreatePropertyCondition(CANFOCUS, True), a.CreateOrCondition(a.CreatePropertyCondition(KIND, 50026), a.CreatePropertyCondition(KIND, 50033)))))
            _client.document = a.CreatePropertyCondition(KIND, 50030)
            _client.tab = a.CreatePropertyCondition(KIND, 50019)
            _client.option = a.CreatePropertyCondition(KIND, 50007)
            _client.edit = a.CreatePropertyCondition(KIND, 50004)
            _client.reload = a.CreatePropertyCondition(CLASS, "ReloadButton")
    return _client


def modern(window_id):
    return native.kind(window_id).startswith(MODERN) or gecko.ours(window_id)


def fox(window_id):
    """Is this a window of a Firefox that tells Windows itself what is in it, as Chrome does?"""
    return gecko.ours(window_id)


def browser(window_id):
    """Is this a window as a browser has them, and not an app that is built like one?"""
    return native.kind(window_id) == MODERN + "1" or fox(window_id)


def part(root, id):
    """The part of the window that its maker calls this. The browser's own come before those of any page."""
    return root.FindFirst(4, client().CreatePropertyCondition(AUTO, id))


def kids(el):
    found = el.FindAll(2, client().CreateTrueCondition())
    return [found.GetElement(i) for i in range(found.Length)]


def wake(hwnd):
    """What a screen reader does on arrival: ask the page's own window for its accessible object."""
    found, out = [], c.c_size_t()
    kid = c.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)(lambda h, _: found.append(h) or True)
    u.EnumChildWindows(w.HWND(hwnd), kid, 0)
    for h in [hwnd] + found:
        for thing in (1, -4):
            u.SendMessageTimeoutW(w.HWND(h), 0x3D, 0, thing, 2, 300, c.byref(out))
    return bool(found)


# What a message box turns into something else while it is typed: an emoji by its name or as itself, and @somebody.
EMOJI = r":[a-z0-9_+-]{2,}:|[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\u200D\uFE0F]+"
TURNS = re.compile(rf"(?P<emoji>{EMOJI})|(?P<who>(?<![^\s(])@\w[\w.-]*)", re.I)
NAMED = re.compile(r"((?<![^\s(])@\w[\w.-]*\w)")


# "- milk", "2. eggs": many editors make a list of that by themselves, show a dot instead of the dash, and begin the next line with a sign of their own.
SIGN = r"(?:[-+*\u2022\u25e6\u25aa\u2023]|\d{1,3}[.)])"
TICK = r"(?:[ \t]+\[[ xX]\](?=\s|$))?"               # "- [ ] milk": one to tick off
LISTED = re.compile(rf"([ \t]*){SIGN}({TICK})[ \t]+(?=\S)")
READY = re.compile(rf"(?:^|\n)[ \t]*{SIGN}({TICK})\s*$")         # a sign with nothing behind it yet
BARE = re.compile(rf"\s*(?:(?:{SIGN})?\s*(?:\[[ xX]?\]?)?|#{{1,6}}|>)\s*")          # nothing but a sign
HIS = "the cursor is in another line of that box by now, so I stopped there. The end of the text may be missing"
HEADS = re.compile(rf"(?m)^[ \t]*(?:{SIGN}{TICK}|#{{1,6}}|>)[ \t]+(?=\S)")
TWICE = re.compile(rf"(?<!\S){SIGN}{TICK}(?=\s+{SIGN}\s)")          # "• - milk"
DOT = r"(?>[\u2022\u25e6\u25aa\u2023]|[-+*](?=\s)|)"       # a dash is only a sign with a space behind it: of "- -5 degrees" a box can show "-5 degrees" beside a dot that nobody can read
SHOWN = {"\ue000": DOT, "\ue001": r"(?>(\d{1,3})[.)]|)", "\ue002": r"(?>(?:#{1,6}|>)(?=\s)|)",
         "\ue003": DOT + r"\s*+(?>\[[ xX]\]|)"}       # what can stand there for a dash, a number, a mark of a heading and a box to tick, if anything does. "?>": once found it stays, see same(). Not "(...)?+": Python 3.11 does not go back to where it was if only the beginning of that fits
AS_SHOWN = re.compile(rf"{TURNS.pattern}|(?P<head>[\ue000-\ue003])", re.I)
HALF = re.compile(rf"(?:^|\n)[ \t]*(?:{SIGN}{TICK}|{SIGN}[ \t]+\[[ xX]?|\d{{1,3}})?[ \t]*(?:@[\w.-]*)?$|(?:^|\s)@[\w.-]*$")         # half a name, or the sign of a list
numbered = lambda sign: any(x.isdigit() for x in sign)


PRESSED = 50000, 50002, 50005, 50007, 50011, 50013, 50019, 50031        # buttons, ticks, links, lines of a list or a menu, tabs
PUSHED = 12, 30, 34, 37, 43, 44, 45, 56, 57, 62                         # the same in the language of screen readers


class Astray(Stop):
    """The cursor is not in the box any more that is being written in."""


def beyond(had, now):
    """What stands behind what was in the box before, if that is still there."""
    had = " ".join(had.split()).casefold()
    if not now.casefold().startswith(had):
        return now
    n = len(had)
    while len(now[:n].casefold()) > len(had):           # "ß" becomes two letters there
        n -= 1
    return now[n:]


def skips(text):
    """Are its lines numbered, and not just 1, 2, 3?"""
    said = [int(re.search(r"\d+", m[0])[0]) for m in HEADS.finditer(text) if numbered(m[0])]
    return any(n not in (before + 1, 1) for before, n in zip([0] + said, said))


def counted(want, now, part=False):
    """Does the box show the numbers that were typed? An editor can count for itself: 1, 2, 3 for 1, 1, 1 is what was meant, and 1, 2 for 1, 3 is not. One that only draws them says nothing.
    part: something stands in front of it. If that is a list, 1 and 2 go on from there as 3 and 4."""
    before = last = None
    on = int(now[0]) - 1 if part and now and now[0] and want[0] == 1 else 0
    for one, its in zip(want, now):
        if its and int(its) != one + on and not (one == before == 1 and int(its) == (last or 0) + 1):
            return False
        before, last = one, its and int(its)
    return True


def filled(rules, tail, now, part):
    """The words of a name an editor filled in can be the next name too. Once two readings reach the same place, try what follows it only once."""
    places = ((i, ()) for i in range(len(now))) if part and part != "start" else [(0, ())]
    more = re.compile(r"[ .]?[\w'-]++")
    for rule in rules:
        found = {}
        for at, before in places:
            if m := rule.match(now, at):
                end = m.end()
                for i in range(3):                  # the name he typed and up to two more words
                    found.setdefault(end, before + m.groups()[:-1] + (now[m.start(m.lastindex):end],))
                    if i == 2 or not (word := more.match(now, end)):
                        break
                    end = word.end()
        if not found:
            return None
        places = found.items()
    last = re.compile(tail, re.I)
    return next((before + m.groups() for at, before in places if (m := (last.match if part else last.fullmatch)(now, at))), None)


def same(want, now, part=False):
    """Is this the text that was typed, apart from emoji that became pictures, names that were filled in, and dashes that became the dots of a list? Gives it with the names as they are now.
    part: it can be a part of what stands there. "start": but nothing may stand in front of it."""
    if HEADS.search(want) and len(TWICE.findall(now)) > len(TWICE.findall(want)):
        return ""
    heads = " ".join(HEADS.sub(lambda m: "\ue001 " if numbered(m[0]) else "\ue002 " if m[0].strip()[0] in "#>" else "\ue003 " if "[" in m[0] else "\ue000 ", want).split())
    typed, (want, now) = want, (" ".join(x.split()) for x in (want, now))
    if want.casefold() == now.casefold() or part and (now.casefold().startswith(want.casefold()) if part == "start" else want.casefold() in now.casefold()):
        return want or " "
    letters = lambda t: r"\s++".join(r"\s*+".join(map(re.escape, x)) for x in t.split())        # a picture leaves empty lines where it is. "+": what is behind a gap never changes how long it was, and to try that out takes for ever with a long list
    rule, at, kinds, rules = "", 0, [], []
    for m in AS_SHOWN.finditer(heads):
        rule = r"\s*+".join(filter(None, (rule, letters(heads[at:m.start()]))))
        if not m["emoji"]:                      # the next line of a list does not stick to the one before
            rule += (r"\s++" if m["head"] else r"\s*+") * bool(rule) + (SHOWN[m["head"]] if m["head"] else f"(@?{re.escape(m[0][1:])})")
            if m["who"]:
                rules.append(re.compile(rule, re.I))
                rule = "(?:)"                   # the next word still has something in front of it
        kinds += ["number"] * (m["head"] == "\ue001") + ["name"] * bool(m["who"])
        at = m.end()
    if not at:
        return ""
    rule = r"\s*+".join(filter(None, (rule, letters(heads[at:]))))
    now = re.sub(EMOJI + "|\ufffc", "", now, flags=re.I).strip()
    if rules:
        groups = filled(rules, rule, now, part)
    else:
        hit = (re.match if part == "start" else re.search if part else re.fullmatch)(rule, now, re.I)
        groups = hit.groups() if hit else None
    if groups is None or not counted([int(re.search(r"\d+", m[0])[0]) for m in HEADS.finditer(typed) if numbered(m[0])], [x for x, kind in zip(groups, kinds) if kind == "number"], part):
        return ""
    names = iter([x for x, kind in zip(groups, kinds) if kind == "name"])
    return TURNS.sub(lambda m: next(names) if m["who"] else m[0], want)


MANY = 60_000                   # controls of one window whose numbers are remembered


class Provider(comtypes.IUnknown):
    """Where another program gives more than Windows' own ways of asking have room for."""
    _iid_ = comtypes.GUID("{6D5140C1-7436-11CE-8034-00AA006009FA}")
    _methods_ = [comtypes.COMMETHOD([], comtypes.HRESULT, "QueryService", (["in"], c.POINTER(comtypes.GUID)), (["in"], c.POINTER(comtypes.GUID)), (["out"], c.POINTER(c.POINTER(comtypes.IUnknown))))]


class IAccessible2(U.IAccessible):
    """What screen readers ask a browser. Only the last of these is used here: the others hold its place in the list."""
    _iid_ = comtypes.GUID("{E89F726E-C4F4-4C19-BB19-B647D7FA8478}")
    _methods_ = [comtypes.COMMETHOD([], comtypes.HRESULT, f"other{n}") for n in range(7)] + [comtypes.COMMETHOD([], comtypes.HRESULT, "states", (["out"], c.POINTER(c.c_long)))]


class Known(Kept):
    """What stays true for one window between reads: the number of each control, and where its tabs are."""
    windows = {}

    def __init__(self):
        super().__init__()
        self.ids, self.next, self.strip, self.looked, self.woken, self.layers = {}, 1, None, False, False, False
        self.reload = None                      # its reload button, which says when a page is loading
        self.frame = None                       # how big the window was when its tabs were looked for: a full screen video hides them
        self.again = 0                          # when to look for its tabs once more
        self.deck = None                        # where Firefox keeps the pages of all its tabs
        self.told = None                        # the list that enter was held back for
        self.trails = {}                        # what was seen of its long lists, see Trail
        self.placed = False                     # Firefox has told where things on its pages are
        self.page, self.since = None, 0         # its page, and when that was seen for the first time
        self.bare = False                       # it does not describe itself, however long one waits
        self.full = None                        # the tab that was last read with something on it
        self.lively = -1e9                      # when it last changed although nothing was done here
        self.thin, self.counting = None, threading.Lock()      # a page that really has next to nothing on it; one reader at a time

    def number(self, key):          # never reused, so an old number can only miss, not hit something else
        with self.counting:             # not "busy": a page being waited for must not hold up a look at the tabs
            n = self.ids[key] = self.ids.pop(key, 0) or self.next       # what was seen last stands last
            self.next += n == self.next
            if len(self.ids) > MANY:        # a browser that stays open for days shows new controls with every page
                for old in list(self.ids)[:MANY // 2]:
                    del self.ids[old]
            return n


def clean(value):
    """Rich text boxes pad themselves with invisible characters and an empty last line."""
    return str(value or "").replace("\u200b", "").replace("\ufeff", "").strip()


def wordings(rows):
    """What the rows of a page say, without the numbers in it: those go on by themselves."""
    bare = lambda t: re.sub(r"\d+", "#", str(t or ""))
    return Counter((r["role"], bare(r["label"]), bare(r["value"]), r["enabled"], r["selected"]) for r in rows)


def units(text):
    """As Windows counts letters: an emoji is two."""
    return len(text.encode("utf-16-le", "surrogatepass")) // 2


def paragraphs(part, most=-1, raw=None):
    """The words of a piece of text, each paragraph on a line of its own. Firefox runs them together, "HomeAboutThe title", and only tells them apart one after the other."""
    said = (part.GetText(most) if raw is None else raw) or ""
    if not said or len(said) < 2 and said != "\ufffc" or part.GetEnclosingElement().CurrentFrameworkId != "Gecko":
        return said
    if said == "\ufffc":                    # what it says of a box with nothing in it. A picture has its name there
        return ""
    one, out, n, end = part.Clone(), [], 0, units(said)
    one.MoveEndpointByRange(1, one, 0)
    one.ExpandToEnclosingUnit(4)
    one.MoveEndpointByRange(0, part, 0)     # it may begin in the middle of one
    while n < end:
        text = (one.GetText(end - n) or "")
        out.append(text if text.endswith("\n") else text + "\n")
        n += units(text)
        if not one.Move(4, 1):
            break
    return "".join(out)[:None if said.endswith("\n") else -1]


def written(el, most=4000):
    """What is in an editor that does not offer its text the usual way."""
    try:
        return clean(paragraphs(el.GetCurrentPattern(10014).QueryInterface(U.IUIAutomationTextPattern).DocumentRange, most))
    except (comtypes.COMError, ValueError, AttributeError):
        return ""


def editor(e):
    """Can one write in this, though it does not say that it is a box? In Firefox it shows in this: of all that can have the keyboard, only a box tells what is written in it."""
    if e.CurrentFrameworkId != "Gecko":
        return bool(e.GetCurrentPropertyValue(CANTYPE))
    return bool(e.CurrentControlType in LOOSE and e.CurrentIsKeyboardFocusable and e.GetCurrentPropertyValue(HASTEXT))


def text_in(window_id, row):
    """What a field in an ordinary window holds, asked of Windows itself: its text, "" if it is really empty, or None if nobody can say. The driver tells the last two the same way."""
    try:
        f, a = row["frame"], client()
        found = a.ElementFromHandle(window_id).FindAll(4, a.CreateOrCondition(a.edit, a.document))
        same = [e for e in map(found.GetElement, range(found.Length)) for b in [e.CurrentBoundingRectangle] if abs(b.left - f["x"]) + abs(b.top - f["y"]) + abs(b.right - b.left - f["w"]) + abs(b.bottom - b.top - f["h"]) < 9]
        if len(same) != 1 or same[0].CurrentIsPassword:
            return None
        said = []
        for number, kind, get in ((10014, U.IUIAutomationTextPattern, lambda p: p.DocumentRange.GetText(-1)), (10002, U.IUIAutomationValuePattern, lambda p: p.CurrentValue)):
            p = same[0].GetCurrentPattern(number)
            if p:
                said.append(get(p.QueryInterface(kind)) or "")
        return max(said, key=len) if said else None
    except (comtypes.COMError, OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def lies_over(window_id, row):
    """What keeps a control in an ordinary window from being pressed by hand: a dialog that has to be answered first, or something that lies over it. Its words, or None if
    the control is free. If Windows cannot say, it counts as free, as before."""
    hwnd = w.HWND(window_id)
    if not u.IsWindow(window_id):
        return None
    if not u.IsWindowEnabled(window_id):
        u.GetWindow.restype, name = w.HWND, c.create_unicode_buffer(200)
        front = u.GetWindow(hwnd, 6)            # the dialog that it waits for
        if not front or front == window_id:
            return None
        try:                                    # what is in that dialog is read with this window, and it is what can be pressed now
            a, f = client(), row["frame"]
            found = a.ElementFromHandle(front).FindAll(4, a.CreatePropertyCondition(NAME, row.get("label") or ""))
            for b in (found.GetElement(i).CurrentBoundingRectangle for i in range(min(found.Length, 200))):
                if all(abs(p - q) <= 3 for p, q in zip((b.left, b.top, b.right, b.bottom), (f["x"], f["y"], f["x"] + f["w"], f["y"] + f["h"]))):
                    return lies_over(front, row)
        except (comtypes.COMError, OSError, ValueError, KeyError, TypeError, AttributeError):
            return None
        u.GetWindowTextW(w.HWND(front), name, 200)
        return name.value.strip() or "a dialog"
    try:
        f, a = row["frame"], client()
        x, y = f["x"] + f["w"] // 2, f["y"] + f["h"] // 2
        u.WindowFromPoint.argtypes, u.WindowFromPoint.restype, u.GetAncestor.restype = [w.POINT], w.HWND, w.HWND
        if u.GetAncestor(w.HWND(u.WindowFromPoint(w.POINT(x, y)) or 0), 2) != window_id:       # another program's window lies there: that does not keep this press from arriving
            return None
        box = lambda e: (lambda b: (b.left, b.top, b.right, b.bottom))(e.CurrentBoundingRectangle)
        holds = lambda b: b[0] <= x < b[2] and b[1] <= y < b[3]
        mine = f["x"], f["y"], f["x"] + f["w"], f["y"] + f["h"]
        found = a.ElementFromHandle(window_id).FindAll(4, a.CreatePropertyCondition(NAME, row.get("label") or ""))
        me = [e for e in map(found.GetElement, range(min(found.Length, 200))) if all(abs(p - q) <= 3 for p, q in zip(box(e), mine))]
        if not me or me[0].CurrentIsOffscreen:
            return None
        walker, around, e = a.RawViewWalker, [], me[0]
        while (e := walker.GetParentElement(e)) and len(around) < 30:
            if any(box(e)) and not holds(box(e)):       # it is scrolled out of sight in there, so what is at that spot says nothing
                return None
            around.append(e)
        hit = a.ElementFromPoint(w.POINT(x, y))
        b = box(hit)
        if b[0] >= mine[0] - 3 and b[1] >= mine[1] - 3 and b[2] <= mine[2] + 3 and b[3] <= mine[3] + 3:       # the control, or something small on it
            return None
        among = lambda e: any(a.CompareElements(e, other) for other in me + around)
        if among(hit):                          # what it lies in does not lie over it
            return None
        words = ""
        while hit and not among(hit) and not words:
            words, hit = (hit.CurrentName or "").strip(), walker.GetParentElement(hit)
            if words == (row.get("label") or "").strip():       # a part of the control itself that is drawn a little larger
                return None
        return words
    except (comtypes.COMError, OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def rows_of(found, known, web):
    out, gecko, door = [], None, {}
    for i in range(found.Length):
        e = found.GetElement(i)
        get = e.GetCachedPropertyValue
        kind = e.CachedControlType
        plain = kind not in (50003, 50004, 50016, 50020) and bool(get(CANTYPE)) and bool(get(CANFOCUS)) and not (kind == 50030 and get(READONLY) is True)       # a page inside the page: what is in it is listed by itself
        if web and gecko is not False and (kind == 50004 or kind in LOOSE and get(CANFOCUS)):
            gecko = gecko or e.CurrentFrameworkId == "Gecko"
            plain = plain or gecko and kind != 50004 and editor(e)
        if kind not in ROLES and not plain:
            continue
        role, r = ROLES.get(kind, "Text"), e.CachedBoundingRectangle
        out.append(dict(id=known.number(tuple(get(RUNTIME) or ())), role="Edit" if plain else role, label=(e.CachedName or "").strip(),
                        value="" if get(PASSWORD) else written(e) if plain else gecko and kind == 50004 and len(get(VALUE) or "") > 1 and written(e, -1) or clean(get(VALUE)), plain=plain, enabled=bool(e.CachedIsEnabled), is_password=bool(get(PASSWORD)), filled=bool(get(PASSWORD) and get(VALUE)), focused=bool(get(FOCUS)),
                        selected=bool(get(PICKED)) if get(CANSELECT) else (get(TOGGLE) == 1 if get(TOGGLE) in (0, 1) else None),
                        open=get(UNFOLDED) if role == "TreeItem" else None, hint=e.CachedAutomationId or "",
                        wrong=web and role in ("Edit", "ComboBox", "Spinner", "CheckBox", "RadioButton") and get(VALID) is False and refused(e, door),
                        at=(r.left, r.top, r.right, r.bottom), web=web, el=e))
    return out


def ask_ahead(doc):
    """Where single words stand, and which of them are in view, Firefox only begins to note when it is asked for the first time, and gives no answer then."""
    try:
        text = doc.GetCurrentPattern(10014).QueryInterface(U.IUIAutomationTextPattern)
        one = text.DocumentRange
        one.MoveEndpointByRange(1, one, 0)
        one.MoveEndpointByUnit(1, 0, 1)
        one.GetBoundingRectangles()
        text.GetVisibleRanges()
    except (comtypes.COMError, ValueError, AttributeError):
        pass


def words_in(el):
    """The words that stand in this part of a page itself, and not in anything it holds."""
    a = client()
    found = el.FindAllBuildCache(2, a.CreatePropertyCondition(KIND, 50020), a.raw)
    return " ".join(found.GetElement(i).CachedName or "" for i in range(min(found.Length, 40)))


DOTS = "\u2022\u25e6\u25aa"               # in front of the lines of a list


def dated(rows):
    """Firefox calls the label beside a box a group, and to him and the model it is text. It calls its box for a date or a time a group as well, and the fields in it only
    "Day" or "Hours". Here they get the names they have in Chrome, "Day Due date", and each one is told what it is. Firefox does not say how far a field goes, which would
    show it in every language, so that is seen from the order: the year is wider than the rest. The dots of a list go, and so do rows of a table that only say again what is in them."""
    rows = [r for r in rows if r["role"] != "Text" or r["label"] not in DOTS]
    for n, g in enumerate(rows):
        if g["role"] == "ListItem":
            sign = next((x for x in rows[n + 1:n + 2] if x["role"] == "Text" and x["label"] and x["at"][2] <= g["at"][0] + 2 and g["label"].startswith(x["label"] + " ")), None)      # its number
            g["label"] = g["label"][len(sign["label"]) if sign else 0:].lstrip(DOTS + " ")
            if sign:
                sign["role"] = None
        elif g["role"] == "DataItem" and len(rows) > n + 2 and rows[n + 1]["role"] == rows[n + 2]["role"] == "DataItem" and inside(rows[n + 1]["at"], g["at"]) and inside(rows[n + 2]["at"], g["at"]) and not g["selected"] and not g["el"].CachedIsKeyboardFocusable:
            g["role"] = None
        if g["role"] != "Group":
            continue
        l, t, r, b = g["at"]
        within = [x for x in rows[n + 1:n + 24] if l <= x["at"][0] and x["at"][2] <= r and min(b, x["at"][3]) - max(t, x["at"][1]) > 3]       # a box can be higher than the line it stands in
        if g["label"] and not within:
            g["role"] = "Text"                      # nothing in it but its own words: the label of a box, or the head of a few
            continue
        if any(x["value"] and " ".join(str(x["value"]).split()) in g["label"] for x in within if x["role"] in ("Edit", "ComboBox", "Spinner")):
            own = " ".join(words_in(g["el"]).split())       # a label around its box carries what he wrote in there as well: "Customer Priya"
            if own and all(x in g["label"] for x in own.split()):
                g.update(role="Text", label=own)
                continue
        fields = [x for x in within if x["role"] in ("Spinner", "Edit") and t <= x["at"][1] and x["at"][3] <= b]
        if len(fields) < 2 or not all((x["el"].CurrentClassName or "").startswith("datetime-edit-field") for x in fields):
            continue
        wide = [x["at"][2] - x["at"][0] for x in fields[:3]]
        day = ("ymd" if wide[0] == max(wide) else "mdy" if fields[0]["label"].casefold() == "month" else "dmy") if len(wide) > 2 and max(wide) > 1.3 * min(wide) else ""        # only in English the month comes before the day
        for x, what in itertools.zip_longest([x for x in fields if x["role"] == "Spinner"], [*day, "h", "mi", "s"]):
            if x:
                x["part"] = what or ""
        for x in fields:
            x.update(role="Spinner", part=x.get("part", "pm"), label=f"{x['label']} {g['label']}".strip())
        g["role"] = "Edit"
    return [r for r in rows if r["role"]]


def old_way(hwnd):
    """The window as programs were told of it before UI Automation: Firefox tells a few things only there. The number of a part is the last one of its id."""
    top = c.POINTER(U.IAccessible)()
    c.oledll.oleacc.AccessibleObjectFromWindow(w.HWND(hwnd), 0xFFFFFFFC, c.byref(U.IAccessible._iid_), c.byref(top))
    return top


def state(e, door):
    """What Firefox says there about a part: 0x800 busy, 0x4000000 has to be filled in, 0x10000000 not valid. door: where the window was asked already, for the next part."""
    try:
        _, hwnd, _, number = e.GetRuntimeId()
        door[hwnd] = door.get(hwnd) or old_way(hwnd)
        return door[hwnd].accChild(number).QueryInterface(U.IAccessible).accState(0)
    except (comtypes.COMError, OSError, ValueError, AttributeError, TypeError):
        return 0


def refused(e, door):
    """Does the page mark this box as not valid?"""
    if e.CurrentFrameworkId != "Gecko":
        return "invalid=true" in (e.CurrentAriaProperties or "")
    state_ = state(e, door)
    return bool(state_ & 0x10000000) and not (state_ & 0x4000000 and not e.GetCurrentPropertyValue(VALUE))         # a box that has to be filled in and is empty counts as not valid from the start


class Typed(str):
    """What stands in one of his boxes, and not a name on the page."""
    typed = True


def labels(window_id, most=700, inside=False):
    """Only the names of what is visible in any window, its tabs included, and what stands in its boxes. Never what is in a password box.
    inside: of a browser only the page, without the names of other tabs, groups and bookmarks. Nobody can tell what sites those belong to."""
    if gaming.closed(window_id):
        return []
    a = client()
    root = a.ElementFromHandle(window_id)
    if inside and modern(window_id):
        root = showing(root, window_id) or (root if not tabs(window_id) else None)
        if not root:
            return []
    found = root.FindAllBuildCache(4, a.visible, a.wanted)
    out = []
    for i in range(min(found.Length, most)):
        e = found.GetElement(i)
        out.append(e.CachedName or "")
        if e.CachedControlType in (50003, 50004) and not e.GetCachedPropertyValue(PASSWORD):
            out.append(Typed(clean(e.GetCachedPropertyValue(VALUE))[:200]))
    return [x for x in out if x]


SIZE = r"\d[\d.,]*\s?[KMGT][Bo]"
DOING = re.compile(r" [-\u2013] (?:(?:High m|M)emory usage - " + SIZE + r"|Audio (?:playing|muted)|(?:Camera|Microphone|Camera and microphone|Screen|Tab|Desktop)[\w ]* (?:recording|sharing|shared)|Inactive tab|" + SIZE + " freed up|"
                   r"Pinned|Permission requested.*|Part of (?:unnamed )?(?:group|tab group).*|(?:Bluetooth|USB|HID|Serial) \w+ connected|Video playing in picture-in-picture mode|Picture-in-picture\w*)$")
# The same in the other languages this program speaks, as Chromium's own translations put it (chrome/app/resources/generated_resources_*.xtb, read on 25 December 2026). Some take a colon, and spaces that do not break
SOUND = "audio playing|audiowiedergabe|reproducción de audio|lecture audio|riproduzione audio in corso|reprodução de áudio|áudio em reprodução"
ABROAD = re.compile(r"(?i)\s?(?:\s[-\u2013]|:)\s(?:" + "|".join((
    SOUND, "stummgeschaltet|audio silenciado|son coupé|audio disattivato|áudio desativado",
    "(?:mikrofon|kamera|kamera und mikrofon) zeichne(?:t|n) auf|enregistrement (?:du micro|de la caméra(?: et du micro)?)|grabación (?:del micrófono|de la cámara(?: y el micrófono)?)|"
    "gravação d[eoa] (?:microfone|câm[ea]ra(?: e (?:do )?microfone)?)|registrazione con (?:microfono|videocamera(?: e microfono)?)",
    "angepinnt|fijad[oa]|épinglée|fissata|fixado", "inaktiver tab|pestaña inactiva|onglet inactif|scheda non attiva|separador inativo",
    "teil (?:der|einer unbenannten) gruppe.*|parte del? (?:un )?grupo .*|fait partie (?:du|d'un) groupe .*|parte (?:del|di un) gruppo .*|parte d[eo] (?:um )?grupo .*",
    "video wird im bild-im-bild-modus abgespielt|reproduciendo vídeo en modo imagen en imagen|el video se reproduce en modo de pantalla en pantalla|vidéo diffusée en mode\\spip|video riprodotto in modalità picture in picture|vídeo reproduzido em picture-in-picture|vídeo em reprodução no modo ecrã no ecrã\\.?",
    "(?:tab|desktop)inhalte geteilt|(?:se compart(?:ió|e) el )?contenido (?:de la pestaña|del ordenador|del escritorio)(?: compartido)?|contenu (?:de l'onglet|du bureau) partagé|contenuti (?:delle schede|del desktop) condivisi|conteúdo d[ao] [\\w ]+ (?:com)?partilhad?o\\.?|conteúdo da [\\w ]+ compartilhado",
    "(?:berechtigung|permiso|se solicitó un permiso|autorisation|autorizzazione|permissão|autorização)\\b.*\\bF6\\b.*",
    "(?:(?:hohe )?arbeitsspeichernutzung|uso (?:elevado )?de memoria|utilisation (?:élevée )?de la mémoire|memoria utilizzata(?: elevata)?|utilização (?:elevada )?de memória)\\W+" + SIZE,
    SIZE + "\\s(?:freigegeben|liberados|libérés|di spazio liberato|libertados)", "memoria liberada: " + SIZE)) + r")$|\s\(fixada\)$")
AHEAD = re.compile(r"(?i)^(?:pestaña inactiva: |guia inativa em )(.+)$|^(?:uso de memoria (?:elevado )?de|uso (?:elevado )?da memória em) (.+): " + SIZE + "$")       # Spanish and Brazilian say some of it first
SPLIT = re.compile(r", Split view (?:left|right|top|bottom)$")          # Firefox, of two pages side by side
SOUNDS = re.compile(rf"(?i)(?:\s[-\u2013]|:)\s(?:{SOUND})(?=$|\s[-\u2013(]|:)")


def tab_name(name):
    """Chrome writes what a tab is doing behind its title: "Song - YouTube - Audio playing". So does Firefox with the two of a split view."""
    while (cut := AHEAD.sub(lambda m: m[1] or m[2], ABROAD.sub("", DOING.sub("", SPLIT.sub("", name))))) != name:
        name = cut
    return name


class Slide:
    """How a part of a window scrolls, for Firefox, which has no answer when Windows asks for that. It tells where everything is, also what cannot be seen, and
    brings into view what it is asked for. The names are those that Windows has for it."""

    def __init__(self, el, page):
        self.el, self.page = el, page

    def look(self, all_=False):
        """How much there is above what shows, how much below, and how much shows, in points of the screen."""
        a, b = client(), self.el.CurrentBoundingRectangle
        found = self.el.FindAllBuildCache(4 if all_ else 2, a.CreateTrueCondition(), a.glimpse)
        self.box, self.held, self.sides = b, [(r.top, r.bottom, e, r.left, r.right) for e in map(found.GetElement, range(found.Length)) for r in [e.CachedBoundingRectangle] if r.bottom - r.top > 1 and r.left < b.right and r.right > b.left], self.page.CurrentBoundingRectangle
        return max([0] + [b.top - x[0] for x in self.held]), max([0] + [x[1] - b.bottom for x in self.held]), max(1, b.bottom - b.top)

    CurrentVerticallyScrollable = property(lambda self: sum(self.look()[:2]) > 2)
    CurrentVerticalViewSize = property(lambda self: self.where()[1])
    CurrentVerticalScrollPercent = property(lambda self: self.where()[0])

    def where(self):
        """How far down it is, 0 to 100, and what share of it can be seen."""
        up, down, seen = self.look()
        return 100 * up / (up + down) if up + down > 2 else -1, 100 * seen / (up + down + seen)

    def SetScrollPercent(self, _, to):
        """What it is asked for comes to the middle, unless it can be seen already. So it is asked for whatever ends up nearest, and if need be for something else first."""
        for all_ in (False, True):              # its largest parts first: often there is one for every row
            up, down, seen = self.look(all_)
            go, middle = to / 100 * (up + down) - up, (self.box.top + self.box.bottom) / 2
            if abs(go) < 3:
                return
            rows = [x for x in self.held if x[1] - x[0] <= seen and self.sides.left <= x[3] and x[4] <= self.sides.right]          # one that sticks out would move the page sideways

            def moves(x, at=0):                 # how far from here it stands after it was asked for this one, or nothing if that one can be seen already
                return None if x[0] - at >= self.box.top and x[1] - at <= self.box.bottom else min(down, max(-up, (x[0] + x[1]) / 2 - middle))
            ways = [(at, [x]) for x in rows if (at := moves(x)) is not None]
            if ways and min(abs(at - go) for at, _ in ways) > 2:
                first = {round(at): x for at, (x,) in ways}
                ways += [(at, [first[a], x]) for a in sorted(first)[::max(1, len(first) // 6)] + sorted(first)[-1:] for x in rows if (at := moves(x, a)) is not None]
            at, way = min(ways, key=lambda x: (abs(x[0] - go), len(x[1])), default=(0, None))
            if way and abs(at - go) < min(seen / 4, abs(go)):
                for x in way:
                    x[2].GetCurrentPattern(10017).QueryInterface(U.IUIAutomationScrollItemPattern).ScrollIntoView()
                return
        raise ValueError("nothing in it can be brought there")


def scrolling(el, page=None):
    """How to ask this part of a page to scroll, or nothing if only the wheel can move it."""
    client()
    p = el.GetCurrentPattern(10004)
    if p:
        return p.QueryInterface(U.IUIAutomationScrollPattern)
    slide = Slide(el, page or el) if el.CurrentFrameworkId == "Gecko" else None
    return slide if slide and slide.CurrentVerticallyScrollable else None


def depth(doc):
    """How far down a page is, 0 to 100, or nothing when it does not say."""
    try:
        at = scrolling(doc).CurrentVerticalScrollPercent
        return at if at >= 0 else None
    except (comtypes.COMError, ValueError, AttributeError):
        return None


def turns_at(window_id, x, y):
    """Would the turn of a wheel at this spot get to that window? Firefox gives it to the one that can be seen there, also to another one of its own that he is reading in."""
    return not fox(window_id) or native.at(x, y) == window_id


ELSEWHERE = "you went to another tab, so nothing is scrolled there"
COVERED = "other windows lie over all of that page, and Firefox lets nothing scroll there. Let a part of it show, then say it again"


def nudge(doc):
    """Asked to show what is already showing, a page tells at once what has changed, and not only 150 to 500 ms later."""
    with contextlib.suppress(comtypes.COMError, ValueError, AttributeError):
        doc.GetCurrentPattern(10017).QueryInterface(U.IUIAutomationScrollItemPattern).ScrollIntoView()


def panes(window_id):
    """The windows in which a Chromium browser shows its pages. Those of tabs behind are hidden, so mostly there is one."""
    found = []
    u.EnumChildWindows(window_id, native.PROC(lambda h, _: found.append(h) or True), 0)
    return [h for h in found if u.IsWindowVisible(w.HWND(h)) and native.kind(h) == "Chrome_RenderWidgetHostHWND"]


def holds(pane, x, y):
    """Is this window of a page still there, visible, and is this spot in it?"""
    r = w.RECT()
    return bool(u.IsWindowVisible(w.HWND(pane)) and u.GetWindowRect(w.HWND(pane), c.byref(r)) and r.left <= x < r.right and r.top <= y < r.bottom)


def size(pane):
    r = w.RECT()
    u.GetWindowRect(w.HWND(pane), c.byref(r))
    return (r.right - r.left) * (r.bottom - r.top)


def host_of(url):
    """The name of a site, however it is written: without www, and münchen.de as it is for a browser's xn--mnchen-3ya.de."""
    def letters(part):
        with contextlib.suppress(UnicodeError):
            return unicodedata.normalize("NFC", part[4:].encode("ascii").decode("punycode")).casefold() or part if part.startswith("xn--") else part
        return part
    try:
        host = urlsplit(url if "//" in url else "//" + url).hostname or ""
    except ValueError:
        return ""
    return ".".join(map(letters, unicodedata.normalize("NFC", host.casefold()).removeprefix("www.").split(".")))


def address_of(doc):
    return doc.GetCurrentPropertyValue(VALUE) or ""


def fits(doc, title):
    """How well a page goes with the title of its window: 3 the same, 2 the beginning, 1 no name of its own but its address is there, 0 not at all."""
    if address_of(doc).startswith(VIVALDI):
        return 0
    name, title = " ".join(tab_name(doc.CurrentName or "").split()).casefold(), " ".join(title.split()).casefold()
    if name:
        rest = title[len(name):] if title.startswith(name) else None
        return 0 if rest is None else 3 if re.match(r"(?: and \d+ more pages?)?(?: [-\u2013\u2014] |$)", rest) else 2
    at = re.sub(r"^\w+://(?:www\.)?", "", doc.GetCurrentPropertyValue(VALUE) or "").casefold()
    return 1 if at and (title.startswith(at.rstrip("/")) or title.startswith("untitled")) else 0


# The button of a player: it switches the sound off, or on again.
QUIET = re.compile(r"(?i)(?:mute|stummschalten|ton aus|silenciar|desactivar (?:el )?(?:sonido|audio)|d\u00e9sactiver le son|couper le son|muet|desativar (?:o )?(?:som|\u00e1udio)|disattiva (?:l['\u2019])?audio)\b")
LOUD = re.compile(r"(?i)(?:unmute|stummschaltung aufheben|ton (?:ein|an)|dejar de silenciar|(?:re)?activar (?:el )?(?:sonido|audio)|(?:r\u00e9)?activer le son|(?:re)?ativar (?:o )?(?:som|\u00e1udio)|(?:ri)?attiva (?:l['\u2019])?audio)\b")
OF_YOUTUBE = re.compile(r"https://(?:www\.|m\.|music\.)?youtube\.com/")
A_VIDEO = re.compile(r"https://(?:www\.|m\.)?youtube\.com/(?:watch\?v=|shorts/)[\w-]{11}")


def showing(root, window_id):
    """The page he sees. A window can hold several that all say they are visible: tabs behind (Brave), a split view, the developer tools.
    The first one is not always his, and what is read or pressed there would happen where he is not looking."""
    a = client()
    if fox(window_id):
        return in_front(root, window_id)[0]
    first = root.FindFirst(4, a.document)
    if not first or native.kind(window_id) != MODERN + "1":
        return first
    if address_of(first).startswith(VIVALDI):           # what he sees stands in this part of it, and pages at its side do not
        found = (root.FindFirst(4, a.CreatePropertyCondition(AUTO, "webview-container")) or root).FindAll(4, a.document)
        docs = [d for d in map(found.GetElement, range(min(found.Length, 16))) if address_of(d) and not address_of(d).startswith(VIVALDI)]
        return max(docs, key=lambda d: fits(d, root.CurrentName or "")) if docs else None
    docs = [d for d in (a.ElementFromHandle(x).FindFirst(7, a.document) for x in panes(window_id)) if d]
    if len(docs) == 1:                      # the browser's own word, and it holds when two tabs have the same name
        return docs[0]
    if not docs:
        found = root.FindAll(4, a.document)
        docs = [found.GetElement(i) for i in range(min(found.Length, 16))]
    if not docs:                            # it went away while it was looked for: the page is being loaded again
        return None
    title = root.CurrentName or ""
    best = max(docs, key=lambda d: (fits(d, title), bool(d.CurrentHasKeyboardFocus)))
    return best if fits(best, title) else first             # nothing goes with the title: an app that is no browser


def awake(root, window_id):
    """The page he sees, for what is read or done there. Firefox lets one sleep that other windows cover completely."""
    for _ in range(3):
        doc = showing(root, window_id)
        if not doc or not fox(window_id) or gecko.rouse(window_id, doc) or not behind(doc):
            break                               # or else he went to another tab while it woke up
    return doc


def in_front(root, window_id):
    """Firefox keeps the pages of all its tabs in one place and marks the one in front. Gives that page, and what the browser asks over it."""
    a, known = client(), Known.of(window_id)
    for again in (True, False):
        try:
            known.deck = known.deck or part(root, "tabbrowser-tabpanels") or None
            shown = next((e for e in kids(known.deck) if "deck-selected" in (e.CurrentClassName or "").split()), None) if known.deck else None       # none in its list of bookmarks and the like
            first = shown and shown.FindFirst(4, a.document) or None
            if first and not address_of(first):     # the developer tools, at the left of the page
                found = shown.FindAll(4, a.document)
                first = next((d for d in map(found.GetElement, range(min(found.Length, 16))) if address_of(d)), first)
            return (first, [e for e in kids(shown) if "dialogFrame" in f"{e.CurrentAutomationId} {e.CurrentClassName}"]) if shown else (None, [])
        except comtypes.COMError:               # that was before the window was built anew
            known.deck = None
            if not again:
                raise


def pages_in(root, window_id):
    """The pages of a window, also those inside another one. In Firefox only of the tab in front: it keeps those of all others in the window as well."""
    top, wide = (in_front(root, window_id)[0], 7) if fox(window_id) else (root, 4)
    found = top.FindAll(wide, client().document) if top else None
    return [found.GetElement(i) for i in range(min(found.Length, 12))] if found else []


def wrapped_document(doc, outer, pile):
    """Chromium sometimes lists an empty-address document around the
    addressed frame. Only unwrap its sole child, never an overlapping peer.
    """
    if not doc or not outer or not 2 < len(pile) < 12 or address_of(doc):
        return doc
    a = client()
    if a.CompareElements(doc, outer):
        return doc
    walk = a.RawViewWalker
    child = walk.GetFirstChildElement(doc)
    if (not child or child.CurrentControlType != 50030 or child.CurrentIsOffscreen or walk.GetNextSiblingElement(child)
            or not address_of(child).startswith(("http://", "https://")) or box_of(child) != box_of(doc)
            or not (parent := walk.GetParentElement(child)) or not a.CompareElements(parent, doc)
            or sum(bool(a.CompareElements(child, d)) for d in pile) != 1):
        return doc
    return child


def holder(el):
    """The part of Firefox's window that one tab shows its pages in, or nothing. It stays the same while he goes from page to page in that tab."""
    walk = client().RawViewWalker
    while el and "browserSidebarContainer" not in (el.CurrentClassName or "").split():
        el = walk.GetParentElement(el)
    return el or None


def covered(part):
    """Is that part of the window not the one that shows?"""
    return not {"deck-selected", "split-view-panel-active"} & set((part.CurrentClassName or "").split())      # in a split view two of them show


def behind(el):
    """Is this on a page in a tab of Firefox that is not showing? There all of them stay in the window. Any other browser takes them out of it."""
    part = holder(el)
    return part is not None and covered(part)


def address(window_id):
    """Only the address of the page that is showing, or nothing."""
    try:
        doc = showing(client().ElementFromHandle(window_id), window_id)
        return doc and doc.GetCurrentPropertyValue(VALUE) or ""
    except comtypes.COMError:
        return ""


def sounds(name):
    return bool(SOUNDS.search(name))


def close_button(tab):
    """Firefox puts the sound button before the cross. A pinned tab may have only sound."""
    found = tab.FindAll(4, client().CreatePropertyCondition(KIND, 50000))
    for i in range(found.Length):
        button = found.GetElement(i)
        name = (button.CurrentClassName or "").casefold()
        if "close" in name or found.Length == 1 and not any(word in name for word in ("alert", "audio", "main-button", "mute", "sound")):
            return button


def makes_sound(tab):
    """Does this tab play something? Chrome says so behind its title. Firefox has a button there that silences it, and gives it a sound again once it is."""
    if tab.CurrentFrameworkId != "Gecko":
        return sounds(tab.CurrentName or "")
    b = tab.FindFirst(4, client().CreatePropertyCondition(CLASS, "main-button"))
    return bool(b) and not (b.CurrentName or "").casefold().startswith("unmute")


def drawn(el, root):
    """Is this a part of a page, and not of the browser around it?"""
    a, up = client(), el
    while up := a.ControlViewWalker.GetParentElement(up):
        if up.CurrentControlType == 50030:
            return not address_of(up).startswith(VIVALDI)       # that one is the browser around it
        if a.CompareElements(up, root):
            break
    return False


def row_of(tab, root):
    """The row that a tab stands in. In Opera a tab can stand in a group, and in Vivaldi the row is a part of a page."""
    a = client()
    up = first = a.ControlViewWalker.GetParentElement(tab)
    for _ in range(4):
        if not up or a.CompareElements(up, root):
            break
        if up.CurrentControlType == 50018:
            return up
        up = a.ControlViewWalker.GetParentElement(up)
    return first if first.CurrentControlType != 50030 else None


def tabs(window_id, again=True):
    """The open tabs of a browser window, in order. Fast after the first time."""
    his = fox(window_id)
    if native.kind(window_id) == gecko.KIND and not his:
        return []
    a, known, frame = client(), Known.of(window_id), frame_of(window_id)
    if known.strip is None and (known.frame != frame or known.again and time.perf_counter() > known.again):
        known.looked = False
    kept = known.strip
    try:
        if known.strip is None and not known.looked:
            root = a.ElementFromHandle(window_id)
            first = root.FindFirst(4, a.tab) if not his else None
            if first and drawn(first, root):        # tabs drawn by the page itself do not count
                first = None
            if not first and native.kind(window_id) == MODERN + "1":
                found = root.FindAll(4, a.tab)
                first = next((e for e in (found.GetElement(i) for i in range(found.Length - 1, -1, -1)) if TABS.search(e.CurrentClassName or "") and not drawn(e, root)), None)
            known.looked, known.frame = True, frame
            if not first and native.kind(window_id) == MODERN + "1":
                doc = root.FindFirst(4, a.document)
                known.looked = bool(doc) and not address_of(doc).startswith(VIVALDI)       # it has not described itself yet, or only its frame: the next look finds them
            if his:
                known.strip = part(root, "tabbrowser-tabs") or None                     # a window of its own has none, such as that of the bookmarks
                known.again = 0 if known.strip else time.perf_counter() + 1             # after a full screen video they come back later than the window
            elif first:
                known.strip = row_of(first, root)
        if known.strip is None:
            return []
        found = rows_of(known.strip.FindAllBuildCache(4, a.tab, a.wanted), known, False)
    except comtypes.COMError:
        known.strip, known.looked = None, False
        return tabs(window_id, False) if kept is not None and again else []         # the browser has built its row anew: that is not a window without tabs
    if not found and his:                       # a full screen video. Firefox makes its row anew after one, and goes on answering for the old one
        known.strip = known.frame = None
    shut = privacy.names.shut(window_id)
    for t in found:
        t["label"] = tab_name(t["label"])
        if t["selected"] and shut or privacy.names.hides(title=t["label"]):
            t["label"] = "(private)"
    return found


def turned(window_id, known=None, doc=None):
    """known, doc: the tabs and the page as they were read a moment ago. A quick question for while something is typed: is another tab in front by now? Firefox changes the title of its window a moment after the tab, and a letter in between would land there.
    While a video fills the screen there is no row of tabs. Then it is asked which page shows, for he can go to another one from there as well."""
    if not fox(window_id):
        return lambda: False
    part, mine = None, next((t["el"] for t in (tabs(window_id) if known is None else known) if t["selected"]), None)
    try:
        part = holder(showing(client().ElementFromHandle(window_id), window_id) if known is None and mine is None else doc)
    except comtypes.COMError:                   # that page went away just now. In the same tab that is no other one
        if mine is None:
            return lambda: True
    if mine is None and part is None:           # one without tabs and pages, such as that of the bookmarks. Any other one is changing right now, and nobody knows to what
        def there():
            Known.of(window_id).looked = False  # now, and not what was so up to a second ago
            try:
                return bool(tabs(window_id) or Known.of(window_id).strip or showing(client().ElementFromHandle(window_id), window_id) or Known.of(window_id).deck)
            except comtypes.COMError:
                return True
        lost = bool(known) or there()
        return lambda: lost or there()          # it can also be one that is still opening, and has its first page a moment later

    def is_it():
        try:
            return mine is not None and not mine.GetCurrentPropertyValue(PICKED) or part is not None and covered(part)
        except comtypes.COMError:               # that tab is closed
            return True
    return is_it


def field(window_id):
    """The address field of a browser, or nothing. Each one calls it something else: Chrome, Edge and Brave, Opera, Vivaldi, Firefox."""
    a = client()
    root = a.ElementFromHandle(window_id)
    if fox(window_id):
        e = part(root, "urlbar-input")
        return e if e and not drawn(e, root) else None
    found = root.FindAll(4, a.edit)
    return next((e for e in map(found.GetElement, range(found.Length)) if BARS.search(e.CurrentClassName or "") and not drawn(e, root)), None)


fields = {}                                     # the address field of each window of Firefox, once it was found


def ask_field(window_id, question):
    """What Firefox's address field answers to this. False: there is none in that window. Nothing: it cannot be told."""
    for again in (True, False):
        try:
            e = fields.get(window_id) or field(window_id)
            if not e:
                return False
            fields[window_id] = e
            return question(e)
        except comtypes.COMError:               # that window is gone, and another one may get its number
            fields.pop(window_id, None)
    return None


def unfolded(window_id):
    """Firefox: its address field, if the list under it is open. False: it is closed. Nothing: it cannot be told."""
    return ask_field(window_id, lambda e: e.GetCurrentPropertyValue(UNFOLDED) == 1 and e)


def in_field(window_id):
    """Firefox: is the cursor in its address field? Also yes if that cannot be told."""
    return ask_field(window_id, lambda e: bool(e.CurrentHasKeyboardFocus)) is not False


def looks_up(name, id):
    """Is this certainly a box to search in? Its name begins or ends with that, as "Search mail" and "Google Search" do. One for writing to "#search-team" is none."""
    if not name.strip():
        return bool(re.fullmatch(r"(?i)(?:[a-z]+[-_])*search[-_]?(?:input|box|field|bar|text|query|term|form|q)?[-_]?\d*", id))
    first, last = re.match(r"(?i)\W*(?:search|find|look ?up|suche)\b", name), re.search(r"(?i)\bsearch\W*$", name)
    return bool(effects.searchy(name) and "#" not in name and "@" not in name and (first or last and not re.search(r"(?i):|\b(?:dm|to|reply|ask|with)\b", name)))


class Trail:
    """What was seen of one list or talk while going through it, each row at its height counted from where the first look began. In memory only, and for a few minutes."""
    lasts, most = 300, 40000

    def __init__(self):
        self.rows, self.tops, self.when = {}, {}, time.perf_counter()
        self.lo = self.hi = None                # from where to where everything was seen
        self.ends, self.holes = set(), False    # which ends were reached (-1 the upper one); a place where something may have been missed
        self.tall = None                        # how long the whole of it was then

    def add(self, rows, shift):
        for r in rows:
            y = r["at"][1] + shift
            if r["label"] and (key := (r["label"], round(y / 24))) not in self.rows and (r["label"], key[1] - 1) not in self.rows and (r["label"], key[1] + 1) not in self.rows:
                if len(self.rows) >= self.most:
                    self.holes = True
                    return
                self.rows[key] = dict(role=r["role"], label=r["label"], at=(r["at"][0], y, r["at"][2], r["at"][3] + shift))
                self.tops.setdefault(r["label"], []).append(y)

    def shift(self, rows, guess=None):
        """How far the list has been moved since that first look, by the rows that were seen before. Most of them have to agree: a heading that stays on top of everything does not."""
        votes = {}
        for r in rows:
            for y in tops if 0 < len(tops := self.tops.get(r["label"], ())) < 6 else ():
                by = round((y - r["at"][1]) / 4)
                n, sure, real = votes.get(by, (0, False, 0))
                votes[by] = n + 1, sure or len(r["label"]) > 7, y - r["at"][1]
        near = lambda by: sum(votes.get(b, (0,))[0] for b in (by - 1, by, by + 1))
        best = max(votes, key=lambda by: (near(by), -abs(votes[by][2] - guess) if guess is not None else 0), default=None)
        return votes[best][2] if best is not None and (near(best) > 1 or votes[best][1]) else None

    def fits(self, rows, shift):
        """Is it still the same list? Not if most of what stands in the part that was seen is new."""
        there = [r["label"] for r in rows if r["label"] and self.lo <= r["at"][1] + shift and r["at"][3] + shift <= self.hi]
        now = [n in self.tops for n in [n for n in there if len(n) > 7] or there]       # who wrote it says little
        return 2 * sum(now) >= len(now)


class Lift:
    """One part of a window that scrolls: through it in steps as long as nothing can be missed, and back to where it was."""

    def __init__(self, page, part, check=lambda: None):
        self.page, self.part, self.check, self.wide = page, part, check, True
        self.full = False                       # all of it is there without going anywhere
        self.grew, self.sure, self.stuck, self.due, self.slow = False, True, False, 0, 0            # did it load more; is it certain where it stands; it does not answer; how far it still has to glide; how long reading it took at most, which tells how busy the PC is
        self.box, self.p, b = page.inside(part), page.scroller(part), part.CurrentBoundingRectangle
        self.high = b.bottom - b.top
        whole = page.doc and page.doc.GetCurrentPattern(10017)
        self.nudge = whole and whole.QueryInterface(U.IUIAutomationScrollItemPattern)
        self.first, self.way, self.behind = self.p and self.where(), 0, 0           # way: the one it goes
        self.tall = self.p and self.height(self.first[1])
        self.look()
        self.recalled = False                   # it was not gone through again, so something new in it may have been missed
        for known in list(Known.windows.values()):
            for old in [k for k, t in list(known.trails.items()) if time.perf_counter() - t.when > t.lasts]:
                known.trails.pop(old, None)
        trails = Known.of(page.at["window_id"]).trails
        key = self.key = tuple(part.GetRuntimeId()), re.sub(r"^\(\d+\+?\) ", "", page.title), re.sub(r"#[\w-]*$", "", page.url)        # another talk often stands in the same box
        self.trail = trails.get(key)
        self.shift = self.trail.shift(self.rows) if self.trail else None
        if self.shift is None or not self.trail.fits(self.rows, self.shift):        # not seen before, or something else is in it by now
            self.trail, self.shift = Trail(), 0
        trails[key] = self.trail
        self.home = self.top
        if not self.joins():                    # it was scrolled to a place that was not come by
            self.trail = trails[key] = Trail()
            self.shift, self.home = 0, self.box[1]
            self.joins()

    @property
    def top(self):
        """The height of the upper edge of what can be seen."""
        return self.box[1] + self.shift

    def where(self):
        """How far down it is, 0 to 100, and what share of it can be seen. One question instead of two: on a busy PC every one waits for its turn."""
        if isinstance(self.p, Slide):
            return self.p.where()
        e = self.part.BuildUpdatedCache(client().scrolled)
        return e.GetCachedPropertyValue(DEEP), e.GetCachedPropertyValue(SHARE)

    def height(self, share):
        """The whole of it, in points of the screen."""
        return self.high * 100 / max(.01, share)

    def look(self):
        a, begun = client(), time.perf_counter()
        for left in (3, 2, 1, 0):
            try:
                found = self.part.FindAllBuildCache(4, a.kinds if self.wide else a.visible, a.glimpse)      # also what is there already a little above and below what can be seen
                rows = []
                for i in range(found.Length):
                    if i % 200 == 199:          # he may say stop while a very long page is read
                        self.check()
                    e = found.GetElement(i)
                    b = e.CachedBoundingRectangle
                    rows.append(dict(role=ROLES.get(e.CachedControlType, "Text"), label=(e.CachedName or "").strip(), at=(b.left, b.top, b.right, b.bottom)))
                self.rows = rows
                break
            except comtypes.COMError:           # a row went away while it was read
                if not left:
                    raise
                time.sleep(.01)
        self.slow = max(self.slow, time.perf_counter() - begun)
        tops = {}
        for r in self.rows:
            if r["label"]:
                tops.setdefault((r["role"], r["label"]), []).append(r["at"][1])
        self.place = {k: min(ys) for k, ys in tops.items() if max(ys) - min(ys) < 24}        # not what stands in many rows, like "Edit". A row and the button in it that has its name are one place

    def reach(self):
        """From where to where on the screen everything is known, also beyond what can be seen, and whether the part that can be seen is filled.
        By the lines of the list: as wide as the list, with words in them, one right after the other."""
        x0, y0, x1, y1 = self.box
        said = sorted((r["at"][1] + r["at"][3]) / 2 for r in self.rows if r["label"] and r["at"][3] > r["at"][1])
        lines = sorted((r["at"][1], r["at"][3]) for r in self.rows if r["at"][2] - r["at"][0] >= (x1 - x0) / 2 and 0 < r["at"][3] - r["at"][1] <= self.high
                       and (n := bisect.bisect_left(said, r["at"][1])) < len(said) and said[n] <= r["at"][3])
        runs, gap = [], max(24, (y1 - y0) / 8)
        for a, b in lines:
            if runs and a <= runs[-1][1] + gap:
                runs[-1][1] = max(runs[-1][1], b)
            else:
                runs.append([a, b])
        run = next(([a, b] for a, b in runs if a <= y0 + gap and b >= y1 - gap), None)
        words = [y for y in said if y0 <= y <= y1]
        return (min(run[0], y0), max(run[1], y1), True) if run else (y0, y1, bool(words) and max(b - a for a, b in zip([y0] + words, words + [y1])) < (y1 - y0) / 3)

    def whole(self):
        """Is all of it there already, as on most plain pages? Then its words stand from its very beginning to its end, without a larger gap."""
        if not self.p or self.way:              # asked once, before it goes anywhere
            return None
        at, share = self.where()
        lo = self.box[1] - at / 100 * (self.height(share) - self.high)
        hi = lo + self.height(share)
        said = [lo] + sorted(y for r in self.rows if r["label"] and lo <= (y := (r["at"][1] + r["at"][3]) / 2) <= hi) + [hi]
        self.full = max(b - a for a, b in zip(said, said[1:])) < self.high / 2
        return (lo, hi, True) if self.full else None

    def joins(self):
        """Adds what is there now to what was seen, if the two touch. Says whether they do."""
        t, (lo, hi, _) = self.trail, self.whole() or self.reach()
        lo, hi = lo + self.shift, hi + self.shift
        if t.lo is not None and (lo > t.hi or hi < t.lo):
            return False
        self.behind = max(0, hi - self.top - self.box[3] + self.box[1] if self.way < 0 else self.top - lo)      # so much is read ahead on the other side
        t.lo, t.hi = min(lo, t.lo if t.lo is not None else lo), max(hi, t.hi if t.hi is not None else hi)
        t.add(self.rows, self.shift)
        self.wide = self.wide and len(self.rows) < 1500         # a whole long page: once is enough
        return True

    def by(self, far):
        """Moves it by so many points, down if more than 0. Says whether it moved."""
        self.stuck = False
        if self.p:
            at, share = self.where()
            self.tall = self.height(share)
            each = 100 / max(1, self.tall - self.high)      # what a point is on its scale
            to = max(0, min(100, at + far * each))
            if abs(to - at) < 2 * each:
                return False
            self.due = far = (to - at) / each
            done = self.moved(lambda: self.p.SetScrollPercent(-1, to), 2)       # it is not at its end, so it will: a busy PC only takes longer
            self.stuck = not done and abs(to - self.where()[0]) > 3 * each
        else:
            for _ in range(2):                              # nobody says whether it is at its end
                turn = far - self.due                       # it may still be gliding from the last time
                self.due += turn
                done = self.moved(lambda: self.wheel(-turn) if abs(turn) > 2 else None, max(.3, min(1.5, 20 * self.slow)))
                if done or self.stuck:
                    break
                self.due = 0
        if done:
            self.stand(self.shift + far)
        return done

    def stand(self, guess):
        """Where it is by now. If nothing in view was seen before: probably there."""
        shift = self.trail.shift(self.rows, guess)
        if shift is None and self.p and self.way < 0:       # perhaps more was put on top, and then all that was seen is further down now
            was, self.tall = self.tall, self.height(self.where()[1])
            guess -= max(0, self.tall - was)
        left = self.due - (guess if shift is None else shift) + self.shift
        self.sure, self.shift, self.due = shift is not None, guess if shift is None else shift, 0 if self.p or left * self.due < 0 else left

    def wheel(self, far, wait=2):
        """As if the wheel were turned over the middle of it, so that it moves by this many points of the screen."""
        h, b, end = w.HWND(self.page.at["window_id"]), self.box, time.perf_counter() + wait
        (x, y), turn = native.free(self.page.at["window_id"], b, .5), self.page.turner()
        while (u.GetAsyncKeyState(0x11) | u.GetAsyncKeyState(0x10)) & 0x8000:
            if time.perf_counter() > end:       # with ctrl the wheel zooms, with shift it goes sideways; he is pressing one of them
                self.stuck = True
                return
            self.check()
            time.sleep(.02)
        most = .95 * (b[3] - b[1])              # a page takes no more than a screen at once
        for _ in range(min(200, int(abs(far) / most) + 1)):
            now = max(-most, min(most, far))
            far, step = far - now, round(now * 1.2 / (u.GetDpiForWindow(h) / 96))         # 120 on the wheel are 100 points on a page
            turn(x, y, step)

    def moved(self, act, wait=.4):
        """Does it, and waits until the rows of the new place are there. First they slide, and a moment later the empty place is filled."""
        old, last, since, first = self.place, None, 0, 0

        def slid():
            """Rows that are read ahead come and go as well. It has moved when what is still there is somewhere else."""
            both = [n for n in old if n in self.place]
            return 2 * sum(abs(old[n] - self.place[n]) > 2 for n in both) > len(both) if both else self.place != old
        act()
        end = time.perf_counter() + wait
        for n in itertools.count():
            self.check()
            if n or not self.p:                 # a part that scrolls when asked is there already with the first look
                time.sleep(.004)
            if self.nudge and (n or not self.p):                      # asked to show what is already showing, a page tells at once what has changed, and not only 150 ms later
                try:
                    self.nudge.ScrollIntoView()
                except comtypes.COMError:
                    pass
            now = time.perf_counter()
            self.look()
            if slid():
                if self.place != last:
                    last, since, first = self.place, now, first or now
                if self.reach()[2] or now - since > .15 or now - first > .6:       # a picture, or the end of it, or something in it never stands still
                    return True
            elif now > end:
                return False

    def rest(self):
        """The wheel makes a list glide. Wait until it stands still."""
        end = time.perf_counter() + 3           # some never do: a clock in it, a talk that goes on
        while self.moved(lambda: None, .06) and time.perf_counter() < end:
            pass
        self.stand(self.shift)
        self.due = 0

    def go(self, top):
        """To where this height is the upper edge of what can be seen, or as near as it gets."""
        end = time.perf_counter() + 8
        while time.perf_counter() < end:
            if abs(top - self.top) < 3:
                self.rest()
            if abs(top - self.top) < 3 or not self.by(top - self.top):
                break

    def longer(self):
        """Did a list load more after it had been gone through to its end? That can take a second, so it is not waited for but looked at once more in the end."""
        if self.p and 1 in self.trail.ends and self.height(self.where()[1]) > 1.001 * self.tall:
            self.trail.ends.discard(1)
            return True

    def grows(self, over, wait=1.2):
        """At its end some lists load more. Then the part that shows is a smaller share of it, or no longer the last one."""
        was, end = self.where(), time.perf_counter() + wait
        while not (more := self.where() != was) and time.perf_counter() < end and not over():
            time.sleep(.025)
        if more:
            self.grew = True
            self.rest()
        return more

    def screens(self, way, over, loads=False):
        """Everything from the end of what was seen up to the end of the list. Where a step was too long it goes back for what is between."""
        t, long, self.way = self.trail, 1, way
        if self.full and not loads:
            t.ends.add(way)
        while way not in t.ends and not over():
            view = self.box[3] - self.box[1]
            ahead = max(0, t.hi - self.top - view if way > 0 else self.top - t.lo)     # so much is known already
            step = way * ((ahead + .8 * self.behind) * long + .85 * view)
            if not self.by(step):
                if self.stuck or over():
                    return
                if not loads or not self.p or not self.grows(over):
                    if not over():
                        t.ends.add(way)
                        t.tall = self.tall = self.p and self.height(self.where()[1])
                    return
            for n in range(6 if t.holes else 10):
                if self.sure and self.joins():
                    long = min(1, long * 1.2)
                    break
                if over():
                    return
                if n > 2:                       # a very busy PC draws the rows later
                    self.check()
                    time.sleep(.1)
                self.rest()                     # perhaps it is only not there yet
                if not self.sure:
                    apart = t.lo - self.top - view if way < 0 else t.hi - self.top
                    long, step = .5, apart - way * .3 * view if apart * way < 0 else -way * abs(step) / 2
                    self.by(step)
            else:                               # nothing in it can be told apart
                t.holes = self.sure = True
                t.lo, t.hi = min(t.lo, self.top), max(t.hi, self.top + view)
                self.joins()
            t.when = time.perf_counter()
            yield self.rows

    def all(self, talk, until, more, loads):
        """All rows there are, first those that were seen before, then the way that is more likely. more: so much longer it may take if that brings it to the end.
        A talk is gone through from its newest line up. What is under the part that he sees stays there: showing a new message can mark it as read for the one who wrote it."""
        t, self.far, begun = self.trail, "", time.perf_counter()
        self.recalled = not talk and not self.full and {-1, 1} <= t.ends
        if not self.recalled and t.tall and self.p and abs(self.tall - t.tall) > 4 + t.tall / 1e5:       # more was loaded since its end was reached
            t.ends.clear()
        yield sorted((dict(r, seen=True) for r in t.rows.values()), key=(lambda r: -r["at"][1]) if talk else lambda r: (r["at"][1] < self.home, abs(r["at"][1] - self.home)))
        for way, share in ((-1, 1),) if talk else ((1, 1 if self.p and self.first[0] < .1 else .5), (-1, 1), (1, 1)):
            stop = [time.perf_counter() + (until - time.perf_counter()) * share, more]

            def over():
                self.check()
                now = time.perf_counter()
                if now > stop[0] and stop[1] and self.p and share == 1 and not self.grew:         # nearly there? One that loads more never is
                    at, share_ = self.where()
                    left = (at if way < 0 else 100 - at) / 100 * (self.height(share_) - self.high)
                    took = (now - begun) / max(1, abs(self.top - self.home))
                    stop[:] = now + stop[1] if left * took < stop[1] else 0, 0
                return now > stop[0]
            for rows in self.screens(way, over, loads and way == (-1 if talk else 1)):
                yield rows[::-1] if talk else rows
        ways = [w for w in ((-1,) if talk else (-1, 1)) if w not in t.ends]
        if ways:
            edge = lambda way: next((r["label"][:60] for r in sorted(t.rows.values(), key=lambda r: way * -r["at"][1]) if len(r["label"]) > 7), "")
            far = " and ".join(f"{'up' if w < 0 else 'down'} to {json.dumps(edge(w), ensure_ascii=False)}" for w in ways)
            self.far = f"In the time I had I got {far}, and there may be more. The same scroll again goes on from there. "
        if t.holes:
            t.when, self.far = 0, self.far + "Some of it could not be read. "
        if talk and not (self.p and self.first[0] > 99.9):
            self.far += "I left what is further down in this talk alone, because showing new messages can mark them as read. If the user wants that, or this is no talk, scroll to the bottom first. "

    def back(self):
        """To where it was."""
        there = False
        for _ in range(6 if self.p else 0):     # more than once: a list that is just loading more ends up a little off
            at, share = self.where()
            if self.first[0] <= 99.9 and abs(share - self.first[1]) > .001 * self.first[1]:
                break                           # it is longer now, so this share of it is another place
            if abs(at - self.first[0]) <= .001:
                if there:                       # a page can be late to tell that it is longer now, and then only the wheel gets to its end
                    if self.sure and 3 <= abs(self.top - self.home) < self.high / 2:
                        self.moved(lambda: self.wheel(self.top - self.home, .15), .3)
                    return
                there = True                    # but the last row may still grow when it is drawn
            else:
                self.moved(lambda: self.p.SetScrollPercent(-1, self.first[0]), 1)
            self.rest()
        self.rest()
        self.go(self.home)

    def forget(self):
        Known.of(self.page.at["window_id"]).trails.pop(self.key, None)
        return self.part

    def leave(self):
        """The same without looking at it: he said stop."""
        self.check = lambda: None
        far = self.home - self.top - self.due
        if self.p:
            at, share = self.first if self.first[0] > 99.9 else self.where()
            same = abs(share - self.first[1]) < .001 * self.first[1]
            self.p.SetScrollPercent(-1, self.first[0] if same else max(0, min(100, at + far * 100 / max(1, self.height(share) - self.high))))
        else:
            self.wheel(-far, .15)               # the keys that say stop may still be down


GLIMPSE = .01               # between two looks for all of a typed text, or for a tab that is to go. A look is cheap. What the old text of the box could pass for is looked for less often: see pause()


def bubbles(hwnd):
    """Small windows with a title that belong to this one: "example.com wants to know your location". Gives each one, and the part to read."""
    out, x, his = [], None, fox(hwnd)
    while x := u.FindWindowExW(None, x, "MozillaDropShadowWindowClass" if his else MODERN + "1", None):
        if u.GetWindow(x, 4) == hwnd and u.IsWindowVisible(w.HWND(x)) and (his or u.GetWindowTextLengthW(w.HWND(x))):
            out.append(x)
    if not his:
        return [(x, client().ElementFromHandle(x)) for x in out]
    root, found = client().ElementFromHandle(hwnd), []          # in Firefox their parts are listed with the window, and menus and lists have such a window as well
    for name in ("notification-popup", "invalid-form-popup") if out else ():            # the second one says "Please fill out this field"
        if note := part(root, name):
            spot = box_of(note)
            found += [(x, note) for x in out if holds(x, (spot[0] + spot[2]) // 2, (spot[1] + spot[3]) // 2)][:1]
    return found + [(hwnd, e) for e in in_front(root, hwnd)[1]]




class Moved(Stop):
    """He went to another tab or box while something was typed. It ends there: tried once more, or in another way, it would land where he is now."""


class NoBar(Stop):
    """There is no address field here that takes an address. Nothing was opened, so it can go into a new tab."""


class Deaf(Stop, pc.Trouble):
    """The window took no key. For whoever expects a step to stop, and for whoever expects trouble with a list or a sheet."""


def from_here(do):
    """A stop counts from when this begins, and not only from its first letter: the press on the box, and marking what is in it, take a moment."""
    @functools.wraps(do)
    def begun(self, *a, **k):
        if self.was_stop is not None:           # this is a part of something that has begun already
            return do(self, *a, **k)
        self.was_stop = self.quit()
        try:
            return do(self, *a, **k)
        finally:
            self.was_stop = None
    return begun


class Page(Window):
    """Same as a Window for the brain: rows with ids. Only what is visible on the page is listed."""
    settle_for = 2.5
    in_bar = False                              # an address is being typed, so it is right that the address field has the cursor
    kept, keeps = "title doc outer_page tabs body url rows options labels text snapshot blind canvas asks".split(), Known
    outer_page = None                          # the browser's document when the reading below chose a different one
    url, title, body, tabs, doc = "", "", (), (), None              # until it has been read
    home = None                 # a browser window belongs to no other, see onward() in pilot.py
    loudness = None             # what the video's sound was before it was changed, for undo
    spaced, lists = False, True             # did the app put a space behind the name it filled in; does it offer names at all
    further = None                      # how much further the numbers of a list are in the box than in what is typed: 2 when "1. milk" went on behind "2. older"
    line, mine, signs, as_typed, dots, was_in = "", None, None, True, frozenset(), False       # see begins(). What was typed into this line so far; did the editor begin it with the sign of a list by itself; does the box show what was typed as it was typed; which kinds of list are only drawn; was the cursor seen in it
    topbar = False              # its address field. False: not looked for yet
    quit = staticmethod(lambda: False)      # did he say stop? Then a slow page is not waited for any longer
    was_stop = None                         # had he said it before this began? See from_here()
    meets = None                            # see lands()
    asks, left, felt = "", None, None       # the browser's own question over the page; how it was before the last press; the spot that was just looked at
    cleared = ""                # what was closed on the way to a control
    swapped = {}                # boxes that the page replaced while they were filled, and the new ones

    @property
    def fox(self):
        """Is it a Firefox? Its window takes the same presses and letters, and tells less about itself."""
        return gecko.ours(self.at["window_id"])

    def read(self):
        """Right after a tab is switched to, a browser says the page is empty for up to a few seconds, until it has described it.
        Taking that for an answer once made TerpPilot open X in a new tab instead of pressing Home. A tab it has described already is believed sooner: "Thank you" can be all there is."""
        known = Known.of(self.at["window_id"])
        with known.busy:
            was = known.last
            self.steady()
            end = time.perf_counter() + 3
            while self.tabs and not self.asks and (not self.doc or len(self.body) < THIN and not self.canvas) and known.thin != (self.title, self.url) and browser(self.at["window_id"]):
                if time.perf_counter() > end or not u.IsWindow(w.HWND(self.at["window_id"])) or self.doc and self.body and self.fox and not state(self.doc, {}) & 0x800 or \
                        self.body and not self.fox and known.full == self.open_tab() and changes.quiet(self.at["window_id"]) > .6 and not self.loading() and not overlay.waiting(self.body):       # Firefox says when it is done
                    known.thin = (self.title, self.url)
                    break
                time.sleep(.07)
                self.steady()
            while self.fox and self.unplaced and time.perf_counter() < known.since + 1.5 and u.IsWindow(w.HWND(self.at["window_id"])):          # a page that has only just come up
                time.sleep(.04)
                self.steady()
            if self.blind and not self.tabs:
                self.unveil(known)
            if len(self.body) >= THIN:
                known.full = self.open_tab()
            if was and was[0] - known.stirred > 1.2 and was[4]["url"] == self.url and [r["label"] for r in was[4]["body"]] != [r["label"] for r in self.body] and wordings(was[4]["body"]) != wordings(self.body):
                known.lively = time.perf_counter()      # nothing was done here, so that was the page itself: a chat, a ticker
            self.keep(self.begun)
        return self

    def open_tab(self):
        """The number of the tab that is open."""
        return next((t["id"] for t in self.tabs if t["selected"]), None)

    def dropped(self):
        """What is in the drop-down list that is open, where the browser keeps it outside the page. Firefox does."""
        box = self.fox and part(client().ElementFromHandle(self.at["window_id"]), "ContentSelectDropdown")
        return knobs.elements(box, 50007) if box and not box.CurrentIsOffscreen else []

    def unveil(self, known):
        """An app such as Discord describes itself only once it is asked, and not while it is busy, as it is right after its start. An empty answer
        is not the last word then. A window that stays empty is waited for only once, and from then on it is looked at as a picture."""
        hwnd, begun = self.at["window_id"], time.perf_counter()
        if not known.bare:
            wake(hwnd)
        while self.blind and not known.bare and u.IsWindow(w.HWND(hwnd)):
            known.bare = time.perf_counter() - begun > (1 if self.doc else 3)
            time.sleep(.07)
            self.steady()

    def holds_still(self, was):
        client()                                # perhaps the first time on this thread
        if any(r.get("win") for r in was["body"]) != bool(was["tabs"] and bubbles(self.at["window_id"])):
            return False                        # the browser asks something, or does not any more, in a window of its own
        try:
            if was["doc"] and self.fox:         # it does not say so when things on a page only move
                there = [r for r in was["body"] if r.get("web")]
                for r in there[::-max(1, len(there) // 12)]:
                    b = r["el"].CurrentBoundingRectangle
                    if (b.left, b.top, b.right, b.bottom) != r["at"]:
                        return False
            return not was["doc"] or (was["doc"].GetCurrentPropertyValue(VALUE) or "") == was["url"]
        except comtypes.COMError:               # that page is gone
            return False

    def filled(self, wait=1.6):
        """Wait until a page that is still coming up stops growing, then give what is on it."""
        if self.still(4) and changes.quiet(self.at["window_id"]) > 1.2:
            return self.body                    # it is up, and has been for a while
        end, last, since = time.perf_counter() + wait, None, time.perf_counter()
        while time.perf_counter() < end:
            now = (self.url, len(self.body))
            if now != last:
                last, since = now, time.perf_counter()
            elif time.perf_counter() - since > .35:
                break
            time.sleep(.05)
            self.steady()
        return self.body

    def glance(self):
        """Only the tabs and the title: 10 to 40 ms."""
        name = c.create_unicode_buffer(300)
        u.GetWindowTextW(w.HWND(self.at["window_id"]), name, 300)
        self.title, self.tabs = "(private)" if privacy.names.shut(self.at["window_id"]) else tab_name(name.value), tabs(self.at["window_id"])
        return self

    def steady(self):
        """A page can change while it is being read; then the answer is thrown away and it is asked again. A large app that is just drawing itself takes a second or two for that: VS Code after it was started, or typed into."""
        end, tries = time.perf_counter() + 2.5, 0
        while True:
            try:
                return self.once()
            except Private:
                raise
            except Stop as e:
                tries += 1
                if tries > 3 and not (GONE in str(e) and time.perf_counter() < end) or not u.IsWindow(w.HWND(self.at["window_id"])):
                    raise
                time.sleep(.06)

    @property
    def known_page(self):
        return Known.of(self.at["window_id"])

    def other_tab(self):
        """Firefox: is another tab in front than when this page was read? What is pressed or typed now would arrive there."""
        return self.fox and self.leaving()()

    def leaving(self):
        """Firefox: a function that says the same later on, also when this page has been read again by then. One that was never read is the one that shows now;
        one that was read while it told neither its tab nor its page is nobody's."""
        return turned(self.at["window_id"], *(() if self.tabs == () and not self.doc else (self.tabs, self.doc)))

    def gone(self):
        """Is another tab in front by now, so that this page does not show any more?"""
        return bool(self.doc.CurrentIsOffscreen) and (not self.fox or behind(self.doc) or not gecko.rouse(self.at["window_id"], self.doc))

    def cursor(self):
        """The control the keyboard would go to in this window, or nothing."""
        if self.fox and (not gecko.active(self.at["window_id"]) and gecko.wake(self.at["window_id"]) or gecko.recall(self)):
            self.steady()                       # only an active window says it, and what a key would do is asked about before it is pressed
        return next((r for r in self.body if r["focused"]), None)

    def once(self):
        a, hwnd = client(), self.at["window_id"]
        known = self.known_page
        self.begun = self.now()
        try:
            root = a.ElementFromHandle(hwnd)
            self.title = tab_name(root.CurrentName or "")
            self.doc = awake(root, hwnd)
            if not self.doc and not known.woken:            # some apps only describe themselves once something asks the old way
                known.woken = True
                if wake(hwnd):
                    end = time.perf_counter() + 1.5
                    while not self.doc and time.perf_counter() < end:
                        time.sleep(.08)
                        self.doc = awake(root, hwnd)
            if self.doc and fox(hwnd) and (page := tuple(self.doc.GetRuntimeId())) != known.page:
                known.page, known.since = page, time.perf_counter()
            outer = self.doc
            address = (outer.GetCurrentPropertyValue(VALUE) or "") if outer else ""
            self.allow(hwnd, address)        # before anything on it is read
            self.tabs = tabs(hwnd)
            if self.doc and fox(hwnd) and self.doc.CurrentIsOffscreen:
                if behind(self.doc):
                    raise Stop("you went to another tab just now")          # once more: the page and the tab that is chosen have to go together
                if not u.IsIconic(w.HWND(hwnd)):
                    raise Stop("Firefox lets a page sleep while other windows cover all of it, and this one did not wake up. Let a part of that window show, then say it again")
            told = dated if fox(hwnd) else list
            def look(doc):
                for _ in range(8):
                    rows = told(rows_of(doc.FindAllBuildCache(4, a.showing, a.wanted), known, True))
                    if known.placed or told is list or not any(r["at"] == (0, 0, 0, 0) for r in rows):
                        break
                    time.sleep(.03)         # Firefox starts to note where things are when somebody asks for the first time, and until then all of it is nowhere
                if rows and not known.placed:
                    known.placed = True
                    if told is dated:
                        ask_ahead(doc)      # so that it has begun to by the time somebody wants to know
                return rows
            body = look(self.doc) if self.doc and not known.layers else []
            if self.doc and len(body) < 2:                  # some apps stack several pages, and the first can be an empty one
                pile = pages_in(root, hwnd)
                if pile and address_of(pile[0]).startswith(VIVALDI):
                    pile = []                   # there the one he sees is known, however little is on it, and another would be a panel at its side
                area = lambda d: (lambda b: (b.right - b.left) * (b.bottom - b.top))(d.CurrentBoundingRectangle)
                for doc in sorted(pile, key=area, reverse=True):
                    rows = look(doc)
                    if len(rows) > len(body):
                        self.doc, body, known.layers = doc, rows, len(pile) > 1
                    if len(body) > 20:
                        break
                if known.layers and not fox(hwnd):
                    frame = wrapped_document(self.doc, outer, pile)
                    if frame is not self.doc:
                        self.allow(hwnd, address_of(frame))
                        self.doc, body = frame, look(frame)
            self.url = (self.doc.GetCurrentPropertyValue(VALUE) or "") if self.doc else ""
            if known.layers:
                self.allow(hwnd, self.url)
            self.outer_page = (outer, address) if self.doc is not outer and not a.CompareElements(self.doc, outer) else None
            if not self.doc:
                body = rows_of(root.FindAllBuildCache(4, a.showing, a.wanted), known, False)
            question = lambda rows: " ".join(r["label"] for r in rows if r["role"] == "Text")[:400] if any(r["focused"] and r["role"] == "Button" for r in rows) else ""
            his = lambda rows: tidy([dict(r, role="Text") if r["role"] == "Group" else r for r in rows]) if fox(hwnd) else rows      # Firefox puts its words into boxes
            self.asks = question(body) if self.tabs and not self.doc else ""
            for x, el in bubbles(hwnd) if self.tabs else ():
                try:
                    seen, end = lambda: his(rows_of(el.FindAllBuildCache(4, a.visible, a.wanted), known, False)), time.perf_counter() + .4
                    while not (more := [dict(r, win=x) for r in seen()]) and x == hwnd and time.perf_counter() < end:
                        time.sleep(.01)         # a message box of the page is there about 40 ms before its words are
                except comtypes.COMError:
                    continue                    # it went away meanwhile; the page itself can be read all the same
                body, self.asks = body + more, self.asks or question(more) or x == hwnd and " ".join(r["label"] for r in more if r["role"] == "Text")[:400] or ""
        except comtypes.COMError as e:
            raise Stop(f"cannot read the window ({e.hresult & 0xFFFFFFFF:#x})")
        self.app = getattr(self, "app", "") or ""
        self.canvas = self.paints_in(body)
        if self.fox and not gecko.active(self.at["window_id"]):
            for r in body:                      # where it was when he left, and not where it is now
                r["focused"] = False
        self.unplaced = sum(r["at"] == (0, 0, 0, 0) for r in body)      # Firefox names the parts of a page before it says where they are, and announces neither
        self.body = tidy(body)
        if spins := [r for r in self.body if r["role"] == "Spinner"]:
            for r in self.body:
                try:
                    if (now := knobs.says(self, r, spins)) is not None:
                        r["value"] = now
                except comtypes.COMError:       # the page has just taken it away
                    pass
        self.rows = {**{r["id"]: r for r in self.tabs + [r for r in self.body if r["role"] != "Text"]}, **self.painted}
        self.options = self.choices()
        self.labels = [r["label"] for r in self.body if r["role"] == "Text"]
        self.text = "\n".join([self.title, self.url] + [t["label"] for t in self.tabs] +
                              [r["label"] + "\n" + str(r["value"]) for r in self.body] + self.labels)
        self.snapshot, self.blind = True, len(self.body) < 2 and not self.tabs
        return self

    def paints_in(self, body):
        """The part of the page that is a picture without a name, if that is a large part: Google Docs, Figma, maps, charts and games are made this way."""
        if not self.doc:
            return None
        d = self.doc.CurrentBoundingRectangle
        cut = [(max(l, d.left), max(t, d.top), min(r, d.right), min(b, d.bottom)) for l, t, r, b in (r["at"] for r in body if r["role"] == "Image" and not r["label"])]
        cut = [b for b in cut if (b[2] - b[0]) * (b[3] - b[1]) > .15 * (d.right - d.left) * (d.bottom - d.top) and b[2] > b[0]]
        return (min(b[0] for b in cut), min(b[1] for b in cut), max(b[2] for b in cut), max(b[3] for b in cut)) if cut else None

    def covers(self):
        x0, y0, x1, y1 = self.canvas or native.inside(self.at["window_id"])
        return [(r["at"], r) for r in self.body if (r["at"][2] - r["at"][0]) * (r["at"][3] - r["at"][1]) < .3 * (x1 - x0) * (y1 - y0)]

    def number(self, n):
        return self.known_page.number(("painted", n))

    def bare(self):
        return self.blind or sum(r["role"] != "Text" for r in self.body) < THIN
    def allow(self, hwnd, url):
        """Stops here when this is an app or a site that he wants left alone. Nothing of it stays, not even its title."""
        shut = gaming.closed(hwnd, url)
        if shut:
            self.outer_page = None
            self.title, self.url, self.doc, self.tabs, self.body, self.rows, self.options, self.labels, self.text = "(private)", "", None, [], (), {}, {}, [], ""
            raise Private(shut)

    def choices(self):
        found, a = {}, client()
        for r in [r for r in self.body if r["role"] == "ComboBox"][:8]:
            try:
                kids = r["el"].FindAllBuildCache(4, a.option, a.wanted)
                names = [kids.GetElement(i).CachedName for i in range(min(kids.Length, 300))]
            except comtypes.COMError:
                names = []
            if names:
                found[r["id"]] = names
        return found

    def describe(self):
        if self.blind:
            return super().describe()
        q = lambda s, n=160: json.dumps(s if len(s) <= n else s[:n] + "...", ensure_ascii=False)
        lines = [f"Window: {q(self.title)}"]
        if self.tabs:
            lines.append("Tabs:")
            lines += [f"[{t['id']}] tab {q(t['label'], 90)}" + (" (showing)" if t["selected"] else "") for t in self.tabs]
        if self.url:
            lines.append(f"Address: {q(self.url, 200)}")
        if state := webstate.note(self):        # "This page says it does not exist (404)." To a model an error page looks like any other
            lines.append(state)
        lines.append("Visible part, top to bottom:")
        body, words, names = [], [], oneof.which(self)
        most = room(self.rows)
        for r in self.body + [dict(role="end")]:
            if r["role"] == "Text":
                words.append(r["label"])
                continue
            if words:
                body.append(q(" ".join(words), 600))
                words = []
            if r["role"] == "end" or r.get("is_password"):
                continue
            line = f"[{r['id']}] {r['role'].lower()} {q(r['label'] or '')}"
            if not r["label"] and r["hint"]:
                line += f" (called {q(r['hint'], 40)})"
            if r["id"] in names:
                line += f" ({names[r['id']]})"
            if r["value"] and r["role"] not in ("Hyperlink", "Image", "ListItem"):
                line += f" = {q(str(r['value']), most if r['role'] in WRITTEN else 300)}" + (f" (only the first {most} of {len(str(r['value']))} characters are shown)" if r["role"] in WRITTEN and len(str(r["value"])) > most else "")
            if r["selected"] is not None:
                line += " (on)" if r["selected"] else " (off)" if r["role"] in ("CheckBox", "RadioButton", "Button") else ""
            elif r["role"] == "CheckBox":
                line += " (mixed)"
            if r.get("open") in (0, 1):         # set opens and closes it
                line += " (open)" if r["open"] else " (closed)"
            if r["focused"]:
                line += " (cursor here)"
            if not r["enabled"]:
                line += " (disabled)"
            if r.get("wrong"):
                line += " (marked as not valid)"
            if r["id"] in self.options:
                line += " options " + json.dumps(self.options[r["id"]], ensure_ascii=False)[:900]
            body.append(line)
        if any(r.get("win") for r in self.body):
            body.append("The last lines are a question of the browser itself.")
        notice = (overlay.notice(self.body, self.url) or {}) if self.url.startswith("http") else {}
        no = notice.get("no")
        if no and safe_dismissal(self.body, no, notice):
            body.append(f"There is a cookie notice. [{no['id']}] turns it down; accept only if he says so.")
        if handover.wall(self):
            body.append("Passwords, codes and proof that he is human are his to give. If the goal needs one, do what comes before it, then end with fail and \"Your turn: \" and what he has to do. You go on after that.")
        if self.painted:
            body.append("Painted part, read from its picture:")
            body += [f"[{i}] {r['role'].lower()}" + (f" {q(r['label'])}" if r["label"] else "") + (f" = {q(r['value'])}" if r["value"] else "") + (f", looks like {r['guess']}" if r["role"] == "Icon" and not self.sees else "")
                     for i, r in self.painted.items() if self.sees or r["role"] != "Icon" or self.guessed(r)]
        size = 0
        for n, line in enumerate(body):
            size += len(line)
            if size > 30000:
                body[n:] = [f"({len(body) - n} more lines are not listed)"]
                break
        return "\n".join(lines + body) + self.about_painted()

    def signature(self, step):
        """What a yes covers here: this page, this control, and what has been typed. Not the video playing next to it."""
        r = self.rows.get(step.get("id")) or {}
        return json.dumps([self.url, r.get("label"), r.get("role"), [(x["label"], x["value"]) for x in self.body if x["role"] == "Edit"]])

    @staticmethod
    def his(r):
        """A password box, or the box that says he is not a robot: nobody fills those in for him."""
        return bool(r.get("is_password")) or r["role"] in ("CheckBox", "Button") and bool(overlay.HUMAN.search(r["label"])) or r["role"] == "Edit" and bool(overlay.LETTERS.search(r["label"]))
    def called(self, r):
        """What the page's own code calls a control, for one that has no name."""
        try:
            return r["el"].CurrentClassName or ""
        except comtypes.COMError:
            return ""

    def around(self, id):
        """The words that belong to a control: those of the dialog it is in, or else of the smallest part of the page that has any."""
        a, el, near, own = client(), self.rows[id].get("el"), "", self.rows[id].get("label") or ""
        if self.blind:
            return super().around(id)
        if not self.doc:                        # a small window of the browser itself, such as "Leave site?"
            return "\n".join([self.title] + self.labels), True
        boxes = [r["at"] for r in self.body if r["role"] == "Edit"]
        mine = lambda b: any(x0 <= b.left and y0 <= b.top and b.right <= x1 and b.bottom <= y1 for x0, y0, x1, y1 in boxes)       # what he wrote himself is not what the page says
        try:
            walk = a.RawViewWalker if self.fox else a.ControlViewWalker         # the usual view of Firefox leaves out the parts of a page that have no name
            for _ in range(40 if self.fox else 25):
                el = walk.GetParentElement(el)
                if not el or el.CurrentControlType == 50030:
                    break
                dialog = "dialog" in f"{el.CurrentAriaRole or ''} {el.CurrentLocalizedControlType or ''}".casefold()
                if near and not dialog:
                    continue
                found = el.FindAllBuildCache(4, a.CreatePropertyCondition(KIND, 50020), a.raw if self.fox else a.wanted)
                said = [x for e in (found.GetElement(i) for i in range(min(found.Length, 60))) for x in [(e.CachedName or "").strip()] if x and x != own and not mine(e.CachedBoundingRectangle)]
                if dialog:
                    return "\n".join([el.CurrentName or ""] + said)[:2000], True
                near = "\n".join(said)[:1200] if len("".join(said)) > 11 else ""
        except (comtypes.COMError, AttributeError):
            pass
        return near or self.above(self.rows[id], self.body), False      # many pages do not say what belongs together

    def whose(self, id, alone=True):
        """Which one it is: the nearest words that are not the name of a button. "Delete" stands in every line of a list, and only its line says of what.
        Not alone: all the words up to where the next one of that name begins, because "Shared" beside the button can stand in every line as well."""
        a, el, best = client(), self.rows[id].get("el"), ""
        if self.blind or not self.doc or not el:
            return self.around(id)[0]
        names = {r["label"] for r in self.body if r["role"] in ("Button", "SplitButton", "MenuItem")}
        try:
            like = a.CreateAndCondition(a.CreatePropertyCondition(KIND, el.CurrentControlType), a.CreatePropertyCondition(NAME, el.CurrentName or ""))
            walk = a.RawViewWalker if self.fox else a.ControlViewWalker
            for _ in range(40 if self.fox else 25):
                el = walk.GetParentElement(el)
                if not el or el.CurrentControlType == 50030 or best and el.FindAll(4, like).Length > 1:
                    break
                found = el.FindAllBuildCache(4, a.CreatePropertyCondition(KIND, 50020), a.raw)
                said = [x for i in range(min(found.Length, 200)) for x in [(found.GetElement(i).CachedName or "").strip()] if re.search(r"\w", x) and x not in names]
                if best and len("".join(said)) > 600:           # no line of a list any more: a whole feed, which never stands still
                    break
                best = "\n".join(said) or best
                if best and alone:
                    break
        except (comtypes.COMError, AttributeError):
            pass
        return best or self.around(id)[0]

    # ---- hands ------------------------------------------------------------
    def point(self, r):
        el = r["el"]
        try:
            if el.CurrentIsOffscreen:
                self.fetch(el)
            box = el.CurrentBoundingRectangle
        except comtypes.COMError:
            raise Stop(f"{r['label']!r} is no longer there")
        if box.right <= box.left or box.bottom <= box.top:
            raise Stop(f"{r['label']!r} is not visible")
        if r["role"] == "TreeItem":
            return knobs.spot(r)
        return self.within(r, box)

    def fetch(self, el):
        """Bring it into view. Many sites glide there for half a second, and a press on the way lands on what passes by: it waits until it stands still."""
        p = el.GetCurrentPattern(10017)
        if p:
            p.QueryInterface(U.IUIAutomationScrollItemPattern).ScrollIntoView()
            self.stands_still(el)

    def stands_still(self, el, least=.15, most=1.5):
        """Waits while this moves, and a moment longer: a page tells where its parts are only now and then."""
        begun = since = time.perf_counter()
        last = box_of(el)
        while (now := time.perf_counter()) < begun + least or since > begun and now < min(since + .15, begun + most):
            time.sleep(.03)
            if self.doc:
                nudge(self.doc)
            if (at := box_of(el)) != last:
                last, since = at, time.perf_counter()

    def within(self, r, box):
        """The middle of a control. One that the edge of the page cuts counts as visible, and its middle can lie outside, where a press reaches nothing: it is brought in first."""
        spot = (box.left + box.right) // 2, (box.top + box.bottom) // 2
        if not r.get("web") or not self.doc:
            return spot
        try:
            for again in (False, True):
                b, d = r["el"].CurrentBoundingRectangle, self.doc.CurrentBoundingRectangle
                spot = (b.left + b.right) // 2, (b.top + b.bottom) // 2
                left, top, right, bottom = max(b.left, d.left), max(b.top, d.top), min(b.right, d.right), min(b.bottom, d.bottom)
                if d.left <= spot[0] < d.right and d.top <= spot[1] < d.bottom:
                    if (left, top, right, bottom) != (b.left, b.top, b.right, b.bottom) and min(spot[0] - d.left, d.right - spot[0], spot[1] - d.top, d.bottom - spot[1]) < 24:
                        return (left + right) // 2, (top + bottom) // 2     # at its very edge a page scrolls away under whatever is dragged there
                    return spot
                if not again:
                    self.fetch(r["el"])
            if right > left and bottom > top:               # it cannot be moved: the middle of what is there
                return (left + right) // 2, (top + bottom) // 2
            raise Stop(f"{r['label']!r} is outside the part of the page that shows")        # above it are the tabs and the address, and they would get the press
        except (comtypes.COMError, ValueError, AttributeError):
            pass
        return spot

    @staticmethod
    def lost(r):
        """Has the page thrown this control away since it was read?"""
        try:
            return "el" in r and r["el"].CurrentControlType is None
        except AttributeError:
            return False
        except comtypes.COMError:
            return True

    def renewed(self, r):
        """Some sites put another box in the place of the one that was pressed, as Wikipedia does with its search. The new one, if it is certain, or else the old one."""
        end, role = time.perf_counter() + .5, lambda x: x["role"].replace("ComboBox", "Edit")        # choose() has one with a list typed into like any other
        while True:
            same = [x for x in self.steady().body if (role(x), x["label"], x.get("is_password")) == (role(r), r["label"], r.get("is_password")) and abs(x["at"][0] - r["at"][0]) < 24 and abs(x["at"][1] - r["at"][1]) < 24]
            if len(same) == 1 and not self.lost(same[0]):
                self.swapped = {**self.swapped, r["id"]: same[0]["id"]}
                return same[0]
            if time.perf_counter() > end:
                return r
            time.sleep(.04)

    def named(self, r):
        """What the control says at this very moment, however old the reading is."""
        try:
            says = (r["el"].CurrentName or "").strip() if "el" in r else r["label"]
            return says if r.get("web") or r["role"] != "TabItem" else tab_name(says)
        except comtypes.COMError:
            raise Stop(f"{r['label']!r} is no longer there")

    def lands(self, box, x, y):
        """Does a press here arrive in this box? True, or the boxes that would get it, from the inside out. The page is asked itself, so it also
        works behind other windows. Its first answer to a question is a guess, the next one, a moment later, is right. self.hits: the things themselves."""
        top, out, self.docs, self.hits, self.meets = self.felt[1] if self.felt and self.felt[0] == (x, y) else None, [], [], [], None       # docs: which of them are pages; meets: what kind of thing lies there
        if not top:
            top = self.guess(x, y)
            time.sleep(.016)
        self.felt = None
        hit = top and top.accHitTest(x, y)
        if isinstance(hit, int) and hit == 0:   # the page itself: there is nothing at this spot
            hit = top
        while hit and not isinstance(hit, int) and len(out) < 40:
            hit = hit.QueryInterface(U.IAccessible)
            left, up, wide, high = hit.accLocation(0)
            out.append((left, up, left + wide, up + high))
            self.hits.append(hit)
            role = hit.accRole(0)
            self.meets = role if self.meets is None or role in PUSHED and self.meets not in PUSHED and len(out) < 5 else self.meets       # a button can have a picture in it
            if inside(out[-1], box):
                return True
            self.docs.append(hit.accRole(0) == 15)
            hit = hit.accParent
        return out or True

    def other(self, r, hits):
        """Is one of these a control of its own, with another name than this one? "Save" on a card that is a link as a whole takes the press for itself.
        A link to the very same address does the same whatever it is called: the picture, the title and "Red shoes, 49 euros" over both of them."""
        names = {"", r["label"].strip(), self.named(r)}
        to = str(r.get("value") or "") if r["role"] == "Hyperlink" else ""
        to = to if to.startswith("http") and to.partition("#")[0] != (self.url or "").partition("#")[0] else None     # one that stays on this page is a button in disguise
        return any((role := h.accRole(0)) in ANSWERS and (h.accName(0) or "").strip() not in names and not (to and role == 30 and h.accValue(0) == to) for h in hits)

    def owns(self, r, box):
        """After lands() said yes: does this control get the press, or something else that lies within its box? Only asked for what is a button or a link as a whole."""
        if r["role"] not in PRESSES:
            return True
        hit, way = self.hits[-1] if self.hits else None, []
        while hit and len(way) < 20:
            left, up, wide, high = hit.accLocation(0)
            at = left, up, left + wide, up + high
            if inside(box, at):
                return inside(at, box) and not self.other(r, way + [hit])       # up to the control itself, or past it: then it lies there without being part of it
            way.append(hit)
            hit = hit.accParent
            hit = hit and hit.QueryInterface(U.IAccessible)
        return not self.hits                    # the page did not say

    def guess(self, x, y):
        """Ask the page what lies there, and do not wait for the answer. Gives whom to ask again."""
        there = [self.at["window_id"]] if self.fox else panes(self.at["window_id"])
        view = min((h for h in there if holds(h, x, y)), key=size, default=there[0] if there else None)     # a split view and the developer tools have one each. That of the tools lies behind the whole page, so the smallest one counts
        if view:
            top = old_way(view)
            top.accHitTest(x, y)
            return top

    def first_line(self, r):
        """A link that runs over two lines has nothing of itself in the middle of its box, so it is pressed on its first line."""
        if r["role"] != "Hyperlink" or " " not in r["label"] or not self.doc or r["at"][3] - r["at"][1] < 21 * native.zoom(self.at["window_id"]):
            return None
        try:
            text = self.doc.GetCurrentPattern(10014).QueryInterface(U.IUIAutomationTextPattern)
            words = text.RangeFromChild(r["el"])
            for wait in (.025, .05, 0):         # the browser works its lines out when it is first asked for them
                lines = words.GetBoundingRectangles() or ()
                if not lines and (own := client().RawViewWalker.GetFirstChildElement(r["el"])):       # Firefox tells them only of the words themselves
                    lines = text.RangeFromChild(own).GetBoundingRectangles() or ()
                if lines:
                    break
                time.sleep(wait)
            page = box_of(self.doc)
            for left, top, wide, high in zip(*[iter(lines)] * 4) if len(lines) > 4 else ():
                x, y = round(left + wide / 2), round(top + high / 2)
                if wide > 4 and high > 4 and holds_spot(page, x, y):       # the first one can be above the edge
                    return x, y
            return None
        except (comtypes.COMError, ValueError, AttributeError):
            return None

    def feel(self, r):
        """Ask ahead what lies at this control, so that the right answer is there by the time it is pressed."""
        try:
            if r.get("web"):
                spot = self.first_line(r) or self.point(r)
                self.felt = spot, self.guess(*spot)
        except (Stop, comtypes.COMError, OSError, ValueError, AttributeError, TypeError):
            pass

    def reach(self, r, clear=True):
        """Where to press so that it arrives at this control. A cookie notice or a popup that lies over it is turned down first."""
        x, y = self.first_line(r) or self.point(r)
        self.left = self.url, self.loading(), overlay.waiting(self.body)
        if not r.get("web"):
            return x, y
        if self.fox:
            self.fold(y)
        try:
            b = r["el"].CurrentBoundingRectangle
            box = b.left, b.top, b.right, b.bottom
            got, near = self.lands(box, x, y), None
            if got is True:
                if self.owns(r, box):
                    return x, y
                near = x, y                     # within its box, but on something else that lies there
            else:
                got, hits = [*zip(got, self.docs)], self.hits
            page = box_of(self.doc) if self.doc else box
            l, t, wide, high = (m := max(box[0], page[0])), (n := max(box[1], page[1])), min(box[2], page[2]) - m, min(box[3], page[3]) - n      # what shows of it
            for a, b in ((.85, .25), (.15, .75), (.12, .5), (.88, .5), (.5, .15), (.5, .85), (.95, .1), (.05, .9), (.05, .1), (.95, .9)):        # a link over two lines has nothing of itself in the middle
                spot = round(l + a * wide), round(t + b * high)
                if holds_spot(page, *spot) and self.lands(box, *spot) is True:
                    if self.owns(r, box):
                        return spot
                    near = near or spot
            if near:                            # every spot of it is something else's
                if knobs.clear_view(self, *near) and self.lands(box, *near) is True and self.owns(r, box):       # a bubble that the pointer had brought up
                    return near
                if clear and self.middle(y, r["el"]):    # it may only float there
                    return self.reach(r, False)
                self.lands(box, *near)
                what = next((said for h in self.hits if (said := (h.accName(0) or "").strip()) and said != r["label"].strip()), "")
                raise Stop(f"something lies over {r['label'][:60]!r}" + (f": {what[:120]!r}" if what else ""))
            holds, up, walk = [], r["el"], client().RawViewWalker
            while up := walk.GetParentElement(up):
                q = up.CurrentBoundingRectangle
                holds.append(((q.left, q.top, q.right, q.bottom), up.CurrentControlType == 50030))
            over, by = layer(got, holds), max(40, 27 * native.zoom(self.at["window_id"]))          # 40 was measured at 150%. A tick box of 24 points is 72 pixels wide at 300%
            foreign = over is not None and r["role"] in PRESSES and self.other(r, hits[:1 + max(n for n, q in enumerate(got) if q[0] == over)])
            if over is None or not foreign and inside(over, (box[0] - by, box[1] - by, box[2] + by, box[3] + by)):
                return x, y                     # only its own decoration, such as the drawn part of a tick box
            if knobs.clear_view(self, x, y) and self.lands(box, x, y) is True:      # a bubble that the pointer had brought up
                return x, y
            self.hover(x, y)                    # a video brings its buttons out when the mouse is over it
            if self.lands(box, x, y) is True:
                return x, y
        except (comtypes.COMError, OSError, ValueError, AttributeError, TypeError):
            return x, y                         # it cannot be told here, so it is pressed as ever
        big = risky(r["label"])                 # "Buy now" under "The price has changed": only a cookie notice is taken away there
        if clear and self.tabs and self.clear_way(over, not big):
            now = self.steady().rows.get(r["id"]) or r
            if wording(now) != wording(r):
                raise Stop(f"that control now says {now['label'][:60]!r}")
            return self.reach(now, False)
        if clear and over[3] - over[1] < .45 * (box_of(self.doc)[3] - box_of(self.doc)[1]) and self.middle(y, r["el"]):
            return self.reach(r, False)         # a bar at the edge
        words = self.lying(over)
        notice = overlay.notice(self.body, self.url) or {}
        no = notice.get("no")
        out = [f"[{o['id']}] {o['label']}" for o in ([no] if no else []) + overlay.closer(self.body, over, self.url)
               if safe_dismissal(self.body, o, notice, doc=self.doc)][:3]
        raise Stop(f"something lies over {r['label'][:60]!r}" + (f": {words!r}" if words else "") + (f"; close it first, with {' or '.join(out)}" if out else ""))

    def lying(self, over):
        """The words on what lies there. A popup often darkens the whole page, so its box holds all the words of the page behind it as well: only those count that a press would arrive at."""
        mid, found = ((over[0] + over[2]) / 2, (over[1] + over[3]) / 2), []
        off = lambda r: abs(r["at"][0] + r["at"][2] - 2 * mid[0]) + abs(r["at"][1] + r["at"][3] - 2 * mid[1])
        there, end = [r for r in self.body if r["role"] == "Text" and inside(r["at"], over)], time.perf_counter() + .3
        for r in sorted(there, key=off):        # what asks him something stands in the middle of it
            if len(found) > 3 or time.perf_counter() > end:
                break
            try:
                if self.lands(r["at"], round((r["at"][0] + r["at"][2]) / 2), round((r["at"][1] + r["at"][3]) / 2)) is True:
                    found.append(r)
            except (comtypes.COMError, OSError, ValueError, AttributeError, TypeError):     # it is gone meanwhile
                continue
        return " ".join(r["label"] for r in there if r in found or not found)[:120]

    def clear_way(self, over=None, popups=True):
        """Turn down the cookie notice or close the popup that lies there. Says what it pressed, or nothing.
        What needs his yes anywhere else, such as "Accept only necessary", is not pressed on the way here either."""
        if not over:
            over = box_of(self.doc) if self.doc else (0, 0, 0, 0)
        buttons = overlay.notice(self.body, self.url) or {}
        notice = {k: r for k, r in buttons.items() if inside(r["at"], over)}
        no, letters = notice.get("no"), {}
        choices = [no] if no else []
        if popups:
            closers = overlay.closer(self.body, over, self.url)
            if buttons and closers:
                # A backdrop can cover a separate cookie bar. Never restore
                # a "Close" or a cross that the notice ruled out as consent.
                index = {id(r): i for i, r in enumerate(self.body)}
                letters = {id(r): group for r in closers if all(r is not b for b in buttons.values())
                           and (group := letter_refusal(self.body, index[id(r)], over))}
                closers = [r for r in closers if r is notice.get("close") or id(r) in letters
                           or not notice and not overlay.SOFT.fullmatch(overlay.plain(r["label"]))]
            choices += closers
        for r in choices:
            if FIRST.search(r["label"]) or STRONG.search(r["label"]) or overlay.AGREES.match(r["label"]):
                continue
            try:
                what = self.lying(over)         # first, because it takes a moment, and between looking and pressing there must be none
                x, y = self.point(r)
                if r is no and overlay.SOFT.fullmatch(overlay.plain(r["label"])) and not cookie_refusal(self, no, buttons.get("yes")):
                    continue
                if id(r) in letters and not separate_letter(self.doc, letters[id(r)], buttons.values()):
                    continue
                if not notice_spot(self, r, x, y, buttons):
                    continue
                self.tap(x, y)
                end = time.perf_counter() + 1.5
                while time.perf_counter() < end:
                    time.sleep(.05)
                    if r["id"] not in self.steady().rows:
                        time.sleep(.1)          # it often fades out
                        self.cleared = f"{what!r} lay over the page and was closed with {r['label'][:40]!r}"
                        return r["label"]
                return None                    # never try a second dismissal on a changed page
            except (Stop, comtypes.COMError, OSError):
                return None
        return None

    def middle(self, y, el):
        """Scroll so that what is at this height comes to the middle of the page. Says whether it moved."""
        try:
            top, bottom = box_of(self.doc)[1::2]
            p = scrolling(self.doc)
            now, seen = p.CurrentVerticalScrollPercent, p.CurrentVerticalViewSize
            to = max(0, min(100, now + 100 * (y - (top + bottom) / 2) / (bottom - top) * seen / max(.5, 100 - seen)))
            if now < 0 or abs(to - now) < .01:
                return False
            p.SetScrollPercent(-1, to)
            self.stands_still(el, .2)
            return True
        except (comtypes.COMError, ValueError, AttributeError):
            return False

    def loading(self):
        """Does the browser say that a page is on its way? Its reload button is a stop button then."""
        known = Known.of(self.at["window_id"])
        if not self.tabs:
            return False
        try:
            if fox(self.at["window_id"]):       # there it is two buttons, and only the one that counts is in the window
                known.reload = known.reload or part(client().ElementFromHandle(self.at["window_id"]), "nav-bar")
                return bool(known.reload) and bool(part(known.reload, "stop-button"))
            if known.reload is None:
                known.reload = client().ElementFromHandle(self.at["window_id"]).FindFirst(4, client().reload) or False
            return bool(known.reload) and bool(STOPS.search(known.reload.GetCurrentPropertyValue(ABOUT) or ""))
        except comtypes.COMError:
            known.reload = None
            return False

    def coming(self):
        """After a press: is the next page still on its way, or does this one say that it is loading something?"""
        return bool(self.left) and not self.quit() and (self.left[0] == self.url and not self.left[1] and self.loading() or overlay.waiting(self.body) > self.left[2])

    def awake(self, r, wait=.8):
        """A button often lights up a moment after the text before it is typed."""
        end = time.perf_counter() + wait
        while time.perf_counter() < end:
            try:
                if r["el"].CurrentIsEnabled:
                    return True
            except comtypes.COMError:
                return False
            time.sleep(.03)
        return False

    def select(self, tab):
        """Show a tab by asking for that very one, wherever it is by now."""
        with contextlib.suppress(comtypes.COMError, ValueError, AttributeError):
            self.stir()
            tab["el"].GetCurrentPattern(10010).QueryInterface(U.IUIAutomationSelectionItemPattern).Select()

    def check_close(self, id, selected, button=None, box=None):
        """Check again after UIA calls and just before pressing. The last tab closes its window."""
        if button is not None and box_of(button) != box:
            raise Stop("the tab moved, so nothing was pressed")
        current = tabs(self.at["window_id"])
        if len(current) < 2:
            raise Stop("there may be only one tab, so I left the window open")
        if selected and [t["id"] for t in current if t["selected"]] != [id]:
            raise Stop("you went to another tab")
        if not selected and not any(t["id"] == id for t in current):
            raise Stop("the tab is gone")

    def close_that(self, id):
        """Press the close button of the tab with this number, once. One that was opened just now may have none yet, or it still slides into its place: whoever asks looks whether it is gone, and asks again."""
        with contextlib.suppress(Stop, comtypes.COMError):
            if t := next((t for t in tabs(self.at["window_id"]) if t["id"] == id), None):
                x = t["el"].FindFirst(4, client().CreatePropertyCondition(KIND, 50000))
                if x and "close" not in (x.CurrentClassName or "").casefold():
                    x = close_button(t["el"])
                b = x and at_rest(x)
                if b and b[2] > b[0]:
                    self.tap((b[0] + b[2]) // 2, (b[1] + b[3]) // 2, stay=lambda: self.check_close(id, False, x, b))
                else:
                    self.close_tab(id)

    def close_tab(self, only=None):
        """Close the tab that is showing. Never the window: with one tab left, that is a different request. only: the number of the one that is meant, when he may go to another one meanwhile."""
        open_ = tabs(self.at["window_id"])
        now = next((t for t in open_ if t["selected"]), None)
        if now is None:
            raise Stop("this window has no tabs")
        if only is not None and now["id"] != only:
            raise Stop("you went to another tab")
        if len(open_) < 2:
            raise Stop("it is the only tab, so closing it closes the window; use close for that")
        x = close_button(now["el"])
        b = box_of(x) if x else None
        def guard():
            self.check_close(now["id"], True, x, b)

        if not x and not self.fox:
            self.chord("ctrl+w", stay=guard)       # a pinned tab has no such button, nor one that is only as wide as its picture, and Vivaldi has it only while a pointer is over the tab
        elif not x:
            raise Stop("this tab has no close button")
        elif b[2] > b[0]:                    # a plain click; asking through accessibility would pull the window to the front
            self.tap((b[0] + b[2]) // 2, (b[1] + b[3]) // 2, stay=guard)
        else:
            press = x.GetCurrentPattern(10000).QueryInterface(U.IUIAutomationInvokePattern)
            guard()
            press.Invoke()
        end = time.perf_counter() + 2
        while time.perf_counter() < end:
            time.sleep(GLIMPSE)
            left = [t["id"] for t in tabs(self.at["window_id"])]
            if left and now["id"] not in left:              # there were two at least, so none at all means that they could not be read just now
                return
        raise Stop("the tab is still open; the page may be asking something first")

    def fold(self, y):
        """Firefox shows what it suggests under the address field in the same window, over the page. A press on what lies below would open one of those pages, so the list is closed first. What he typed up there stays."""
        end, was, closed = time.perf_counter() + .6, False, False
        while (bar := unfolded(self.at["window_id"])) is not False:
            if bar and y <= bar.CurrentBoundingRectangle.bottom:
                return
            if bar and not closed and self.has_cursor(bar, 0):
                self.key("escape")
                closed = True
            if time.perf_counter() > end:
                raise Stop("the list under the address field is in the way" if bar else "Firefox does not say whether the list under its address field is open")
            time.sleep(.01)
            was = True
        if was:
            time.sleep(.03)                     # pressed at once, it still hits what was there

    @native.single
    def tap(self, x, y, hwnd=None, pause=.012, top=False, *, stay=None):
        """top: it is a part of the browser itself and not of the page, such as a line of the list under the address field."""
        self.stir()
        if stay:
            stay()              # waiting for the keyboard or waking the page can outlast the selected tab
        if self.fox and not top:
            self.fold(y)
            if self.other_tab():
                raise Moved("you went to another tab, so nothing was pressed there")
        hwnd, p = hwnd or self.at["window_id"], w.POINT(x, y)
        u.ScreenToClient(hwnd, c.byref(p))
        spot = (p.y & 0xFFFF) << 16 | p.x & 0xFFFF
        me, them, was, out = c.windll.kernel32.GetCurrentThreadId(), u.GetWindowThreadProcessId(hwnd, None), (c.c_ubyte * 256)(), c.c_size_t()
        if fox(hwnd):
            gecko.wake(hwnd)
            self.ripe()
            for message, keys in ((0x200, 0), (0x201, 1), (0x202, 0)):
                if keys and not top and self.other_tab():       # both of these take a moment
                    raise Moved("you went to another tab, so nothing was pressed there")
                if keys and stay:
                    stay()
                try:
                    self.tell(hwnd, message, keys, spot)
                except Stop:
                    if keys:                    # once it answers again it must not believe that the button is still down
                        u.PostMessageW(hwnd, 0x202, 0, spot)
                    raise
                time.sleep(pause)
            return
        if u.AttachThreadInput(me, them, True):
            try:
                u.GetKeyboardState(was)
                held = [k for k in native.HANDS if was[k] & 0x80]
                if held:                # he holds ctrl, or the browser never saw him let go of it: a link would open in a new tab
                    free = (c.c_ubyte * 256)(*was)
                    for k in held:
                        free[k] = 0
                    u.SetKeyboardState(free)
                    try:
                        for message, keys in ((0x200, 0), (0x201, 1), (0x202, 0)):
                            if keys and stay:
                                stay()
                            u.SendMessageTimeoutW(hwnd, message, keys, spot, 2, 800, c.byref(out))
                    finally:
                        u.SetKeyboardState(native.as_held(was))
                    return
            finally:
                u.AttachThreadInput(me, them, False)
        for message, keys in ((0x200, 0), (0x201, 1), (0x202, 0)):
            if keys and stay:   # recheck just before button down, never suppress its matching release
                stay()
            u.PostMessageW(hwnd, message, keys, spot)
            native.FED.pop(self.at["window_id"], None)
            time.sleep(pause)

    def aimed(self):
        """Before each key. Nothing may be typed into a page where he is working, and with several windows Firefox would do that, see gecko.wake."""
        if self.fox and not gecko.wake(self.at["window_id"]):
            raise Stop(gecko.why(self.at["window_id"]))

    def apart(self):
        """Can no key be sent to it for that reason? Then a box can still be given its whole text."""
        return self.fox and gecko.elsewhere(self.at["window_id"])

    def ripe(self):
        """Firefox takes no press and no key for a page that has only been there for a tenth of a second, so that nobody hits what he has not seen yet. Nothing says that they are lost."""
        time.sleep(max(0, Known.of(self.at["window_id"]).since + .15 - time.perf_counter()))

    def tell(self, hwnd, message, keys, spot):
        """Firefox: a movement or a press, taken at once. It asks Windows whether the button is down and does not go by the message; and shift, ctrl and alt of his do not count."""
        self.ripe()
        me, them, now = c.windll.kernel32.GetCurrentThreadId(), u.GetWindowThreadProcessId(hwnd, None), (c.c_ubyte * 256)()
        joined = u.AttachThreadInput(me, them, True)
        try:
            if joined:
                u.GetKeyboardState(now)
                now[1] = 0x80 * keys
                for k in native.HANDS:
                    now[k] = 0
                u.SetKeyboardState(now)
            took = u.SendMessageTimeoutW(hwnd, message, keys, spot, 2, 3000, c.byref(c.c_size_t()))
        finally:
            if joined:
                now[1] = 0x80 if u.GetAsyncKeyState(1) & 0x8000 else 0
                u.SetKeyboardState(native.as_held(now))
                u.AttachThreadInput(me, them, False)
        if not took and u.IsWindow(w.HWND(hwnd)):
            raise Deaf("Firefox is not answering right now")

    def hover(self, x=None, y=None):
        """Point at the upper middle of the page, where a video is, so that it shows its buttons. His own mouse stays where it is."""
        self.stir()
        if self.doc:
            b, p = self.doc.CurrentBoundingRectangle, w.POINT()
            x, y = x or b.left + int(.35 * (b.right - b.left)), y or b.top + int(.35 * (b.bottom - b.top))
            for step in (12, 5, 0):
                p.x, p.y = x - step, y - step
                u.ScreenToClient(self.at["window_id"], c.byref(p))
                u.PostMessageW(self.at["window_id"], 0x200, 0, (p.y & 0xFFFF) << 16 | p.x & 0xFFFF)
                native.FED.pop(self.at["window_id"], None)
                time.sleep(.015)
            time.sleep(.09)

    def player(self):
        """The volume slider of the one video or stream on this page, or nothing. It is often there without being drawn, so it is asked for by name."""
        if not self.doc:
            self.steady()
        if not self.doc:
            return None
        a = client()
        found = self.doc.FindAll(4, a.CreatePropertyCondition(KIND, 50015))
        hits = [found.GetElement(i) for i in range(min(found.Length, 12))]
        hits = [e for e in hits if re.search(r"\bvolumen?\b|lautst\u00e4rke", e.CurrentName or "", re.I) or "ytp-volume" in (e.CurrentClassName or "")]        # YouTube's is known by its class in every language
        return hits[0] if len(hits) == 1 and (re.search(r"youtube\.com/(?:watch|shorts|live)|twitch\.tv/\w|vimeo\.com/\d|netflix\.com/watch", self.url or "") or self.sounding()) else None

    def sounding(self):
        """Does the browser say that the tab in front is making sound?"""
        a = client()
        strip = Known.of(self.at["window_id"]).strip
        if not strip:
            return False
        found = strip.FindAll(4, a.tab)
        for i in range(found.Length):
            e = found.GetElement(i)
            if e.GetCurrentPropertyValue(PICKED) is True:
                return makes_sound(e)
        return False

    def loud(self, slider, act, to=None, by=None):
        """The video's own sound, as its slider and its button do it. Gives the volume it ended up at."""
        button = lambda: next((r for r in self.steady().body if r["role"] == "Button" and (QUIET.match(r["label"]) or LOUD.match(r["label"]))), None)
        silent = lambda b: bool(LOUD.match(b["label"]))

        def switch(off):
            self.hover()
            b = button()
            if b and silent(b) != off:
                try:                            # by name, not by place: over an advert a click there opened its website
                    b["el"].GetCurrentPattern(10000).QueryInterface(U.IUIAutomationInvokePattern).Invoke()
                except (comtypes.COMError, ValueError):
                    spot = self.point(b)
                    self.hover(*spot)
                    self.tap(*spot)
                end = time.perf_counter() + 1
                while (b := button()) and silent(b) != off and time.perf_counter() < end:
                    time.sleep(.05)
                self.loudness = self.loudness or (None, None)
            if not b or silent(b) != off:
                raise Stop("the video's sound did not change")
        if act in ("mute", "unmute"):
            return switch(act == "mute")
        q = slider.GetCurrentPattern(10003).QueryInterface(U.IUIAutomationRangeValuePattern)
        low, high = q.CurrentMinimum, q.CurrentMaximum
        now = lambda: 100 * (q.CurrentValue - low) / ((high - low) or 1)
        was = now()
        self.loudness = was, now
        want = max(0, min(100, was + (by or 10) if act == "louder" else was - (by or 10) if act == "quieter" else float(to)))

        def settled(old, wait):
            end = time.perf_counter() + wait
            while abs(now() - old) < .5 and time.perf_counter() < end:
                time.sleep(.02)
            time.sleep(.04)
            return now()
        self.stir()
        try:
            q.SetValue(low + want / 100 * (high - low))     # a plain slider takes this
        except comtypes.COMError:
            pass
        if abs(want - was) >= 1 and abs(settled(was, .1) - want) > 1:
            def focus():                        # it returns seconds later, long after the slider has the keyboard
                comtypes.CoInitializeEx(0)
                try:
                    slider.SetFocus()
                except comtypes.COMError:
                    pass
            if not slider.CurrentHasKeyboardFocus:
                threading.Thread(target=focus, daemon=True).start()
            end = time.perf_counter() + 3       # usually a third of a second, more while the page is still loading
            while not slider.CurrentHasKeyboardFocus and time.perf_counter() < end:
                time.sleep(.02)
            if not slider.CurrentHasKeyboardFocus:
                raise Stop("the video's volume cannot be reached")
            step = 0
            for _ in range(4):                  # one press shows how far a press goes; then the rest at once
                left, at = want - now(), now()
                if abs(left) <= max(1, step / 2):
                    break
                for _ in range(max(1, round(abs(left) / step)) if step else 1):
                    self.key("up" if left > 0 else "down")
                    time.sleep(.008)
                step = step or abs(settled(at, .5) - at)
                settled(at, .3)
                if not step:
                    break
            if abs(now() - want) > max(3, step / 2 + .5):
                raise Stop("the video's volume did not change")
        if want:
            self.hover()
            b = button()
            if b and silent(b):
                switch(False)
        return round(now())

    def click(self, r, *, notice=False):
        if notice:
            # Bringing an offscreen switch into view can change the notice.
            # Don't dismiss another popup or press a replacement button.
            try:
                x, y = self.reach(r, False)
                matches = notice_spot(self, r, x, y)
            except (comtypes.COMError, OSError):
                matches = False
            if not matches:
                raise Stop("the cookie notice changed, so I left it alone")
            return self.tap(x, y, r.get("win"))
        if not r["web"] and r["role"] == "TabItem":
            if not r.get("selected"):
                import deck
                deck.leave(self)
            b = r["el"].CurrentBoundingRectangle
            if not self.fox and b.right - b.left > 24 and not u.IsIconic(w.HWND(self.at["window_id"])) and not r["el"].CurrentIsOffscreen:       # with many tabs, Firefox has arrows over the first and the last one
                return self.tap((b.left + b.right) // 2 - 8, (b.top + b.bottom) // 2, pause=0)      # left of its close button. No pause: if his mouse moved in it, Vivaldi took the press for a drag and tore the tab off into a window of its own
            p = r["el"].GetCurrentPattern(10010)
            if p:
                self.stir()
                p.QueryInterface(U.IUIAutomationSelectionItemPattern).Select()
                return
        if not self.video(r) and not self.press(r):
            self.tap(*self.reach(r), r.get("win"), **{} if r["web"] else dict(top=True))

    def video(self, r):
        """A video on YouTube is opened by its link, and by its address when that link leads somewhere else by now. Never by the place where it lies: an advert that slides in there would get the press. Gives whether it was one."""
        if not r.get("web") or r["role"] != "Hyperlink" or not OF_YOUTUBE.match(getattr(self, "url", "") or "") or not A_VIDEO.match(r.get("value") or ""):
            return False
        still = self.staying()
        if not self.still_there():              # he can have gone to another tab. The link would open the video in the one behind it, and the address in the one he is in now
            raise Moved("another page is in front by now, so I did not open the video there. Say it again where you want it")
        if not self.press(r):
            self.visit(r["value"], still)
        return True

    def press(self, r):
        """A video on YouTube, or its play button, is pressed itself and not the place where it lies: an advert that slides in at that moment would get the press. Gives whether it was."""
        if not r.get("web") or not OF_YOUTUBE.match(getattr(self, "url", "") or ""):
            return False
        try:
            if r["role"] == "Hyperlink" and A_VIDEO.match(r.get("value") or ""):
                if r["el"].GetCurrentPropertyValue(VALUE) != r["value"]:
                    return False                # the page uses this row for another video by now
            elif r["role"] != "Button" or not re.match(r"(?i)play\b", r["el"].CurrentName or "") or "ytp-" not in (r["el"].CurrentClassName or ""):
                return False
            self.stir()
            r["el"].GetCurrentPattern(10000).QueryInterface(U.IUIAutomationInvokePattern).Invoke()
            import deck
            deck.begun(self)
            return True
        except (comtypes.COMError, ValueError, AttributeError):
            return False

    def wandered(self):
        """A function that says whether he went to another tab, or to another box in this window. For while he holds a key in this browser: it can be ctrl+tab or ctrl+l, and what waits for him to let go would land there."""
        a, hwnd = client(), self.at["window_id"]
        tab = next((t["el"] for t in self.tabs or () if t["selected"]), None)

        def cursor():
            """What has it in this window, and whether that is the address field."""
            try:
                bar = ask_field(hwnd, lambda e: e.CurrentHasKeyboardFocus and e)
                if bar:
                    return bar, True
                return self.with_cursor() if self.fox else self.doc and self.doc.FindFirst(4, a.CreatePropertyCondition(FOCUS, True)) or None, False
            except comtypes.COMError:           # that page is gone
                return None, False
        had, _ = cursor()

        def is_it():
            try:
                if tab is not None and not tab.GetCurrentPropertyValue(PICKED):
                    return True
                now, bar = cursor()
                return bar and not self.in_bar or bool(had) and not (now and a.CompareElements(had, now))
            except comtypes.COMError:           # that tab is closed, or what had the cursor is gone
                return True
        return is_it

    def let_go(self, them, minds):
        """He presses something in this very browser: all its windows share one keyboard, and there it has to count. So it waits until he lets go, and then looks again where a key would land."""
        busy = lambda: u.GetWindowThreadProcessId(u.GetForegroundWindow(), None) == them and any(u.GetAsyncKeyState(k) & 0x8000 for k in minds)
        if not busy():
            return
        went, end, free = self.wandered(), time.perf_counter() + 2, None
        while free is None or time.perf_counter() - free < .12:        # the browser needs a moment to do what he pressed, and he can press the next one
            time.sleep(.01)
            free = None if busy() else free or time.perf_counter()
            if time.perf_counter() > end:
                raise Deaf("he is holding shift, ctrl or alt in this browser right now, so this was not pressed")
        if went():
            raise Moved("you went to another tab or box in that browser meanwhile, so this was not pressed")
        return True

    @contextlib.contextmanager
    def held(self, keys=(), minds=native.HANDS[:5], stay=None):
        """Meanwhile this window believes that these keys are held, and no others. It would count in what he holds for something else, also while he types in another program: shift for a capital there makes shift+enter of enter and ctrl+shift+a of ctrl+a, and ctrl for a copy there makes ctrl+enter, which sends in many mails and chats. His own keyboard never sees it."""
        me, them = c.windll.kernel32.GetCurrentThreadId(), u.GetWindowThreadProcessId(w.HWND(self.at["window_id"]), None)
        self.let_go(them, minds)
        # The cursor can move while the browser is catching up, even without a modifier.
        # Run the check outside AttachThreadInput, which joins the two keyboard queues.
        if stay:
            stay()
            if self.let_go(them, minds):       # a key went down while the last letter was being read
                stay()
        with native.JOINED:
            # Another Firefox window may now take the keys even while the field
            # still reports its caret. Check after the waits, before joining.
            self.aimed()
            if not u.AttachThreadInput(me, them, True):
                raise Deaf("the window does not take shortcuts right now")
            now, caps = (c.c_ubyte * 256)(), 0
            try:
                u.GetKeyboardState(now)
                caps, now[0x14] = now[0x14], 0  # with Caps Lock on, a page would see J and not j
                for k in native.HANDS:
                    now[k] = 0x80 if k in keys else 0
                u.SetKeyboardState(now)
                yield
            finally:
                now[0x14] = caps
                u.SetKeyboardState(native.as_held(now))
                u.AttachThreadInput(me, them, False)

    def hears(self, again=False):
        """Does the window take what is handed over to it? That overtakes what still waits in its queue, such as a click, so those have their turn first. No: it is gone.
        again: they had it, and this is only about now."""
        hwnd, out = w.HWND(self.at["window_id"]), c.c_size_t()
        again = again or time.perf_counter() - native.FED.get(self.at["window_id"], 0) < .3
        for _ in range(1 if again else 4):
            again or time.sleep(.001)
            if not u.SendMessageTimeoutW(hwnd, 0, 0, 0, 2, 5000, c.byref(out)):
                if u.IsWindow(hwnd):
                    raise Deaf("the window does not answer right now, so nothing was pressed")
                return False
        return True

    def stroke(self, code, letter=0, held=(), stay=None):
        """A key, its letter, and the key up again. Handed over: from a key in its queue a browser makes the letter by itself, and with one beside it enter sent a form twice. Firefox makes that of enter, tab, escape and backspace in any case."""
        hwnd, scan, out = w.HWND(self.at["window_id"]), u.MapVirtualKeyW(code, 0), c.c_size_t()
        wide = 1 << 24 if code in (33, 34, 35, 36, 37, 38, 39, 40, 46) else 0
        down, up = (0x104, 0x105) if 18 in held and 17 not in held else (0x100, 0x101)
        left = [(down, code, 1 | scan << 16 | wide), *[(0x102, letter, 1 | scan << 16)] * (letter > 0 and not (self.fox and letter in (8, 9, 13, 27))), (up, code, 1 | scan << 16 | wide | 3 << 30)]
        gone, begun = "that window is closed by now, so this was not pressed", False
        if not self.hears():
            raise Deaf(gone)
        if self.fox:
            self.ripe()
            self.aimed()                        # last of all: he can go to another window while it waits
        takes = lambda m, ms: u.SendMessageTimeoutW(hwnd, *m, 2, ms, c.byref(out))
        try:
            # A slow browser can change tabs during the last wait. For a guarded
            # Chrome key, wait before held rechecks the target outside the joined queues.
            guarded = stay is not None and not self.fox
            if guarded and not self.hears(True):
                raise Deaf(gone)
            with self.held(held, stay=stay):
                if not guarded and not self.hears(True):
                    raise Deaf(gone)
                for n, m in enumerate(left):
                    begun = True
                    if m is left[-1] and code in (13, 32):
                        # A release can activate a button. A timeout cannot tell whether
                        # the handler already ran. Send once, then wait on a harmless probe.
                        if not u.SendNotifyMessageW(hwnd, *m):
                            if u.IsWindow(hwnd):
                                u.PostMessageW(hwnd, *m)
                            return
                        if not takes((0, 0, 0), 800):
                            native.FED.pop(self.at["window_id"], None)
                            return
                        break
                    if takes(m, 800):
                        continue
                    native.FED.pop(self.at["window_id"], None)
                    if not u.IsWindow(hwnd):    # the key closed it
                        return
                    took, last = takes((0, 0, 0), 200), m is left[-1]
                    if took or n:
                        u.PostMessageW(hwnd, *left[-1])         # no key stays down
                    if last or took and (not u.IsWindowEnabled(hwnd) or u.GetLastActivePopup(hwnd) not in (None, 0, self.at["window_id"])):        # the key did arrive: it opened a question, and that keeps the window busy
                        return
                    raise Deaf("the window was busy just then, so perhaps that key did not arrive" if took else "the window stopped answering, so perhaps that key did not arrive")       # what it does not take in that time is dropped
        except Deaf:
            if u.IsWindow(hwnd):
                raise
            if not begun:
                raise Deaf(gone) from None
            return                              # the key closed it
        native.FED[self.at["window_id"]] = time.perf_counter()

    def chord(self, keys, stay=None):
        """A key with ctrl, shift or alt held, for this window only: the user's own keyboard never sees it."""
        self.stir()
        *mods, last = [k.strip().casefold() for k in re.split(r"\+(?=.)", keys.strip())]
        held = [dict(ctrl=17, control=17, shift=16, alt=18).get(m) for m in mods]
        code, sign = KEYS.get(last) or (ord(last.upper()) if len(last) == 1 and last.isascii() and last.isalnum() else None), ""
        if not code and len(last) == 1:         # "/" and "?" are somewhere else on every keyboard, and often with shift
            code = u.VkKeyScanExW(last, u.GetKeyboardLayout(u.GetWindowThreadProcessId(w.HWND(self.at["window_id"]), None)))
            held, sign = held + [16] * (code & 0x100 > 0 and 16 not in held), "" if mods else last
            code = None if code & 0x600 or code & 0xFF == 0xFF else code & 0xFF
        if None in held or code is None:
            raise Stop(f"the keys {keys!r} cannot be pressed here")
        letter = ord(sign) if sign else 0
        if code == 13 and held in ([], [16]):
            letter = 13
        elif held in ([], [16]) and len(last) == 1 and (last.isalpha() or not held):       # as a keyboard does it: some pages wait for the letter and not for the key. One that took the key is sent no letter, Chrome sees to that
            letter = ord(last.upper() if held else last)
        self.stroke(code, letter, held, stay)

    def lines(self, r):
        """Does this box hold more than one line? Firefox says it only in the language of screen readers. If it does not say it there either, it is one that has a line break in it, or an editor of the
        page's own or a high box that is not there to search. What is not certain counts as one line: a new line becomes a space then, but shift+enter would send the form."""
        try:
            if "multiline=true" in (r["el"].CurrentAriaProperties or ""):
                return True
        except comtypes.COMError:
            return False
        if r.get("is_password") or not self.fox:
            return False
        if told := r.get("web") and self.states(r) & 0x2200:
            return told & 0x200 > 0
        if r["role"] != "Edit":
            return False
        if "\n" in self.value_of(r):
            return True
        high = r["at"][3] - r["at"][1] > 90 * (u.GetDpiForWindow(w.HWND(self.at["window_id"])) or 96) / 96
        return (high or bool(r.get("plain"))) and not SEARCHY.search(f"{r['label']} {r.get('hint') or ''}")

    def states(self, r):
        """What Firefox says about a box in the language of screen readers, for which Windows has a translator. If it cannot be told: nothing."""
        try:
            spot = self.point(r)
            for wait in (.02, .05, .1, 0):
                hit = self.guess(*spot)
                hit = hit and hit.accHitTest(*spot)
                if hit and not isinstance(hit, int):
                    break
                time.sleep(wait)
            for _ in range(8):                  # from the words in it to the box itself
                hit = hit.QueryInterface(U.IAccessible)
                said = hit.QueryInterface(Provider).QueryService(c.byref(U.IAccessible._iid_), c.byref(IAccessible2._iid_)).QueryInterface(IAccessible2).states()
                if said & 0x2200:               # one line, or several
                    left, top, wide, high = hit.accLocation(0)
                    return said if inside(r["at"], (left, top, left + wide, top + high)) or inside((left, top, left + wide, top + high), box_of(r["el"])) else 0
                hit = hit.accParent
        except (Stop, comtypes.COMError, OSError, ValueError, AttributeError, TypeError):
            pass
        return 0

    def begins(self, line="", mine=None, had_it=False):
        """A text of its own begins here. line: what the last line of the box has in it already. mine: the part of it that has the cursor, from aim().
        signs: the one that its editor has just put there; unsigned: which kinds of list are left to him to go on with. had_it: did the box have the cursor when it was pressed?"""
        self.line, self.writes_at, self.signs, self.unsigned, self.as_typed, self.dots, self.was_in, self.further = line, mine, None, set(), True, set(), had_it, None

    def write(self, text, many, more=False, box=None, line="", still=None, bar=False, had_it=False, send=None):
        """Type. A new line is shift+enter where the box has lines, because a bare enter sends in many chats; elsewhere it is a space.
        more: this goes on where the last piece ended, and whoever says so looks whether the cursor is still there. Else that is done here, in Firefox, before each piece.
        box: this is typed at the end of that one, so it can be read what its editor puts there by itself. line: what its last line has in it already.
        still: says whether the cursor is where it has to be. Without that it has to stay where it is now. bar: that is the address field, which all tabs share, so there it is asked before each letter. had_it: see begins(). send: dictation checks each letter."""
        if self.fox and not more:
            still, bar = (still, bar) if still else self.rooted()
            self.begins(line)
            if (sent := self.pieces(text if bar else BITS.findall(text), many, still, box=box, send=send)) < len(text):
                raise Moved(f"{'only a part of the text was typed' if sent else 'nothing was typed'}: the cursor went on to another box")
            return
        self.spaced = more and self.spaced
        chars = send or self.chars
        if not more:
            self.begins(line, had_it=had_it)
        parts = text.replace("\r", "").replace("\t", "    " if many else " ").split("\n")            # a page takes no tab as a letter: "Name" and "City" would become one word
        if not many:
            if box and had_it and self.gone_from(box):
                raise Astray("the cursor went somewhere else before I could type, so nothing was typed")
            return chars(" ".join(parts))
        over = self.had_stop()
        for n, part in enumerate(parts):
            if n:
                if self.quit() and not over:
                    raise Stop("he said stop in the middle of the text")
                if self.signs:                  # an empty line ends the list
                    self.unsign(box)
                listed, last, self.line, self.signs = LISTED.match(self.line), self.line, "", None
                kind = listed and (numbered(listed[0]), listed[1] > "", listed[2] > "")      # an editor can take a dash for a list, and not one that is set in, or one to tick off
                asks = box and listed and kind not in self.unsigned
                before = asks and self.by_now(box, last[listed.end():])
                if box and self.gone_from(box):
                    raise Astray("the cursor went to another box while I was typing, so I stopped there")
                time.sleep(.02)                 # and the time that chord() waits for the letters
                if send:
                    send("\n")
                else:
                    self.chord("shift+enter")
                time.sleep(.03)
                if asks and (kind in self.dots or not (sign := self.signed(box, before))):
                    end, sign = before.rpartition("\n")[2].strip().casefold(), ""
                    if end and end in (last[listed.end():].strip().casefold(), last[listed.start(2):].strip().casefold()):       # it took the sign for itself and draws a dot that is no letter, or a number. The next line has one, too
                        self.dots.add(kind)
                        sign = re.sub(r"\d+", lambda m: str(int(m[0]) + 1), last[:listed.start(2)]) + (listed[2] if not end.startswith("[") else "")
                    else:
                        self.unsigned.add(kind)
                self.signs = asks and sign and (sign, listed[1]) or None
            sign, there = LISTED.match(part), self.signs or not n and READY.search(self.line) and (self.line, None)
            number = lambda x: int((re.search(r"\d+", x) or [0])[0])
            if sign and numbered(sign[0]) and self.further is None:
                self.further = max(0, number(there[0]) - number(sign[0])) if there and number(sign[0]) == 1 else 0
            if part and there:                  # the editor has begun this line with a sign already, or it stood there before
                box_ = "[" in there[0]
                if sign and numbered(sign[0]) == numbered(there[0]) and there[1] in (sign[1], None) and number(sign[0]) in (number(there[0]), 1, number(there[0]) - (self.further or 0)) and (not box_ or sign[2] and ("[ ]" in sign[2]) == ("[ ]" in there[0])):
                    part = part[sign.end():] if box_ or not sign[2] else part[sign.start(2):].lstrip(" \t")
                    self.line = sign[0] if box_ or not sign[2] else part[:0] + sign[0][:sign.start(2)] + " "
                elif box and (self.signs or sign):          # another kind of list begins, or none
                    self.unsign(box)
                    self.line = ""
                self.signs = None
            if box and part and self.gone_from(box):
                raise Astray("the cursor went to another box while I was typing, so I stopped there")
            self.line += part
            for bit in filter(None, NAMED.split(part)):
                old = {r["id"] for r in self.body}
                chars(bit[1:] if self.spaced and bit[0] == " " else bit)
                self.spaced = bool(NAMED.fullmatch(bit)) and self.mention(bit[1:], old)
        if self.signs and not more:             # it ended with a new line, and the editor began that one
            self.unsign(box)

    def by_now(self, box, end):
        """What is in the box, once it shows this at its end: it can need a moment for the last letters. One that shows them in its own way, such as a name as a button, is not waited for at every line."""
        till, end = time.perf_counter() + .3 * self.as_typed, end.strip().casefold()
        while not (now := self.value_of(box)).strip().casefold().endswith(end):
            if time.perf_counter() > till:
                self.as_typed = False
                break
            time.sleep(.01)
        return now

    def signed(self, box, before):
        """The next dash or number of the list, if the editor began the new line with that by itself. Nothing: this one does not do that. before: what was in the box, for one that shows the new line itself late."""
        end = time.perf_counter() + .4
        while time.perf_counter() < end:
            now = self.value_of(box)
            if now != before:
                if there := READY.search(now):
                    return there[0].strip()
                before, end = now, min(end, time.perf_counter() + .2)
            time.sleep(.01)
        return ""

    def astray(self, box):
        """Is the cursor on something else than this box, a part of it or what stands around it? He may have clicked there by now, and a letter or a mail of his would go with the next backspace.
        Only a yes that lasts is one: a page can need a moment to say where the cursor is."""
        el, end = box["el"], time.perf_counter() + .3
        while True:
            try:
                away = self.up_there() or not self.cursor_in(box, self.writes_at) if self.fox else self.up_there() or not el.CurrentHasKeyboardFocus and (not (e := self.focused()) or not self.kin(el, e))
            except comtypes.COMError:           # the page has taken it away
                away = True
            if not away or time.perf_counter() > end:
                return away
            time.sleep(.03)

    def gone_from(self, box):
        """The same before what is typed, where only another box counts, or the address field: a page can put a new box in the place of this one while it is written in."""
        try:
            if self.up_there():
                return True
            if self.fox:                        # each key goes to whatever has the cursor there
                return self.astray(box)
            if box["el"].CurrentHasKeyboardFocus:
                self.was_in = True
                return False
            e = self.writes_in()
            if e is False:                      # in no box at all: on a button, the next new line would press it. Unless the page says that he goes through a list, that is about what is typed
                e = self.focused()
                if e and self.kin(box["el"], e):        # the page calls it a group, and it is what is written in inside this box
                    self.was_in = True
                    return False
                return (bool(e.CurrentIsKeyboardFocusable) if e else self.was_in) and self.astray(box)
            if e and self.kin(box["el"], e):
                self.was_in = True
                return False
            return bool(e) and self.astray(box)
        except comtypes.COMError:
            return False

    def got_it(self, box):
        """Does this box, or a part of it, say that it has the cursor? Some never say it."""
        self.was_in = False
        self.gone_from(box)
        return self.was_in

    def up_there(self):
        """Is the cursor in the address field? The page goes on saying that it is in a box of its own."""
        try:
            self.topbar = field(self.at["window_id"]) if self.topbar is False else self.topbar
            return bool(self.topbar and self.topbar.CurrentHasKeyboardFocus)
        except comtypes.COMError:
            self.topbar = False
            return False

    def focused(self):
        return self.doc and self.doc.FindFirst(4, client().CreatePropertyCondition(FOCUS, True))

    def kin(self, el, e):
        """Is e this box, a part of it that takes letters, an editor around it, or what is chosen in the list under it? The page as a whole is not, nor is a dialog around it or a button in it: they would take the keys for themselves."""
        a, kind = client(), e.CurrentControlType
        if kind == 50030 and e.GetCurrentPropertyValue(READONLY) is True:
            return False
        if kind in (50007, 50011) and self.under(el, e):
            return True
        writes = kind in (50003, 50004, 50030) or bool(e.GetCurrentPropertyValue(CANTYPE)) and e.GetCurrentPropertyValue(READONLY) is not True
        for up, other in ((e, el), (el, e)):
            if not writes and (up is el or kind in PRESSED):
                return a.CompareElements(e, el)
            for _ in range(12):
                if not up:
                    break
                if a.CompareElements(up, other):
                    return True
                up = a.RawViewWalker.GetParentElement(up)
        return False

    @staticmethod
    def under(el, e):
        """Is this an entry of the list that has opened under this box? While he goes through one with the arrows, the page says that the cursor is on the entry, and it is in the box all the same.
        The box names its list. If it does not, then it says that one is open, or that it offers one and the entry is one that cannot have the cursor itself."""
        a = client()
        try:
            its = el.GetCurrentPropertyValue(LISTS).QueryInterface(U.IUIAutomationElementArray)
        except (AttributeError, ValueError):
            its = None
        if not (its and its.Length):
            up, says = a.RawViewWalker.GetParentElement(e), el.CurrentAriaProperties or ""
            if el.CurrentFrameworkId == "Gecko":        # there it shows in what can be done with the box
                says = "expanded=true" if el.GetCurrentPropertyValue(UNFOLDED) == 1 else "haspopup=true" if el.GetCurrentPropertyValue(CANUNFOLD) else ""
            if not up or not re.search("expanded=true" if e.CurrentIsKeyboardFocusable else r"expanded=true|haspopup=(?!false)", says):
                return False
            b, r = el.CurrentBoundingRectangle, up.CurrentBoundingRectangle
            return r.left < b.right and r.right > b.left and min(abs(r.top - b.bottom), abs(b.top - r.bottom)) < b.bottom - b.top + 60
        for i in range(its.Length):
            up = e
            for _ in range(8):
                if not up:
                    break
                if a.CompareElements(up, its.GetElement(i)):
                    return True
                up = a.RawViewWalker.GetParentElement(up)
        return False

    def wipe(self, box, had, all_of_it=False):
        """What is selected goes. Only needed when nothing takes its place, or when it is a list: in many editors its first sign would stay, and the new text would begin behind it."""
        listed = LISTED.match(had + " x")
        if listed or all_of_it:
            if self.astray(box):
                raise Astray("the cursor went somewhere else at that moment, so nothing was typed")
            self.key("backspace")
            if listed:
                time.sleep(.05)
                self.unsign(box)

    def unsign(self, box):
        """What comes now does not belong to the list any more: the sign goes away again. Where it is made of letters, all of its line is marked first. Where it is drawn, there is nothing to mark, and backspace ends the list."""
        inside = self.bare_line(box)[:1] in (" ", "\t")
        for n in range(4):
            last = self.bare_line(box)
            if not (READY.search(self.value_of(box)) or n and inside and last and not last.strip(" \t") or not n and self.signs and not last):
                break
            if self.astray(box):
                raise Astray("the cursor went somewhere else while I was typing, so I stopped there")
            if self.further_up(box):
                raise Stop(HIS)
            seen, end = self.value_of(box), time.perf_counter() + .6
            self.chord("shift+home")
            sign = self.only_a_sign(box)
            if self.astray(box):                # he can have clicked somewhere else since, and there a letter of his would go
                raise Astray("the cursor went somewhere else while I was typing, so I stopped there")
            if not sign:
                self.key("right")               # what was marked is not any more, and the cursor is where he put it
                raise Stop(HIS)
            self.key("backspace")
            time.sleep(.05)
            while READY.search(seen) and self.value_of(box) == seen:             # a page can be late to show it, and a second backspace would take a line of his
                if time.perf_counter() > end:
                    raise Stop("the box did not show that the sign of the list went away, so I stopped there")
                time.sleep(.01)
        self.signs = None

    def marked(self, box):
        """What is marked in this box, and what stands behind that or behind the cursor. Nothing: the box does not say it."""
        with contextlib.suppress(comtypes.COMError, ValueError, AttributeError):
            text = box["el"].GetCurrentPattern(10014).QueryInterface(U.IUIAutomationTextPattern)
            its, rest = text.GetSelection(), text.DocumentRange
            if its.Length:
                rest.MoveEndpointByRange(0, its.GetElement(0), 1)
                return tuple(re.sub("[\u200b\ufeff\ufffc]", "", x.GetText(-1) or "") for x in (its.GetElement(0), rest))
        return None

    def further_up(self, box):
        """Did he click into an earlier line of this very box? What would be marked and taken away then are words of his. Only a yes that lasts is one: the page can be late to say where the cursor is."""
        end = time.perf_counter() + .3
        while (now := self.marked(box)) and self.words_behind(box, now):
            if time.perf_counter() > end:
                return True
            time.sleep(.02)
        return False

    def words_behind(self, box, now):
        """Does any of the text of this box stand behind what is marked? Else that is a part of the editor, such as its buttons."""
        flat = lambda t: "".join(t.split())
        return bool(flat(now[1])) and flat(self.all_of(box)).endswith(flat(now[1]))

    def only_a_sign(self, box):
        """Is nothing marked but the sign of a list, and spaces, in the last line? A dot that is drawn cannot be marked, so then it is nothing at all."""
        end = time.perf_counter() + .08
        while (now := self.marked(box)) and not now[0] and time.perf_counter() < end:
            time.sleep(.01)
        return not now or bool(BARE.fullmatch(now[0])) and not self.words_behind(box, now)

    def bare_line(self, box):
        """The last line of a box with the spaces in it, if it says those."""
        with contextlib.suppress(comtypes.COMError, ValueError, AttributeError):
            text = box["el"].GetCurrentPropertyValue(VALUE)
            if self.fox and (box.get("plain") or box["role"] == "Edit" and box.get("web")) and (its := box["el"].GetCurrentPattern(10014)):
                full, lines = its.QueryInterface(U.IUIAutomationTextPattern).DocumentRange.GetText(-1), written(box["el"], -1)
                if box.get("plain") or lines.count("\n") > (text or "").count("\n"):             # of an editor Firefox gives only the beginning, and that without its lines
                    text = lines + full[len(full.rstrip()):].replace("\n", "")
            return re.sub("[\u200b\ufeff\r]", "", text or "").rpartition("\n")[2]
        return ""

    def waits(self, box, had):
        """Does it end with the sign of a list and nothing behind it, so that what comes belongs there? "5." alone is only that if a space follows, and the box says whether one does. A line with nothing but spaces under it is a line of its own."""
        bare = self.bare_line(box)
        return bool(READY.search(had)) and (bare[-1:].isspace() or had[-1] in "\u2022\u25e6\u25aa\u2023") and not (bare and not bare.strip())

    def so_far(self, box, had):
        """What its last line has in it already. An editor can leave out the space behind a sign that waits."""
        return re.sub(r"\s*$", " ", self.bare_line(box) or had.rpartition("\n")[2]) if self.waits(box, had) else had.rpartition("\n")[2]

    def had_stop(self):
        """Was there a stop already? One from before is not about this: he may be dictating by now."""
        return self.quit() if self.was_stop is None else self.was_stop

    def pieces(self, bits, many, still, spaced=False, box=None, send=None):
        """Type them one after the other, as long as still() says that the cursor is where it was. Gives how many letters were sent."""
        sent, self.spaced, over, named = 0, spaced, self.had_stop(), False
        told = self.once_told(box["el"]) if self.fox and box and len(bits) > 1 else None
        for bit in bits:
            if self.quit() and not over:
                raise Stop("he said stop in the middle of the text")
            end = time.perf_counter() + .5 * named          # a name was taken from a list, and the box has the cursor back a moment later
            while not (here := still()) and time.perf_counter() < end:
                time.sleep(.02)
            if not here:
                break
            try:
                if send:
                    self.write(bit, many, True, box, send=send)
                else:
                    self.write(bit, many, True, box)
            except Astray:
                break
            sent, named = sent + len(bit), bit[0] == "@"
            if told and sent == len(bit):
                told()
        return sent

    @staticmethod
    def once_told(el):
        """Firefox tells a moment later what the first letters in a box did. A page can have moved the cursor on by then, and the rest is not for that place. Gives a function that waits for it."""
        def now():
            with contextlib.suppress(comtypes.COMError, AttributeError):
                return el.GetCurrentPropertyValue(VALUE)

        def wait():
            end = time.perf_counter() + .06
            while now() == was and time.perf_counter() < end:
                time.sleep(.005)
        was = now()
        return wait

    def rooted(self):
        """Firefox: (a function that says whether the cursor is still where it is now, whether that is the address field)."""
        old, away, bar = {x["id"] for x in self.body}, self.leaving(), field(self.at["window_id"])
        bar = bar if bar and self.has_cursor(bar, 0) else None
        if not bar and (e := self.writes_in()):
            return lambda: self.cursor_in(dict(el=e), e), False

        def still():
            """In no box: then it can be one that opens for the first letter, but not one that was there already."""
            e = not away() and not bar and self.writes_in()
            return not away() and (self.has_cursor(bar, 0) if bar else not e or self.known_page.number(tuple(e.GetRuntimeId())) not in old)
        return still, bool(bar)

    def offers(self, word, box, first=True):
        """The entries of a list that popped up at the text cursor, for what was just typed: people after "@", emoji after ":", commands after "/".
        It opens over or under the box. A list of chats beside it has names in it, too, and pressing one would open that chat."""
        name = lambda r: r["label"].casefold()
        fits = lambda r: re.match(rf"\W*{re.escape(word.casefold())}(?![\w-])", name(r)) and ("@" not in name(r) or re.search(rf"@{re.escape(word.casefold())}(?![\w.-])", name(r))) if first else word.casefold() in name(r)
        return [r for r in self.steady().body if r["role"] == "ListItem" and r["selected"] is not None and r["at"][0] < box["at"][2] and r["at"][2] > box["at"][0] and fits(r)]

    def mention(self, name, old):
        """After "@Ada" a chat offers the people it knows. Take Ada from its list, or nobody hears of it. If several fit, the text stays as it is.
        old: what was there before the name was typed, so it is no answer to it. Says whether the app put a space behind the name."""
        end, hits, box = time.perf_counter() + (.7 if self.lists else .15), [], self.cursor()
        while box and not hits and time.perf_counter() < end:
            time.sleep(.04)
            hits = [r for r in self.offers(name, box) if r["id"] not in old]
        self.lists = bool(hits)                 # a box that offers nobody is not waited for at every name
        exact = [r for r in hits if r["label"].casefold() == name.casefold()] or hits
        if len(exact) != 1:
            return False
        self.tap(*self.point(exact[0]))
        end = time.perf_counter() + .6
        while time.perf_counter() < end and self.offers(name, box):
            time.sleep(.03)
        box = self.cursor()
        try:
            return bool(box) and re.sub("[\u200b\ufeff]", "", box["el"].GetCurrentPropertyValue(VALUE) or "")[-1:] in (" ", "\u00a0")
        except comtypes.COMError:
            return False

    def picking(self):
        """What enter would pick instead of sending, because a list is open over the message box. Nothing if no such list is open."""
        at = self.cursor()                      # with such a list open, its marked entry can count as the place of the cursor
        known = self.known_page
        for box in [at] if at and at["role"] == "Edit" else [r for r in self.body if r["role"] == "Edit"] if at and at["role"] == "ListItem" else []:
            last = re.search(r"(?:^|\s)[@:/#]([\w+-]+)$", self.value_of(box))
            if last and self.lines(box):
                found = self.offers(last[1], box, False)
                now = self.value_of(box), [r["label"] for r in found]
                known.told = None if known.told == now else now         # still there after this was said once: then it is no list that enter picks from
                return found if known.told else []
        return []

    def pictures(self, r):
        try:
            return r["el"].FindAll(4, client().CreatePropertyCondition(KIND, 50006)).Length
        except comtypes.COMError:
            return 0

    def says(self, r, text):
        """What is in the box, for the question before it is sent. Emoji that became pictures are only in what was typed; pictures that nobody typed are counted."""
        now, seen = self.value_of(r), self.pictures(r)
        said = text and seen and not re.search(EMOJI, now, re.I) and self.took(r, text, now) or now or text
        more = seen - len(re.findall(r":[a-z0-9_+-]{2,}:|[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF]", said, re.I))
        return said, f" (and {more} emoji or picture{'s' * (more > 1)})" if more > 0 else ""

    def took(self, r, text, now=None, part=False, less=0):
        """Does the box hold this text? Emoji may have become pictures by now, if there are as many of them. Gives it with the names that were filled in. less: pictures that stood there before."""
        now = self.value_of(r) if now is None else now
        hit, many = same(text, now, part), len(re.findall(EMOJI, text, re.I))
        return hit if hit and (not many or len(re.findall(EMOJI, now, re.I)) + self.pictures(r) - less >= many) else ""

    def keeps_numbers(self, r, text):
        """It is all there. But an editor can put a number of its own in the place of his a moment later, and with "1, 3, 7" that matters."""
        if not skips(text):
            return True
        time.sleep(.25)
        return bool(self.took(r, text, None, True))

    def mixed(self, r):
        """Firefox: would this box lose something if it were given its text anew? Of an editor of the page's own only the beginning is read."""
        try:
            return bool(r.get("plain")) or knobs.mixed(r["el"])
        except comtypes.COMError:
            return True

    def pause(self, r, had, text):
        """Seconds between two looks for a text typed after `had`. "yes" after "yes yes" seems to be there before a letter has arrived, so that one is given longer.
        So is one with emoji: pictures that were there before count for them, and ":tada: a" is found in half of ":tada:"."""
        return .03 if re.search(EMOJI, text, re.I) or self.took(r, text, had + text.rstrip()[:-1], True) else GLIMPSE

    def exact(self, r):
        """All that is in a box, with the spaces and empty lines at both ends, for giving it back whole. When it cannot be read that is said: it may be full."""
        try:
            if r.get("is_password") or knobs.says(self, r) is not None:
                return self.value_of(r)
            text = r["el"].GetCurrentPattern(10014).QueryInterface(U.IUIAutomationTextPattern).DocumentRange.GetText(-1) if r.get("plain") else r["el"].GetCurrentPropertyValue(VALUE)
            return str(text or "").replace("\u200b", "").replace("\ufeff", "")
        except (comtypes.COMError, ValueError, AttributeError):
            raise Stop("Firefox does not say what is in that box just now, and it only takes the whole text anew. So nothing was changed")

    @from_here
    def add(self, r, value):
        """Type after what is already in the box."""
        had, seen, many, more = self.all_of(r), self.pictures(r), self.lines(r), value
        waits = self.waits(r, had)              # a sign with nothing behind it waits for this
        gap = lambda had: "" if not (had or seen) or had[-1:].isspace() or more[:1] in "\n ,.;:!?" or waits else "\n" if many else " "

        def whole():
            """For giving it back all at once: with the spaces and empty lines at both ends of it."""
            full = self.exact(r) if self.fox else had
            full = full if full.strip() else had
            return full + " " * (waits and not full[-1:].isspace()) + gap(full) + more
        value, said = gap(had) + value, value
        plain = lambda: not ((had.strip() or seen) and self.mixed(r))       # else it would lose its links and pictures
        if self.apart():
            plain() or self.aimed()
            return self.set(r, whole())
        if not (mine := self.aim(r)):           # typed now, it would end up where he was writing
            if plain():
                return self.anew(r, whole())
            raise Stop(f"{r['label']!r} did not take the cursor, so nothing was typed")
        had_it = not self.fox and self.got_it(r)          # else it may be late to say it: asked once more below
        if had or seen:
            self.chord("ctrl+end")
            time.sleep(.15)
        had_it = had_it or not self.fox and self.got_it(r)
        if (sent := self.letters(r, mine, value, many, self.so_far(r, had), had_it)) < len(value):
            return self.finish(r, had, said, max(0, sent - len(value) + len(said)), many, seen)
        was, end = " ".join((had.rpartition("\n")[0] if waits else had).split()), time.perf_counter() + 1.2 + len(value) / 1000          # was: a sign that waits can go, or become another one
        pause = self.pause(r, had, value)
        while time.perf_counter() < end:
            time.sleep(pause)
            shown = " ".join(self.all_of(r).split())
            new = beyond(had, shown)            # the same words can have stood there before
            if waits and new == shown:
                new = beyond(was, shown)
            if (new != shown or not was or not self.fox) and self.took(r, value, new, True if new == shown else "start", seen) and len(shown) >= len(was) and self.keeps_numbers(r, value):
                return
        raise Stop(f"the box shows {shown[-80:]!r} at its end, not what was typed")

    @from_here
    def pour(self, r, flow, add, here, check):
        """Type a text while it is still being written. If he clicks somewhere else meanwhile, nothing more is typed until all of it is there."""
        if not r or r["role"] not in ("Edit", "Document"):
            raise Stop("there is no box to type into")
        if self.apart():
            if here:
                self.aimed()
            return (self.add if add else self.set)(r, flow.whole(check))
        had, many, seen = self.all_of(r), self.lines(r), self.pictures(r)
        flat = lambda t: " ".join(t.split()).casefold()
        mine = not here and self.aim(r)
        lost = not here and not mine
        if not here and not lost:
            full = had or seen
            if full and add:
                self.chord("ctrl+end")
                time.sleep(.15)
            elif full:
                try:
                    self.mark(r, had, mine)
                    time.sleep(.25)
                except (comtypes.COMError, ValueError, AttributeError):
                    return self.set(r, flow.whole(check))
        waits = not here and add and self.waits(r, had)
        was = had.rpartition("\n")[0] if waits else had        # see add()
        gap = "" if here or not add or not had or had[-1:].isspace() or waits else "\n" if many else " "
        last, held, self.spaced, done, before, still = 0.0, "", False, None, "", self.stays_in(r, mine)
        self.begins("" if here or not add else self.so_far(r, had), mine)
        try:
            if had and not here and not add and not lost:
                self.wipe(r, had)
        except Astray:
            lost = True
        for piece in itertools.chain(flow.pieces(check), [""]):
            piece, held = held + piece, ""
            if piece and (half := HALF.search(piece)) and not flow.over:         # half a name, or the sign of a list: wait for the rest of it
                piece, held = piece[:half.start()], piece[half.start():]
            if lost or not piece:
                continue
            time.sleep(max(0, last + .03 - time.perf_counter()))
            last = time.perf_counter()
            if done is None:                    # known only now: at the beginning there may be no letter of it yet
                gap = before = "" if piece[0] in "\n ,.;:!?" else gap
                done = -len(gap)
            sent = self.pieces(BITS.findall(gap + piece), many, still, self.spaced, None if here else r)
            done, lost, gap = done + sent, sent < len(gap + piece), ""
        if done is None:                        # it never had the cursor, so none of it was typed
            done, before = 0, "" if flow.text[:1] in tuple("\n ,.;:!?") else gap
        try:
            if self.signs and not lost:         # it ended with a new line, and the editor began that one
                self.unsign(r)
        except Astray:
            lost = True
        text = flow.text
        end, pause = time.perf_counter() + 1.2 + len(text) / 1000, self.pause(r, had, text)
        while not lost and time.perf_counter() < end:
            shown = " ".join(self.all_of(r).split())
            now, new = flat(shown), beyond(had, shown) if add and not here else shown        # the same words can have stood there before, or he writes in it as well
            if waits and new == shown:
                new = beyond(was, shown)
            if (new != shown or here or not add or not was.strip() or not self.fox) and self.took(r, text, new, True if new == shown else "start", seen if add and not here else 0) and \
                    (add or len(now) <= len(flat(text)) + 2 or self.took(r, text, shown)) and self.keeps_numbers(r, text):
                return
            time.sleep(pause)
        if here:
            raise Stop("not all of the text arrived where the cursor was")
        if self.lost(r):
            r = self.renewed(r)
        if add and (had or self.pictures(r)):
            if self.fox and done <= 0 and flat(self.all_of(r)) == flat(had) and not self.mixed(r):       # it never had the cursor, and loses nothing when it is given its whole text
                full = self.exact(r)
                return self.anew(r, (full if full.strip() else had) + before + text)
            return self.finish(r, had, text, max(0, done), many, seen)
        self.set(r, text)

    def finish(self, r, had, text, done, many, seen=0):
        """What was added to a box is not all there yet. Given its whole text anew the box would lose its links, pictures and bold words, and what he wrote in it meanwhile. had: what was in it before, and seen: how many pictures; done: how many letters
        of the text were sent. If that is all of them, they are only waited for: a busy page takes them seconds later and shows nothing meanwhile, and typed again they would be there
        twice. If the cursor went to another box, all that was sent before is in this one by then, so what is missing goes behind it. When it cannot be told what that is, nothing."""
        flat = lambda t: " ".join(t.split()).casefold()
        was, bare, long = flat(had), flat(had.rpartition("\n")[0]) if READY.search(had) else None, 3 + len(text) * .03         # bare: a sign that waited can have become another one

        def behind(want, wait):
            """What stands behind the old text once all of `want` is there, or nothing has come for so long. None: the old text is another one by now, or it does not come to rest."""
            last, since, end = None, time.perf_counter(), time.perf_counter() + wait + 12
            while (t := time.perf_counter()) < end and not self.quit():
                now = flat(self.all_of(r))
                now = now[len(was):].strip() if now.startswith(was) else now[len(bare):].strip() if bare is not None and now.startswith(bare) else None
                if now != last:
                    last, since = now, t
                if now and self.took(r, want, now, less=seen) or t - since > (min(2, wait) if now and len(now) > .9 * len(flat(want)) else wait):        # so long, but not the same: the editor writes it in its own way
                    return now
                time.sleep(.03)
            return None
        now = behind(text[:done], 1 if text[done:] else long)
        got = None if now is None else done if not text[done:] else next((n for n in range(done, -1, -1) if (same(text[:n], now) if text[:n].strip() else not now)), None)
        if got is None:
            raise Stop(f"not all of the text arrived in {r['label']!r}, and it does not show how much. What stood there before is still there")
        if got < done:
            done = len(text[:got].rstrip())
        if text[done:]:
            if self.fox and (bar := field(self.at["window_id"])) and self.has_cursor(bar, 0):
                raise Stop(f"{'only a part' if done else 'nothing'} of the text is in {r['label']!r}: the cursor is in the address field now")
            if not (mine := self.aim(r)) or not self.fox and self.elsewhere(r):
                raise Stop(f"{'only a part' if done else 'nothing'} of the text is in {r['label']!r}: the cursor went on to another box")
            self.chord("ctrl+end")
            time.sleep(.15)
            old = self.all_of(r)                # the new line can be there already
            rest = ("" if done or not had or old[-1:].isspace() or self.waits(r, old) or text[:1] in "\n ,.;:!?" else "\n" if many else " ") + text[done:]
            self.begins(self.so_far(r, old), mine)
            if self.pieces(BITS.findall(rest), many, self.stays_in(r, mine), box=r) < len(rest):         # in every browser: by now it is known that something went wrong
                raise Stop(f"only a part of the text is in {r['label']!r}: the cursor went on to another box")
            if (now := behind(text, long)) and self.took(r, text, now, less=seen):
                return
        elif self.took(r, text, now, less=seen):
            return
        raise Stop(f"not all of the text arrived in {r['label']!r}. What stood there before is still there")

    @staticmethod
    def holds_cursor(r):
        try:
            return bool(r["el"].CurrentHasKeyboardFocus)
        except comtypes.COMError:
            return False

    def chars(self, text, sure=False, stay=None, between=None, *, delivered=None):
        """sure: whoever calls has just seen the cursor in the right box. stay: check before each letter. With between, use that check after the first letter of the piece.
        delivered runs once per complete character, even if waiting for a modifier made the check run twice.
        Every letter is taken before the next one goes. Left in the window's queue, they would come after the enter that is handed over behind them.
        With ctrl, alt or the Windows key down a letter is none: one that he holds, one that hangs in the browser, or the one of a shortcut that another part of the app presses there at this moment."""
        sure or self.aimed()
        self.stir()
        hwnd, out, taken, over, his = w.HWND(self.at["window_id"]), c.c_size_t(), self.hears(), self.had_stop(), self.fox
        some = 1 if his or stay or between or delivered else 20
        for n in range(0, len(text), some):
            if self.quit() and not over:
                raise Stop("he said stop in the middle of the text")
            if his:                             # all windows of a Firefox share one cursor, and he may be in another of them by now
                self.ripe()
                self.aimed()
            raw = text[n:n + some].encode("utf-16-le")
            units = [raw[i] | raw[i + 1] << 8 for i in range(0, len(raw), 2)]
            try:
                with self.held(minds=native.HANDS[1:5], stay=between if n and between else stay):
                    if his and units[1:]:
                        self.emoji(*units)
                    elif taken:
                        for x in units:
                            if not over and not 0xdc00 <= x <= 0xdfff and self.quit():       # never stop halfway through an emoji
                                raise Stop("he said stop in the middle of the text")
                            taken = u.SendMessageTimeoutW(hwnd, 0x102, x, 1, 2, 5000, c.byref(out))
                            if not taken:
                                break
            except (Deaf, Moved) as e:
                if n and taken:
                    raise type(e)(f"{e}. Only the beginning of the text is there") from None
                raise
            if not taken:
                raise Deaf("the window stopped taking letters, so perhaps not all of the text has arrived")
            if delivered:
                delivered()
        if taken:
            native.FED[self.at["window_id"]] = time.perf_counter()

    def digits(self, text):
        """A number, into one field of a date. Firefox goes by the keys there, and those of the number block are the same on every keyboard."""
        if not self.fox:
            return self.chars(text, True)
        for x in text:
            self.stroke(0x60 + int(x))

    def emoji(self, high, low):
        """For Windows an emoji is two letters. Firefox drops a half that comes alone, and takes both when they wait behind a key in its queue. So they have to be there before it gets to that key:
        some messages that mean nothing go in front, and nothing comes in between while these are sent, neither another thread here nor another program. Without that, one emoji in 50 was lost on a PC
        with few cores. The next letter, which goes straight in, waits until the queue is empty."""
        hwnd, out = self.at["window_id"], c.byref(c.c_size_t())
        all_ = *((hwnd, 0, 0, 0),) * 24, (hwnd, 0x100, 0xE7, 1), (hwnd, 0x102, high, 1), (hwnd, 0x102, low, 1), (hwnd, 0x101, 0xE7, 1 | 3 << 30)
        self.aimed()
        me = native.k.GetCurrentThread()
        was, columns = native.k.GetThreadPriority(me), tuple(zip(*all_))
        native.k.SetThreadPriority(me, 15)        # before all others, for less than a thousandth of a second
        try:
            deque(map(at_once, *columns), maxlen=0)
        finally:
            native.k.SetThreadPriority(me, was)
        for _ in range(40):                     # each answer means that it has been at its queue once more
            if not u.SendMessageTimeoutW(hwnd, 0, 0, 0, 2, 3000, out):
                raise Deaf("Firefox is not answering right now")

    def writes_in(self):
        """The box on this page that has the cursor, also while another window is in front. False: the cursor is in no box. Nothing: nobody knows."""
        if self.fox and not gecko.active(self.at["window_id"]):
            return None
        try:
            self.fox and gecko.recall(self)
            e = self.doc and self.doc.FindFirst(4, client().CreatePropertyCondition(FOCUS, True))
            if not e:
                return False if self.doc else None
            return e if e.CurrentControlType in (50003, 50004) or editor(e) and (self.fox or e.GetCurrentPropertyValue(READONLY) is not True) else False
        except (comtypes.COMError, AttributeError):
            return None

    def with_cursor(self):
        """Firefox: what has the cursor in this window, a box or not, on the page or around it. Quick while the window is in front. Nothing: nobody knows."""
        hwnd = self.at["window_id"]
        gecko.recall(self)
        if gecko.front() == hwnd:
            e, pid = client().GetFocusedElement(), w.DWORD()
            u.GetWindowThreadProcessId(w.HWND(hwnd), c.byref(pid))
            if e and e.CurrentProcessId == pid.value and gecko.front() == hwnd:           # else that is a part of the program he just went to
                return e
        return self.has_it()

    def has_it(self):
        """What says that it has the cursor: the address field, the page itself, or something on it. Nothing: none of them does."""
        return ask_field(self.at["window_id"], lambda e: e.CurrentHasKeyboardFocus and e) or self.doc and (
            self.doc.CurrentHasKeyboardFocus and self.doc or self.doc.FindFirst(4, client().CreatePropertyCondition(FOCUS, True))) or None

    def wanders(self, moves):
        """While a key is held down, has the cursor moved to another control? Each key goes to whatever has it. So a backspace that is held would empty the next box
        he clicks into, and enter would press the next button. moves: a key that goes from row to row by itself, as the arrows do. It may, but not into a box."""
        fox = self.fox
        cursor = self.with_cursor if fox else self.has_it
        hwnd, at, begun = self.at["window_id"], cursor(), time.perf_counter()
        box = lambda e: e.CurrentControlType in (50003, 50004, 50016) or editor(e)
        inside = at and box(at)

        def other():
            nonlocal at
            if at and gecko.front() != hwnd and at.CurrentHasKeyboardFocus:
                return False                    # he cannot click anywhere there while it is behind, so the quick question is enough
            now = cursor()
            if at and now and client().CompareElements(at, now):
                return False
            if at and not now or inside or now and (box(now) or at and not moves or not at and time.perf_counter() > begun + .5):
                return True                     # also when nobody says where it is now: that can be a question of Firefox's own
            at = now or at
            return False

        def gone():
            end = time.perf_counter() + .15     # when he comes back to that window, it is a moment without a cursor
            while (not fox or gecko.active(hwnd)) and other():       # Firefox is woken before a key goes there, and asked again then
                if time.perf_counter() > end:
                    return True
                time.sleep(.02)
            return False
        return gone

    def key(self, name, stay=None):
        """stay: looks once more whether it may still be pressed, if it had to wait until he let go of a key of his."""
        name = name.casefold().replace(" ", "").replace("arrow", "")
        self.aimed()
        if len(name) == 1:
            check = dict(stay=stay) if stay else {}
            return self.chord(name, **check) if (name.isascii() or not name.isalnum()) and self.writes_in() is False else self.chars(name, True, **check)       # "l" on YouTube, "j" in Gmail: a page's own shortcut wants the key itself, and a letter alone is none
        self.stir()
        code = KEYS.get(name)
        if code is None:
            raise Stop(f"the key {name!r} cannot be pressed here")
        if code == 13:
            self.left = self.url, self.loading(), overlay.waiting(self.body)
        self.stroke(code, code if code in (13, 32, 8, 27, 9) else 0, stay=stay)

    def value_of(self, r):
        if r.get("is_password"):
            return ""
        try:
            if (now := knobs.says(self, r)) is not None:
                return now
            text = "" if r.get("plain") else clean(r["el"].GetCurrentPropertyValue(VALUE))
            return written(r["el"]) if r.get("plain") else written(r["el"], -1) or text if len(text) > 1 and r["role"] == "Edit" and r.get("web") and self.fox else text
        except comtypes.COMError:
            return ""

    def all_of(self, r):
        """What is in a box, with the end of a long one: of an editor value_of gives only the first 4000 letters."""
        now = self.value_of(r)
        return written(r["el"], -1) or now if r.get("plain") and len(now) > 3000 else now

    def mark(self, r, had, mine, again=False):
        """Select all that is in a box the cursor is in. Where names were filled in or emoji are pictures, Windows would select only a part of it. mine: from aim()"""
        if again and not (mine := self.aim(r, self.point(r))):
            raise ValueError("it did not take the cursor")
        if again or NAMED.search(had) or LISTED.match(had) or self.pictures(r):          # of a list it would come a moment too late
            if self.fox and not self.cursor_in(r, mine):
                raise ValueError("the cursor went on to another box")
            return self.chord("ctrl+a")
        text = r["el"].GetCurrentPattern(10014) or self.fox and mine.GetCurrentPattern(10014)       # Firefox: only the part of a box that is written in has it
        text.QueryInterface(U.IUIAutomationTextPattern).DocumentRange.Select()

    @from_here
    def set(self, r, value):
        """Type into a box the way a person would, so the page notices. Replaces what was there."""
        if r["id"] in self.options:
            return self.choose(r, value)
        try:
            if knobs.page_put(self, r, value):
                return
        except ValueError as e:                 # "gold" is not one of the options: said the same way as everything else that a box refuses
            raise Stop(str(e))
        if r["role"] not in ("Edit", "ComboBox", "Spinner", "Slider"):
            raise Stop(f"{r['label']!r} is not something you can type into")
        flat, many = value, self.lines(r)
        if r["role"] == "Slider":
            return self.put(r, value)
        if r["role"] == "ComboBox" and r["web"] and not r["el"].GetCurrentPattern(10014):
            return self.pick(r, value)
        if self.apart():
            with contextlib.suppress(Stop):
                return self.anew(r, value)
            self.aimed()
        mine = self.aim(r)
        if self.lost(r):
            r = self.renewed(r)
            mine = mine if self.lost(r) else self.aim(r)
        text = lambda: " ".join(self.all_of(r).split())
        want, first, now = " ".join(flat.split()), text(), None
        if not mine or not self.fox and self.elsewhere(r):          # the page moved the cursor on by itself: what is typed now would end up in another box
            return self.put(r, value)
        had_it = not self.fox and self.got_it(r)
        for pause in (.04, .25):                # some editors notice a selection only a moment later
            had = text()
            if had or self.pictures(r):         # a box with nothing but an emoji in it says that it is empty
                try:
                    self.mark(r, had, mine, now == had)
                    time.sleep(pause)
                except (comtypes.COMError, ValueError, AttributeError):
                    return self.put(r, value)
            try:
                if self.fox and not self.cursor_in(r, mine):
                    raise Astray("the cursor went on to another box")
                self.begins(mine=mine)
                self.wipe(r, had, not flat and bool(had or self.pictures(r)))
                whole = self.letters(r, mine, flat, many, had_it=had_it) == len(flat)
            except Astray:
                if not self.fox:
                    raise
                whole = False
            if not whole:                       # he went to another box meanwhile
                return self.anew(r, value)
            now, since, end = None, 0, time.perf_counter() + 1 + len(flat) / 1000
            again = .03 if not want or self.took(r, want, had) else GLIMPSE        # the same text once more, or none: what stood there, or a box that cannot be read just now, looks like it
            while time.perf_counter() < end:
                time.sleep(again)
                if not (seen := text()) and self.lost(r):
                    r = self.renewed(r)
                    seen = text()
                if reshaped(want, seen):
                    return
                if seen == want or self.took(r, flat, seen):
                    if self.keeps_numbers(r, flat):
                        return
                    seen = text()               # it shows other numbers by now
                if seen != now:
                    now, since = seen, time.perf_counter()
                elif time.perf_counter() - since > .3 and now != had:
                    break                       # it settled on something else
            if now == first and not had:
                break
        apart = lambda t: re.sub(r"\d+", "", t)
        if now == first and not self.pictures(r) and not (skips(flat) and apart(now) == apart(want)):       # that one took the keys, and counts by itself
            return self.put(r, value)
        if not want or want.casefold() not in now.casefold() or len(TWICE.findall(now)) > len(TWICE.findall(want)) or first and first.casefold() in now.casefold() and first.casefold() not in want.casefold():
            raise Stop(f"the box shows {now[:80]!r} instead of just what was typed")

    def anew(self, r, value):
        """Give a box its whole text at once. That needs no cursor."""
        try:
            return self.put(r, value)
        except Stop:
            if "\n" not in value or self.lines(r):
                raise
        return self.put(r, " ".join(value.split("\n")))         # a box of one line keeps no new line

    def aim(self, r, spot=None):
        """Press on a box, so that it gets the cursor. In Firefox a press can be lost while a page is busy, and then the cursor is still where he was writing. So there it is tried once more, and only a yes is
        a yes. Gives the box that has the cursor now, for cursor_in(). But the first press can also have opened something over the box, such as a calendar or a list of places, and the second one would pick
        a line of that. So it is only pressed again if the same thing lies there as before."""
        if self.fox and not gecko.wake(self.at["window_id"]):
            return None
        spot, had, old = spot or self.reach(r), self.fox and self.writes_in(), {x["id"] for x in self.body}

        def there():
            try:
                return self.lands(box_of(r["el"]), *spot)
            except (comtypes.COMError, OSError, ValueError, AttributeError, TypeError):
                return None
        lay = self.fox and there()
        for again in (False, True)[:1 + self.fox]:
            if again and ((now := there()) is not True and (now is None or now != lay) or self.meets in PUSHED):
                break
            self.tap(*spot)
            time.sleep(.06)
            end = time.perf_counter() + .6
            while self.fox and not (mine := self.took_cursor(r, had, old)) and time.perf_counter() < end:
                time.sleep(.02)
            if not self.fox or mine:
                return True if not self.fox else mine
        return None

    def at_entry(self, r):
        """Firefox: does the page say that the cursor is on an entry of the list that has opened under this box? Then it is in the box all the same."""
        with contextlib.suppress(comtypes.COMError):
            e = self.focused()
            return bool(e) and e.CurrentControlType in (50007, 50011) and self.under(r["el"], e)
        return False

    def cursor_in(self, r, mine):
        """Is the cursor still in this box? In Firefox it can also be in a part of it, or in the one that aim() found in its place. Asked before each thing that is typed."""
        if self.holds_cursor(r) and (not self.fox or gecko.active(self.at["window_id"])):
            return True
        e = self.fox and self.writes_in()
        if self.fox and e is False:
            return self.at_entry(r)
        try:
            return bool(e) and (mine not in (True, False, None) and bool(client().CompareElements(e, mine)) or self.part_of(e, r))
        except comtypes.COMError:
            return False

    def stays_in(self, r, mine):
        """A function that says whether the cursor is still in this box. In Firefox only a yes counts: each key goes to whatever has it."""
        return (lambda: self.cursor_in(r, mine)) if self.fox else lambda: not self.astray(r)

    def letters(self, r, mine, text, many, line="", had_it=False):
        """Type it, in Firefox word by word and only as long as the cursor stays there. Gives how many letters were sent. line: what the last line of the box has in it already."""
        if not self.fox:
            self.write(text, many, box=r, line=line, had_it=had_it)
            return len(text)
        self.begins(line, mine)
        sent = self.pieces(BITS.findall(text), many, self.stays_in(r, mine), box=r)
        with contextlib.suppress(Astray):       # then it stands there, and whoever reads the box again says so
            if self.signs and sent == len(text):
                self.unsign(r)
        return sent

    @staticmethod
    def part_of(e, r):
        """Is e this box or a part of it? Where they are on the screen says nothing: one can lie over the other."""
        with contextlib.suppress(comtypes.COMError):            # the page can have taken it away
            for _ in range(12):
                if not e:
                    break
                if client().CompareElements(e, r["el"]):
                    return True
                e = client().RawViewWalker.GetParentElement(e)
        return False

    def strays(self, on, at):
        """Firefox, after a press on something that does not say whether it has the cursor, such as a cell: is that in a box away from what was pressed? It can be the one he was writing in, one he clicked into since,
        or one that opened by itself. on: the box that takes what is typed there, if it is known by now: writes_in() from a moment ago. at: that thing, or where it is.
        A page tells late where a box is that it has just moved, as a sheet does with its own from cell to cell. So it only counts if it stays like that. In no box is fine as well: a sheet takes the letters
        itself. But not in the address field."""
        end, seen = time.perf_counter() + .4, False
        try:
            while self.fox and not (on and on.CurrentHasKeyboardFocus):
                e = self.writes_in()
                if not e:
                    return seen and e is None or in_field(self.at["window_id"])
                if on and client().CompareElements(e, on) or not self.away(e, at):
                    return False
                if time.perf_counter() > end:
                    return True
                seen = True
                time.sleep(.03)
        except comtypes.COMError:
            return seen
        return False

    def near(self, spot):
        """Firefox, before a press on something painted: a function that says whether the cursor can be there, so not in a box away from it and not in another tab."""
        gone = self.leaving()
        return lambda: not gone() and not self.strays(None, spot) and not gone()         # the second takes a moment, if there is any doubt

    def away(self, e, at):
        """Is this a box that he can see, and somewhere else? A sheet's own box for its letters cannot be seen, or lies on the cell."""
        rect = lambda x: x if isinstance(x, tuple) else (lambda b: (b.left, b.top, b.right, b.bottom))(x.CurrentBoundingRectangle)
        over = lambda a, b: a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]
        box = rect(e)
        return box[2] - box[0] > 20 and box[3] - box[1] > 8 and not over(box, rect(at)) and (not self.doc or over(box, rect(self.doc)))

    def elsewhere(self, r, wait=1):
        """Did the cursor end up in another box than this one? A busy page is slow to say where it is; what is typed waits its turn there."""
        end = time.perf_counter() + wait
        try:
            while not r["el"].CurrentHasKeyboardFocus:
                at, b = self.steady().cursor(), r["el"].CurrentBoundingRectangle
                if not at or at["role"] != "Edit" or at["id"] == r["id"] or \
                        at["at"][0] >= b.left - 4 and at["at"][1] >= b.top - 4 and at["at"][2] <= b.right + 4 and at["at"][3] <= b.bottom + 4:       # the box inside this one
                    return False
                if time.perf_counter() > end:
                    return True
                time.sleep(.05)
        except (comtypes.COMError, Stop):
            pass
        return False

    def typing(self):
        """Is the cursor somewhere that takes letters? Editors that draw their text themselves keep a box for it that cannot be seen."""
        a = client()
        try:
            at = self.cursor() or self.doc and self.doc.FindFirst(4, a.CreatePropertyCondition(FOCUS, True))
            if not at and self.fox and (bar := field(self.at["window_id"])) and bar.CurrentHasKeyboardFocus:
                return True                     # he dictates into the address field
            return bool(at) and (isinstance(at, dict) or at.CurrentControlType == 50004 or editor(at) and at.CurrentControlType != 50030)
        except comtypes.COMError:
            return not self.fox                 # not known, so it is not held back; in Firefox it is

    def landed(self, box, had, text):
        """Did anything of what was typed arrive where the cursor was? A box may well write it in its own way, and one that stays empty may have drawn it somewhere else."""
        end = time.perf_counter() + .8
        while had and text.strip() and self.value_of(box) == had:
            if time.perf_counter() > end:
                raise Stop("the box with the cursor did not take what was typed. Look before anything is typed again")
            time.sleep(.03)

    def put(self, r, value):
        self.stir()
        try:
            r["el"].GetCurrentPattern(10002).QueryInterface(U.IUIAutomationValuePattern).SetValue(value)
        except (comtypes.COMError, ValueError, AttributeError):
            raise Stop(f"{r['label']!r} did not take the text")
        end = time.perf_counter() + .6
        while time.perf_counter() < end:
            time.sleep(.03)
            if (now := self.value_of(r)).casefold().split() == clean(value).casefold().split() or reshaped(value, now):         # an editor of the page's own has its own way with empty lines
                return
        raise Stop(f"{r['label']!r} did not keep the text")

    def pick(self, r, value):
        """A drop-down of a page that is closed names no choices and has no text. With the keyboard on it, it goes to the choice whose name is typed."""
        value = " ".join(value.split())         # a line break would be enter, and that can send the form
        def focus():                            # returns seconds after the box has the keyboard
            comtypes.CoInitializeEx(0)
            try:
                r["el"].SetFocus()
            except comtypes.COMError:
                pass
        threading.Thread(target=focus, daemon=True).start()
        end = time.perf_counter() + 3
        while not r["el"].CurrentHasKeyboardFocus and time.perf_counter() < end:
            time.sleep(.02)
        if not r["el"].CurrentHasKeyboardFocus:
            raise Stop(f"{r['label']!r} cannot be reached")
        self.write(value, False, still=lambda: self.cursor_in(r, None))
        end = time.perf_counter() + .8
        while self.value_of(r).casefold() != value.casefold():
            if time.perf_counter() > end:
                raise Stop(f"{r['label']!r} says {self.value_of(r)[:60]!r}, not {value!r}")
            time.sleep(.02)

    def choose(self, r, value):
        self.stir()
        a = client()
        kids = r["el"].FindAllBuildCache(4, a.option, a.wanted)
        names = [kids.GetElement(i).CachedName for i in range(kids.Length)]
        hit = next((i for i, n in enumerate(names) if n.casefold() == value.casefold()), None)
        if hit is None:                         # a page moves an option in with blanks that no brain writes
            flat = lambda t: " ".join(t.split()).casefold()
            alike = [i for i, n in enumerate(names) if flat(n) == flat(value) != ""]
            hit = alike[0] if len(alike) == 1 else None
        if hit is None:
            raise Stop(f"{value!r} is not one of the options")
        if not kids.GetElement(hit).CachedIsEnabled:
            raise Stop(f"{value!r} is greyed out right now")
        try:
            kids.GetElement(hit).GetCurrentPattern(10010).QueryInterface(U.IUIAutomationSelectionItemPattern).Select()
        except (comtypes.COMError, ValueError, AttributeError):
            raise Stop(f"{value!r} could not be chosen")
        if self.fox and not gecko.chosen(self, r, names[hit]):
            raise Stop(f"{r['label']!r} says {self.value_of(r)[:60]!r}, not {names[hit]!r}")

    @property
    def vivaldi(self):
        """It draws its own window, so it takes some things only the way a keyboard asks for them."""
        return bool(self.tabs) and str(getattr(self.tabs[0].get("el"), "CurrentClassName", "") or "").startswith("tab-wrapper")

    def dead_end(self, way):
        """Does the browser say that there is no page before this one, or after it? Its own button cannot be pressed then. They stand beside the one that loads again, back first; one alone may be either."""
        bar = Known.of(self.at["window_id"]).reload             # loading() has looked for it
        with contextlib.suppress(comtypes.COMError, ValueError, AttributeError):
            up = bar and way != "reload" and client().ControlViewWalker.GetParentElement(bar)
            two = up and up.FindAll(2, client().CreatePropertyCondition(CLASS, "BackForwardButton"))
            return bool(two) and two.Length == 2 and not two.GetElement(int(way == "forward")).CurrentIsEnabled
        return False
    @property
    def failed(self):
        """Is this the browser's own page, because the one that was asked for did not come? Firefox leaves the address as it was and says so on the page."""
        if self.url.startswith(ERRORS) or not self.doc or not self.fox or not any(r["hint"] == "error-title" for r in self.body):
            return self.url.startswith(ERRORS)
        try:                                    # a site may call something that as well, but not this
            return bool(self.doc.FindFirst(4, client().CreatePropertyCondition(CLASS, "felt-privacy-container")))
        except comtypes.COMError:
            return False

    def travel(self, way):
        """Back, forward or reload, the way a keyboard's own buttons ask for it. Works in the background."""
        self.steady()
        self.stir()
        mark = lambda: (self.url, self.title, [r["id"] for r in self.body[:60]])      # an address alone can lag behind the page
        was, self.left, over = mark(), (self.url, self.loading(), overlay.waiting(self.body)), self.quit()
        if self.dead_end(way):                  # a page with a clock on it would look as if it had gone somewhere
            raise Stop(f"there is no page to go {way} to")
        if self.vivaldi:
            self.chord(dict(back="alt+left", forward="alt+right", reload="ctrl+r")[way])
        else:
            u.PostMessageW(self.at["window_id"], 0x319, self.at["window_id"], dict(back=1, forward=2, reload=3)[way] << 16)
        began = time.perf_counter()
        while time.perf_counter() < began + (2.5 if way != "reload" else .3) or way != "reload" and time.perf_counter() < began + 25 and self.coming():
            time.sleep(.04)
            if self.quit() and not over:
                raise Stop("he said stop while the page was on its way")
            try:
                self.steady()
            except Stop:
                continue
            if self.asks:
                raise Stop(f"the page asks something first: {self.asks[:160]!r}")
            if self.doc and mark() != was:
                return
        if way != "reload":
            if not self.left[1] and self.loading():
                raise Stop("the page is taking too long to load")
            raise Stop(f"there is no page to go {way} to")

    def which(self):
        """The page itself, not its address: loaded again it is another one."""
        try:
            return self.doc and tuple(self.doc.GetRuntimeId())
        except comtypes.COMError:
            return None

    @staticmethod
    def has_cursor(el, wait=.5):
        end = time.perf_counter() + wait
        while not el.CurrentHasKeyboardFocus:
            if time.perf_counter() > end:
                return False
            time.sleep(.02)
        return True

    def another(self, old):
        """Is it another page than that one? No as long as one of them cannot be told."""
        return bool(old) and self.which() not in (old, None)

    def still_there(self, *, expected=None):
        """Is the page that was read here the one that shows?"""
        try:
            now = showing(client().ElementFromHandle(self.at["window_id"]), self.at["window_id"])
            doc = self.doc if expected is None else expected
            return bool(now and doc and client().CompareElements(now, doc))
        except comtypes.COMError:
            return False

    def staying(self):
        """See pilot.staying()."""
        gone = turned(self.at["window_id"])

        def still():
            if gone():
                raise Moved("you went to another tab, so I did not open the address there. Say it again where you want it")
        return still

    @from_here
    def visit(self, url, still=None):
        """Go to an address in the tab that is showing. True if it led to the very page he was on: then nothing on it will change any more. still: from staying(), asked for earlier."""
        still = still or self.staying()
        self.tabs, self.in_bar = tabs(self.at["window_id"]), True       # that tab can have been opened just now, for this
        try:
            return self.go_there(url, still)
        finally:
            self.in_bar = False

    def go_there(self, url, still):
        over = self.had_stop()
        bars = list(filter(None, [field(self.at["window_id"])]))
        if not bars:
            raise NoBar("this window has no address bar")
        if self.apart():
            raise NoBar("he is in another window of Firefox, and that one gets everything that is typed")
        b, was, old = bars[0].CurrentBoundingRectangle, (self.url, self.title), self.which()
        there = lambda: url.split("//")[-1] in (bars[0].GetCurrentPropertyValue(VALUE) or "")

        def stays():
            """Before each thing that is typed: all tabs share this field, and he can have gone to another one meanwhile, or into the page. There enter could send what he writes."""
            still()
            on = not self.fox or self.has_cursor(bars[0], 0)
            if self.quit() and not over:
                on and self.key("escape")
                raise Moved("he said stop before the address was opened")            # so nobody tries it in another way
            return on

        def surely():
            if not stays():
                raise NoBar("the cursor did not stay in the address bar")
        for again in (self.fox, False):         # Firefox can still be busy with the page before, and then the first press is lost
            stays()
            self.tap((b.left + b.right) // 2, (b.top + b.bottom) // 2, top=True)
            time.sleep(.08)
            if self.fox and not self.has_cursor(bars[0]):       # all of it would go into what he was writing on the page
                stays()                         # gone to another tab: then it is not opened in a new one either, nor tried again
                if again:
                    continue
                raise NoBar("the address bar did not take the cursor")
            if not stays():
                if again:
                    continue
                raise NoBar("the cursor did not stay in the address bar")
            self.chord("ctrl+a")
            for part in url if self.fox else [url]:
                if not stays():
                    break
                try:
                    self.chars(part)
                except Stop:
                    stays()                     # if that was his stop, it is said as such
                    raise
            time.sleep(.05)
            end = time.perf_counter() + 1
            while stays() and not there() and time.perf_counter() < end:    # a busy PC needs a moment longer
                time.sleep(.02)
            if there() and stays():
                break
            stays() and self.key("escape")
            if not again:
                raise NoBar("the address bar did not take the address")
        for key in ("delete", "enter"):         # the first one drops what the browser would like to add to it
            surely()
            if key == "enter" and A_VIDEO.match(url):
                import deck
                deck.begun(self)                # only now: until here he can have gone to another tab, and then none begins
            self.key(key, surely)               # he can hold ctrl at this moment, and until he lets go he can say stop
        began, came = time.perf_counter(), False
        while time.perf_counter() < began + 10 or time.perf_counter() < began + 25 and self.loading():
            time.sleep(.05)
            if self.quit() and not over:
                raise Stop("he said stop while the page was on its way")
            try:
                self.steady()
            except Stop:
                continue
            if self.asks:
                raise Stop(f"the page asks something first: {self.asks[:160]!r}")
            if self.fox and old and not self.body and time.perf_counter() < began + 3:
                continue                        # it names the new page before there is anything on it, and that can be that it did not come
            on = self.loading()
            fresh = self.url != was[0] or self.another(old) or self.title != was[1] and not on       # asked for the address that is showing already, or one that leads back to it, only the page itself is another one. A name alone may be the old page counting its news
            if self.url.startswith("http") and fresh and not self.failed:
                return
            if self.failed and (fresh or came and not on if self.url.startswith(ERRORS) else (self.url, self.title) != was):          # not the error that was there before he tried again
                raise Stop(f"the page did not load. {webstate.wrong(self)}".strip())
            came = came or on
            try:
                came = came or time.perf_counter() > began + 1.5 and not there()        # it came so fast that nobody saw it: the bar shows the page's own address again
            except comtypes.COMError:
                pass
            if came and not on and self.failed:
                raise Stop("the page did not load")
            if came and not on and (self.url, self.title) == was and host_of(self.url) == host_of(url):
                return True                     # it came, and it is the page he was on already, also where a page has no number of its own
        raise Stop("the page is taking too long to load")

    def leave_full(self, settle=True):
        """Out of a full screen video. Escape is what the browser itself offers for that, and it is only pressed while one is showing."""
        hwnd, few = self.at["window_id"], len(self.steady().body)
        for way in (lambda: self.key("escape"), lambda: self.chord("escape")):
            if pc.covers(hwnd):
                way()
                end = time.perf_counter() + 1.5
                while pc.covers(hwnd) and time.perf_counter() < end:
                    time.sleep(.03)
        if pc.covers(hwnd):
            raise Stop("it is still full screen")
        if not settle:                          # nothing else was asked
            return self
        end = time.perf_counter() + 1
        while not self.glance().tabs and time.perf_counter() < end:
            time.sleep(.04)
        end = time.perf_counter() + 1.2         # the rest of the page, its search box too, comes back a moment later
        while len(self.steady().body) < few + 12 and time.perf_counter() < end:
            time.sleep(.04)
        return self

    def links(self):
        return tuple(r["value"] for r in self.body if r["role"] == "Hyperlink" and r["value"])[:60]

    def arrived(self, before, wait=4):
        """A site can change its address at once and go on showing the old page for a second. Wait until what is on it has changed and stays, or it is another page
        altogether: that one can have the same links as the last. before: the links and which page it was."""
        end, last, (links, old) = time.perf_counter() + wait, None, before
        while time.perf_counter() < end:
            self.steady()
            now = self.links()
            if now and now == last and (now != links or self.another(old)):
                return True
            last = now
            time.sleep(.04)
        return False

    def covered(self, r, x, y):
        """Is a list that popped up, such as search suggestions, lying over this spot?"""
        a = r["at"]
        for o in self.body:
            b = o["at"]
            if o["role"] in ("ListItem", "MenuItem") and o["id"] != r["id"] and b[0] <= x <= b[2] and b[1] <= y <= b[3] and \
                    not (a[0] >= b[0] - 4 and a[1] >= b[1] - 4 and a[2] <= b[2] + 4 and a[3] <= b[3] + 4):
                return True
        return False

    def took_cursor(self, r, had, old):
        """Did the press on this box bring the cursor into it, or into one that came up in its place? In Firefox a press can be lost, and then the cursor is still where he was writing.
        had: where it was before; old: the numbers of what was on the page then. A box that lies under the search box is not meant, nor one that had the cursor already, nor one that came up by itself just now, such as
        one for his mail address. Gives the one that has it."""
        if self.fox and gecko.active(self.at["window_id"]) and self.holds_cursor(r):
            return r["el"]
        e = self.writes_in()
        if not self.fox:
            return e is not False               # there the keys wait behind the press, so one that nobody can tell is no danger
        try:
            if not e:
                return e is False and self.at_entry(r) and r["el"]
            new = lambda: not (had and client().CompareElements(e, had)) and self.known_page.number(tuple(e.GetRuntimeId())) not in old
            return e if self.part_of(e, r) or new() and self.instead(e, r) else False
        except comtypes.COMError:
            return False

    def instead(self, e, r):
        """Did this new box come up for the one that was pressed? Then the old one is gone, and the new one has its name, or its place if one of them has no name. Two boxes to search in are the same thing, wherever they are, but "Message the Research Team" is none."""
        name = e.CurrentName or ""
        if SEARCHY.search(f"{r['label']} {r.get('hint') or ''}") and looks_up(name, e.CurrentAutomationId or ""):
            return True
        mine, its = (" ".join(x.split()).casefold() for x in (r["label"], name))
        try:
            gone = bool(r["el"].CurrentIsOffscreen) or not r["el"].CurrentBoundingRectangle.right
        except comtypes.COMError:
            gone = True
        a, b = r["at"], e.CurrentBoundingRectangle
        return gone and (mine == its if mine and its else b.left < a[2] and a[0] < b.right and b.top < a[3] and a[1] < b.bottom)

    @from_here
    def seek(self, r, text):
        """Search with the page's own search box. Says whether it took the words; what came of it is for the caller to see."""
        spot, old = self.reach(r), {x["id"] for x in self.body}
        self.aimed()
        had, want = self.fox and self.writes_in(), " ".join(text.split()).casefold()

        def says(e):
            try:
                return bool(e) and " ".join((e.GetCurrentPropertyValue(VALUE) or "").split()).casefold() == want
            except comtypes.COMError:
                return False
        there = lambda: " ".join(self.value_of(r).split()).casefold() == want or says(self.writes_in())        # Wikipedia puts another box in the place of the one that was clicked
        for again in (True, False):             # a page that is still waking up can miss the first press, or put a new box there
            self.tap(*spot)
            end = time.perf_counter() + .6
            time.sleep(.07)
            while not (mine := self.took_cursor(r, had, old)) and time.perf_counter() < end:
                time.sleep(.02)
            if self.other_tab():
                raise Moved("you went to another tab, so I did not search there")
            if not mine:                        # never typed at the page itself: there every letter is a shortcut
                continue
            self.chord("ctrl+a")
            if self.letters(r, mine, text, False) < len(text):
                if again and self.took_cursor(r, had, old):         # the page put a new box there with the first letter
                    continue
                raise Moved("you went to another box, so I did not search there")
            end = time.perf_counter() + .8
            while not there():
                if time.perf_counter() > end:
                    break
                time.sleep(.02)
            else:
                break
        else:
            return False
        def surely():
            if self.quit() and not self.had_stop():
                raise Stop("he said stop before it was searched")
            if self.fox and (not self.cursor_in(r, mine) and not says(self.took_cursor(r, had, old)) or self.other_tab()):        # enter would send what is in the box where he is now
                raise Moved("you went to another box, so I did not search there")
        surely()
        self.key("enter", surely)
        return True

    def at_end(self, where):
        """Does the page itself say that this is its top or its bottom?"""
        try:
            p = self.doc and scrolling(self.doc)
            return bool(p and p.CurrentVerticallyScrollable) and (p.CurrentVerticalScrollPercent < .01 if where in ("up", "top") else p.CurrentVerticalScrollPercent > 99.9)
        except (comtypes.COMError, AttributeError, ValueError):
            return False

    def scroll(self, where, row=None):
        """Scroll, and make sure something moved. With a row: the list that row is in."""
        gone = self.leaving()                   # for the tab he said it in, before it is read once more
        still = self.read().canvas and self.glimpse() == self.glimpse()        # on a page that paints itself the picture tells, unless it moves anyway
        mark = lambda: ([(r["id"], r["at"][1]) for r in self.read().body], still and self.glimpse())
        before = mark()
        for last in (False, True):
            self.wheel(where, row, gone)
            end = time.perf_counter() + .6
            while time.perf_counter() < end:
                time.sleep(.06)
                if mark() != before:
                    return
            if not last and row is None and self.at_end(where):
                break
            if not last:                        # a page that is still loading misses the first turn
                self.settle(3)
                before = mark()
        there = row is None and self.at_end(where)              # with a row it is about that list, and the page says nothing about it
        if there and where in ("top", "bottom"):
            return                              # it is there already, and that is what he wants
        raise Stop(f"this is already the {'top' if where == 'up' else 'bottom'}" if there else "it does not scroll any further that way")

    def glimpse(self):
        """What the painted part looks like, roughly."""
        from sight import Sight
        try:
            return (Sight.of(self).shot(self)[::6, ::6] >> 4).tobytes()
        except OSError:
            return time.perf_counter()          # no picture, so nothing to compare

    def parts(self, turned=False):
        """Every part of the window that scrolls by itself, the biggest first. turned: also long lists that only the wheel can move. In many apps
        nobody is told that something scrolls: it does so in a nameless box around the list, or by the app's own hand, as in VS Code."""
        a, root = client(), self.doc or client().ElementFromHandle(self.at["window_id"])
        all_ = lambda rule, most, view=None: (lambda f: [f.GetElement(i) for i in range(min(f.Length, most))])(root.FindAllBuildCache(4, rule, view) if view else root.FindAll(4, rule))
        size = lambda e: (lambda b: max(0, b[2] - b[0]) * max(0, b[3] - b[1]))(self.inside(e))
        if self.fox:
            found = ([self.doc] if self.doc and scrolling(self.doc) else []) + [e for e in all_(a.holders, 40) if scrolling(e)]
        else:
            found = ([self.doc] if self.doc and self.doc.GetCurrentPropertyValue(SCROLLS) else []) + all_(a.scrolls, 40)
        if not self.fox and (turned or not found or 2 * max(map(size, found)) < size(self.doc or root)):       # the nameless ones, which the usual view leaves out: in many chats the talk itself
            found += [e for e in all_(a.scrolls, 60, a.raw) if self.scroller(e) and not any(a.CompareElements(e, x) for x in found)]
        if turned:
            found = [e for e in found if self.scroller(e)]
            taken = [self.inside(e) for e in found]
            apart = lambda b: all(b[2] <= t[0] or b[0] >= t[2] or b[3] <= t[1] or b[1] >= t[3] for t in taken)
            found += [e for e in all_(a.lists, 20) if apart(self.inside(e)) and e.FindAll(2, a.visible).Length > 5]
        return sorted(found, key=size, reverse=True)

    def inside(self, part):
        """The part of it that is within the window. A long list says how tall it would be."""
        b, d = part.CurrentBoundingRectangle, (self.doc or part).CurrentBoundingRectangle
        return max(b.left, d.left), max(b.top, d.top), min(b.right, d.right), min(b.bottom, d.bottom)

    def scroller(self, part):
        """How to scroll this part by asking it, or nothing if it has to be the wheel."""
        p = scrolling(part, self.doc)
        return p if p and p.CurrentVerticallyScrollable and p.CurrentVerticalViewSize < 95 else None

    def find(self, what, check=lambda: None, wait=15, exact=False, test=None):
        """Bring into view what is further up or down in a list. Apps with long lists keep only the rows near those that can be seen, so it goes through them:
        small lists first, because they hold the names, and the big one last. Gives the row, or nothing, and then every list is where it was.
        If the time was not enough, self.far says how far it got; the next search goes on from there. test: which of the names that have it in them can be meant."""
        want = " ".join(words.clean(what))

        def best(rows):
            """The row that is called that, or says it; and one that only resembles it."""
            rows = [r for r in rows if r["label"] and r["role"] != "Edit" and (not test or test(r["label"]))]
            hit = next((r for r in rows if r["role"] != "Text" and want in (reflex.label(r), reflex.lead(r))), None)
            said = [r for r in rows if f" {want} " in f" {' '.join(words.clean(r['label']))} "]
            return hit or None if exact else hit or next((r for r in said if r["role"] == "Text"), None), None if exact else next(iter(said), None)
        self.passed, self.far = [], ""          # passed: buttons that came by meanwhile: the one that was meant may be called something else
        if not want:
            return None
        hit, close = best(self.read().body)
        here = {r["label"] for r in self.body}
        if hit:
            return hit
        end = time.perf_counter() + wait
        try:
            parts = self.parts(True)
        except (comtypes.COMError, ValueError):
            raise Stop("the lists of this window cannot be read right now")
        if self.told_of(want, what, len(parts) < 2 or bool(test), test) and (hit := best(self.steady().body)[0]):
            return hit
        big = parts.pop(0) if parts else None
        parts = parts[::-1] + ([big] if big and not (exact and parts) else [])     # for a name not the talk itself
        parts.sort(key=lambda p: (p is big and " " not in what.strip(), not self.scroller(p)))       # those that scroll when asked are the fastest. One word is rather a name than something that was said
        gone, once = [], len(parts)
        for n, part in enumerate(parts):
            if self.far and time.perf_counter() > end:
                self.far += "Other parts of the window are not looked through yet. "
                break
            until = time.perf_counter() + (end - time.perf_counter()) / (1 if n == len(parts) - 1 else 1.25 if part is big else 2)        # one endless list may not use up all the time
            lift = None
            try:
                lift, like, talk = Lift(self, part, check), None, not exact and part is big and self.talk(part)
                for rows in lift.all(talk, until, wait if part is big and not exact else 0, part is big and not exact):
                    self.passed += [r["label"] for r in rows if r["role"] == "Button" and r["label"] and r["label"] not in here and r["label"] not in self.passed]
                    for _ in range(5):
                        hit, near = best(rows)
                        if talk:
                            hit = hit or near       # nothing in a talk is called that
                        like = like or near and near["label"]
                        if not hit:
                            break
                        if there := self.stands(lift, hit, best):
                            return there
                        lift.recalled |= "seen" in hit          # it is gone by now, but there may be another one
                        rows = [r for r in rows if r is not hit]
                if like and not close:          # nothing is called exactly that, but this comes close
                    close = like
                self.far = lift.far if lift.far and (part is big or not self.far) else self.far
                lift.back()
                gone.append(lift)
                if n == len(parts) - 1:         # what was only remembered is looked through once more before it is called missing
                    parts += [x.forget() if x.recalled else x.part for x in gone if x.recalled and n < once or not exact and x.part is not big and x.longer()]
                    gone = []
            except (comtypes.COMError, ValueError):
                if not u.IsWindow(w.HWND(self.at["window_id"])):
                    raise Stop("the window is gone")
                self.far = self.far or "One of its lists could not be read to its end. "          # that part went away meanwhile
                with contextlib.suppress(comtypes.COMError, ValueError):
                    lift and lift.leave()
            except BaseException:                       # he said stop
                with contextlib.suppress(comtypes.COMError, ValueError):
                    lift and lift.leave()
                raise
        if isinstance(close, str):                      # further away: its full name finds it again
            return self.find(close, check, max(3, end - time.perf_counter()), test=test) if close != what else None
        return close

    def talk(self, part):
        """Is this a talk, the newest at its end? Then the box to write in is right under it, or it says that it is one."""
        x0, _, x1, y1 = self.inside(part)
        return part.CurrentAriaRole == "log" or any(r["role"] == "Edit" and y1 - 8 <= r["at"][1] <= y1 + 160 and min(x1, r["at"][2]) - max(x0, r["at"][0]) > (x1 - x0) / 2 for r in self.body)

    def told_of(self, want, what, said, test=None):
        """Many pages tell of things that cannot be seen right now, and show them when asked. That is much faster than looking screen by screen.
        said: also words that only occur in something, if there is no list in which something is called that."""
        a, near = client(), None
        try:
            found = (self.doc or a.ElementFromHandle(self.at["window_id"])).FindAll(4, a.CreatePropertyConditionEx(NAME, what, 3))        # 3: anywhere in the name, capitals or not
            for el in (found.GetElement(i) for i in range(min(found.Length, 200))):
                name = " ".join(words.clean(el.CurrentName or ""))
                if test and not test(el.CurrentName or ""):
                    continue
                if name == want and el.CurrentControlType != 50020:
                    near = el
                    break
                if said and f" {want} " in f" {name} " and (not near or len(name) < len(near.CurrentName)):
                    near = el
            p = near and near.GetCurrentPattern(10017)
            if p:
                p.QueryInterface(U.IUIAutomationScrollItemPattern).ScrollIntoView()
                knobs.until(lambda: not near.CurrentIsOffscreen, .5)
            return bool(p)
        except (comtypes.COMError, ValueError):
            return False

    def stands(self, lift, r, best):
        """The row was seen while its list was moving. Once that stands still, the row has to be in view."""
        mid, high = (r["at"][1] + r["at"][3]) / 2 + (0 if r.get("seen") else lift.shift), lift.box[3] - lift.box[1]
        for _ in range(4):
            if not .2 * high < mid - lift.top < .8 * high:
                lift.go(mid - high / 2)
            lift.rest()
            now = min((x for x in lift.rows if x["label"] == r["label"]), key=lambda x: abs((x["at"][1] + x["at"][3]) / 2 + lift.shift - mid), default=None)
            if not now:
                return None                     # no longer there
            y = (now["at"][1] + now["at"][3]) / 2
            if lift.box[1] < y < lift.box[3]:
                hit, near = best([x for x in self.steady().body if x["at"][1] < y < x["at"][3] and lift.box[0] <= x["at"][0] < lift.box[2]])
                return hit or near
            mid = y + lift.shift
        return None

    def wheel(self, where, row=None, gone=None):
        """Ask the page itself, or the biggest part of it that scrolls. It works the same behind other windows. gone: from leaving(), asked for earlier."""
        gone = gone or self.leaving()
        if where not in ("down", "up", "top", "bottom"):
            raise Stop("scroll up, down, top or bottom")
        self.stir()
        mid = row and ((row["at"][0] + row["at"][2]) // 2, (row["at"][1] + row["at"][3]) // 2)
        try:
            p = self.doc and not row and scrolling(self.doc)
            spots = [self.doc] if p and p.CurrentVerticallyScrollable else self.parts()
            if spots[:1] == [self.doc]:         # a page that as good as fits, and is at its end: what still scrolls is a list on it
                p = scrolling(self.doc)
                if p.CurrentVerticalViewSize > 70 and (p.CurrentVerticalScrollPercent > 99.5 if where in ("down", "bottom") else p.CurrentVerticalScrollPercent < .5):
                    spots = [s for s in self.parts() if s is not self.doc]
            if row:                             # the smallest part around it
                spots = [s for s in spots for b in [s.CurrentBoundingRectangle] if b.left <= mid[0] <= b.right and b.top <= mid[1] <= b.bottom][::-1]
            for spot in spots[:1]:
                p = scrolling(spot, self.doc)
                now, seen = p.CurrentVerticalScrollPercent, p.CurrentVerticalViewSize
                page = 85 * seen / max(.5, 100 - seen)          # most of one screen, as a share of the whole way
                if gone():
                    raise Moved(ELSEWHERE)
                return p.SetScrollPercent(-1, dict(top=0, bottom=100, down=min(100, now + page), up=max(0, now - page))[where])
        except (comtypes.COMError, ValueError, AttributeError):
            pass
        box = self.doc.CurrentBoundingRectangle if self.doc else None
        if not box:
            raise Stop("there is nothing to scroll here")
        (x, y), turn = mid or native.free(self.at["window_id"], (box.left, box.top, box.right, box.bottom), .5), self.turner(gone)
        turns = dict(down=-6, up=6, bottom=-60, top=60)[where]
        for _ in range(abs(turns)):
            turn(x, y, 120 if turns > 0 else -120)
            time.sleep(.01)

    def turner(self, gone=None):
        """A function that turns the wheel at a spot of this page. In Firefox no longer once he has gone to another tab, or another window lies there: it would move what he is reading."""
        h = self.at["window_id"]
        gone = gone or self.leaving()

        def turn(x, y, step):
            if gone():                          # this takes a moment, and the next question none. So nothing can come over it in between
                raise Moved(ELSEWHERE)
            if not turns_at(h, x, y):
                raise Stop(COVERED)
            u.PostMessageW(w.HWND(h), 0x20A, (step & 0xFFFF) << 16, (y & 0xFFFF) << 16 | x & 0xFFFF)
        return turn

    def gist(self):
        """How the page is now, for outdated()."""
        last = Known.of(self.at["window_id"]).last
        return last and last[1], (self.url, self.asks), wordings(self.body), Counter(r["label"] for r in self.body)

    def outdated(self, was, idle, done, check):
        """Did it turn into another page than it was when the brain was asked? A slow site may do so when the answer is under way already. was: its gist then; done: when something was done here last.
        idle: that had shown nothing at all by then, so the page gets a second in all to do something. Most brains take that long anyway.
        A clock that goes on or a message that fades away is no other page. What is new after a while, or where new things come all the time, need not have to do with what was done."""
        mark, was, known = was[0], was[1:], Known.of(self.at["window_id"])
        while True:
            check()
            now = changes.mark(self.at["window_id"])
            if now != mark or now is None:
                calm = time.perf_counter() - known.lively > LIVELY
                soon = calm and time.perf_counter() - done < 3
                where, rows, words = (self.settle(most=1) if calm else self.read()).gist()[1:]      # it had its time to load before the brain was asked, and one that never rests need not be waited for
                came, gone, more = (rows - was[1]).total(), (was[1] - rows).total(), 0 if soon else len(self.body) // 4
                if where != was[0] or came > more or gone > more + 4 or (words - was[2]).total() > more + 3:
                    return True
                mark = now
            if not idle or time.perf_counter() > done + 1:
                return False
            time.sleep(.015)

    def settle(self, wait=None, most=10):
        """After something was done the page changes a moment later, or the next one is on its way. Wait until it stands still, and have it read by then.
        It announces every change itself, so it need not be looked at again and again. What a press changes at once is announced up to 0.2 s later.
        A page that never rests, or one that is painted, counts as standing still when three looks agree."""
        hwnd, known, began = self.at["window_id"], Known.of(self.at["window_id"]), time.perf_counter()
        looked, last, same = began, None, 0
        new = wait or self.left and self.left[0] != self.url or began - known.lively < LIVELY       # a page that has only just come up fills itself in pieces
        while (now := time.perf_counter()) < began + min(wait or self.settle_for, most) or now < began + most and self.coming():
            since, calm, painted = now - known.stirred, changes.quiet(hwnd), self.canvas or self.blind       # calm: so long nothing was announced
            try:
                if now - looked > .12 if painted else (calm > .03 and (calm < since or since > .2) or now - began > .25 and now - looked > .12) and not self.still(4):
                    self.read()
                    looked, state = time.perf_counter(), (self.url, self.title, len(self.body))
                    same, last = same + 1 if state == last else 0, state
                    if same >= 2 and looked - began > .3 and (len(self.body) > 1 or self.canvas) and not self.coming():
                        if not painted:
                            known.lively = looked
                        break
                    continue
                if not painted and since > .25 and calm > (.35 if new or self.loading() else .12) and self.still(4) and len(self.body) > 1 and not self.coming():
                    break
            except Private:
                break
            except Stop:
                if not u.IsWindow(w.HWND(hwnd)):
                    break
            time.sleep(.015)
        return self


def without(box, rows, inside):
    """What a box says that nothing inside it says as well. If its words are listed as such, only a name before the first of them: "Ada" over her message."""
    left, rows = box["label"], [r for r in rows if inside(r["at"], box["at"]) and r["label"]]
    if any(r["role"] == "Text" for r in rows):
        left = left[:max(left.find(rows[0]["label"]), 0)].strip() if rows[0]["role"] == "Text" else ""
        return left if re.search(r"\w", left) and len(left) <= 80 else ""
    for r in sorted(rows, key=lambda r: -len(r["label"])):
        left = left.replace(r["label"], " ", 1)
    left = " ".join(left.split())
    return left[:200] if len(re.findall(r"\w", left)) > 2 else ""


def inside(a, b):
    return a[0] >= b[0] - 3 and a[1] >= b[1] - 3 and a[2] <= b[2] + 3 and a[3] <= b[3] + 3


def holds_spot(box, x, y):
    return box[0] <= x < box[2] and box[1] <= y < box[3]


def letter_refusal(rows, i, over):
    """Which rows look like a sign-up offer? Their live containers must still be checked."""
    no = rows[i]
    label = overlay.plain(no["label"])
    if (not overlay.SOFT.fullmatch(label) or not overlay.LATER.fullmatch(label) or overlay.switch(no)
            or not no.get("web", True) or no.get("is_password") or not inside(no["at"], over)):
        return False
    signup = email = False
    for n in range(i - 1, max(-1, i - 7), -1):
        r = rows[n]
        if len(r.get("at") or ()) != 4 or not inside(r["at"], over) or r.get("is_password") or overlay.switch(r):
            return False
        text = overlay.plain(r["label"])
        if r["role"] == "Text":
            if (signup and text.strip() and (email or re.search(r"\bnewsletter\b", text))
                    and not overlay.told(r["label"]) and not overlay.BY_CLOSING.search(text)):
                return rows[n:i + 1]
            return False
        if r["role"] == "Edit":
            if not re.search(r"\be ?mail\b", text):
                return False
            email = True
        elif r["role"] in overlay.PRESS:
            if signup or not re.fullmatch(r"(?:subscribe|sign me up|sign up) ", text):
                return False
            signup = True
    return False


PREFERENCE_REMINDER = re.compile(
    r"(?:(?:you (?:can|may) (?:also )?)?(?:change|manage|edit|review|update|adjust) (?:your |these )?(?:cookie )?(?:choices|settings|preferences)(?: later| at any time| anytime)?"
    r"|(?:see|read|review) (?:our |the )?(?:cookie|privacy) policy(?: for (?:details|more information))?) ")
PAGE_SECTION = re.compile(
    r"(?:(?:latest|top|recent|featured|popular|more|related|today's) )?(?:news|headlines|stories|articles|posts|updates)"
    r"|main content|table of contents|overview", re.I)


def consent_warning(label, *, close=False, headings=()):
    """A close instruction can give its consequence in the following sentence."""
    dismissed = refusal = False
    for sentence in re.split(r"[.!?]+", label or ""):
        # A semicolon separates an explicit refusal from a reminder. It
        # does not separate a dismissal from its consequences on either side.
        clauses = []
        for part in sentence.split(";"):
            text = overlay.plain(part)
            # After an explicit refusal, only a reminder about the user's
            # choices is harmless. An extra condition need not say "consent"
            # to turn on tracking. Leave uncertain notices for the user.
            if refusal and text.strip():
                if not PREFERENCE_REMINDER.fullmatch(text):
                    return True
                continue
            if closing := overlay.BY_CLOSING.search(text):
                dismissed = True
                if not close or not overlay.BUT.search(text):
                    return True
                consequence = re.sub(rf"^(?:{overlay.BOXED} ){{0,3}}", "", text[closing.end():].lstrip())
                if overlay.kind(consequence) != "no" or overlay.SOFT.fullmatch(consequence):
                    return True
                refusal = True
                # Check any terms that preceded the verified refusal.
                text = text[:closing.start()]
            clauses.append(text)
        terms = " ".join(clauses)
        if re.search(r"\b(?:clos(?:e|ing|ed)|dismiss\w*|unchanged|without chang\w*|do nothing|take no action)\b", terms):
            dismissed = True
        if dismissed and re.search(r"\b(?:accept\w*|consent\w*|agree\w*|allow\w*)\b", terms):
            return True
    # A heading can still be a clause such as "You agree" or "We share
    # your data". Only complete, neutral titles can follow a verified refusal.
    return any(not refusal or not PAGE_SECTION.fullmatch(" ".join(title.split()).replace("\u2019", "'"))
               for title in headings)


def safe_dismissal(rows, row, notice, *, doc=None):
    """Check every generic fallback, even when the notice reader found no cookie buttons."""
    label = row["label"]
    if overlay.switch(row):
        return False  # switches belong to the settings flow, never to automatic dismissal
    if row["role"] not in overlay.PRESS:
        return True
    if (notice.get("no") is row or overlay.kind(label) in ("no", "more", "save")) and not overlay.SOFT.fullmatch(overlay.plain(label)):
        return True  # includes a contextual no, e.g. both choices are for analytics only
    at = next((i for i, r in enumerate(rows) if r is row or row.get("id") is not None and r.get("id") == row["id"]), None)
    if at is None:
        return False
    near = rows[max(0, at - 14):at + 15]
    # Adjacent text runs can make up one sentence. Do not join button
    # captions: "Accept all" and "Close" are often simply two choices.
    if any(consent_warning(r["label"]) for r in near if r["role"] in overlay.PRESS):
        return False
    close = notice.get("close") is row
    words = " ".join(r["label"] or "" for r in near if r["role"] in ("Text", "Image", "StatusBar"))
    if not consent_warning(words, close=close):
        return True
    return close and panel_refusal(doc, near, row, notice.get("yes"))


def notice_panel(a, doc, r, *, allow_page=False):
    """One top-level panel. A verified path outside any panel differs from a broken path."""
    el, found = r.get("el"), None
    if not el or ROLES.get(el.CurrentControlType) != r["role"] or (el.CurrentName or "").strip() != r["label"]:
        return None
    if r["role"] == "Edit" and (el.CurrentIsPassword or el.GetCurrentPropertyValue(VALUE)):
        return None
    for _ in range(24):
        el = a.RawViewWalker.GetParentElement(el)
        if not el:
            return None
        if el.CurrentControlType == 50030:
            if not a.CompareElements(el, doc):
                return None
            return found or (doc if allow_page else None)
        if (el.CurrentAriaRole or "").casefold() in ("dialog", "alertdialog", "banner"):
            if found is not None or consent_warning(el.CurrentName):
                return None
            found = el
    return None


def section_heading(el):
    """Live UIA evidence on the text itself, not its position or appearance."""
    role = (el.CurrentAriaRole or "").casefold()
    if role:
        return role == "heading"
    level = el.GetCurrentPropertyValue(30173)  # UIA_HeadingLevelPropertyId
    return type(level) is int and 80051 <= level <= 80059


def panel_refusal(doc, near, close, yes):
    """Only verified page headings can end a refusal, never the buttons themselves."""
    if not doc or not yes or not any(r is yes for r in near):
        return False
    try:
        a = client()
        bar = notice_panel(a, doc, close)
        if not bar:
            return False
        terms, after = [], []
        for r in near:
            owner = notice_panel(a, doc, r, allow_page=True)
            if not owner:
                return False
            if a.CompareElements(owner, bar):
                if after:
                    return False  # interleaved panels are not a boundary
                if r is close or r is yes:
                    continue
                if r["role"] not in ("Text", "Image"):
                    return False  # another control could carry terms of its own
                terms.append(r["label"])
            elif r["role"] == "Text" and a.CompareElements(owner, doc) and section_heading(r["el"]):
                after.append(r["label"])
            else:
                return False
        words = " ".join(terms)
        return bool(after) and overlay.told(words) and not consent_warning(words, close=True, headings=after)
    except (comtypes.COMError, OSError, AttributeError, ValueError):
        return False


def cookie_refusal(page, no, yes):
    """A nearby signup can share the consent form or merely follow it in the reading."""
    def signup(label):
        return re.search(r"\b(?:newsletter|subscribe|sign (?:me )?up)\b", overlay.plain(label or ""))

    at = next((i for i, r in enumerate(page.body) if r is no), None)
    if at is None:
        return False
    near = page.body[max(0, at - 14):at + 15]
    competing = [r for r in near if (r["role"] in overlay.PRESS or r["role"] == "Text") and signup(r["label"])]
    if not competing:
        return True
    doc = getattr(page, "doc", None)
    if not doc or not yes or not no.get("el") or not yes.get("el"):
        return False
    try:
        a = client()
        bar = notice_panel(a, doc, no)
        if not bar or signup(bar.CurrentName):
            return False
        def belongs(r):
            panel = notice_panel(a, doc, r)
            return panel and a.CompareElements(bar, panel)
        return (belongs(yes) and any(belongs(r) for r in near if r["role"] == "Text" and overlay.told(r["label"]))
                and all((other := notice_panel(a, doc, r, allow_page=True)) and not a.CompareElements(bar, other) for r in competing))
    except (comtypes.COMError, OSError, AttributeError, ValueError):
        return False


def separate_letter(doc, offer, notice):
    """Require distinct top-level panels under this document, not a form nested in consent."""
    if not doc or not all(r.get("el") for r in (*offer, *notice)):
        return False
    try:
        a = client()
        letter = notice_panel(a, doc, offer[-1])
        if not letter or (letter.CurrentAriaRole or "").casefold() != "dialog":
            return False
        name = overlay.plain(letter.CurrentName or "")
        if overlay.COOKIE.search(name) or overlay.told(name):
            return False
        return (all((other := notice_panel(a, doc, r)) and not a.CompareElements(letter, other) for r in notice)
                and all((same := notice_panel(a, doc, r)) and a.CompareElements(letter, same) for r in offer[:-1]))
    except (comtypes.COMError, OSError, AttributeError, ValueError):
        return False


def notice_spot(page, row, x, y, buttons=None):
    """A button covering the old button can have exactly the same rectangle."""
    # Surf.pressed checked a settings switch against the entire notice,
    # including controls scrolled out of page.body. Recheck its live state below.
    if buttons is None and not overlay.switch(row):
        buttons = overlay.notice(page.body, getattr(page, "url", "")) or {}
    if buttons is not None and not safe_dismissal(page.body, row, buttons, doc=getattr(page, "doc", None)):
        return False
    el = row.get("el")
    box = box_of(el) if el is not None else row["at"]
    if not holds_spot(box, x, y) or page.lands(box, x, y) is not True or not page.hits or not page.owns(row, box):
        return False
    if row["role"] not in PRESSES and page.other(row, page.hits):
        return False
    if el is not None:
        if not el.CurrentIsEnabled or ROLES.get(el.CurrentControlType) != row["role"]:
            return False
        get = el.GetCurrentPropertyValue
        if row["role"] == "Hyperlink" and clean(get(VALUE)) != row["value"]:
            return False
        if overlay.switch(row):
            state = get(PICKED) if get(CANSELECT) else get(TOGGLE)
            if state not in (0, 1) or bool(state) != row["selected"]:
                return False
    return page.named(row) == row["label"]


def at_rest(el, wait=.6):
    """Where this is on the screen, as soon as it stays there. A tab that was opened just now slides into its place, and a press on it would miss."""
    end, was = time.perf_counter() + wait, None
    while (now := box_of(el)) != was and time.perf_counter() < end:
        was = now
        time.sleep(.05)
    return now


def box_of(el):
    b = el.CurrentBoundingRectangle
    return b.left, b.top, b.right, b.bottom


def layer(got, holds):
    """What lies over a control, or nothing. got: what a press there arrives in; holds: what the control stands in. Both from the inside out, each with its box and whether it is a page.
    From the first that is in both on, it is what holds both. A dark layer over the whole page has the size of the page, so then there is one more of that size than the control has around it."""
    in_page = lambda those: those[:max((n for n, (_, page) in enumerate(those, 1) if page), default=len(those))]        # a frame in a page is a page as well. The window around the outermost one does not count
    alike = lambda q, those: sum(q[1] == h[1] and max(abs(m - n) for m, n in zip(q[0], h[0])) < 3 for h in in_page(those))
    over = None
    for q in got:
        if 0 < alike(q, holds) >= alike(q, got):
            break
        if min(q[0][2] - q[0][0], q[0][3] - q[0][1]) > 0 or not over:           # Firefox also tells of the box without a size that a floating layer is written in
            over = q[0]
    return over


def tidy(rows):
    """Drop boxes that only repeat what is inside them, and text that a control already carries."""
    out, open_ = [], []
    inside = lambda a, b: a[0] >= b[0] - 2 and a[1] >= b[1] - 2 and a[2] <= b[2] + 2 and a[3] <= b[3] + 2
    for n, r in enumerate(rows):
        x0, y0, x1, y1 = r["at"]
        if x1 - x0 < 2 or y1 - y0 < 2:
            continue
        if r["role"] in WRAP:
            nearby = rows[n + 1:n + 4]
            if not r["label"] or r["selected"] is None and any(inside(k["at"], r["at"]) for k in nearby):
                more = without(r, rows[n + 1:n + 60], inside)
                if more:                                    # words that stand loose in a box are nowhere else: "Shop A" next to its "Unsubscribe"
                    out.append(dict(r, role="Text", label=more, value="", selected=None))
                continue                                    # its contents follow anyway
        if r["role"] == "Image" and not r["label"]:
            continue
        open_ = [o for o in open_[-6:] if inside(r["at"], o["at"])]
        if r["role"] in ("Text", "Image") and any(r["label"].casefold() in o["label"].casefold() for o in open_):
            continue
        if r["role"] == "Text" and any(o["role"] == "Edit" for o in open_):
            continue
        if any(o["role"] == r["role"] and o["label"] == r["label"] and r["role"] != "Text" for o in open_):
            continue                                        # the same link twice, one inside the other
        if r["role"] == "Text" and not r["label"]:
            continue
        out.append(r)
        if r["role"] != "Text":
            open_.append(r)
    return out

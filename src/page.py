"""Browsers and the many apps built like one (Discord, ChatGPT, VS Code and so on).

The driver walks a page piece by piece and gives up after a second, so on a long
page it never reached the tabs. Here Windows is asked once, for the tabs and for
what is visible, and answers in 50 to 350 ms however long the page is.

Clicks and typing are posted to the window itself. It stays in the background:
the keyboard, the pointer and the window in front are left alone.
"""
import contextlib
import ctypes as c
import itertools
import json
import re
import sys
import threading
import time
from urllib.parse import urlsplit

sys.coinit_flags = 0        # one shared COM apartment, so any thread may use what another one found
import comtypes                                                         # noqa: E402
import comtypes.client                                                  # noqa: E402

import alike
import handover                                                         # noqa: E402
import knobs                                                            # noqa: E402
import gaming                                                           # noqa: E402
import native                                                           # noqa: E402
import overlay                                                          # noqa: E402
import pc
import privacy                                                          # noqa: E402
import reflex                                                           # noqa: E402
import words                                                            # noqa: E402
from fresh import Kept, changes, frame_of                               # noqa: E402
from pilot import FIRST, STRONG, WRITTEN, Private, Stop, Window, risky, room, wording        # noqa: E402
from native import u, w                                                 # noqa: E402

comtypes.client.GetModule("UIAutomationCore.dll")
from comtypes.gen import UIAutomationClient as U                        # noqa: E402

ROLES = {50000: "Button", 50002: "CheckBox", 50003: "ComboBox", 50004: "Edit", 50005: "Hyperlink", 50006: "Image", 50007: "ListItem",
         50011: "MenuItem", 50013: "RadioButton", 50015: "Slider", 50016: "Spinner", 50019: "TabItem", 50020: "Text", 50024: "TreeItem",
         50026: "Group", 50029: "DataItem", 50031: "SplitButton"}
WRAP = {"ListItem", "Group", "DataItem", "TreeItem"}                    # often just boxes around the real controls
RUNTIME, RECT, KIND, NAME, FOCUS, ENABLED, AUTO, PASSWORD, OFF, VALUE, PICKED, TOGGLE = \
    30000, 30001, 30003, 30005, 30008, 30010, 30011, 30019, 30022, 30045, 30079, 30086
SCROLLS, UNFOLDED, READONLY, CLASS, ABOUT = 30058, 30070, 30046, 30012, 30159
CANSELECT, CANINVOKE, CANTYPE, CANFOCUS, VALID = 30036, 30031, 30149, 30009, 30103
WANTED = (RUNTIME, RECT, KIND, NAME, FOCUS, ENABLED, AUTO, PASSWORD, VALUE, PICKED, TOGGLE, CANSELECT, CANINVOKE, CANTYPE, CANFOCUS, UNFOLDED, VALID, READONLY)
MODERN = "Chrome_WidgetWin_"
VIVALDI = "chrome-extension://mpognobbkildjkofajifpdfhcoklimli/"        # its own window is a page as well, with the name of the page in it
BARS = re.compile(r"Omnibox|^AddressTextfieldView$|^UrlBar-UrlField\b")
GONE = "0x80040201"                             # Windows: that part of the window is not there any more
THIN = 6                                # fewer things than this on a web page: probably not described yet
KEYS = dict(enter=13, tab=9, escape=27, esc=27, space=32, backspace=8, delete=46, up=38, down=40, left=37, right=39,
            pageup=33, pagedown=34, home=36, end=35, f5=116, f11=122, plus=187, minus=189)
u.PostMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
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
            _client.lists = a.CreateAndCondition(a.CreateOrCondition(a.CreatePropertyCondition(KIND, 50008), a.CreatePropertyCondition(KIND, 50023)), a.CreatePropertyCondition(OFF, False))
            _client.document = a.CreatePropertyCondition(KIND, 50030)
            _client.tab = a.CreatePropertyCondition(KIND, 50019)
            _client.option = a.CreatePropertyCondition(KIND, 50007)
            _client.edit = a.CreatePropertyCondition(KIND, 50004)
            _client.reload = a.CreatePropertyCondition(CLASS, "ReloadButton")
    return _client


def modern(window_id):
    return native.kind(window_id).startswith(MODERN)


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


def same(want, now, part=False):
    """Is this the text that was typed, apart from emoji that became pictures and names that were filled in? Gives it with the names as they are now."""
    want, now = (" ".join(x.split()) for x in (want, now))
    if want.casefold() == now.casefold() or part and want.casefold() in now.casefold():
        return want or " "
    letters = lambda t: r"\s*".join(map(re.escape, "".join(t.split())))         # a picture leaves empty lines where it is
    rule, at = [], 0
    for m in TURNS.finditer(want):
        rule += [letters(want[at:m.start()]), f"(@?{re.escape(m[0][1:])}(?:[ .]?[\\w'-]++){{0,2}}?)" if m["who"] else ""]
        at = m.end()
    if not rule:
        return ""
    hit = (re.search if part else re.fullmatch)(r"\s*".join(filter(None, rule + [letters(want[at:])])), re.sub(EMOJI + "|\ufffc", "", now, flags=re.I).strip(), re.I)
    names = iter(hit.groups()) if hit else ()
    return TURNS.sub(lambda m: next(names) if m["who"] else m[0], want) if hit else ""


class Known(Kept):
    """What stays true for one window between reads: the number of each control, and where its tabs are."""
    windows = {}

    def __init__(self):
        super().__init__()
        self.ids, self.next, self.strip, self.looked, self.woken, self.layers = {}, 1, None, False, False, False
        self.reload = None                      # its reload button, which says when a page is loading
        self.frame = None                       # how big the window was when its tabs were looked for: a full screen video hides them
        self.told = None                        # the list that enter was held back for
        self.bare = False                       # it does not describe itself, however long one waits
        self.view = None                        # the window the page itself is drawn in
        self.thin, self.counting = None, threading.Lock()      # a page that really has next to nothing on it; one reader at a time

    def number(self, key):          # never reused, so an old number can only miss, not hit something else
        with self.counting:             # not "busy": a page being waited for must not hold up a look at the tabs
            if key not in self.ids:
                self.ids[key] = self.next
                self.next += 1
            return self.ids[key]


def clean(value):
    """Rich text boxes pad themselves with invisible characters and an empty last line."""
    return str(value or "").replace("\u200b", "").replace("\ufeff", "").strip()


def written(el):
    """What is in an editor that does not offer its text the usual way."""
    try:
        return clean(el.GetCurrentPattern(10014).QueryInterface(U.IUIAutomationTextPattern).DocumentRange.GetText(4000))
    except (comtypes.COMError, ValueError, AttributeError):
        return ""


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
    if not u.IsWindow(hwnd):
        return None
    if not u.IsWindowEnabled(hwnd):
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
    out = []
    for i in range(found.Length):
        e = found.GetElement(i)
        get = e.GetCachedPropertyValue
        kind = e.CachedControlType
        plain = kind not in (50003, 50004, 50016, 50020) and bool(get(CANTYPE)) and bool(get(CANFOCUS)) and not (kind == 50030 and get(READONLY) is True)       # a page inside the page: what is in it is listed by itself
        if kind not in ROLES and not plain:
            continue
        role, r = ROLES.get(kind, "Text"), e.CachedBoundingRectangle
        out.append(dict(id=known.number(tuple(get(RUNTIME) or ())), role="Edit" if plain else role, label=(e.CachedName or "").strip(),
                        value="" if get(PASSWORD) else written(e) if plain else clean(get(VALUE)), plain=plain, enabled=bool(e.CachedIsEnabled), is_password=bool(get(PASSWORD)), filled=bool(get(PASSWORD) and get(VALUE)), focused=bool(get(FOCUS)),
                        selected=bool(get(PICKED)) if get(CANSELECT) else (get(TOGGLE) == 1 if get(TOGGLE) in (0, 1) else None),
                        open=get(UNFOLDED) if role == "TreeItem" else None, hint=e.CachedAutomationId or "",
                        wrong=web and role in ("Edit", "ComboBox", "Spinner", "CheckBox", "RadioButton") and get(VALID) is False and "invalid=true" in (e.CurrentAriaProperties or ""),
                        at=(r.left, r.top, r.right, r.bottom), web=web, el=e))
    return out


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


def tab_name(name):
    """Chrome writes what a tab is doing behind its title: "Song - YouTube - Audio playing"."""
    while (cut := re.sub(r" [-\u2013] (?:(?:High m|M)emory usage(?: - .*)?|Audio (?:playing|muted)|(?:Camera|Microphone|Camera and microphone|Screen|Tab)[\w ]* (?:recording|sharing|shared)|"
                         r"Pinned|Permission requested.*|Part of (?:unnamed )?(?:group|tab group).*|(?:Bluetooth|USB|HID|Serial) \w+ connected|Picture-in-picture\w*)$", "", name)) != name:
        name = cut
    return name


def depth(doc):
    """How far down a page is, 0 to 100, or nothing when it does not say."""
    try:
        client()
        at = doc.GetCurrentPattern(10004).QueryInterface(U.IUIAutomationScrollPattern).CurrentVerticalScrollPercent
        return at if at >= 0 else None
    except (comtypes.COMError, ValueError, AttributeError):
        return None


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


OF_YOUTUBE = re.compile(r"https://(?:www\.|m\.|music\.)?youtube\.com/")
A_VIDEO = re.compile(r"https://(?:www\.|m\.)?youtube\.com/(?:watch\?v=|shorts/)[\w-]{11}")


def showing(root, window_id):
    """The page he sees. A window can hold several that all say they are visible: tabs behind (Brave), a split view, the developer tools.
    The first one is not always his, and what is read or pressed there would happen where he is not looking."""
    a = client()
    first = root.FindFirst(4, a.document)
    if first and native.kind(window_id) == "MozillaWindowClass":        # Firefox has the pages of all its tabs in there, and those behind say that they are off screen
        deck = root.FindFirst(4, a.CreatePropertyCondition(AUTO, "tabbrowser-tabpanels")) or root
        return deck.FindFirst(4, a.CreateAndCondition(a.document, a.CreatePropertyCondition(OFF, False))) or first
    if not first or native.kind(window_id) != MODERN + "1":
        return first
    if address_of(first).startswith(VIVALDI):   # what he sees stands in this part of it, and pages at its side do not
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


def address(window_id):
    """Only the address of the page that is showing, or nothing."""
    try:
        doc = showing(client().ElementFromHandle(window_id), window_id)
        return doc and doc.GetCurrentPropertyValue(VALUE) or ""
    except comtypes.COMError:
        return ""


def makes_sound(name):
    return " - Audio playing" in name


def drawn(el, root):
    """Is this a part of the page, and not of the browser around it?"""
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


def tabs(window_id):
    """The open tabs of a browser window, in order. Fast after the first time."""
    a, known, frame = client(), Known.of(window_id), frame_of(window_id)
    if known.strip is None and known.frame != frame:
        known.looked = False
    try:
        if known.strip is None and not known.looked:
            root = a.ElementFromHandle(window_id)
            first = root.FindFirst(4, a.tab)
            if first and drawn(first, root):    # tabs drawn by the page itself do not count
                first = None
            if not first and native.kind(window_id) == MODERN + "1":
                found = root.FindAll(4, a.tab)
                first = next((e for e in map(found.GetElement, range(found.Length - 1, -1, -1)) if re.search("Tab|^tab-wrapper", e.CurrentClassName or "") and not drawn(e, root)), None)
            known.looked, known.frame = True, frame
            if not first and native.kind(window_id) == MODERN + "1":
                doc = root.FindFirst(4, a.document)
                known.looked = bool(doc) and not address_of(doc).startswith(VIVALDI)       # it has not described itself yet, or only its frame: the next look finds them
            if first:
                known.strip = row_of(first, root)
        if known.strip is None:
            return []
        found = rows_of(known.strip.FindAllBuildCache(4, a.tab, a.wanted), known, False)
    except comtypes.COMError:
        known.strip, known.looked = None, False
        return []
    shut = privacy.names.shut(window_id)
    for t in found:
        t["label"] = tab_name(t["label"])
        if t["selected"] and shut or privacy.names.hides(title=t["label"]):
            t["label"] = "(private)"
    return found


def field(window_id):
    """The address field of a browser, or nothing. Each one calls it something else: Chrome, Edge and Brave, Opera, Vivaldi."""
    a = client()
    root = a.ElementFromHandle(window_id)
    found = root.FindAll(4, a.edit)
    return next((e for e in map(found.GetElement, range(found.Length)) if BARS.search(e.CurrentClassName or "") and not drawn(e, root)), None)


class Lift:
    """One part of a window that scrolls: screen by screen, and back to where it was."""

    def __init__(self, page, part):
        self.page, self.part, self.turns, self.seen = page, part, 0, set()
        self.box, self.p = page.inside(part), page.scroller(part)
        whole = page.doc and page.doc.GetCurrentPattern(10017)
        self.nudge = whole and whole.QueryInterface(U.IUIAutomationScrollItemPattern)
        self.first, self.start = self.p and self.p.CurrentVerticalScrollPercent, self.look()

    def look(self):
        for left in (3, 2, 1, 0):
            try:
                found = self.part.FindAllBuildCache(4, client().visible, client().glimpse)
                self.rows = [dict(role=ROLES.get(e.CachedControlType, "Text"), label=(e.CachedName or "").strip(), at=(b.left, b.top, b.right, b.bottom))
                             for e in (found.GetElement(i) for i in range(found.Length)) for b in [e.CachedBoundingRectangle]]
                break
            except comtypes.COMError:           # a row went away while it was read
                if not left:
                    raise
                time.sleep(.01)
        self.place = [(r["label"], r["at"][1]) for r in self.rows if r["label"]]
        return self.place

    def turn(self, way, wait=.4):
        """Most of a screen further. Says whether there was any more."""
        if self.p:
            at, seen = self.p.CurrentVerticalScrollPercent, self.p.CurrentVerticalViewSize
            if at > 99.9 if way > 0 else at < .1:
                return False
            to = max(0, min(100, at + way * 85 * seen / max(.5, 100 - seen)))
            return self.moved(lambda: self.p.SetScrollPercent(-1, to), 1)      # it is not at its end, so it will: a busy page only takes longer to say so
        self.turns += way
        done = self.moved(lambda: self.wheel(-way * .8 * (self.box[3] - self.box[1])), wait)
        self.turns -= 0 if done else way
        return done

    def wheel(self, far):
        """As if the wheel were turned over the middle of it, so that it moves by this many points of the screen."""
        h, end = w.HWND(self.page.at["window_id"]), time.perf_counter() + 2
        x, y = native.free(self.page.at["window_id"], self.box, .5)
        while (u.GetAsyncKeyState(0x11) | u.GetAsyncKeyState(0x10)) & 0x8000 and time.perf_counter() < end:
            time.sleep(.02)                     # with ctrl the wheel zooms, with shift it goes sideways; he is pressing one of them
        step = round(far * 1.2 / (u.GetDpiForWindow(h) / 96))          # 120 on the wheel are 100 points on a page
        u.PostMessageW(h, 0x20A, (step & 0xFFFF) << 16, (y & 0xFFFF) << 16 | x & 0xFFFF)

    def moved(self, act, wait=.4):
        old = self.place
        act()
        end = time.perf_counter() + wait
        while time.perf_counter() < end:
            time.sleep(.015)
            if self.nudge:                      # asked to show what is already showing, a page tells at once what has changed, and not only 150 to 500 ms later
                try:
                    self.nudge.ScrollIntoView()
                except comtypes.COMError:
                    pass
            if self.look() and self.place != old:
                return True
        return False

    def rest(self):
        """The wheel makes a list glide. Wait until it stands still."""
        for _ in range(40):                     # some never do: a clock in it, a talk that goes on
            if not self.moved(lambda: None, .06):
                break

    def grows(self, over, wait=1.2):
        """At its end some lists load more. Then the part that shows is a smaller share of it, or no longer the last one."""
        now = lambda: (self.p.CurrentVerticalScrollPercent, self.p.CurrentVerticalViewSize)
        was, end = now(), time.perf_counter() + wait
        if was[0] < 99.9 and self.moved(lambda: self.p.SetScrollPercent(-1, 100)):      # what it says about itself lags behind while it loads
            return True
        while not (more := now() != was) and time.perf_counter() < end and not over():
            time.sleep(.025)
        return more

    def screens(self, way, over, loads=False):
        """Every screenful from here to the end, while it glides on. If a slow moment made it miss some, it goes back for them."""
        told = lambda: {t for t, _ in self.place if len(t) > 7}
        self.seen |= told()
        while not over() and (self.turn(way) or loads and self.p and way > 0 and self.grows(over)):
            if self.seen and not self.seen & told():
                for _ in range(8):
                    self.rest()
                    yield self.rows
                    if self.seen & told() or not self.turn(-way):
                        break
            self.seen |= told()
            yield self.rows

    def back(self):
        """To where it was."""
        if self.p:
            return self.moved(lambda: self.p.SetScrollPercent(-1, self.first), .2)
        way = 1 if self.turns > 0 else -1
        while self.turns and (self.turn(-way, 1.5) or self.turn(-way, 1.5)):   # one by one: a page takes no more than a screen at once, and a busy one can miss one
            pass
        for _ in range(3):                      # and exactly: the last turn at the end of a list was a short one, so this is a little too far
            self.rest()
            now = dict(self.place)
            far = next((y - now[t] for t, y in self.start if len(t) > 7 and t in now), None)
            if far:
                self.moved(lambda: self.wheel(far))
            if far is not None or not self.turn(way):
                break
        self.turns = 0


def bubbles(hwnd):
    """Small windows with a title that belong to this one: "example.com wants to know your location"."""
    out, x = [], None
    while x := u.FindWindowExW(None, x, MODERN + "1", None):
        if u.GetWindow(x, 4) == hwnd and u.IsWindowVisible(w.HWND(x)) and u.GetWindowTextLengthW(w.HWND(x)):
            out.append(x)
    return out


class Page(Window):
    """Same as a Window for the brain: rows with ids. Only what is visible on the page is listed."""
    settle_for = 2.5
    kept, keeps = "title doc tabs body url rows options labels text snapshot blind canvas asks".split(), Known
    url, title, body, tabs, doc = "", "", (), (), None              # until it has been read
    home = None                 # a browser window belongs to no other, see onward() in pilot.py
    loudness = None             # what the video's sound was before it was changed, for undo
    spaced, lists = False, True             # did the app put a space behind the name it filled in; does it offer names at all
    quit = staticmethod(lambda: False)      # did he say stop? Then a slow page is not waited for any longer
    asks, left, felt = "", None, None       # the browser's own question over the page; how it was before the last press; the spot that was just looked at
    cleared = ""                # what was closed on the way to a control

    def read(self):
        """Right after a tab is switched to, a browser says the page is empty for up to a few seconds, until it has described it.
        Taking that for an answer once made TerpPilot open X in a new tab instead of pressing Home."""
        known = Known.of(self.at["window_id"])
        with known.busy:
            self.steady()
            end = time.perf_counter() + 3
            while self.tabs and not self.asks and (not self.doc or len(self.body) < THIN and not self.canvas) and known.thin != (self.title, self.url) and native.kind(self.at["window_id"]) == MODERN + "1":
                if time.perf_counter() > end or not u.IsWindow(w.HWND(self.at["window_id"])):
                    known.thin = (self.title, self.url)
                    break
                time.sleep(.07)
                self.steady()
            if self.blind and not self.tabs:
                self.unveil(known)
            self.keep(self.begun)
        return self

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

    def cursor(self):
        """The control the keyboard would go to in this window, or nothing."""
        return next((r for r in self.body if r["focused"]), None)

    def once(self):
        a, hwnd = client(), self.at["window_id"]
        known = self.known_page
        self.begun = self.now()
        try:
            root = a.ElementFromHandle(hwnd)
            self.title = tab_name(root.CurrentName or "")
            self.doc = showing(root, hwnd)
            if not self.doc and not known.woken:            # some apps only describe themselves once something asks the old way
                known.woken = True
                if wake(hwnd):
                    end = time.perf_counter() + 1.5
                    while not self.doc and time.perf_counter() < end:
                        time.sleep(.08)
                        self.doc = showing(root, hwnd)
            self.allow(hwnd, (self.doc.GetCurrentPropertyValue(VALUE) or "") if self.doc else "")        # before anything on it is read
            self.tabs = tabs(hwnd)
            look = lambda doc: rows_of(doc.FindAllBuildCache(4, a.showing, a.wanted), known, True)
            body = look(self.doc) if self.doc and not known.layers else []
            if self.doc and len(body) < 2:                  # some apps stack several pages, and the first can be an empty one
                docs = root.FindAll(4, a.document)
                pile = [docs.GetElement(i) for i in range(min(docs.Length, 12))]
                if pile and address_of(pile[0]).startswith(VIVALDI):
                    pile = []                   # there the one he sees is known, however little is on it, and another would be a panel at its side
                area = lambda d: (lambda b: (b.right - b.left) * (b.bottom - b.top))(d.CurrentBoundingRectangle)
                for doc in sorted(pile, key=area, reverse=True):
                    rows = look(doc)
                    if len(rows) > len(body):
                        self.doc, body, known.layers = doc, rows, docs.Length > 1
                    if len(body) > 20:
                        break
            self.url = (self.doc.GetCurrentPropertyValue(VALUE) or "") if self.doc else ""
            if known.layers:
                self.allow(hwnd, self.url)
            if not self.doc:
                body = rows_of(root.FindAllBuildCache(4, a.showing, a.wanted), known, False)
            question = lambda rows: " ".join(r["label"] for r in rows if r["role"] == "Text")[:400] if any(r["focused"] and r["role"] == "Button" for r in rows) else ""
            self.asks = question(body) if self.tabs and not self.doc else ""
            for x in bubbles(hwnd) if self.tabs else ():
                try:
                    more = [dict(r, win=x) for r in rows_of(a.ElementFromHandle(x).FindAllBuildCache(4, a.visible, a.wanted), known, False)]
                except comtypes.COMError:
                    continue                    # it went away meanwhile; the page itself can be read all the same
                body, self.asks = body + more, self.asks or question(more)
        except comtypes.COMError as e:
            raise Stop(f"cannot read the window ({e.hresult & 0xFFFFFFFF:#x})")
        self.app = getattr(self, "app", "") or ""
        self.canvas = self.paints_in(body)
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
            self.title, self.url, self.doc, self.tabs, self.body, self.rows, self.options, self.labels, self.text = "(private)", "", None, (), (), {}, {}, [], ""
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
        lines.append("Visible part, top to bottom:")
        body, words, names = [], [], alike.which(self)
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
        no = (overlay.notice(self.body) or {}).get("no") if self.url.startswith("http") else None
        if no:
            body.append(f"There is a cookie notice. [{no['id']}] turns it down; accept only if he says so.")
        if handover.wall(self):
            body.append("Passwords, codes and proof that he is human are his to give. If the goal needs one, do what comes before it, then end with fail and \"Your turn: \" and what he has to do. You go on after that.")
        if self.painted:
            body.append("Painted part, read from its picture:")
            body += [f"[{i}] {r['role'].lower()}" + (f" {q(r['label'])}" if r["label"] else "") + (f" = {q(r['value'])}" if r["value"] else "")
                     for i, r in self.painted.items() if self.sees or r["role"] != "Icon"]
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
            for _ in range(25):
                el = a.ControlViewWalker.GetParentElement(el)
                if not el or el.CurrentControlType == 50030:
                    break
                dialog = "dialog" in f"{el.CurrentAriaRole or ''} {el.CurrentLocalizedControlType or ''}".casefold()
                if near and not dialog:
                    continue
                found = el.FindAllBuildCache(4, a.CreatePropertyCondition(KIND, 50020), a.wanted)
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
            for _ in range(25):
                el = a.ControlViewWalker.GetParentElement(el)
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
                p = el.GetCurrentPattern(10017)
                if p:
                    p.QueryInterface(U.IUIAutomationScrollItemPattern).ScrollIntoView()
                    time.sleep(.15)
            box = el.CurrentBoundingRectangle
        except comtypes.COMError:
            raise Stop(f"{r['label']!r} is no longer there")
        if box.right <= box.left or box.bottom <= box.top:
            raise Stop(f"{r['label']!r} is not visible")
        if r["role"] == "TreeItem":
            return knobs.spot(r)
        return self.within(r, box)

    def within(self, r, box):
        """The middle of a control. One that the edge of the page cuts counts as visible, and its middle can lie outside, where a press reaches nothing: it is brought in first."""
        spot = (box.left + box.right) // 2, (box.top + box.bottom) // 2
        if not r.get("web") or not self.doc:
            return spot
        try:
            for again in (False, True):
                b, d = r["el"].CurrentBoundingRectangle, self.doc.CurrentBoundingRectangle
                spot = (b.left + b.right) // 2, (b.top + b.bottom) // 2
                if d.left <= spot[0] < d.right and d.top <= spot[1] < d.bottom:
                    return spot
                p = None if again else r["el"].GetCurrentPattern(10017)
                if p:
                    p.QueryInterface(U.IUIAutomationScrollItemPattern).ScrollIntoView()
                    time.sleep(.15)
            left, top, right, bottom = max(b.left, d.left), max(b.top, d.top), min(b.right, d.right), min(b.bottom, d.bottom)
            if right - left > 3 and bottom - top > 3:       # it cannot be moved: the middle of what is there
                return (left + right) // 2, (top + bottom) // 2
        except (comtypes.COMError, ValueError, AttributeError):
            pass
        return spot

    def named(self, r):
        """What the control says at this very moment, however old the reading is."""
        try:
            says = (r["el"].CurrentName or "").strip() if "el" in r else r["label"]
            return says if r.get("web") or r["role"] != "TabItem" else tab_name(says)
        except comtypes.COMError:
            raise Stop(f"{r['label']!r} is no longer there")

    def lands(self, box, x, y):
        """Does a press here arrive in this box? True, or the boxes that would get it, from the inside out. The page is asked itself, so it also
        works behind other windows. Its first answer to a question is a guess, the next one, a moment later, is right."""
        top, out, self.docs = self.felt[1] if self.felt and self.felt[0] == (x, y) else None, [], []       # docs: which of them are pages
        if not top:
            top = self.guess(x, y)
            time.sleep(.016)
        self.felt = None
        hit = top and top.accHitTest(x, y)
        while hit and not isinstance(hit, int) and len(out) < 40:
            hit = hit.QueryInterface(U.IAccessible)
            left, up, wide, high = hit.accLocation(0)
            out.append((left, up, left + wide, up + high))
            if inside(out[-1], box):
                return True
            self.docs.append(hit.accRole(0) == 15)
            hit = hit.accParent
        return out or True

    def guess(self, x, y):
        """Ask the page what lies there, and do not wait for the answer. Gives whom to ask again."""
        known = self.known_page
        if not known.view or not holds(known.view, x, y):
            there = panes(self.at["window_id"])
            known.view = min((h for h in there if holds(h, x, y)), key=size, default=there[0] if there else None)     # a split view has one each; that of the developer tools lies around the page's own
        if known.view:
            top = c.POINTER(U.IAccessible)()
            c.oledll.oleacc.AccessibleObjectFromWindow(w.HWND(known.view), 0xFFFFFFFC, c.byref(U.IAccessible._iid_), c.byref(top))
            top.accHitTest(x, y)
            return top

    def first_line(self, r):
        """A link that runs over two lines has nothing of itself in the middle of its box, so it is pressed on its first line."""
        if r["role"] != "Hyperlink" or " " not in r["label"] or not self.doc or r["at"][3] - r["at"][1] < 21 * native.zoom(self.at["window_id"]):
            return None
        try:
            words = self.doc.GetCurrentPattern(10014).QueryInterface(U.IUIAutomationTextPattern).RangeFromChild(r["el"])
            for wait in (.025, .05, 0):         # the browser works its lines out when it is first asked for them
                lines = words.GetBoundingRectangles() or ()
                if lines:
                    break
                time.sleep(wait)
            left, top, wide, high = lines[:4]
            return (round(left + wide / 2), round(top + high / 2)) if len(lines) > 4 and wide > 4 and high > 4 else None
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
        try:
            b = r["el"].CurrentBoundingRectangle
            box = b.left, b.top, b.right, b.bottom
            got = self.lands(box, x, y)
            if got is True:
                return x, y
            got = [*zip(got, self.docs)]
            for a, b in ((.85, .25), (.15, .75), (.12, .5), (.88, .5), (.5, .15), (.5, .85)):        # a link over two lines has nothing of itself in the middle
                spot = round(box[0] + a * (box[2] - box[0])), round(box[1] + b * (box[3] - box[1]))
                if self.lands(box, *spot) is True:
                    return spot
            holds, up, walk = [], r["el"], client().RawViewWalker
            while up := walk.GetParentElement(up):
                q = up.CurrentBoundingRectangle
                holds.append(((q.left, q.top, q.right, q.bottom), up.CurrentControlType == 50030))
            over = layer(got, holds)
            if over is None or inside(over, (box[0] - 40, box[1] - 40, box[2] + 40, box[3] + 40)):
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
        if clear and over[3] - over[1] < .45 * (box_of(self.doc)[3] - box_of(self.doc)[1]) and self.middle(y):
            return self.reach(r, False)         # a bar at the edge
        words = self.lying(over)
        no = (overlay.notice(self.body) or {}).get("no")
        out = [f"[{o['id']}] {o['label']}" for o in ([no] if no else []) + overlay.closer(self.body, over)][:3]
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
        no = (overlay.notice(self.body) or {}).get("no")
        no = no if no and inside(no["at"], over) else None      # a notice somewhere else on the page is not what is in the way
        for r in ([no] if no else []) + (overlay.closer(self.body, over) if popups else []):
            if FIRST.search(r["label"]) or STRONG.search(r["label"]):
                continue
            try:
                what = self.lying(over)         # first, because it takes a moment, and between looking and pressing there must be none
                x, y = self.point(r)
                if self.lands(r["at"], x, y) is not True:
                    continue
                self.tap(x, y)
                end = time.perf_counter() + 1.5
                while time.perf_counter() < end:
                    time.sleep(.05)
                    if r["id"] not in self.steady().rows:
                        time.sleep(.1)          # it often fades out
                        self.cleared = f"{what!r} lay over the page and was closed with {r['label'][:40]!r}"
                        return r["label"]
            except (Stop, comtypes.COMError, OSError):
                continue
        return None

    def middle(self, y):
        """Scroll so that what is at this height comes to the middle of the page. Says whether it moved."""
        try:
            top, bottom = box_of(self.doc)[1::2]
            p = self.doc.GetCurrentPattern(10004).QueryInterface(U.IUIAutomationScrollPattern)
            now, seen = p.CurrentVerticalScrollPercent, p.CurrentVerticalViewSize
            to = max(0, min(100, now + 100 * (y - (top + bottom) / 2) / (bottom - top) * seen / max(.5, 100 - seen)))
            if now < 0 or abs(to - now) < .01:
                return False
            p.SetScrollPercent(-1, to)
            time.sleep(.2)
            return True
        except (comtypes.COMError, ValueError, AttributeError):
            return False

    def loading(self):
        """Does the browser say that a page is on its way? Its reload button is a stop button then."""
        known = Known.of(self.at["window_id"])
        if not self.tabs:
            return False
        try:
            if known.reload is None:
                known.reload = client().ElementFromHandle(self.at["window_id"]).FindFirst(4, client().reload) or False
            return bool(known.reload) and bool(re.match(r"stop\b", known.reload.GetCurrentPropertyValue(ABOUT) or "", re.I))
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

    def close_tab(self):
        """Close the tab that is showing. Never the window: with one tab left, that is a different request."""
        a, open_ = client(), tabs(self.at["window_id"])
        now = next((t for t in open_ if t["selected"]), None)
        if now is None:
            raise Stop("this window has no tabs")
        if len(open_) < 2:
            raise Stop("it is the only tab, so closing it closes the window; use close for that")
        x = now["el"].FindFirst(4, a.CreatePropertyCondition(KIND, 50000))
        if not x and self.vivaldi:
            self.chord("ctrl+w")                # Vivaldi has the button only while a pointer is over the tab
        elif not x:
            raise Stop("this tab has no close button")
        elif (r := x.CurrentBoundingRectangle).right > r.left:                    # a plain click; asking through accessibility would pull the window to the front
            self.tap((r.left + r.right) // 2, (r.top + r.bottom) // 2)
        else:
            x.GetCurrentPattern(10000).QueryInterface(U.IUIAutomationInvokePattern).Invoke()
        end = time.perf_counter() + 2
        while time.perf_counter() < end:
            time.sleep(.05)
            if now["id"] not in [t["id"] for t in tabs(self.at["window_id"])]:
                return
        raise Stop("the tab is still open; the page may be asking something first")

    def tap(self, x, y, hwnd=None, pause=.012):
        self.stir()
        hwnd, p = hwnd or self.at["window_id"], w.POINT(x, y)
        u.ScreenToClient(hwnd, c.byref(p))
        spot = (p.y & 0xFFFF) << 16 | p.x & 0xFFFF
        me, them, was, out = c.windll.kernel32.GetCurrentThreadId(), u.GetWindowThreadProcessId(hwnd, None), (c.c_ubyte * 256)(), c.c_size_t()
        if u.AttachThreadInput(me, them, True):
            try:
                u.GetKeyboardState(was)
                held = [k for k in (16, 17, 18, 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5) if was[k] & 0x80]
                if held:                # he holds ctrl, or the browser never saw him let go of it: a link would open in a new tab
                    free = (c.c_ubyte * 256)(*was)
                    for k in held:
                        free[k] = 0
                    u.SetKeyboardState(free)
                    for message, keys in ((0x200, 0), (0x201, 1), (0x202, 0)):
                        u.SendMessageTimeoutW(hwnd, message, keys, spot, 2, 800, c.byref(out))
                    u.SetKeyboardState(was)
                    return
            finally:
                u.AttachThreadInput(me, them, False)
        for message, keys in ((0x200, 0), (0x201, 1), (0x202, 0)):
            u.PostMessageW(hwnd, message, keys, spot)
            time.sleep(pause)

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
        hits = [e for e in hits if re.search(r"\bvolume\b", e.CurrentName or "", re.I)]
        return hits[0] if len(hits) == 1 and (re.search(r"youtube\.com/(?:watch|shorts|live)|twitch\.tv/\w|vimeo\.com/\d|netflix\.com/watch", self.url or "") or self.sounding()) else None

    def sounding(self):
        """Does Chrome say that the tab in front is making sound?"""
        a = client()
        strip = Known.of(self.at["window_id"]).strip
        if not strip:
            return False
        found = strip.FindAll(4, a.tab)
        for i in range(found.Length):
            e = found.GetElement(i)
            if e.GetCurrentPropertyValue(PICKED) is True:
                return makes_sound(e.CurrentName or "")
        return False

    def loud(self, slider, act, to=None):
        """The video's own sound, as its slider and its button do it. Gives the volume it ended up at."""
        button = lambda: next((r for r in self.steady().body if r["role"] == "Button" and re.match(r"(?:un)?mute\b", r["label"], re.I)), None)
        silent = lambda b: b["label"].casefold().startswith("unmute")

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
        want = max(0, min(100, was + 10 if act == "louder" else was - 10 if act == "quieter" else float(to)))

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

    def click(self, r):
        if not r["web"] and r["role"] == "TabItem":
            if not r.get("selected"):
                import deck
                deck.leave(self)
            b = r["el"].CurrentBoundingRectangle
            if b.right - b.left > 24 and not u.IsIconic(w.HWND(self.at["window_id"])) and not r["el"].CurrentIsOffscreen:
                return self.tap((b.left + b.right) // 2 - 8, (b.top + b.bottom) // 2, pause=0)      # left of its close button. No pause: if his mouse moved in it, Vivaldi took the press for a drag and tore the tab off into a window of its own
            p = r["el"].GetCurrentPattern(10010)
            if p:
                self.stir()
                p.QueryInterface(U.IUIAutomationSelectionItemPattern).Select()
                return
        if not self.video(r) and not self.press(r):
            self.tap(*self.reach(r), r.get("win"))

    def video(self, r):
        """A video on YouTube is opened by its link, and by its address when that link leads somewhere else by now. Never by the place where it lies: an advert that slides in there would get the press. Gives whether it was one."""
        if not r.get("web") or r["role"] != "Hyperlink" or not OF_YOUTUBE.match(getattr(self, "url", "") or "") or not A_VIDEO.match(r.get("value") or ""):
            return False
        if not self.press(r):
            self.visit(r["value"])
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

    def chord(self, keys):
        """A key with ctrl, shift or alt held, for this window only: the user's own keyboard never sees it."""
        self.stir()
        *mods, last = [k.strip().casefold() for k in keys.split("+")]
        held = [dict(ctrl=17, control=17, shift=16, alt=18).get(m) for m in mods]
        code = KEYS.get(last) or (ord(last.upper()) if len(last) == 1 and last.isalnum() else None)
        if None in held or code is None:
            raise Stop(f"the keys {keys!r} cannot be pressed here")
        hwnd, me = w.HWND(self.at["window_id"]), c.windll.kernel32.GetCurrentThreadId()
        them, scan, out = u.GetWindowThreadProcessId(hwnd, None), u.MapVirtualKeyW(code, 0), c.c_size_t()
        wide = 1 << 24 if code in (33, 34, 35, 36, 37, 38, 39, 40, 46) else 0
        if not u.AttachThreadInput(me, them, True):
            raise Stop("the window does not take shortcuts right now")
        was, now = (c.c_ubyte * 256)(), (c.c_ubyte * 256)()
        try:
            u.GetKeyboardState(was)
            u.GetKeyboardState(now)
            for h in held:
                now[h] = 0x80
            u.SetKeyboardState(now)
            down, up = (0x104, 0x105) if 18 in held and 17 not in held else (0x100, 0x101)
            u.SendMessageTimeoutW(hwnd, down, code, 1 | scan << 16 | wide, 2, 800, c.byref(out))
            if code == 13 and held in ([], [16]):
                u.SendMessageTimeoutW(hwnd, 0x102, 13, 1 | scan << 16, 2, 800, c.byref(out))
            elif held in ([], [16]) and len(last) == 1 and (last.isalpha() or not held):       # as a keyboard does it: some pages wait for the letter and not for the key. One that took the key is sent no letter, Chrome sees to that
                u.SendMessageTimeoutW(hwnd, 0x102, ord(last.upper() if held else last), 1 | scan << 16, 2, 800, c.byref(out))
            u.SendMessageTimeoutW(hwnd, up, code, 1 | scan << 16 | wide | 3 << 30, 2, 800, c.byref(out))
        finally:
            u.SetKeyboardState(was)
            u.AttachThreadInput(me, them, False)

    def lines(self, r):
        """Does this box hold more than one line?"""
        try:
            return "multiline=true" in (r["el"].CurrentAriaProperties or "")
        except comtypes.COMError:
            return False

    def write(self, text, many, more=False):
        """Type. A new line is shift+enter where the box has lines, because a bare enter sends in many chats; elsewhere it is a space.
        more: this goes on where the last piece ended."""
        self.spaced = more and self.spaced
        parts = text.replace("\r", "").split("\n")
        if not many:
            return self.chars(" ".join(parts))
        for n, part in enumerate(parts):
            if n:
                time.sleep(.05)
                self.chord("shift+enter")
                time.sleep(.03)
            for bit in filter(None, NAMED.split(part)):
                old = {r["id"] for r in self.body}
                self.chars(bit[1:] if self.spaced and bit[0] == " " else bit)
                self.spaced = bool(NAMED.fullmatch(bit)) and self.mention(bit[1:], old)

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

    def took(self, r, text, now=None, part=False):
        """Does the box hold this text? Emoji may have become pictures by now, if there are as many of them. Gives it with the names that were filled in."""
        now = self.value_of(r) if now is None else now
        hit, many = same(text, now, part), len(re.findall(EMOJI, text, re.I))
        return hit if hit and (not many or len(re.findall(EMOJI, now, re.I)) + self.pictures(r) >= many) else ""

    def add(self, r, value):
        """Type after what is already in the box."""
        had = self.value_of(r)
        self.tap(*self.reach(r))
        time.sleep(.06)
        if had or self.pictures(r):
            self.chord("ctrl+end")
            time.sleep(.15)
            value = ("" if had[-1:].isspace() or value[:1] in "\n ,.;:!?" else "\n" if self.lines(r) else " ") + value
        self.write(value, self.lines(r))
        end = time.perf_counter() + 1.2 + len(value) / 1000
        while time.perf_counter() < end:
            time.sleep(.03)
            now = " ".join(self.value_of(r).split())
            if self.took(r, value, now, True) and len(now) >= len(" ".join(had.split())):
                return
        raise Stop(f"the box shows {now[-80:]!r} at its end, not what was typed")

    def pour(self, r, flow, add, here, check):
        """Type a text while it is still being written. If he clicks somewhere else meanwhile, nothing more is typed until all of it is there."""
        if not r or r["role"] not in ("Edit", "Document"):
            raise Stop("there is no box to type into")
        had, many = self.value_of(r), self.lines(r)
        flat = lambda t: " ".join(t.split()).casefold()
        if not here:
            self.tap(*self.reach(r))
            time.sleep(.06)
            full = had or self.pictures(r)
            if full and add:
                self.chord("ctrl+end")
                time.sleep(.15)
            elif full:
                try:
                    self.mark(r, had)
                    time.sleep(.25)
                except (comtypes.COMError, ValueError, AttributeError):
                    return self.set(r, flow.whole(check))
        gap = "" if here or not add or not had or had[-1:].isspace() or flow.text[:1] in "\n ,.;:!?" else "\n" if many else " "
        lost, last, held, self.spaced = False, 0.0, "", False
        for piece in itertools.chain(flow.pieces(check), [""]):
            piece, held = held + piece, ""
            if piece and (half := re.search(r"(?:^|\s)@[\w.-]*$", piece)) and not flow.over:         # half a name: wait for the rest of it
                piece, held = piece[:half.start()], piece[half.start():]
            if lost or not piece:
                continue
            time.sleep(max(0, last + .03 - time.perf_counter()))
            last = time.perf_counter()
            for bit in re.findall(r"(?:[^\n@]|\B@[\w.-]*|@){1,32}|\n", gap + piece):
                try:
                    lost = lost or not r["el"].CurrentHasKeyboardFocus
                except comtypes.COMError:
                    lost = True
                if lost:
                    break
                self.write(bit, many, True)
            gap = ""
        text = flow.text
        end = time.perf_counter() + 1.2 + len(text) / 1000
        while not lost and time.perf_counter() < end:
            now = flat(self.value_of(r))
            if self.took(r, text, now, True) and (add or len(now) <= len(flat(text)) + 2 or self.took(r, text, now)):
                return
            time.sleep(.03)
        if here:
            raise Stop("not all of the text arrived where the cursor was")
        before = "" if not add or not had else had + ("" if had[-1:].isspace() else "\n" if many else " ")
        self.set(r, before + text)

    behind = 0                                  # how many letters may still wait in the window's queue

    def chars(self, text):
        self.stir()
        hwnd, raw = self.at["window_id"], text.encode("utf-16-le")
        for i in range(0, len(raw), 2):
            u.PostMessageW(hwnd, 0x102, raw[i] | raw[i + 1] << 8, 1)
            if i % 64 == 62:
                time.sleep(.004)
        self.behind = min(24, self.behind + len(raw) // 2)

    def writes_in(self):
        """The box on this page that has the cursor, also while another window is in front. False: the cursor is in no box. Nothing: nobody knows."""
        try:
            e = self.doc and self.doc.FindFirst(4, client().CreatePropertyCondition(FOCUS, True))
            if not e:
                return False if self.doc else None
            return e if e.CurrentControlType in (50003, 50004) or e.GetCurrentPropertyValue(CANTYPE) and e.GetCurrentPropertyValue(READONLY) is not True else False
        except (comtypes.COMError, AttributeError):
            return None

    def key(self, name):
        name = name.casefold().replace(" ", "").replace("arrow", "")
        if len(name) == 1 and name.isalnum():
            return self.chord(name) if self.writes_in() is False else self.chars(name)       # "l" on YouTube, "j" in Gmail: a page's own shortcut wants the key itself, and a letter alone is none
        self.stir()
        code = KEYS.get(name)
        if code is None:
            raise Stop(f"the key {name!r} cannot be pressed here")
        if code == 13:
            self.left = self.url, self.loading(), overlay.waiting(self.body)
        hwnd, scan = self.at["window_id"], u.MapVirtualKeyW(code, 0)
        wide = 1 << 24 if code in (33, 34, 35, 36, 37, 38, 39, 40, 46) else 0
        u.PostMessageW(hwnd, 0x100, code, 1 | scan << 16 | wide)       # the browser makes the letter of it by itself, as with a real key. One from here as well sent a form twice
        u.PostMessageW(hwnd, 0x101, code, 1 | scan << 16 | wide | 3 << 30)
        if code in (8, 9, 13, 27, 32):          # the letter of it goes to the end of the queue once the browser takes the key. What is typed next would stand in front of it: between two of these questions it takes one message at least
            for _ in range(self.behind + 4):
                time.sleep(.001)
                if not u.SendMessageTimeoutW(hwnd, 0, 0, 0, 2, 500, c.byref(c.c_size_t())):
                    break
            self.behind = 0

    def value_of(self, r):
        if r.get("is_password"):
            return ""
        try:
            if (now := knobs.says(self, r)) is not None:
                return now
            return written(r["el"]) if r.get("plain") else clean(r["el"].GetCurrentPropertyValue(VALUE))
        except comtypes.COMError:
            return ""

    def mark(self, r, had, again=False):
        """Select all that is in a box the cursor is in. Where names were filled in or emoji are pictures, Windows would select only a part of it."""
        if again:
            self.tap(*self.point(r))
            time.sleep(.06)
        if again or NAMED.search(had) or self.pictures(r):
            return self.chord("ctrl+a")
        r["el"].GetCurrentPattern(10014).QueryInterface(U.IUIAutomationTextPattern).DocumentRange.Select()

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
        self.tap(*self.reach(r))
        time.sleep(.06)
        text = lambda: " ".join(self.value_of(r).split())
        want, first, now = " ".join(flat.split()), text(), None
        if self.elsewhere(r):                   # the page moved the cursor on by itself: what is typed now would end up in another box
            return self.put(r, value)
        for pause in (.04, .25):                # some editors notice a selection only a moment later
            had = text()
            if had or self.pictures(r):         # a box with nothing but an emoji in it says that it is empty
                try:
                    self.mark(r, had, now == had)
                    time.sleep(pause)
                except (comtypes.COMError, ValueError, AttributeError):
                    return self.put(r, value)
            if flat:
                self.write(flat, many)
            elif had or self.pictures(r):
                self.key("backspace")
            now, since, end = None, 0, time.perf_counter() + 1 + len(flat) / 1000
            while time.perf_counter() < end:
                time.sleep(.03)
                seen = text()
                if seen == want or self.took(r, want, seen):
                    return
                if seen != now:
                    now, since = seen, time.perf_counter()
                elif time.perf_counter() - since > .3 and now != had:
                    break                       # it settled on something else
            if now == first and not had:
                break
        if now == first and not self.pictures(r):
            return self.put(r, value)
        if not want or want.casefold() not in now.casefold() or first and first.casefold() in now.casefold() and first.casefold() not in want.casefold():
            raise Stop(f"the box shows {now[:80]!r} instead of just what was typed")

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
            return bool(at) and (isinstance(at, dict) or at.CurrentControlType == 50004 or bool(at.GetCurrentPropertyValue(CANTYPE)) and at.CurrentControlType != 50030)
        except comtypes.COMError:
            return True                         # not known, so it is not held back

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
            if self.value_of(r).casefold() == value.casefold():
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
        self.chars(value)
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
        if hit is None:
            raise Stop(f"{value!r} is not one of the options")
        try:
            kids.GetElement(hit).GetCurrentPattern(10010).QueryInterface(U.IUIAutomationSelectionItemPattern).Select()
        except (comtypes.COMError, ValueError, AttributeError):
            raise Stop(f"{value!r} could not be chosen")

    @property
    def vivaldi(self):
        """It draws its own window, so it takes some things only the way a keyboard asks for them."""
        return bool(self.tabs) and str(getattr(self.tabs[0].get("el"), "CurrentClassName", "") or "").startswith("tab-wrapper")

    def travel(self, way):
        """Back, forward or reload, the way a keyboard's own buttons ask for it. Works in the background."""
        self.steady()
        self.stir()
        mark = lambda: (self.url, self.title, [r["id"] for r in self.body[:60]])      # an address alone can lag behind the page
        was, self.left = mark(), (self.url, self.loading(), overlay.waiting(self.body))
        if self.vivaldi:
            self.chord(dict(back="alt+left", forward="alt+right", reload="ctrl+r")[way])
        else:
            u.PostMessageW(self.at["window_id"], 0x319, self.at["window_id"], dict(back=1, forward=2, reload=3)[way] << 16)
        began = time.perf_counter()
        while time.perf_counter() < began + (2.5 if way != "reload" else .3) or way != "reload" and time.perf_counter() < began + 10 and self.coming():
            time.sleep(.04)
            try:
                self.steady()
            except Stop:
                continue
            if self.asks:
                raise Stop(f"the page asks something first: {self.asks[:160]!r}")
            if self.doc and mark() != was:
                return
        if way != "reload":
            raise Stop(f"there is no page to go {way} to")

    def visit(self, url):
        """Go to an address in the tab that is showing. True if it led to the very page he was on: then nothing on it will change any more."""
        bars = list(filter(None, [field(self.at["window_id"])]))
        if not bars:
            raise Stop("this window has no address bar")
        b, was = bars[0].CurrentBoundingRectangle, (self.url, self.title)
        if A_VIDEO.match(url):
            import deck
            deck.begun(self)
        self.tap((b.left + b.right) // 2, (b.top + b.bottom) // 2)
        time.sleep(.08)
        self.chord("ctrl+a")
        self.chars(url)
        time.sleep(.05)
        end, there = time.perf_counter() + 1, lambda: url.split("//")[-1] in (bars[0].GetCurrentPropertyValue(VALUE) or "")
        while not there() and time.perf_counter() < end:        # a busy PC needs a moment longer
            time.sleep(.02)
        if not there():
            self.key("escape")
            raise Stop("the address bar did not take the address")
        self.key("delete")                      # drop what the browser would like to add to it
        self.key("enter")
        began, came = time.perf_counter(), False
        while time.perf_counter() < began + 10 or time.perf_counter() < began + 25 and not self.quit() and self.loading():
            time.sleep(.05)
            try:
                self.steady()
            except Stop:
                continue
            if self.asks:
                raise Stop(f"the page asks something first: {self.asks[:160]!r}")
            if (self.url, self.title) != was and self.url.startswith("http"):
                return
            if self.url.startswith("chrome-error"):
                raise Stop("the page did not load")
            on = self.loading()
            came = came or on
            try:
                came = came or time.perf_counter() > began + 1.5 and not there()        # it came so fast that nobody saw it: the bar shows the page's own address again
            except comtypes.COMError:
                pass
            if came and not on and (self.url, self.title) == was and urlsplit(self.url).netloc == urlsplit(url if "//" in url else "//" + url).netloc:
                return True                     # it came, and it is the page he was on already: a search for it leads there again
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
        """A site can change its address at once and go on showing the old page for a second. Wait until what is on it has changed and stays."""
        end, last = time.perf_counter() + wait, None
        while time.perf_counter() < end:
            self.steady()
            now = self.links()
            if now and now != before and now == last:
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

    def seek(self, r, text):
        """Search with the page's own search box. Says whether it took the words; what came of it is for the caller to see."""
        spot = self.reach(r)
        want = " ".join(text.split()).casefold()

        def there():
            if " ".join(self.value_of(r).split()).casefold() == want:
                return True
            e = self.writes_in()                   # Wikipedia puts another box in the place of the one that was clicked
            try:
                return bool(e) and " ".join((e.GetCurrentPropertyValue(VALUE) or "").split()).casefold() == want
            except comtypes.COMError:
                return False
        for again in (True, False):             # a page that is still waking up can miss the first press, or put a new box there
            self.tap(*spot)
            end = time.perf_counter() + .6
            time.sleep(.07)
            while self.writes_in() is False and time.perf_counter() < end:
                time.sleep(.02)
            if self.writes_in() is False:          # never typed at the page itself: there every letter is a shortcut
                continue
            self.chord("ctrl+a")
            self.chars(text)
            end = time.perf_counter() + .8
            while not there():
                if time.perf_counter() > end:
                    break
                time.sleep(.02)
            else:
                break
        else:
            return False
        self.key("enter")
        return True

    def at_end(self, where):
        """Does the page itself say that this is its top or its bottom?"""
        try:
            p = self.doc and self.doc.GetCurrentPattern(10004)
            p = p and p.QueryInterface(U.IUIAutomationScrollPattern)
            return bool(p and p.CurrentVerticallyScrollable) and (p.CurrentVerticalScrollPercent < .01 if where in ("up", "top") else p.CurrentVerticalScrollPercent > 99.9)
        except (comtypes.COMError, AttributeError, ValueError):
            return False

    def scroll(self, where, row=None):
        """Scroll, and make sure something moved. With a row: the list that row is in."""
        still = self.read().canvas and self.glimpse() == self.glimpse()        # on a page that paints itself the picture tells, unless it moves anyway
        mark = lambda: ([(r["id"], r["at"][1]) for r in self.read().body], still and self.glimpse())
        before = mark()
        for last in (False, True):
            self.wheel(where, row)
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
        all_ = lambda rule, most: (lambda f: [f.GetElement(i) for i in range(min(f.Length, most))])(root.FindAll(4, rule))
        size = lambda e: (lambda b: max(0, b[2] - b[0]) * max(0, b[3] - b[1]))(self.inside(e))
        found = ([self.doc] if self.doc and self.doc.GetCurrentPropertyValue(SCROLLS) else []) + all_(a.scrolls, 40)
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
        p = part.GetCurrentPattern(10004)
        p = p and p.QueryInterface(U.IUIAutomationScrollPattern)
        return p if p and p.CurrentVerticallyScrollable and p.CurrentVerticalViewSize < 95 else None

    def find(self, what, check=lambda: None, wait=15, exact=False, test=None):
        """Bring into view what is further up or down in a list. Apps with long lists keep only the rows that can be seen, so it is looked for screen by
        screen: small lists first, because they hold the names, and the big one last. Gives the row, or nothing, and then every list is where it was.
        test: which of the names that have it in them can be meant."""
        want = " ".join(words.clean(what))

        def best(rows):
            """The row that is called that, or says it; and one that only resembles it."""
            rows = [r for r in rows if r["label"] and r["role"] != "Edit" and (not test or test(r["label"]))]
            hit = next((r for r in rows if r["role"] != "Text" and want in (reflex.label(r), reflex.lead(r))), None)
            said = [r for r in rows if f" {want} " in f" {' '.join(words.clean(r['label']))} "]
            return hit or None if exact else hit or next((r for r in said if r["role"] == "Text"), None), None if exact else next(iter(said), None)
        self.passed = []                        # buttons that came by meanwhile: the one that was meant may be called something else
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
        parts = sorted(parts[::-1], key=lambda p: not self.scroller(p)) + [big] * bool(big)     # those that scroll when asked are the fastest
        if exact and len(parts) > 1:
            parts.pop()                         # the talk itself, not a list of names
        for n, part in enumerate(parts):
            until = time.perf_counter() + (end - time.perf_counter()) / (1 if n == len(parts) - 1 else 2)        # one endless list may not use up all the time
            try:
                lift, like = Lift(self, part), None
                for way in (1, -1):
                    for rows in lift.screens(way, lambda: check() or time.perf_counter() > until, not exact):
                        hit, near = best(rows)
                        self.passed += [r["label"] for r in rows if r["role"] == "Button" and r["label"] and r["label"] not in here and r["label"] not in self.passed]
                        if hit:
                            return self.stands(lift, hit, way, best)
                        like = like or near and near["label"]
                    lift.back()
                if like and not close:                  # nothing is called exactly that, but this comes close
                    close = like
            except (comtypes.COMError, ValueError):
                if not u.IsWindow(w.HWND(self.at["window_id"])):
                    raise Stop("the window is gone")
                continue                                # that part went away meanwhile
        if isinstance(close, str):                      # further away: its full name finds it again
            return self.find(close, check, max(3, end - time.perf_counter()), test=test) if close != what else None
        return close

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

    def stands(self, lift, r, way, best):
        """The row was seen while its list was moving. Once that stands still, the row has to be in view."""
        for _ in range(6):
            lift.rest()
            now = next((x for x in lift.rows if x["label"] == r["label"]), None)
            if now:
                mid = (now["at"][1] + now["at"][3]) / 2
                if not lift.box[1] < mid < lift.box[3]:         # half cut off at the edge
                    lift.moved(lambda: lift.wheel((lift.box[1] + lift.box[3]) / 2 - mid))
                    continue
                hit, near = best([x for x in self.steady().body if x["at"][1] < mid < x["at"][3] and lift.box[0] <= x["at"][0] < lift.box[2]])
                return hit or near
            lift.turn(-way)
        return None

    def wheel(self, where, row=None):
        """Ask the page itself, or the biggest part of it that scrolls. It works the same behind other windows."""
        if where not in ("down", "up", "top", "bottom"):
            raise Stop("scroll up, down, top or bottom")
        self.stir()
        mid = row and ((row["at"][0] + row["at"][2]) // 2, (row["at"][1] + row["at"][3]) // 2)
        try:
            spots = [self.doc] if self.doc and self.doc.GetCurrentPropertyValue(SCROLLS) and not row else self.parts()
            if spots[:1] == [self.doc]:         # a page that as good as fits, and is at its end: what still scrolls is a list on it
                p = self.doc.GetCurrentPattern(10004).QueryInterface(U.IUIAutomationScrollPattern)
                if p.CurrentVerticalViewSize > 70 and (p.CurrentVerticalScrollPercent > 99.5 if where in ("down", "bottom") else p.CurrentVerticalScrollPercent < .5):
                    spots = [s for s in self.parts() if s is not self.doc]
            if row:                             # the smallest part around it
                spots = [s for s in spots for b in [s.CurrentBoundingRectangle] if b.left <= mid[0] <= b.right and b.top <= mid[1] <= b.bottom][::-1]
            for spot in spots[:1]:
                p = spot.GetCurrentPattern(10004).QueryInterface(U.IUIAutomationScrollPattern)
                now, seen = p.CurrentVerticalScrollPercent, p.CurrentVerticalViewSize
                page = 85 * seen / max(.5, 100 - seen)          # most of one screen, as a share of the whole way
                return p.SetScrollPercent(-1, dict(top=0, bottom=100, down=min(100, now + page), up=max(0, now - page))[where])
        except (comtypes.COMError, ValueError, AttributeError):
            pass
        box = self.doc.CurrentBoundingRectangle if self.doc else None
        if not box:
            raise Stop("there is nothing to scroll here")
        x, y = mid or native.free(self.at["window_id"], (box.left, box.top, box.right, box.bottom), .5)
        turns = dict(down=-6, up=6, bottom=-60, top=60)[where]
        for _ in range(abs(turns)):
            u.PostMessageW(self.at["window_id"], 0x20A, (120 if turns > 0 else -120) << 16 & 0xFFFFFFFF, (y & 0xFFFF) << 16 | x & 0xFFFF)
            time.sleep(.01)

    def settle(self, wait=None):
        """After a click the next page may still be on its way. Wait until two looks in a row agree."""
        began, last, same, known = time.perf_counter(), None, 0, Known.of(self.at["window_id"])
        while time.perf_counter() < began + (wait or self.settle_for) or time.perf_counter() < began + 10 and self.coming():
            time.sleep(.12)
            if same == 0 and last and len(self.body) > 1 and known.last and known.last[1] == changes.mark(self.at["window_id"]):
                same = 1                        # nothing was announced, so of the two more looks only the last one is a real one
                continue
            try:
                self.read()
            except Private:
                break
            except Stop:
                continue
            now = (self.url, self.title, len(self.body))
            same = same + 1 if now == last and (len(self.body) > 1 or self.canvas) and not self.coming() else 0
            if same >= 2:
                break
            last = now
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

"""Browsers and the many apps built like one (Discord, ChatGPT, VS Code and so on).

The driver walks a page piece by piece and gives up after a second, so on a long
page it never reached the tabs. Here Windows is asked once, for the tabs and for
what is visible, and answers in 50 to 350 ms however long the page is.

Clicks and typing are posted to the window itself. It stays in the background:
the keyboard, the pointer and the window in front are left alone.
"""
import ctypes as c
import json
import re
import sys
import threading
import time

sys.coinit_flags = 0        # one shared COM apartment, so any thread may use what another one found
import comtypes                                                         # noqa: E402
import comtypes.client                                                  # noqa: E402

import checks                                                           # noqa: E402
import native                                                           # noqa: E402
import pc
from pilot import NO_NAMES, PRESSED, Stop, Window, fit, nameless, room, WRITTEN                                         # noqa: E402
from native import u, w                                                 # noqa: E402

comtypes.client.GetModule("UIAutomationCore.dll")
from comtypes.gen import UIAutomationClient as U                        # noqa: E402

ROLES = {50000: "Button", 50002: "CheckBox", 50003: "ComboBox", 50004: "Edit", 50005: "Hyperlink", 50006: "Image", 50007: "ListItem",
         50011: "MenuItem", 50013: "RadioButton", 50015: "Slider", 50016: "Spinner", 50019: "TabItem", 50020: "Text", 50024: "TreeItem",
         50026: "Group", 50029: "DataItem", 50031: "SplitButton"}
WRAP = {"ListItem", "Group", "DataItem", "TreeItem"}                    # often just boxes around the real controls
RUNTIME, RECT, KIND, NAME, FOCUS, ENABLED, AUTO, PASSWORD, OFF, VALUE, PICKED, TOGGLE = \
    30000, 30001, 30003, 30005, 30008, 30010, 30011, 30019, 30022, 30045, 30079, 30086
SCROLLS = 30058
CANSELECT, CANINVOKE, CANTYPE, CANFOCUS = 30036, 30031, 30149, 30009
WANTED = (RUNTIME, RECT, KIND, NAME, FOCUS, ENABLED, AUTO, PASSWORD, VALUE, PICKED, TOGGLE, CANSELECT, CANINVOKE, CANTYPE, CANFOCUS)
MODERN = "Chrome_WidgetWin_"
PIECE = 60                              # characters typed before looking whether he said stop
THIN = 6                                # fewer things than this on a web page: probably not described yet
KEYS = dict(enter=13, tab=9, escape=27, esc=27, space=32, backspace=8, delete=46, up=38, down=40, left=37, right=39,
            pageup=33, pagedown=34, home=36, end=35, f5=116, f11=122)
u.PostMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
u.ScreenToClient.argtypes = [w.HWND, c.POINTER(w.POINT)]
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
            _client.scrolls = a.CreateAndCondition(a.CreatePropertyCondition(SCROLLS, True), a.CreatePropertyCondition(OFF, False))
            _client.document = a.CreatePropertyCondition(KIND, 50030)
            _client.tab = a.CreatePropertyCondition(KIND, 50019)
            _client.option = a.CreatePropertyCondition(KIND, 50007)
            _client.edit = a.CreatePropertyCondition(KIND, 50004)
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


class Known:
    """What stays true for one window between reads: the number of each control, and where its tabs are."""
    windows = {}

    def __init__(self):
        self.ids, self.next, self.strip, self.looked, self.woken, self.layers = {}, 1, None, False, False, False
        self.frame = None                       # how big the window was when its tabs were looked for: a full screen video hides them
        self.thin, self.busy, self.counting = None, threading.RLock(), threading.Lock()      # a page that really has next to nothing on it; one reader at a time

    @classmethod
    def of(cls, window_id):
        return cls.windows.setdefault(window_id, cls())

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
        return clean(el.GetCurrentPattern(10014).QueryInterface(U.IUIAutomationTextPattern).DocumentRange.GetText(100_000))
    except (comtypes.COMError, ValueError, AttributeError):
        return ""


def types(el):
    """Can one type into it, or only choose?"""
    try:
        return bool(el.GetCurrentPattern(10014) or el.GetCurrentPattern(10032))
    except comtypes.COMError:
        return True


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
        r = e.CachedBoundingRectangle
        get = e.GetCachedPropertyValue
        role = ROLES.get(e.CachedControlType, "Text")
        plain = bool(get(CANTYPE)) and bool(get(CANFOCUS)) and e.CachedControlType != 50020 and role not in ("Edit", "ComboBox", "Spinner")
        out.append(dict(id=known.number(tuple(get(RUNTIME) or ())), role="Edit" if plain else role, label=(e.CachedName or "").strip(),
                        value=written(e) if plain else clean(get(VALUE)), plain=plain, enabled=bool(e.CachedIsEnabled), is_password=bool(get(PASSWORD)), focused=bool(get(FOCUS)),
                        selected=bool(get(PICKED)) if get(CANSELECT) else (get(TOGGLE) == 1 if get(TOGGLE) in (0, 1) else None),
                        hint=e.CachedAutomationId or "", at=(r.left, r.top, r.right, r.bottom), web=web, el=e))
    return out


def tab_name(name):
    """Chrome writes what a tab is doing behind its title: "Song - YouTube - Audio playing"."""
    while (cut := re.sub(r" [-\u2013] (?:(?:High m|M)emory usage(?: - .*)?|Audio (?:playing|muted)|(?:Camera|Microphone|Camera and microphone|Screen|Tab)[\w ]* (?:recording|sharing|shared)|"
                         r"Pinned|Part of (?:unnamed )?(?:group|tab group).*|(?:Bluetooth|USB|HID|Serial) \w+ connected|Picture-in-picture\w*)$", "", name)) != name:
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


def makes_sound(name):
    return " - Audio playing" in name


def tabs(window_id):
    """The open tabs of a browser window, in order. Fast after the first time."""
    a, known, box = client(), Known.of(window_id), w.RECT()
    u.GetWindowRect(w.HWND(window_id), c.byref(box))
    frame = (box.left, box.top, box.right, box.bottom)
    if known.strip is None and known.frame != frame:
        known.looked = False
    try:
        if known.strip is None and not known.looked:
            root = a.ElementFromHandle(window_id)
            first = root.FindFirst(4, a.tab)
            walker, up = a.ControlViewWalker, first
            while up:                       # tabs drawn by the page itself do not count
                if up.CurrentControlType == 50030:
                    first = None
                    break
                up = walker.GetParentElement(up)
                if not up or a.CompareElements(up, root):
                    break
            if not first and native.kind(window_id) == MODERN + "1":
                found = root.FindAll(4, a.tab)
                for i in range(found.Length - 1, -1, -1):
                    if "Tab" in (found.GetElement(i).CurrentClassName or ""):
                        first = found.GetElement(i)
                        break
            known.looked, known.frame = True, frame
            if first:
                known.strip = walker.GetParentElement(first)
        if known.strip is None:
            return []
        found = rows_of(known.strip.FindAllBuildCache(4, a.tab, a.wanted), known, False)
    except comtypes.COMError:
        known.strip, known.looked = None, False
        return []
    for t in found:
        t["label"] = tab_name(t["label"])
    return found


class Page(Window):
    """Same as a Window for the brain: rows with ids. Only what is visible on the page is listed."""
    settle_for = 2.5
    url, title, body, tabs, doc = "", "", (), (), None              # until it has been read
    go_on = staticmethod(lambda: None)                              # asked between two pieces of typing and while waiting: it raises if he said stop, see pilot.heeding

    def read(self):
        """Right after a tab is switched to, a browser says the page is empty for up to a few seconds, until it has described it.
        Taking that for an answer once made TerpPilot open X in a new tab instead of pressing Home."""
        known = Known.of(self.at["window_id"])
        with known.busy:
            self.steady()
            end = time.perf_counter() + 3
            while self.tabs and (not self.doc or len(self.body) < THIN) and known.thin != (self.title, self.url) and native.kind(self.at["window_id"]) == MODERN + "1":
                if time.perf_counter() > end or not u.IsWindow(w.HWND(self.at["window_id"])):
                    known.thin = (self.title, self.url)
                    break
                time.sleep(.07)
                self.steady()
        return self

    def filled(self, wait=1.6):
        """Wait until a page that is still coming up stops growing, then give what is on it."""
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
        self.title, self.tabs = tab_name(name.value), tabs(self.at["window_id"])
        return self

    def steady(self):
        """A page can change while it is being read; then the answer is thrown away and it is asked again."""
        for left in (3, 2, 1, 0):
            try:
                return self.once()
            except Stop:
                if not left or not u.IsWindow(w.HWND(self.at["window_id"])):
                    raise
                time.sleep(.06)

    def cursor(self):
        """The control the keyboard would go to in this window, or nothing."""
        return next((r for r in self.body if r["focused"]), None)

    def once(self):
        a, hwnd = client(), self.at["window_id"]
        known = self.known_page = Known.of(hwnd)
        try:
            root = a.ElementFromHandle(hwnd)
            self.title = tab_name(root.CurrentName or "")
            self.doc = root.FindFirst(4, a.document)
            if not self.doc and not known.woken:            # some apps only describe themselves once something asks the old way
                known.woken = True
                if wake(hwnd):
                    end = time.perf_counter() + 1.5
                    while not self.doc and time.perf_counter() < end:
                        time.sleep(.08)
                        self.doc = root.FindFirst(4, a.document)
            self.tabs = tabs(hwnd)
            look = lambda doc: rows_of(doc.FindAllBuildCache(4, a.visible, a.wanted), known, True)
            body = look(self.doc) if self.doc and not known.layers else []
            if self.doc and len(body) < 2:                  # some apps stack several pages, and the first can be an empty one
                docs = root.FindAll(4, a.document)
                area = lambda d: (lambda b: (b.right - b.left) * (b.bottom - b.top))(d.CurrentBoundingRectangle)
                for doc in sorted([docs.GetElement(i) for i in range(min(docs.Length, 12))], key=area, reverse=True):
                    rows = look(doc)
                    if len(rows) > len(body):
                        self.doc, body, known.layers = doc, rows, docs.Length > 1
                    if len(body) > 20:
                        break
            self.url = (self.doc.GetCurrentPropertyValue(VALUE) or "") if self.doc else ""
            if not self.doc:
                body = rows_of(root.FindAllBuildCache(4, a.visible, a.wanted), known, False)
        except comtypes.COMError as e:
            raise Stop(f"cannot read the window ({e.hresult & 0xFFFFFFFF:#x})")
        self.app = getattr(self, "app", "") or ""
        self.body = tidy(body)
        self.rows = {r["id"]: r for r in self.tabs + [r for r in self.body if r["role"] != "Text"]}
        self.options = self.choices()
        self.labels = [r["label"] for r in self.body if r["role"] == "Text"]
        self.text = "\n".join([self.title, self.url] + [t["label"] for t in self.tabs] +
                              [r["label"] + "\n" + str(r["value"]) for r in self.body] + self.labels)
        self.snapshot, self.blind = True, len(self.body) < 2 and not self.tabs
        if self.blind and self.eyes:
            self.see()
        return self

    def choices(self):
        found, a = {}, client()
        for r in [r for r in self.body if r["role"] == "ComboBox"][:8]:
            try:
                kids = r["el"].FindAllBuildCache(4, a.option, a.wanted)
                names = [kids.GetElement(i).CachedName for i in range(min(kids.Length, 60))]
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
        down = depth(self.doc) if self.doc else None
        lines.append("Visible part, top to bottom" + (" (the page goes on below, find looks there too):" if down is not None and down < 99 else ":"))
        body, words, twins, most = [], [], checks.which(self), room(self.rows)
        for r in self.body + [dict(role="end")]:
            if r["role"] == "Text":
                words.append(r["label"])
                continue
            if words:
                body.append(q(" ".join(words), 600))
                words = []
            if r["role"] == "end" or r.get("is_password"):
                continue
            line = f"[{r['id']}] {r['role'].lower()} {'(no name)' if nameless(r) and r['role'] in PRESSED else q(r['label'] or '')}"
            if not r["label"] and r["hint"]:
                line += f" (called {q(r['hint'], 40)})"
            if r["id"] in twins:
                line += f" ({twins[r['id']]})"
            if r["value"] and r["role"] not in ("Hyperlink", "Image", "ListItem"):
                long = r["role"] in WRITTEN and len(str(r["value"])) > most
                line += f" = {q(str(r['value']), most if r['role'] in WRITTEN else 300)}" + (f" (only the first {most} of {len(str(r['value']))} characters are shown)" if long else "")
            if r["selected"] is not None:
                line += " (on)" if r["selected"] else " (off)" if r["role"] in ("CheckBox", "RadioButton", "Button") else ""
            if r["focused"]:
                line += " (cursor here)"
            if not r["enabled"]:
                line += " (disabled)"
            if r["id"] in self.options:
                line += " options " + json.dumps(self.options[r["id"]], ensure_ascii=False)[:900]
            elif r["role"] == "ComboBox" and r.get("web") and not types(r["el"]):
                line += " (closed: set chooses an entry, and tells you all of them if yours is not there)"
            body.append(line)
        listed = fit(body, 30000, self.want, "lines")
        self.left_out = len(body) - sum(x[:1] != "(" for x in listed)
        return "\n".join(lines + listed) + (NO_NAMES if self.points() else "")

    def signature(self, step):
        """What a yes covers here: this page, this control, and what has been typed. Not the video playing next to it."""
        r = self.rows.get(step.get("id")) or {}
        return json.dumps([self.url, r.get("label"), r.get("role"), [(x["label"], x["value"]) for x in self.body if x["role"] == "Edit"]])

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
        return (box.left + box.right) // 2, (box.top + box.bottom) // 2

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
        if not x:
            raise Stop("this tab has no close button")
        r = x.CurrentBoundingRectangle
        if r.right > r.left:                    # a plain click; asking through accessibility would pull the window to the front
            self.tap((r.left + r.right) // 2, (r.top + r.bottom) // 2)
        else:
            x.GetCurrentPattern(10000).QueryInterface(U.IUIAutomationInvokePattern).Invoke()
        end = time.perf_counter() + 2
        while time.perf_counter() < end:
            time.sleep(.05)
            if now["id"] not in [t["id"] for t in tabs(self.at["window_id"])]:
                return
        raise Stop("the tab is still open; the page may be asking something first")

    def tap(self, x, y):
        hwnd, p = self.at["window_id"], w.POINT(x, y)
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
            time.sleep(.012)

    def hover(self, x=None, y=None):
        """Point at the upper middle of the page, where a video is, so that it shows its buttons. His own mouse stays where it is."""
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
                spot = self.point(b)
                self.hover(*spot)
                self.tap(*spot)
                end = time.perf_counter() + 1
                while (b := button()) and silent(b) != off and time.perf_counter() < end:
                    time.sleep(.05)
            if not b or silent(b) != off:
                raise Stop("the video's sound did not change")
        if act in ("mute", "unmute"):
            return switch(act == "mute")
        q = slider.GetCurrentPattern(10003).QueryInterface(U.IUIAutomationRangeValuePattern)
        low, high = q.CurrentMinimum, q.CurrentMaximum
        now = lambda: 100 * (q.CurrentValue - low) / ((high - low) or 1)
        was = now()
        want = max(0, min(100, was + 10 if act == "louder" else was - 10 if act == "quieter" else float(to)))

        def settled(old, wait):
            end = time.perf_counter() + wait
            while abs(now() - old) < .5 and time.perf_counter() < end:
                time.sleep(.02)
            time.sleep(.04)
            return now()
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
            b = r["el"].CurrentBoundingRectangle
            if b.right - b.left > 24 and not u.IsIconic(w.HWND(self.at["window_id"])) and not r["el"].CurrentIsOffscreen:
                return self.tap((b.left + b.right) // 2 - 8, (b.top + b.bottom) // 2)      # left of its close button
            p = r["el"].GetCurrentPattern(10010)
            if p:
                p.QueryInterface(U.IUIAutomationSelectionItemPattern).Select()
                return
        self.tap(*self.point(r))

    def chord(self, keys):
        """A key with ctrl, shift or alt held, for this window only: the user's own keyboard never sees it."""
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
            if code == 13 and held == [16]:
                u.SendMessageTimeoutW(hwnd, 0x102, 13, 1 | scan << 16, 2, 800, c.byref(out))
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

    def write(self, text, many, box=None):
        """Type. A new line is shift+enter where the box has lines, because a bare enter sends in many chats; elsewhere it is a space.
        box: where it goes, so that no more is on its way than "stop" can still hold back."""
        parts = text.replace("\r", "").split("\n")
        if not many:
            return self.pour(" ".join(parts), box)
        for n, part in enumerate(parts):
            if n:
                time.sleep(.05)
                self.chord("shift+enter")
                time.sleep(.03)
            self.pour(part, box)

    def pour(self, text, box=None):
        """Long text goes in piece by piece. All of it at once lies in the window's queue, and then no "stop" can reach it any more."""
        for at in range(0, len(text), PIECE):
            self.go_on()
            was = self.value_of(box) if box and len(text) > PIECE else None
            self.chars(text[at:at + PIECE])
            if was is None or at + PIECE >= len(text):
                continue
            end = time.perf_counter() + .25
            while self.value_of(box) == was:        # the next piece once this one shows
                if time.perf_counter() > end:
                    box = None                      # this box does not say, or not in time: go on without asking
                    break
                time.sleep(.01)

    def add(self, r, value):
        """Type after what is already in the box."""
        had = self.value_of(r)
        self.tap(*self.point(r))
        time.sleep(.06)
        if had:
            self.chord("ctrl+end")
            time.sleep(.15)
            value = ("" if had[-1:].isspace() or value[:1] in "\n ,.;:!?" else "\n" if self.lines(r) else " ") + value
        self.write(value, self.lines(r), r)
        want, end = " ".join(value.split()), time.perf_counter() + 1.2 + len(value) / 1000
        while time.perf_counter() < end:
            time.sleep(.03)
            now = " ".join(self.value_of(r).split())
            if want.casefold() in now.casefold() and len(now) >= len(" ".join(had.split())):
                return
        raise Stop(f"the box shows {now[-80:]!r} at its end, not what was typed")

    def chars(self, text):
        hwnd, raw = self.at["window_id"], text.encode("utf-16-le")
        for i in range(0, len(raw), 2):
            u.PostMessageW(hwnd, 0x102, raw[i] | raw[i + 1] << 8, 1)
            if i % 64 == 62:
                time.sleep(.004)

    def key(self, name):
        name = name.casefold().replace(" ", "").replace("arrow", "")
        if len(name) == 1 and name.isalnum():
            return self.chars(name)
        code = KEYS.get(name)
        if code is None:
            raise Stop(f"the key {name!r} cannot be pressed here")
        hwnd, scan = self.at["window_id"], u.MapVirtualKeyW(code, 0)
        wide = 1 << 24 if code in (33, 34, 35, 36, 37, 38, 39, 40, 46) else 0
        u.PostMessageW(hwnd, 0x100, code, 1 | scan << 16 | wide)       # the browser makes the letter of it itself; sending that too pressed enter twice
        u.PostMessageW(hwnd, 0x101, code, 1 | scan << 16 | wide | 3 << 30)

    def value_of(self, r):
        try:
            return written(r["el"]) if r.get("plain") else clean(r["el"].GetCurrentPropertyValue(VALUE))
        except comtypes.COMError:
            return ""

    def set(self, r, value):
        """Type into a box the way a person would, so the page notices. Replaces what was there."""
        if r["id"] in self.options or r["role"] == "ComboBox" and not types(r["el"]):
            return self.choose(r, value)
        if r["role"] not in ("Edit", "ComboBox", "Spinner", "Slider"):
            raise Stop(f"{r['label']!r} is not something you can type into")
        flat, many = value, "\n" in value and self.lines(r)
        if r["role"] == "Slider":
            return self.put(r, value)
        self.tap(*self.point(r))
        time.sleep(.06)
        text = lambda: " ".join(self.value_of(r).split())
        want, first = " ".join(flat.split()), text()
        for pause in (.04, .25):                # some editors notice a selection only a moment later
            had = text()
            if had:
                try:
                    r["el"].GetCurrentPattern(10014).QueryInterface(U.IUIAutomationTextPattern).DocumentRange.Select()
                    time.sleep(pause)
                except (comtypes.COMError, ValueError, AttributeError):
                    return self.put(r, value)
            if flat:
                self.write(flat, many, r)
            elif had:
                self.key("backspace")
            now, since, end = None, 0, time.perf_counter() + 1 + len(flat) / 1000
            while time.perf_counter() < end:
                time.sleep(.03)
                seen = text()
                if seen == want:
                    return
                if seen != now:
                    now, since = seen, time.perf_counter()
                elif time.perf_counter() - since > .3 and now != had:
                    break                       # it settled on something else
            if now == first and not had:
                break
        if now == first:
            return self.put(r, value)
        if not want or want.casefold() not in now.casefold() or first and first.casefold() in now.casefold() and first.casefold() not in want.casefold():
            raise Stop(f"the box shows {now[:80]!r} instead of just what was typed")

    def put(self, r, value):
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

    def choose(self, r, value):
        """One entry of a drop-down. A closed one shows no entries, so it is opened first. What the box says afterwards decides whether it worked."""
        flat = lambda t: " ".join(str(t or "").split()).casefold()
        shows = lambda: flat(self.value_of(r) or (self.read().rows.get(r["id"]) or {}).get("label"))
        a, was, known, fold, own = client(), shows(), {x["id"] for x in self.body if x["role"] == "ListItem"}, None, True
        def entries():
            """(name, what to press, is it one of the browser's own)"""
            kids = r["el"].FindAllBuildCache(4, a.option, a.wanted)
            own = [(e.CachedName, e, True, bool(e.CachedIsEnabled)) for e in map(kids.GetElement, range(kids.Length))]
            return own or [(x["label"], x, False, x["enabled"]) for x in self.read().body if x["role"] == "ListItem" and x["id"] not in known]
        try:
            found = entries()
            if not found:
                p = r["el"].GetCurrentPattern(10005)
                fold = p and p.QueryInterface(U.IUIAutomationExpandCollapsePattern)
                if not fold:
                    raise Stop(f"{r['label']!r} shows no entries and cannot be opened")
                fold.Expand()
                end, before = time.perf_counter() + 2, None
                while time.perf_counter() < end:
                    time.sleep(.08)
                    self.go_on()
                    found = entries()
                    if found and len(found) == before:      # it is not still being filled
                        break
                    before = len(found)
            hits = [x for x in found if flat(x[0]) == flat(value)]
            if len(hits) != 1 or not hits[0][3]:
                names = "; ".join(repr(x[0]) for x in found[:60])
                raise Stop(f"{value!r} is there {len(hits)} times, so nothing was chosen" if len(hits) > 1 else f"{value!r} cannot be chosen now, it is greyed out" if hits else
                           f"{value!r} is not one of the options" + (f". They are: {names}" if names else ", and none are shown"))
            name, it, own, _ = hits[0]
            if own:
                it.GetCurrentPattern(10010).QueryInterface(U.IUIAutomationSelectionItemPattern).Select()
            else:
                self.tap(*self.point(it))
        except (comtypes.COMError, ValueError, AttributeError):
            raise Stop(f"{value!r} could not be chosen")
        finally:
            try:
                end = time.perf_counter() + .5          # a list that the page made itself closes a moment after the press
                while fold and fold.CurrentExpandCollapseState == 1:
                    if own or time.perf_counter() > end:
                        fold.Collapse()
                        break
                    time.sleep(.05)
            except comtypes.COMError:
                pass
        end = time.perf_counter() + 1.5
        while True:
            now = shows()
            if now == flat(name) or now != was and flat(name) in now or now.endswith(": " + flat(name)):
                return
            if time.perf_counter() > end:
                raise Stop(f"{name!r} was pressed in the list, but the box shows {now[:80]!r}")
            time.sleep(.06)

    def travel(self, way):
        """Back, forward or reload, the way a keyboard's own buttons ask for it. Works in the background."""
        self.steady()
        mark = lambda: (self.url, self.title, [r["id"] for r in self.body[:60]])      # an address alone can lag behind the page
        was = mark()
        u.PostMessageW(self.at["window_id"], 0x319, self.at["window_id"], dict(back=1, forward=2, reload=3)[way] << 16)
        end = time.perf_counter() + (2.5 if way != "reload" else .3)
        while time.perf_counter() < end:
            time.sleep(.04)
            try:
                self.steady()
            except Stop:
                continue
            if mark() != was:
                return
        if way != "reload":
            raise Stop(f"there is no page to go {way} to")

    def visit(self, url):
        """Go to an address in the tab that is showing."""
        a = client()
        bars = [e for e in (lambda f: [f.GetElement(i) for i in range(f.Length)])(a.ElementFromHandle(self.at["window_id"]).FindAll(4, a.edit)) if "Omnibox" in (e.CurrentClassName or "")]
        if not bars:
            raise Stop("this window has no address bar")
        b, was = bars[0].CurrentBoundingRectangle, (self.url, self.title)
        self.tap((b.left + b.right) // 2, (b.top + b.bottom) // 2)
        time.sleep(.08)
        self.chord("ctrl+a")
        self.chars(url)
        time.sleep(.05)
        if url.split("//")[-1] not in (bars[0].GetCurrentPropertyValue(VALUE) or ""):
            self.key("escape")
            raise Stop("the address bar did not take the address")
        self.key("delete")                      # drop what the browser would like to add to it
        self.key("enter")
        end = time.perf_counter() + 10
        while time.perf_counter() < end:
            self.go_on()
            time.sleep(.05)
            try:
                self.steady()
            except Stop:
                continue
            if (self.url, self.title) != was and self.url.startswith("http"):
                return
            if self.url.startswith("chrome-error"):
                raise Stop("the page did not load")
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
        """Is a list that popped up, such as search suggestions, lying over this spot? The row that a button is in comes before it, so what comes later and is around it lies over it."""
        a, later = r["at"], False
        for o in self.body:
            b, later = o["at"], later or o["id"] == r["id"]
            if o["role"] in ("ListItem", "MenuItem") and o["id"] != r["id"] and b[0] <= x <= b[2] and b[1] <= y <= b[3] and \
                    not (not later and a[0] >= b[0] - 4 and a[1] >= b[1] - 4 and a[2] <= b[2] + 4 and a[3] <= b[3] + 4):
                return True
        return self.over(r, x, y) is not None

    def over(self, r, x, y):
        """What lies over a control at this spot, such as a dialog or a banner: its words, or nothing when the control is free. The page itself is asked,
        so the window need not be in front. When it cannot say, the control counts as free, as it did before this was asked."""
        kid = u.FindWindowExW(w.HWND(self.at["window_id"]), None, "Chrome_RenderWidgetHostHWND", None)
        if not kid or not r.get("web"):
            return None
        near = lambda a, b: all(abs(p - q) <= 3 for p, q in zip(a, b))
        inside = lambda a, b: a[0] >= b[0] - 3 and a[1] >= b[1] - 3 and a[2] <= b[2] + 3 and a[3] <= b[3] + 3
        def lies(a):
            left, top, wide, high = a.accLocation(0)
            return left, top, left + wide, top + high
        try:
            b = r["el"].CurrentBoundingRectangle
            mine, root = (b.left, b.top, b.right, b.bottom), c.POINTER(U.IAccessible)()
            c.oledll.oleacc.AccessibleObjectFromWindow(w.HWND(kid), c.c_ulong(0xFFFFFFFC), c.byref(U.IAccessible._iid_), c.byref(root))
            root.accHitTest(x, y)           # the first answer can be from memory; the second one is looked up
            time.sleep(.02)
            hit = root.accHitTest(x, y)
            if not hasattr(hit, "accName"):
                return None
            there, up = lies(hit), hit
            if inside(there, mine):
                return None
            for _ in range(6):              # something small in it can stick out
                up = up.accParent
                if not hasattr(up, "accName"):
                    break
                if near(lies(up), mine):
                    return None
            walker, el = client().RawViewWalker, r["el"]
            for _ in range(12):             # what it lies in does not lie over it
                el = walker.GetParentElement(el)
                if not el:
                    break
                b = el.CurrentBoundingRectangle
                if near((b.left, b.top, b.right, b.bottom), there):
                    return None
            return (hit.accName(0) or "").strip()
        except (comtypes.COMError, OSError, AttributeError, TypeError, ValueError):
            return None

    def find(self, text):
        """Scroll to the control or words that say this, however far down they are. Gives what they say."""
        words = " ".join(str(text).split())
        if not self.doc or not words:
            raise Stop("nothing can be looked for in this window")
        whole = re.compile(r"(?<!\w)" + re.escape(words) + r"(?!\w)", re.I)         # "part 61" is not "part 612"
        try:
            found = self.doc.FindAll(4, client().CreatePropertyConditionEx(30005, words, 3))
            hits = [e for e in (found.GetElement(i) for i in range(min(found.Length, 400))) if whole.search(e.CurrentName or "")]
            hits.sort(key=lambda e: (ROLES.get(e.CurrentControlType, "Text") == "Text", len(e.CurrentName)))
            for e in hits[:5]:
                p = e.GetCurrentPattern(10017)
                if p:
                    p.QueryInterface(U.IUIAutomationScrollItemPattern).ScrollIntoView()
                    time.sleep(.2)
                    self.read()
                    if not e.CurrentIsOffscreen:
                        return e.CurrentName.strip()
        except comtypes.COMError:
            pass
        raise Stop(f"{words!r} is nowhere on this page, not further down either. It may be worded differently")

    def seek(self, r, text):
        """Search with the page's own search box. Says whether it took the words; what came of it is for the caller to see."""
        self.tap(*self.point(r))
        time.sleep(.07)
        self.chord("ctrl+a")
        self.chars(text)
        end = time.perf_counter() + 1
        while " ".join(self.value_of(r).split()).casefold() != text.casefold():
            if time.perf_counter() > end:
                return False
            time.sleep(.02)
        self.key("enter")
        return True

    def scroll(self, where):
        """Scroll, and make sure something moved."""
        mark = lambda: [(r["id"], r["at"][1]) for r in self.read().body[:80]]
        before = mark()
        for last in (False, True):
            self.wheel(where)
            end = time.perf_counter() + .6
            while time.perf_counter() < end:
                time.sleep(.06)
                if mark() != before:
                    return
            if not last:                        # a page that is still loading misses the first turn
                self.settle(3)
                before = mark()
        raise Stop("it does not scroll any further that way")

    def wheel(self, where):
        """Ask the page itself, or the biggest part of it that scrolls. It works the same behind other windows."""
        if where not in ("down", "up", "top", "bottom"):
            raise Stop("scroll up, down, top or bottom")
        size = lambda e: (lambda b: (b.right - b.left) * (b.bottom - b.top))(e.CurrentBoundingRectangle)
        try:
            spots = [self.doc] if self.doc and self.doc.GetCurrentPropertyValue(SCROLLS) else []
            if not spots:
                found = (self.doc or client().ElementFromHandle(self.at["window_id"])).FindAll(4, client().scrolls)
                spots = sorted([found.GetElement(i) for i in range(min(found.Length, 40))], key=size, reverse=True)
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
        x, y = (box.left + box.right) // 2, (box.top + box.bottom) // 2
        turns = dict(down=-6, up=6, bottom=-60, top=60)[where]
        for _ in range(abs(turns)):
            u.PostMessageW(self.at["window_id"], 0x20A, (120 if turns > 0 else -120) << 16 & 0xFFFFFFFF, (y & 0xFFFF) << 16 | x & 0xFFFF)
            time.sleep(.01)

    def settle(self, wait=None):
        """After a click the next page may still be on its way. Wait until two looks in a row agree."""
        end, last, same = time.perf_counter() + (wait or self.settle_for), None, 0
        while time.perf_counter() < end:
            self.go_on()
            time.sleep(.12)
            try:
                self.read()
            except Stop:
                continue
            now = (self.url, self.title, len(self.body))
            same = same + 1 if now == last and len(self.body) > 1 else 0
            if same >= 2:
                break
            last = now
        return self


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

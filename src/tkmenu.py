"""Tk's owner-drawn Windows menus. A click may reveal choices; only a new, exact menu step can take one."""
import ctypes as c
import io
import time
import unicodedata
from ctypes import wintypes as w
from typing import NamedTuple

import chords
import gaming
import knobs
import native
import tk
from native import u


CHANGED = "the menu changed, so I left it alone"
UNCLEAR = "that opens a menu I cannot read reliably, so I left the choice to you"
GONE = "the menu is no longer the one I read; look again before choosing"
for f, args, result in (
    (u.GetMenuItemRect, [w.HWND, w.HMENU, w.UINT, c.POINTER(w.RECT)], w.BOOL),
    (u.GetWindowDpiAwarenessContext, [w.HWND], w.HANDLE),
    (u.SetThreadDpiAwarenessContext, [w.HANDLE], w.HANDLE),
):
    f.argtypes, f.restype = args, result


class Unconfirmed(Exception):
    """Enter was sent. Never have a planner repair repeat an uncertain choice."""


class Offer(NamedTuple):
    opener: tuple
    items: tuple
    expires: float

    def bind(self, step, window):
        """The model's menu path names the opener and the leaf. Only the bound row can reopen it."""
        key, title, hwnd, pid = self.opener[:4]
        path = step.get("path")
        if (window.at["window_id"] != hwnd or window.at["pid"] != pid or
                step.get("id", key) != key or not isinstance(path, list) or len(path) != 2
                or not all(isinstance(x, str) for x in path) or title.casefold() != path[0].casefold()):
            raise ValueError(GONE)
        i = self.choose(window.rows.get(key), path[1:])
        return dict(step, id=key, path=[self.items[i][0]])

    def choose(self, row, path):
        if not row or (row.get("id"), row.get("label")) != self.opener[:2] or time.monotonic() > self.expires:
            raise ValueError(GONE)
        if len(path) != 1:
            raise ValueError("choose exactly one item from the menu I read")
        for i, (name, enabled, *_) in enumerate(self.items):
            if name and name.casefold() == path[0].casefold():
                if not enabled:
                    raise ValueError("that menu item is disabled")
                return i
        raise ValueError("that exact name was not in the menu I read")


def thread(hwnd):
    return u.GetWindowThreadProcessId(hwnd, None)


def gui(tid):
    info = chords.Focus()
    info.size = c.sizeof(info)
    if not tid or not u.GetGUIThreadInfo(tid, c.byref(info)):
        raise ValueError(CHANGED)
    return info


def read(h, m, entries, eyes):
    """Match a complete OCR line to each native command rectangle, even in a DPI-virtualized app."""
    from PIL import Image
    import strokes

    # GetMenuItemRect reports the program's own coordinates. PrintWindow
    # and GetWindowRect must agree with them, including at 150% scale.
    old = u.SetThreadDpiAwarenessContext(u.GetWindowDpiAwarenessContext(h))
    if not old:
        raise ValueError(UNCLEAR)
    try:
        boxes = []
        for i in range(len(entries)):
            r = w.RECT()
            if not u.GetMenuItemRect(None, m, i, c.byref(r)):
                raise ValueError(UNCLEAR)
            boxes.append((r.left, r.top, r.right, r.bottom))
        left, top, right, bottom = knobs.rect(h)
        if not (0 < right - left <= 1000 and 0 < bottom - top <= 1000):
            raise ValueError(UNCLEAR)
        for delay in (0, .04, .06, .08, .10):
            if delay:
                time.sleep(delay)
            if knobs.send(h, 0x1E1) != m or knobs.rect(h) != (left, top, right, bottom):
                raise ValueError(CHANGED)
            pixels, corner = strokes.picture(h)
            if pixels.size and pixels.min() != pixels.max():
                break
        else:
            raise ValueError(UNCLEAR)
    finally:
        if not u.SetThreadDpiAwarenessContext(old):
            raise ValueError(UNCLEAR)
    if corner != (left, top) or pixels.shape[:2] != (bottom - top, right - left):
        raise ValueError(CHANGED)
    image = Image.fromarray(pixels[:, :, ::-1])
    data = io.BytesIO()
    image.resize((3 * image.width, 3 * image.height), Image.Resampling.BICUBIC).save(data, format="PNG")
    names = [""] * len(entries)
    for line in eyes.words(data.getvalue()):
        if not line:
            raise ValueError(UNCLEAR)
        name = " ".join(word[0] for word in line).strip()
        if (not name or len(name) > 64 or not name.isprintable() or not any(ch.isalnum() for ch in name)
                or any(ch in name for ch in '"[]{}<>\\|')):
            raise ValueError(UNCLEAR)
        hits = [i for i, (l, t, r, b) in enumerate(boxes)
                if all(l <= left + x / 3 < left + (x + width) / 3 <= r and
                       t <= top + y / 3 < top + (y + height) / 3 <= b for _, x, y, width, height in line)]
        if len(hits) != 1 or names[hits[0]]:
            raise ValueError(UNCLEAR)
        names[hits[0]] = name
    distinct, items = set(), []
    for i, (label, enabled, deep, command, state) in enumerate(entries):
        name = names[i]
        key = unicodedata.normalize("NFKC", name).casefold()
        if state & 0x800:                 # a separator still takes a native position
            if name:
                raise ValueError(UNCLEAR)
        elif not name or deep or key in distinct or label and label != name:
            raise ValueError(UNCLEAR)
        else:
            distinct.add(key)
        items.append((name, enabled, command, state, boxes[i]))
    if not distinct:
        raise ValueError(UNCLEAR)
    return tuple(items)


class Menu:
    def __init__(self, window, row, check, offer=None, choice=None):
        self.window, self.row, self.check = window, row, check
        self.offer, self.choice = offer, choice
        self.hwnd, self.pid = window.at["window_id"], window.at["pid"]
        self.tid = thread(self.hwnd)
        self.popup = None

    def press(self):
        # ready() can update the picture origin without replacing a row.
        # Its original absolute rectangle may now point at a different button.
        self.box = self.window.sight.outer(self.row["box"])
        x, y, r, b = self.box
        return tk.press(self.hwnd, (x + r) // 2, (y + b) // 2, menu=self)

    def bind(self, hwnd, part, x, y):
        self.part, self.at = part, (x, y)
        self.opener = self.identity()
        if (self.offer and self.opener != self.offer.opener) or gui(self.tid).flags & 4:
            raise ValueError(GONE)
        self.check()

    def before_press(self):
        """Revalidate after waiting for held keys and moving covering windows."""
        from sight import differ

        watch = self.window.sight
        self.check()
        try:
            shot = watch.shot(self.window)
        except OSError as error:
            raise ValueError(CHANGED) from error
        box = self.row["box"]
        if (watch.outer(box) != self.box or watch.read.shape != shot.shape
                or watch.part(differ(shot, watch.read), box).mean() > .005
                or self.identity() != self.opener or gui(self.tid).flags & 4
                or self.offer and time.monotonic() > self.offer.expires):
            raise ValueError(GONE)
        self.check()

    def identity(self):
        h, p = self.hwnd, self.part
        if (not self.tid or native.kind(h) != tk.KIND or gaming.closed(h)
                or any(thread(a) != self.tid or gaming.owner(a) != self.pid or not u.IsWindowEnabled(a)
                       or not u.IsWindowVisible(a) for a in (h, p))
                or knobs.under(h, *self.at) != p):
            raise ValueError(GONE)
        return (self.row["id"], self.row["label"], h, self.pid, self.tid, p, knobs.rect(p), native.title(h))

    def current(self):
        """A Tk popup has no GW_OWNER. Require the thread's menu owner and capture, target, and placement."""
        info = gui(self.tid)
        owner = info.menu
        if (not info.flags & 4 or info.active != self.hwnd or not owner or owner != info.capture
                or native.kind(owner) != "MenuWindowClass" or thread(owner) != self.tid or gaming.owner(owner) != self.pid):
            return None
        found = [h for h in knobs.tops(self.pid) if thread(h) == self.tid and native.kind(h) == knobs.POPUP]
        if len(found) != 1 or found[0] in self.before:
            return None
        h = found[0]
        l, t, r, b = self.opener[6]
        a, y, c_, d = knobs.rect(h)
        if a >= r or c_ <= l or min(abs(y - b), abs(d - t)) > 8:
            return None
        m = knobs.send(h, 0x1E1)
        return (h, m, owner, (a, y, c_, d)) if m else None

    def snapshot(self, *, highlighted=False):
        self.check()
        if self.opener != self.identity() or self.current() != self.popup:
            raise ValueError(CHANGED)
        h, m, *_ = self.popup
        if not 0 < u.GetMenuItemCount(m) <= 24:
            raise ValueError(UNCLEAR)
        entries = knobs.entries(m)
        states = [u.GetMenuState(m, i, 0x400) for i in range(len(entries))]
        if not states or any(s in (-1, 0xffffffff) for s in states):
            raise ValueError(CHANGED)
        if highlighted and [i for i, s in enumerate(states) if s & 0x80] != [self.choice]:
            raise ValueError(CHANGED)
        return tuple((*entry, state & ~0x80) for entry, state in zip(entries, states))

    def inspect(self, *, highlighted=False):
        entries = self.snapshot(highlighted=highlighted)
        h, m, *_ = self.popup
        try:
            items = read(h, m, entries, self.window.eyes)
        except Exception as exc:
            raise ValueError(UNCLEAR) from exc
        if entries != self.snapshot(highlighted=highlighted):
            raise ValueError(CHANGED)
        return items

    def open(self, before, push):
        self.before = before
        if any(native.kind(h) == knobs.POPUP and thread(h) == self.tid for h in before):
            raise ValueError(GONE)
        sent, ordinary = False, False
        try:
            push()
            until = time.monotonic() + (.45 if self.offer else .045)
            while True:
                tk.tell(self.hwnd, 0)
                self.popup = self.current()
                if self.popup or time.monotonic() >= until:
                    break
                self.check()
                time.sleep(.01)
            if not self.popup:
                tk.opened(self.hwnd, before, menus=False)
                if self.offer or gui(self.tid).flags & 4:
                    raise ValueError(GONE)
                ordinary = True
                return None
            h, m, *_ = self.popup
            time.sleep(.06)                  # let the program paint the owner-drawn labels
            items = self.inspect()
            if not self.offer:
                return Offer(self.opener, items, time.monotonic() + 45)
            if items != self.offer.items or not items[self.choice][1]:
                raise ValueError(CHANGED)
            self.check()
            knobs.send(h, 0x1E5, self.choice)
            if self.inspect(highlighted=True) != items or time.monotonic() > self.offer.expires:
                raise ValueError(CHANGED)
            self.check()
            if not u.PostMessageW(h, 0x100, knobs.ENTER, 1):
                raise ValueError("the menu did not take the key")
            sent = True
            if not knobs.until(lambda: not u.IsWindowVisible(h), .65):
                raise Unconfirmed(tk.NOWHERE)
        finally:
            # A late popup may appear after Stop or a timed-out button down.
            # Never send Escape to a pre-existing menu or its replacement.
            if not ordinary:
                import sys
                failing = sys.exc_info()[0] is not None
                try:
                    if not sent or u.IsWindowVisible(self.popup[0]):
                        self.dismiss()
                except ValueError:
                    if not failing:
                        raise

    def dismiss(self):
        if not self.popup:
            until = time.monotonic() + .35
            while not self.popup and time.monotonic() < until:
                self.popup = self.current()
                if not self.popup:
                    time.sleep(.01)
        if self.popup:
            if self.current() != self.popup:
                raise ValueError(CHANGED)
            h = self.popup[0]
            if not u.PostMessageW(h, 0x100, knobs.ESCAPE, 1) or not knobs.until(lambda: not u.IsWindowVisible(h), .45):
                raise ValueError("the menu is still open; close it before continuing")

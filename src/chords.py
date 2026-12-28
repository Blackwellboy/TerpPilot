"""Shortcuts in normal Windows programs, while the window stays where it is: "ctrl+s", "ctrl+shift+n", "alt+f4", "f5".

A key sent to a window in the background arrives without its ctrl, and a bare "s" then lands in the document. So there are four ways here, and none can write a letter:
- the text box with the cursor in it is told directly to undo, redo, copy, cut, paste or mark everything, and is read afterwards;
- the window's own menu says "Save  Ctrl+S": then that command is given to it. The menu also says what the shortcut does, so the user is asked about Delete under any key;
- alt and a letter presses the button, or names the menu, that has this letter underlined;
- everything else goes to the program as a key, with ctrl held for its thread only, and marked as a key on its way up: programs look their shortcuts up all the same,
  and Windows makes no letter of it, not even when the program looks too late and ctrl is up again.
What does not work raises a ValueError in plain words. Nothing here moves the keyboard or brings a window to the front.
"""
import ctypes as c
import re
import time

import deaf
import gaming
import knobs
import native
from native import u, w


class Focus(c.Structure):
    _fields_ = [("size", w.DWORD), ("flags", w.DWORD)] + [(n, w.HWND) for n in ("active", "focus", "capture", "menu", "move", "caret")] + [("rect", w.RECT)]


for f, args, back in ((u.GetGUIThreadInfo, [w.DWORD, c.c_void_p], w.BOOL), (u.GetAncestor, [w.HWND, w.UINT], w.HWND), (u.GetKeyboardLayout, [w.DWORD], c.c_void_p), (u.VkKeyScanW, [w.WCHAR], c.c_short), (u.VkKeyScanExW, [w.WCHAR, c.c_void_p], c.c_short), (u.GetWindowLongW, [w.HWND, c.c_int], c.c_long)):
    f.argtypes, f.restype = args, back

# What menus call the keys, also in German, French, Spanish, Italian, Portuguese and Dutch, and shift in Swedish, Danish, Norwegian and Finnish.
SAME = {a: k for k, all_ in dict(ctrl="control strg", shift="umschalt skift vaihto maj mayús mayus mayúsculas maiusc maiúsc", alt="", win="windows super cmd meta", enter="return eingabe entrée entrée intro invio", delete="del entf suppr supr canc",
                                 insert="ins einfg inser", escape="esc échap", backspace="back rück retour", pageup="pgup pageup bild↑ bildauf", pagedown="pgdn pgdown pagedn bild↓ bildab", home="pos1 début inicio", end="ende fin", space="spacebar leertaste",
                                 plus="+", minus="-", up="↑", down="↓", left="←", right="→").items() for a in (k, *all_.split())}
CODES = dict(enter=13, tab=9, escape=27, space=32, backspace=8, delete=46, insert=45, up=38, down=40, left=37, right=39, pageup=33, pagedown=34, home=36, end=35, plus=0xBB, minus=0xBD, **{f"f{i}": 111 + i for i in range(1, 25)})
MARKS = dict(zip(";=,-./`[\\]'", (0xBA, 0xBB, 0xBC, 0xBD, 0xBE, 0xBF, 0xC0, 0xDB, 0xDC, 0xDD, 0xDE)))         # where programs look for these when the keyboard writes Russian, Greek, Hebrew or Arabic
HELD = dict(ctrl=(17, 0xA2), shift=(16, 0xA0), alt=(18, 0xA4))                # WPF asks for the left one of each, everything else for either
MODS = (16, 17, 18, 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5)
WINDOWS = {("alt", "tab"), ("alt", "escape"), ("alt", "space"), ("ctrl", "escape"), ("ctrl", "shift", "escape"), ("alt", "ctrl", "delete"), ("alt", "shift", "tab"), ("alt", "ctrl", "tab")}
EDITS = dict(z=("undo", 0x304), y=("redo", 0x454), a=("all", 0xB1), c=("copy", 0x301), x=("cut", 0x300), v=("paste", 0x302))
DASHED = re.compile(r"(?<!\w)(ctrl|control|strg|shift|alt|option|win|windows|cmd|command)\s*-\s*(?=\S)", re.I)            # "Ctrl-S", as many people and some menus write it. In "ctrl+-" the minus is the key
MOVED = "what this shortcut does here has just changed, so it was not pressed"
SHY = re.compile(r"HwndWrapper|TkTopLevel|SunAwt", re.I)                             # these look at no key at all unless a part of them has the cursor
FRONT = "that program takes shortcuts only when the cursor is in it"          # then pilot.py brings it to the front for a moment, as menus need it, too
LONG = {50004, 50007, 50008, 50014, 50024, 50023, 50028, 50029, 50030, 50036}         # texts, lists, trees and tables: no letters in there, and with 5,000 entries every look took two seconds
UNKNOWN = "was sent, but nothing that can be seen changed, so this program may not know it. Look whether it worked; if it did not, use the menu or a button"
BUSY = "that program is busy right now, so the shortcut was not sent"


def read(keys):
    """ "Strg+Umschalt+S" as the keys that are held and the last one: ({"ctrl", "shift"}, "s"). Nothing if it is no such thing."""
    *held, last = [SAME.get(x, x) for x in re.split(r"\s*\+\s*(?=.)", DASHED.sub(r"\1+", re.sub(r"\s+", " ", str(keys)).strip()).casefold())]
    last = SAME.get(re.sub(r"[ _]|arrow", "", last), last)
    if len(set(held)) != len(held):
        return None
    return (frozenset(held), last) if set(held) <= {"ctrl", "shift", "alt", "win"} and (last in CODES or len(last) == 1 and last.isprintable()) else None


def plain(keys):
    """The same shortcut by its usual names, so that "strg+entf" is asked about like "ctrl+delete"."""
    it = read(keys)
    return "+".join([*sorted(it[0]), it[1]]) if it else keys


def ours(keys):
    """Is this one for here? A key alone goes the usual way, but for F5 and its like, which menus have, too."""
    it = read(keys)
    return bool(it and (it[0] or re.fullmatch(r"f\d+", it[1])) or "+" in str(keys).strip()[1:])


def focus(hwnd):
    """The part of this window that has the cursor. A window he is not in usually has none."""
    g = Focus(c.sizeof(Focus))
    u.GetGUIThreadInfo(u.GetWindowThreadProcessId(hwnd, None), c.byref(g))
    return g.focus if g.focus and u.GetAncestor(g.focus, 2) == hwnd else None


def only(hwnd):
    """The one box for longer texts in this window, if there is just one: an editor's."""
    boxes = [h for h in knobs.children(hwnd) if "EDIT" in native.kind(h).upper() and u.IsWindowVisible(h) and u.GetWindowLongW(h, -16) & 4]
    return boxes[0] if len(boxes) == 1 else None


def meant(hwnd, keys):
    """The entry of the window's own menu bar with this shortcut behind it, or nothing: its path, its number, the menus on the way there, and the menu and place it is in."""
    bar, want, found = u.GetMenu(hwnd), read(keys), {}
    if not bar or not want or not u.IsWindow(hwnd):
        return None

    def walk(menu, path, way, depth):
        for i in range(min(max(0, u.GetMenuItemCount(menu)), 300)):
            b = c.create_unicode_buffer(300)
            u.GetMenuStringW(menu, i, b, 300, 0x400)
            name, _, key = re.sub(r"[\t\a]|\s{3,}", "\t", b.value).partition("\t")
            name, deep = re.sub(r"(?:\.{3}|\u2026)$", "", name.replace("&", "")).strip(), u.GetSubMenu(menu, i)
            if deep and depth:
                walk(deep, path + [name], way + [(menu, i, deep)], depth - 1)
            elif not deep and name and key and read(key) == want:
                found.setdefault(u.GetMenuItemID(menu, i), (path + [name], way, menu, i))
    walk(bar, [], [], 5)
    if len(found) != 1:                             # two entries that both claim it say nothing
        return None
    (number, (path, way, menu, i)), = found.items()
    return path, number, way, menu, i


def says(hwnd, keys):
    """What the window itself says that this shortcut does: the path of a menu entry, or the button with that letter underlined.
    Programs bring a menu up to date when it is about to open, so it is told that first."""
    if j := knobs.java(hwnd):
        return j.says(hwnd, keys)
    hit, it = meant(hwnd, keys), read(keys)
    if it and ("win" in it[0] or (*sorted(it[0]), it[1]) in WINDOWS):
        raise ValueError(f"{keys} belongs to Windows, not to this window. Use a step that does what it is for")
    if not hit:
        hit = it and it[0] == {"alt"} and len(it[1]) == 1 and u.IsWindow(hwnd) and underlined(hwnd, it[1])
        return [hit[0]] if hit else None
    try:
        knobs.send(hwnd, 0x116, u.GetMenu(hwnd))
        for menu, i, deep in hit[2]:
            knobs.send(hwnd, 0x117, deep, i)
    except ValueError:
        pass                                        # too busy to answer: then nothing is pressed either
    hit = meant(hwnd, keys)
    return hit and hit[0]


def underlined(hwnd, letter):
    """The control with this letter underlined, as (its name, the control), or nothing. Only when it is the only one."""
    if not awake(hwnd):
        raise ValueError(BUSY)
    try:
        return lettered(hwnd, letter)
    except knobs.COMError:                          # it hangs, or the window closed meanwhile
        raise ValueError("that program does not say what this shortcut does there, so it was not sent")


def lettered(hwnd, letter):
    (a, U), hits, seen = knobs.uia(), [], 0
    want, all_ = a.CreateCacheRequest(), a.CreateTrueCondition()
    for p in (30003, 30007, 30010, 30022):          # what it is, its letter, is it switched on, is it out of sight
        want.AddProperty(p)
    todo = [a.ElementFromHandle(hwnd)]
    while todo and seen < 2000:
        found = todo.pop(0).FindAllBuildCache(2, all_, want)
        seen += found.Length
        for e in (found.GetElement(i) for i in range(found.Length)):
            if (e.CachedAccessKey or "").casefold() == f"alt+{letter}" and e.CachedIsEnabled and not e.CachedIsOffscreen:
                hits.append(e)
            if e.CachedControlType not in LONG:
                todo.append(e)
    if len(hits) != 1 or todo:                      # a window with thousands of parts: there may be a second one
        return None
    name = (hits[0].CurrentName or "").replace("&", "")
    if knobs.opener(hits[0]):
        raise ValueError(f"alt+{letter} only opens {name!r}. Use menu with the whole path of the entry, or set for a drop-down")
    if not knobs.pattern(hits[0], 10000, U.IUIAutomationInvokePattern):
        raise ValueError(f"alt+{letter} only goes to {name!r}. Use the step for that control")
    return name, hits[0]


def awake(hwnd):
    """Does it answer? What a hanging program is sent it does whenever it wakes up."""
    return u.SendMessageTimeoutW(hwnd, 0, 0, 0, 2, 500, c.byref(c.c_size_t()))


def settled(hwnd, wait=2000):
    """Until the program has dealt with what was sent, or waits in a window that this opened."""
    for _ in range(3):
        time.sleep(.01)
        if not u.SendMessageTimeoutW(hwnd, 0, 0, 0, 2, wait, c.byref(c.c_size_t())):
            return False
    return True


def post(hwnd, message, a, b):
    if not u.PostMessageW(hwnd, message, a, b):
        raise ValueError("Windows does not let me press keys in that program. It may be running as administrator")


# ---- the four ways ---------------------------------------------------------------
def edit(box, what, message):
    """Undo and the like in a text box, given to it directly. Every one but copying is seen in the box afterwards."""
    size, style = lambda: knobs.send(box, 0xE), u.GetWindowLongW(box, -16)

    def selection():
        a, b = c.c_uint(), c.c_uint()
        knobs.send(box, 0xB0, c.addressof(a), c.addressof(b))
        return a.value, b.value

    def text():
        b = c.create_unicode_buffer(min(size(), 2_000_000) + 1)
        knobs.send(box, 0xD, len(b), c.addressof(b))
        return b.value
    if what in ("cut", "paste") and (style & 0x800 or not u.IsWindowEnabled(box)):
        raise ValueError("that text can only be read, not changed")
    if style & 0x20:
        raise ValueError("that is a password box, which is his to fill in")
    if what in ("undo", "redo") and not knobs.send(box, 0xC6 if what == "undo" else 0x455):
        raise ValueError(f"there is nothing to {what} in that box")
    if not size() and what == "all":
        raise ValueError("that box is empty, so there is nothing to mark")
    if what in ("cut", "copy") and len(set(selection())) == 1:
        raise ValueError(f"nothing is marked in that box, so there is nothing to {what}")
    was = (text(), size()), selection(), u.GetClipboardSequenceNumber()
    if what == "all":
        knobs.send(box, message, 0, -1)
        if len(set(selection())) == 1:
            raise ValueError("the text in that box could not be marked")
        return
    try:
        knobs.send(box, message, wait=3000)
    except ValueError:
        raise ValueError(f"the box did not answer, so nobody knows whether it did {what}. Look at it before you do it again")
    done = (lambda: u.GetClipboardSequenceNumber() != was[2]) if what == "copy" else lambda: ((text(), size()), selection()) != was[:2]
    if not until(done, .4):
        raise ValueError(f"I told the box to {what}, but nothing in it changed" if what != "copy" else "nothing was copied")


def until(test, wait):
    end = time.perf_counter() + wait
    while not (ok := test()) and time.perf_counter() < end:
        time.sleep(.01)
    return ok


def typing(hwnd):
    """Wait until he is not typing in this very window: his letters would get the ctrl. Moving the mouse is not typing."""
    last, end = (c.c_uint * 2)(8), time.perf_counter() + 2
    pressed = lambda: any([native.since(k, "chords", u.GetAsyncKeyState) & 1 for k in range(8, 256) if k not in MODS])          # since it was asked last, and all of them are asked
    if u.GetForegroundWindow() != hwnd or not u.GetLastInputInfo(last) or (native.k.GetTickCount() - last[1]) & 0xFFFFFFFF > 250:
        return
    pressed()
    while time.sleep(.12) or pressed():
        if time.perf_counter() > end:
            raise ValueError("he is typing in that window right now, so the shortcut was not sent")


def strike(hwnd, held, code):
    """The key itself. The thread of that window sees ctrl held while it looks, and nobody else does."""
    at, me, them = focus(hwnd), c.windll.kernel32.GetCurrentThreadId(), u.GetWindowThreadProcessId(hwnd, None)
    if not at and SHY.search(native.kind(hwnd)):
        raise ValueError(FRONT)
    typing(hwnd)
    front = u.GetForegroundWindow() == hwnd
    if not u.AttachThreadInput(me, them, True):
        raise ValueError("that window does not take shortcuts right now")
    was, now = (c.c_ubyte * 256)(), (c.c_ubyte * 256)()
    try:
        u.GetKeyboardState(was)
        c.memmove(now, was, 256)
        for m in MODS:                              # one of them can hang there from when he left the window
            was[m] = 0x80 if front and u.GetAsyncKeyState(m) & 0x8000 else 0
            now[m] = 0
        for h in held:
            for m in HELD[h]:
                now[m] = 0x80
        u.SetKeyboardState(now)
        alt = "alt" in held and "ctrl" not in held
        how = 1 | u.MapVirtualKeyW(code, 0) << 16 | (1 << 24 if code in range(33, 41) or code in (45, 46) else 0) | alt << 29 | 3 << 30       # 3 << 30: "on its way up". No letter comes of such a key
        for message in (0x104, 0x105) if alt else (0x100, 0x101):
            post(at or hwnd, message, code, c.c_long(how).value)
        settled(hwnd, 1000)
    finally:
        u.SetKeyboardState(was)
        u.AttachThreadInput(me, them, False)


def looks(hwnd):
    """What a shortcut can change that is seen from outside."""
    pid, at, kids = w.DWORD(), focus(hwnd), knobs.children(hwnd)
    u.GetWindowThreadProcessId(hwnd, c.byref(pid))
    kinds = [(h, native.kind(h).upper()) for h in kids[:200]]
    marked = [native.send(h, 0xB0) for h, k in kinds if h == at and "EDIT" in k] + [native.send(h, 0x1032) for h, k in kinds if "LISTVIEW" in k]        # how much is marked in the box, how many are picked in a list
    return native.title(hwnd), at, native.words(at) if at else "", marked, [native.words(h) for h, k in kinds if "STATUSBAR" in k], u.IsWindowEnabled(hwnd), len(knobs.tops(pid.value)), len(kids)


def scan(hwnd, ch):
    """The key for this letter on the keyboard of that window, which can be another one than here: he can have several, and Windows remembers one for each window."""
    return u.VkKeyScanExW(ch, layout(hwnd))


def layout(hwnd):
    return u.GetKeyboardLayout(u.GetWindowThreadProcessId(hwnd, None) if hwnd else 0) or u.GetKeyboardLayout(0)          # some windows do not say


def number(held, last, hwnd=None):
    """The key's own number, and what is held for it on the keyboard of that window."""
    code = CODES.get(last) or (ord(last.upper()) if last.isascii() and last.isalnum() else last in MARKS and u.VkKeyScanExW("c", layout(hwnd)) == -1 and MARKS[last] or scan(hwnd, last))
    if last == "=" and "ctrl" in held and code & 0x700:         # "ctrl+=" makes things larger, and that is the plus key. On a German keyboard = is on the 0
        code = CODES["plus"]
    if code & 0xFF == 0xFF or code & 0x600:         # none, or one that takes AltGr here: ctrl+@ would be ctrl+q on a German keyboard
        raise ValueError(f"there is no key {last!r} on this keyboard")
    if held and 65 <= code & 0xFF <= 90 and not (last.isascii() and last.isalnum()) and ("ctrl" in held or not last.isalnum()):          # a Russian \u0432 is on the D and an Arabic { on the C. ctrl+d is asked about, and ctrl+\u0432 is not
        raise ValueError(f"{last!r} is on the key {chr(code & 0xFF).lower()} here. Write the shortcut with that letter")
    return held | ({"shift"} if code & 0x100 else set()), code & 0xFF


def driven(keys, hwnd):
    """The driver's tool for these keys, and what it needs. Of a name that it does not know it presses the first letter, "ctrl+plus" would be ctrl+p, and it leaves out
    the shift that a sign needs on this keyboard."""
    it = read(keys)
    if len(keys) == 1:
        return "press_key", dict(key=keys)
    if not it or not it[0] and len(it[1]) > 1 and it[1] not in ("plus", "minus") and not re.fullmatch(r"f\d+", it[1]):
        return ("hotkey", dict(keys=keys.split("+"))) if "+" in keys else ("press_key", dict(key=keys))
    held, last = it
    if re.fullmatch(r"f\d+", last) and int(last[1:]) > 12:
        raise ValueError(f"{keys} cannot be pressed in that program")
    sign = dict(plus="+", minus="-").get(last, last)
    if not held:
        return "press_key", dict(key=sign)
    if len(sign) == 1 and not (sign.isascii() and sign.isalnum()):
        if sign != "+" or scan(hwnd, sign) & 0xFF != 0xBB:      # ctrl and plus is meant without the shift that the + itself needs
            held, code = number(held, sign, hwnd)
        else:
            code = 0xBB
        sign = chr(code).lower() if 0x30 <= code <= 0x39 or 0x41 <= code <= 0x5A else next((x for x in sign + "=+-,./;'[]\\`#<^" if u.VkKeyScanW(x) & 0xFF == code), None)
        if not sign:
            raise ValueError(f"{keys} cannot be pressed on this keyboard")
    return "hotkey", dict(keys=[*sorted(held), sign])


def press(window, keys, box=None, agreed=lambda: True):
    """Do it. box: the text box that was used last, for when the window has no cursor. agreed: is what it does now still what he was asked about?
    Gives what to tell the brain, if there is something to tell."""
    hwnd, it = window.at["window_id"], read(keys)
    if closed := gaming.closed(hwnd):               # a game, or a window he wants left alone
        raise ValueError(closed)
    if not it:
        raise ValueError(f"the keys {str(keys)!r} cannot be pressed here")
    held, last = it
    if not u.IsWindow(hwnd):
        raise ValueError("that window is gone")
    if not u.IsWindowEnabled(hwnd):
        raise ValueError("a dialog of this program is open and has to be answered first")
    if not awake(hwnd):
        raise ValueError(BUSY)
    if j := knobs.java(hwnd):
        path = j.says(hwnd, keys, True)
        if not agreed():
            raise ValueError(MOVED)
        if path:
            j.menu(hwnd, path)
            return None
        if knobs.flat(plain(keys)) in j.KEYS:
            return j.program(hwnd).ask("key", knobs.flat(plain(keys)), press=keys)
    at = focus(hwnd) or box or only(hwnd)
    if held == {"ctrl"} and last in EDITS and at and ("RICHEDIT" if last == "y" else "EDIT") in native.kind(at).upper():       # a plain box knows no redo; the program itself may
        return edit(at, *EDITS[last])
    path = says(hwnd, keys)
    hit, button = meant(hwnd, keys), path and held == {"alt"} and len(last) == 1 and underlined(hwnd, last)
    if not agreed() or path != (hit[0] if hit else [button[0]] if button else None):
        raise ValueError(MOVED)
    if hit:
        if u.GetMenuState(hit[3], hit[4], 0x400) & 3:
            raise ValueError(f"{' > '.join(path)} is greyed out right now")
        info = (w.DWORD * 10)(40, 0x10)
        if not (u.GetMenuInfo(w.HMENU(u.GetMenu(hwnd)), info) and info[2] & 0x08000000):       # some want to be told the place in the menu instead of a number
            post(hwnd, 0x111, hit[1], 0)
            settled(hwnd)
            return None
    if held == {"alt"} and last == "f4":
        post(hwnd, 0x112, 0xF060, 0)
        settled(hwnd)
        return None
    if button:
        name, e = button
        f = e.CurrentBoundingRectangle
        if not native.press(hwnd, dict(role="Button", label=name, frame=dict(x=f.left, y=f.top, w=f.right - f.left, h=f.bottom - f.top))):
            knobs.invoke(e)
        return None
    held, code = number(held, last, hwnd)
    if way := deaf.way(hwnd, "shortcut"):               # one that would say nothing and do nothing
        if way == "front":
            raise ValueError(FRONT)
        saw = deaf.watched(hwnd, "keys", way, lambda: deaf.send("hotkey", dict(window_id=hwnd, keys=[*held, last])))
        return None if saw else f"{keys} {UNKNOWN}"
    was = looks(hwnd)
    strike(hwnd, held, code)
    if not until(lambda: not u.IsWindow(hwnd) or looks(hwnd) != was, .15):
        return f"{keys} {UNKNOWN}"
    return None


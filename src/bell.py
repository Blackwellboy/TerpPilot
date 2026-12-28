"""Windows rings when this program is closed: each timer and schedule is also on Windows' own list of notifications to come.

While the program runs it rings by itself and takes its entry off that list, so nothing rings twice. If it was ended, or crashed, the entry
is still there and Windows shows it. Nothing to install and nothing that keeps running: the few calls go straight to Windows, about 10 ms for all of them.

    python bell.py try        a notification in ten seconds, with nothing of TerpPilot running, to see that Windows shows them on this PC
"""
import ctypes as c
import os
import re
import sys
import time
import uuid
import winreg
import zlib
from pathlib import Path
from html import escape

import silent

APP, HERE = "OnlyTerp.TerpPilot", Path(__file__).resolve().parent        # the name shell/main.js gives the windows
LAB = bool(os.environ.get("TERPPILOT_LAB") or os.environ.get("TERPPILOT_LAB"))        # a test must never ring on somebody's screen
TOASTS, ENTRY, XML = "Windows.UI.Notifications.ToastNotificationManager", "Windows.UI.Notifications.ScheduledToastNotification", "Windows.Data.Xml.Dom.XmlDocument"
MANAGER, MANAGER2, MAKER = "50ac103f-d235-4598-bbef-98fe4d1a3ad4", "7ab93c52-0e48-4750-ba9d-1a4113981847", "e7bed191-0bb9-4189-8394-31761b476fd7"
XML_IO, XML_DOC, LABELS = "6cd0e74e-ee65-4489-9ebf-ca43e87ba637", "f7f3a506-1e87-42d6-bcfb-b8c809fa5494", "a66ea09c-31b4-43b0-b5dd-7a40e85363b1"
HISTORY2, SHOWN = "3bc3d253-2f31-4092-9129-8ad5abf067da", "9dfb9fd1-143a-490e-90bf-b9fba7132de7"
ONE, SHOW = "Windows.UI.Notifications.ToastNotification", "04124b20-82c6-4229-b109-fd9ed4662b53"


class Visit:
    """One visit to Windows. Everything it hands out is given back at the end."""

    def __enter__(self):
        self.rt, self.got, self.texts = c.WinDLL("combase"), [], []
        self.began = self.rt.RoInitialize(1) >= 0           # fine if this thread has done it before, in either way
        return self

    def __exit__(self, *_):
        for p in reversed(self.got):
            self.call(p, 2)
        for h in self.texts:
            self.rt.WindowsDeleteString(h)

    def text(self, s):
        h = c.c_void_p()
        self.sure(self.rt.WindowsCreateString(c.c_wchar_p(s), len(s.encode("utf-16-le")) // 2, c.byref(h)))
        self.texts.append(h)
        return h

    @staticmethod
    def sure(code):
        if code < 0:
            raise OSError(f"Windows' notifications said {code & 0xffffffff:#x}")

    def call(self, thing, n, *args):
        """Method number n of a Windows object."""
        kinds = [type(a) if isinstance(a, c._SimpleCData) else c.c_void_p for a in args]
        table = c.cast(c.cast(thing, c.POINTER(c.c_void_p))[0], c.POINTER(c.c_void_p))
        back = c.WINFUNCTYPE(c.c_int32, c.c_void_p, *kinds)(table[n])(thing, *args)
        if n != 2:                              # giving back answers with a count
            self.sure(back)

    def get(self, thing, n, *args):
        p = c.c_void_p()
        self.call(thing, n, *args, c.byref(p))
        self.got.append(p)
        return p

    def a(self, thing, kind):
        return self.get(thing, 0, c.create_string_buffer(uuid.UUID(kind).bytes_le, 16))

    def maker(self, name, kind):
        p = c.c_void_p()
        self.sure(self.rt.RoGetActivationFactory(self.text(name), c.create_string_buffer(uuid.UUID(kind).bytes_le, 16), c.byref(p)))
        self.got.append(p)
        return p

    def read(self, thing, n):
        h, size = c.c_void_p(), c.c_uint32()
        self.call(thing, n, c.byref(h))
        self.texts.append(h)
        self.rt.WindowsGetStringRawBuffer.restype = c.c_wchar_p
        return self.rt.WindowsGetStringRawBuffer(h, c.byref(size)) or ""

    def each(self, view):
        n = c.c_uint32()
        self.call(view, 7, c.byref(n))
        return [self.get(view, 6, c.c_uint32(i)) for i in range(n.value)]

    def document(self, text):
        p = c.c_void_p()
        self.sure(self.rt.RoActivateInstance(self.text(XML), c.byref(p)))
        self.got.append(p)
        self.call(self.a(p, XML_IO), 6, self.text(text))
        return self.a(p, XML_DOC)


def register(root=winreg.HKEY_CURRENT_USER, app=APP):
    """Windows shows notifications only for a name it knows. Two values under the user's own settings, no rights needed."""
    with winreg.CreateKey(root, rf"Software\Classes\AppUserModelId\{app}") as key:
        winreg.SetValueEx(key, "DisplayName", 0, winreg.REG_SZ, "TerpPilot")
        winreg.SetValueEx(key, "IconUri", 0, winreg.REG_SZ, str(HERE / "terppilot.ico"))


QUIET = "q"             # behind the name of the group, for entries that make no sound. One letter: 16 are the most an older Windows takes
SNOOZE = '<input id="later" type="selection" defaultInput="10">' + "".join(f'<selection id="{m}" content="{m} min"/>' for m in (5, 10, 30)) + "</input>"


def looks(title, text, stay, quiet=False):
    """stay: it waits on the screen until he closes it, with a Snooze of Windows' own. "alarm": and it rings until then. quiet: without a sound."""
    title, text = (re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]", "", x) for x in (title, text))       # one such letter, and Windows takes none of the list
    alarm = stay == "alarm"
    return (f'<toast{" scenario=%s" % chr(34) + ("alarm" if alarm else "reminder") + chr(34) if stay else ""}><visual><binding template="ToastGeneric"><text>{escape(title)}</text><text>{escape(text)}</text></binding></visual>'
            + (f'<actions>{SNOOZE}<action activationType="system" arguments="snooze" hint-inputId="later" content=""/><action activationType="system" arguments="dismiss" content=""/></actions>'
               if stay else "") + ('<audio silent="true"/>' if quiet else f'<audio src="ms-winsoundevent:Notification.{"Looping.Alarm" if alarm else "Reminder"}"{" loop=%strue%s" % (chr(34), chr(34)) if alarm else ""}/>' if stay else "") + "</toast>")


class Bell:
    """The entries of one kind ("timer") that belong to one data folder. Two copies of the program never touch each other's."""

    def __init__(self, data, kind, app=APP, on=not LAB):
        self.app, self.on, self.known, self.trouble, self.data = app, on, app != APP, "", data
        self.group = f"{kind}-{zlib.crc32(str(Path(data).resolve()).casefold().encode()):08x}"

    def visit(self, do, otherwise):
        if not self.on:
            return otherwise
        try:
            with Visit() as v:
                return do(v)
        except (OSError, AttributeError) as e:          # an older Windows, or the notifications are switched off: then it rings while the program is open, as before
            self.trouble = str(e)
            return otherwise

    def greet(self, v, to):
        """Windows drops every planned notification of a program that has never shown one itself, and says nothing about it. So there is one first that nobody sees: no window, no sound, and gone at once."""
        try:
            one = v.get(v.maker(ONE, SHOW), 6, v.document(looks("TerpPilot", "", False, True)))
            labels, name = v.a(one, SHOWN), v.text("first")
            v.call(labels, 6, name)
            v.call(labels, 8, name)
            v.call(labels, 10, c.c_ubyte(1))
            v.call(to, 6, one)
            v.call(v.get(v.maker(TOASTS, MANAGER2), 6), 7, name, v.text(self.app))
        except OSError as e:                    # the planned ones are tried all the same
            self.trouble = str(e)

    def keep(self, rows, only=""):
        """Make Windows' list the same as this one: {name: (when, title, text, stay)}, stay as in looks(). A name stands for one moment, so another moment needs another name.
        only: how the names begin that this is about. The others stay as they are."""
        quiet = silent.on or silent.kept(self.data)       # in force also when the file could not be written
        group = self.group + QUIET * quiet      # so that those with a sound are not taken for the same

        def do(v):
            new = bool(rows) and not self.known
            if new:
                register()
            to = v.get(v.maker(TOASTS, MANAGER), 7, v.text(self.app))
            if new:
                self.greet(v, to)
                self.known = True
            there = set()
            for entry in v.each(v.get(to, 11)):
                labels = v.a(entry, LABELS)
                if (of := v.read(labels, 9)).removesuffix(QUIET) == self.group:
                    name = v.read(labels, 7)
                    if name.startswith(only):
                        there.add(name) if name in rows and of == group else v.call(to, 10, entry)
            for name, (at, title, text, stay) in rows.items():
                if name in there or at <= time.time() + 1:
                    continue
                entry = v.get(v.maker(ENTRY, MAKER), 6, v.document(looks(title, text, stay, quiet)), c.c_int64(int((at + 11644473600) * 10 ** 7)))
                labels = v.a(entry, LABELS)
                v.call(labels, 6, v.text(name))
                v.call(labels, 8, v.text(group))
                v.call(to, 9, entry)
            return True
        return self.visit(do, False)

    def list(self, otherwise=frozenset()):
        """What Windows still has to show. otherwise: the answer if it does not say."""
        def do(v):
            labels = [v.a(x, LABELS) for x in v.each(v.get(v.get(v.maker(TOASTS, MANAGER), 7, v.text(self.app)), 11))]
            return {v.read(x, 7) for x in labels if v.read(x, 9).removesuffix(QUIET) == self.group}
        return self.visit(do, otherwise if otherwise is None else set())

    def shown(self):
        """What Windows has shown while the program was not there, as long as it is still among his notifications."""
        def do(v):
            old = v.get(v.maker(TOASTS, MANAGER2), 6)
            labels = [v.a(x, SHOWN) for x in v.each(v.get(v.a(old, HISTORY2), 7, v.text(self.app)))]
            return {v.read(x, 7) for x in labels if v.read(x, 9).removesuffix(QUIET) == self.group}
        return self.visit(do, set())


if __name__ == "__main__":
    if sys.argv[1:] != ["try"]:
        sys.exit(__doc__)
    b = Bell(HERE / "try", "try", on=True)
    print("Look at the corner of your screen in ten seconds." if b.keep({"try": (time.time() + 10, "TerpPilot", "Reminders reach you, also while TerpPilot is closed.", True)}) else f"That did not work: {b.trouble}.")

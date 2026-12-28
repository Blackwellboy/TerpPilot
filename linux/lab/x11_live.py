"""Tries the X11 parts on a desktop that nobody sees. Start it through the script that makes one:

    for wm in openbox xfwm4 kwin marco; do linux/lab/desks/x11.sh $wm -- python3 linux/lab/x11_live.py; done

Nothing here asks xdotool or wmctrl: windows of its own (GTK 3, GTK 4, Qt, xterm) write down what reached them. Words limit it to the checks that have one of them in their name.
"""
from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
HERE = str(Path(__file__).resolve())


# ---- the windows it works in ----

def gtk(version: str, title: str, out: str, *more: str) -> None:
    import gi
    gi.require_version("Gdk", version)
    gi.require_version("Gtk", version)
    from gi.repository import Gdk, GLib, Gtk
    log: dict = {"text": "", "keys": [], "mouse": [], "wheel": 0, "drag": 0}
    old = version == "3.0"

    def save() -> bool:
        with open(out + ".new", "w") as f:
            json.dump(log, f)
        os.replace(out + ".new", out)
        return False

    def build(app=None):
        w = Gtk.Window(title=title) if old else Gtk.ApplicationWindow(application=app, title=title)
        w.set_default_size(500, 320)
        if "csd" in more:
            w.set_titlebar(Gtk.HeaderBar(show_close_button=True, title=title) if old else Gtk.HeaderBar())
        v = Gtk.TextView(wrap_mode=Gtk.WrapMode.CHAR)
        b = v.get_buffer()

        def changed(*_):
            log["text"] = b.get_text(b.get_start_iter(), b.get_end_iter(), True)
            GLib.timeout_add(20, save)
        b.connect("changed", changed)
        if old:
            def key(_, e):
                log["keys"].append([Gdk.keyval_name(e.keyval), e.type == Gdk.EventType.KEY_PRESS, int(e.state) & 0xff])
                GLib.idle_add(save)
                return "keys" in more

            def mouse(_, e):
                log["mouse"].append([e.type.value_nick, getattr(e, "button", None) and e.button, int(e.x_root), int(e.y_root)])
                GLib.idle_add(save)
                return True

            def move(_, e):
                log["drag"] += bool(e.state & Gdk.ModifierType.BUTTON1_MASK)

            def wheel(_, e):
                log["wheel"] += {Gdk.ScrollDirection.UP: -1, Gdk.ScrollDirection.DOWN: 1}.get(e.direction, 100)
                GLib.idle_add(save)
            for n, f in (("key-press-event", key), ("key-release-event", key)) if {"keys", "log"}.intersection(more) else ():
                w.connect(n, f)
            v.add_events(Gdk.EventMask.SCROLL_MASK)
            for n, f in (("button-press-event", mouse), ("button-release-event", mouse), ("motion-notify-event", move), ("scroll-event", wheel)):
                v.connect(n, f)
            w.connect("destroy", Gtk.main_quit)
            w.add(v)
            w.show_all()
            if "dialog" in more:
                def ask():
                    d = Gtk.Dialog(title=title + " asks", transient_for=w, modal=True)
                    d.set_default_size(200, 100)
                    d.show_all()
                GLib.timeout_add(200, ask)
        else:
            w.set_child(v)
            w.present()
        save()
    if old:
        build()
        Gtk.main()
    else:
        app = Gtk.Application(application_id="org.terp.Practice4")
        app.connect("activate", build)
        app.run([])


def qt(title: str, out: str) -> None:
    from PyQt5 import QtWidgets
    a = QtWidgets.QApplication([])
    w = QtWidgets.QPlainTextEdit()
    w.setWindowTitle(title)
    w.resize(500, 300)
    w.textChanged.connect(lambda: Path(out).write_text(json.dumps({"text": w.toPlainText()})))
    Path(out).write_text(json.dumps({"text": ""}))
    w.show()
    a.exec_()


def dock() -> None:
    """A panel of 40 pixels at the top."""
    from Xlib import X, Xatom, display
    d = display.Display()
    s = d.screen()
    w = s.root.create_window(0, 0, s.width_in_pixels, 40, 0, X.CopyFromParent, background_pixel=0x336699)
    w.change_property(d.intern_atom("_NET_WM_WINDOW_TYPE"), Xatom.ATOM, 32, [d.intern_atom("_NET_WM_WINDOW_TYPE_DOCK")])
    w.change_property(d.intern_atom("_NET_WM_STRUT_PARTIAL"), Xatom.CARDINAL, 32, [0, 0, 40, 0, 0, 0, 0, 0, 0, s.width_in_pixels - 1, 0, 0])
    w.map()
    d.flush()
    signal.pause()


class Win:
    """One of these windows, in a program of its own."""

    def __init__(self, kind: str, title: str, *more: str):
        self.out = tempfile.mktemp(suffix=".json", dir=os.environ["XDG_RUNTIME_DIR"])
        self.title = title
        cmd = ["xterm", "-T", title, "-u8", "-e", "sh", "-c", f"stty -echo; cat > {self.out}"] if kind == "xterm" else [sys.executable, HERE, "--window", kind, title, self.out, *more]
        with open(self.out + ".said", "wb") as said:
            self.p = subprocess.Popen(cmd, stderr=said)
        end = time.time() + 15
        while time.time() < end and self.p.poll() is None:
            if got := [w for w in X.windows() if w.title == title]:
                self.info, self.h = got[0], got[0].handle
                time.sleep(.25)
                try:
                    X.activate(self.h)
                except Trouble as e:
                    raise AssertionError(f"{title}: {e}, {self._how()}") from e
                return
            time.sleep(.05)
        raise AssertionError(f"{title} did not open, {self._how()}")

    def _how(self) -> str:
        """How its program is, for the one who reads a failure."""
        return f"exit {self.p.poll()}, and it said: {Path(self.out + '.said').read_text(errors='replace')[-600:]}"

    @property
    def log(self) -> dict:
        s = Path(self.out).read_text()
        return json.loads(s) if s.startswith('{"') else {"text": s}

    def now(self):
        return next((w for w in X.windows() if w.handle == self.h), None)

    def wait(self, ok, seconds: float = 3.0) -> dict:
        end = time.time() + seconds
        while time.time() < end:
            try:
                if ok(log := self.log):
                    return log
            except (OSError, ValueError):
                pass
            time.sleep(.02)
        return self.log

    def close(self) -> None:
        self.p.terminate()
        self.p.wait(5)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


def soon(ok, seconds: float = 1.5) -> bool:
    end = time.time() + seconds
    while time.time() < end:
        if ok():
            return True
        time.sleep(.01)
    return bool(ok())


def took(f, *a, **k) -> float:
    t = time.perf_counter()
    f(*a, **k)
    return (time.perf_counter() - t) * 1000


def layout(*a: str) -> None:
    subprocess.run(["setxkbmap", *a], check=True, timeout=10)
    time.sleep(.15)


def refused(f, *a) -> str:
    try:
        f(*a)
    except Trouble as e:
        return str(e)
    raise AssertionError("it should have raised Trouble")


def near(a, b, by: int = 2) -> bool:
    return all(abs(x - y) <= by for x, y in zip(a, b))


# ---- windows ----

def check_windows_order_and_activate():
    with Win("gtk3", "One") as a, Win("gtk3", "Two", "csd") as b, Win("xterm", "Three") as c:
        ws = X.windows()
        assert [w.title for w in ws] == ["Three", "Two", "One"], ws
        assert [w.number for w in ws] == [1, 2, 3] and [w.current for w in ws] == [True, False, False]
        assert ws[0].bundle == "xterm" and ws[0].pid == c.p.pid and ws[2].pid == a.p.pid, ws
        ms = []
        for w in (a, b, c, a, c, b):
            ms.append(took(X.activate, w.h))
            assert X.windows()[0].title == w.title and X.windows()[0].current
        r = X.windows()[0].frame
        assert X.at(*r.middle).title == "Two", X.at(*r.middle)
        assert "gone" in refused(X.activate, 0x1fffff1)
        return f"activate {max(ms):.0f} ms at most, windows() {took(X.windows):.0f} ms"


def check_focus_stealing():
    """The user types in one window. Bringing up another one must work all the same."""
    with Win("gtk3", "Back") as a, Win("gtk3", "Busy") as b:
        for _ in range(5):
            H.type("busy")
            X.activate(a.h)
            H.type("x")
            assert X.windows()[0].title == "Back"
            X.activate(b.h)
        assert a.wait(lambda l: l["text"] == "xxxxx")["text"] == "xxxxx", a.log


def check_states():
    with Win("gtk3", "State") as a, Win("gtk3", "Shadow", "csd") as b, Win("xterm", "Term") as c:
        out = []
        for w in (a, b, c):
            old = w.now().frame
            X.act(w.h, "minimize")
            assert w.now().minimized and not w.now().current and X.windows()[-1].handle == w.h
            X.act(w.h, "restore")
            assert not w.now().minimized and w.now().current
            X.act(w.h, "maximize")
            assert soon(lambda: near(w.now().frame, (0, 0, W, HIGH), 20 if w is c else 2)), w.now().frame
            X.act(w.h, "maximize")
            X.act(w.h, "minimize")
            X.activate(w.h)
            assert soon(lambda: near(w.now().frame, (0, 0, W, HIGH), 20 if w is c else 2)), w.now().frame
            X.act(w.h, "restore")
            assert soon(lambda: near(w.now().frame, old, 3)), (w.now().frame, old)          # GTK draws its shadow a moment later
            X.act(w.h, "fullscreen")
            assert near(w.now().frame, (0, 0, W, HIGH), 20 if w is c else 0), w.now().frame
            X.act(w.h, "leave fullscreen")
            assert soon(lambda: near(w.now().frame, old, 3)), (w.now().frame, old)
            X.act(w.h, "left half")
            assert near(w.now().frame, (0, 0, W // 2, HIGH), 20 if w is c else 2), w.now().frame
            X.act(w.h, "right half")
            f = w.now().frame
            assert abs(f.x - W // 2) < 3 and f.y == 0 and abs(f.w - W // 2) < 20, f
            X.act(w.h, "maximize")
            ms = took(X.act, w.h, "right third")
            assert near(w.now().frame, (W * 2 // 3, 0, W // 3, HIGH), 20 if w is c else 3), w.now().frame
            X.move(w.h, Rect(100, 120, 640, 400))
            assert near(w.now().frame, (100, 120, 640, 400), 20 if w is c else 1), w.now().frame
            X.act(w.h, "restore")
            assert abs(w.now().frame.x - W * 2 // 3) < 4, w.now().frame
            out.append(f"{ms:.0f}")
        assert "can't do" in refused(X.act, a.h, "explode")
        assert "only one screen" in refused(X.act, a.h, "other screen")
        for w in (a, b, c):
            X.act(w.h, "close")
            assert soon(lambda: w.p.poll() is not None, 3)
        return f"maximized to a third {'/'.join(out)} ms"


def check_panel_and_two_screens():
    d = subprocess.Popen([sys.executable, HERE, "--window", "dock"])
    try:
        time.sleep(.6)
        with Win("gtk3", "Free") as a:
            assert [w.title for w in X.windows()] == ["Free"], X.windows()
            X.act(a.h, "left half")
            assert near(a.now().frame, (0, 40, W // 2, HIGH - 40)), a.now().frame
            subprocess.run(["xrandr", "--setmonitor", "Left", f"{W // 2}/200x{HIGH}/200+0+0", "screen"], check=True)
            subprocess.run(["xrandr", "--setmonitor", "Right", f"{W // 2}/200x{HIGH}/200+{W // 2}+0", "none"], check=True)
            time.sleep(.5)
            got = X.screens()
            assert sorted(r for _, r, _ in got) == [(0, 0, W // 2, HIGH), (W // 2, 0, W // 2, HIGH)], got
            X.move(a.h, Rect(50, 100, 300, 300))
            X.act(a.h, "other screen")
            f = a.now().frame
            assert f.x >= W // 2 and near(f[2:], (300, 300)), f
            X.act(a.h, "left half")
            assert near(a.now().frame, (W // 2, 40, W // 4, HIGH - 40)), a.now().frame
            X.act(a.h, "other screen")
            assert a.now().frame.x == 0
            return str(got)
    finally:
        d.terminate()
        for n in ("Left", "Right"):
            subprocess.run(["xrandr", "--delmonitor", n])
        time.sleep(.3)


def check_other_desktop():
    """A window on another virtual desktop: that desktop comes with it."""
    if (X._first(X._root, "_NET_NUMBER_OF_DESKTOPS") or 1) < 2:
        X._tell(X._root, "_NET_NUMBER_OF_DESKTOPS", 2)
        time.sleep(.3)
    if (X._first(X._root, "_NET_NUMBER_OF_DESKTOPS") or 1) < 2:
        return "this window manager has one here"
    with Win("gtk3", "Far") as a, Win("gtk3", "Near") as b:
        X._tell(X._d.create_resource_object("window", a.h), "_NET_WM_DESKTOP", 1, 2)
        assert soon(lambda: X._first(X._d.create_resource_object("window", a.h), "_NET_WM_DESKTOP") == 1)
        assert [w.title for w in X.windows()] == ["Near", "Far"]
        X.activate(a.h)
        assert X._first(X._root, "_NET_CURRENT_DESKTOP") == 1 and X.windows()[0].title == "Far"
        X.activate(b.h)
        assert X._first(X._root, "_NET_CURRENT_DESKTOP") == 0 and X.windows()[0].title == "Near"


def check_dialog():
    """A window with an open question: the question is what comes to the front."""
    with Win("gtk3", "Boss", "dialog") as a, Win("gtk3", "Other"):
        assert soon(lambda: any(w.title == "Boss asks" for w in X.windows())), X.windows()
        X.activate(a.h)
        assert X.windows()[0].title in ("Boss asks", "Boss"), X.windows()


def check_scale():
    subprocess.run(["xrdb", "-merge"], input=b"Xft.dpi: 144\n", check=True)
    try:
        assert X.screens()[0][2] == 1.5, X.screens()
    finally:
        subprocess.run(["xrdb", "-remove"], check=True)
    assert X.screens()[0][2] == 1.0


def check_picture():
    with Win("gtk3", "Shot") as a:
        t = took(lambda: Path("/tmp/x11_live.png").write_bytes(X.picture()))
        f = a.now().frame
        p = X.picture(f)
        w, h = int.from_bytes(p[16:20], "big"), int.from_bytes(p[20:24], "big")
        assert (w, h) == (f.w, f.h) and p[:4] == b"\x89PNG"
        n = int.from_bytes(p[33:37], "big")
        raw = zlib.decompress(p[41:41 + n])
        assert len(raw) == h * (w * 3 + 1) and raw[(h // 2) * (w * 3 + 1) + 1 + w // 2 * 3:][:3] == b"\xff\xff\xff"
        assert "nothing to see" in refused(X.picture, Rect(9000, 9000, 10, 10))
        return f"the whole screen in {t:.0f} ms"


# ---- hands ----

HARD = "Grüße, café ñandú! €20 @home #1 {a|b} ~x^y` \"quoted\" \\ Привет мир, γειά σου, 漢字かな 한국어 עברית العربية ½ → … – ✓ 😀🎉 \tTab\nNew LINE of text. "


def _types(w: Win, text: str) -> float:
    ms = took(H.type, text)
    want = text.replace("\r\n", "\n")
    got = w.wait(lambda l: l["text"] == want, 6)["text"]
    at = next((n for n, (a, b) in enumerate(zip(got, want)) if a != b), min(len(got), len(want)))
    assert got == want, f"{len(got)} characters of {len(want)}, and not the same from {at} on\n  want {want[max(0, at - 20):at + 80]!r}\n  got  {got[max(0, at - 20):at + 80]!r}"
    H.key("ctrl+a")
    H.key("backspace")
    assert w.wait(lambda l: l["text"] == "")["text"] == ""
    return ms


def _caught_up() -> float:
    """Each new key and each new layout makes window managers grab all of their keys again. Until they are through with that, for seconds, they put no new window on the screen."""
    from Xlib import X as C, display
    d, t = display.Display(), time.time()
    w = d.screen().root.create_window(0, 0, 20, 20, 0, C.CopyFromParent)
    w.set_wm_name("caught up?")
    w.map()
    d.sync()
    try:
        assert soon(lambda: w.id in (X._get(X._root, "_NET_CLIENT_LIST") or []), 60), "the window manager is busy for more than a minute"
        return time.time() - t
    finally:
        w.destroy()
        d.close()
        time.sleep(.1)


def check_typing_in_layouts():
    out = []
    try:
        with Win("gtk3", "Typing") as w:
            for l in ("us", "de", "fr", "us -variant intl", "ru", "gr", "us,ru -option grp:alt_shift_toggle", "de -variant neo", "jp", "cz"):
                layout("-option", "", *("-layout " + l).split())
                out.append(f"{l.split()[0]} {_types(w, HARD):.0f}")
    finally:
        layout("-option", "", "-layout", "us")
    return f"{len(HARD)} characters, in ms: " + ", ".join(out) + f". The window manager was busy with it for another {_caught_up():.1f} s"


def check_typing_in_toolkits():
    out = []
    for kind in ("gtk4", "qt", "gtk3"):
        with Win(kind, "Kit " + kind) as w:
            out.append(f"{kind} {_types(w, HARD):.0f} ms")
            _types(w, HARD * 6)
        _caught_up()
    with Win("xterm", "Kit xterm") as w:
        text = "ls -la | grep 'é' && echo \"漢字 €\" ~/x\n"
        H.type(text * 5)
        assert w.wait(lambda l: l["text"] == text * 5)["text"] == text * 5, w.log
    return ", ".join(out)


def check_typing_in_chrome():
    exe = next((e for e in ("google-chrome", "chromium", "chromium-browser") if shutil.which(e)), None)
    if not exe:
        return "there is none here"
    page = "data:text/html,<title>empty</title><textarea autofocus rows=9 cols=60 oninput=\"document.title='T:'+JSON.stringify(this.value)\"></textarea>"
    with tempfile.TemporaryDirectory(dir=os.environ["XDG_RUNTIME_DIR"]) as home:
        p = subprocess.Popen([exe, "--no-sandbox", "--no-first-run", "--disable-gpu", "--password-store=basic", "--disable-background-networking", "--user-data-dir=" + home, "--app=" + page], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        try:
            assert soon(lambda: any(w.title == "empty" for w in X.windows()), 25), X.windows()
            time.sleep(1)                       # it moves, and gets a warning about its flags above the page
            w = next(w for w in X.windows() if w.title == "empty")
            X.activate(w.handle)
            H.click(w.frame.x + 100, w.frame.y + 150)
            text = HARD.replace("\t", " ").replace("  ", " ")
            ms = took(H.type, text)
            want = "T:" + json.dumps(text, ensure_ascii=False).replace("  ", " ")
            shown = lambda: X.windows()[0].title.strip("\u200e\u202a\u202b\u202c")      # noqa: E731   Chrome marks titles that begin in Hebrew or Arabic
            assert soon(lambda: shown() == want, 5), f"\n  want {want}\n  got  {shown()}"
            return f"{ms:.0f} ms, {w.app}, {w.bundle}"
        finally:
            os.killpg(p.pid, signal.SIGTERM)
            p.wait(10)
            time.sleep(.5)


def check_many_strange_characters():
    """More of them than there are spare keys."""
    text = "".join(chr(0x4e00 + n * 7) for n in range(400))
    with Win("gtk3", "Many") as w:
        ms = _types(w, text)
    busy = _caught_up()
    return f"400 different ones in {ms:.0f} ms, with {len(H._spare)} spare keys. The window manager was busy with it for another {busy:.1f} s"


def check_long_text():
    text = "The quick brown Fox jumps over the lazy Dog, 0123456789 times.\n" * 50
    with Win("gtk3", "Long") as w:
        ms = _types(w, text)
    return f"{len(text)} characters in {ms:.0f} ms"


def check_spare_keys_come_back():
    from Xlib import display
    d = display.Display()
    keys = lambda: d.get_keyboard_mapping(8, 248)       # noqa: E731
    H._idle(), time.sleep(.1)
    with H._lock:
        H._give_back()
    before = [list(r) for r in keys()]
    with Win("gtk3", "Spare") as w:
        H.type("漢é")
        assert [list(r) for r in keys()] != before
        assert soon(lambda: [k for r in keys() for k in r if k] == [k for r in before for k in r if k], 5), "not given back"
        assert w.wait(lambda l: l["text"] == "漢é")["text"] == "漢é"


def check_held_and_locked():
    """Ctrl that somebody holds, and Caps Lock."""
    from Xlib import display
    d = display.Display()
    with Win("gtk3", "Held") as w:
        d.xtest_fake_input(2, 37), d.sync()                 # Ctrl
        _types(w, "abc é")
        assert not d.query_keymap()[37 // 8] >> 37 % 8 & 1
        d.xtest_fake_input(2, 66), d.xtest_fake_input(3, 66), d.sync()
        _types(w, "Small and BIG éÉ")
        assert d.screen().root.query_pointer().mask & 2, "Caps Lock should be on again"
        d.xtest_fake_input(2, 66), d.xtest_fake_input(3, 66), d.sync()


def check_keys():
    try:
        with Win("gtk3", "Keys", "keys") as w:
            for l in ("us", "fr", "us,ru -option grp:alt_shift_toggle"):
                layout("-option", "", *("-layout " + l).split())
                if "ru" in l:
                    H._xkb._lock(display=H._d.display, opcode=H._xkb.op, device=0x100, which=0, locks=0, lock_group=1, group=1, which_latches=0, latches=0, latch_group=0, group_latch=0)
                    H._d.sync()
                for c, names, mods in (("ctrl+a", ("a", "Cyrillic_ef"), 4), ("ctrl+shift+t", ("T", "Cyrillic_IE"), 5), ("alt+left", ("Left",), 8), ("super+f8", ("F8",), 0x40), ("f5", ("F5",), 0), ("ctrl++", ("plus",), 5), ("ctrl+/", ("slash",), 4), ("page down", ("Page_Down", "Next"), 0), ("ctrl+enter", ("Return",), 4), ("ctrl+ö", ("odiaeresis",), 4)):
                    if l == "fr" and c == "ctrl+/" or "ru" in l and c in ("ctrl+/", "ctrl++"):
                        mods = None                         # they are elsewhere there
                    had = len(w.log["keys"])
                    H.key(c)
                    log = w.wait(lambda x: [k for k in x["keys"][had:] if k[1] is False and k[0] in names])["keys"][had:]
                    assert [k for k in log if k[1] and k[0] in names and (mods is None or k[2] & 0x4d == mods)], (l, c, log)
            layout("-option", "", "-layout", "us")
            ms = took(H.key, "ctrl+s")
            w.wait(lambda x: x["keys"][-1][:2] == ["Control_L", False])
            had = len(w.log["keys"])
            H.hold("w + shift", .9)
            log = w.wait(lambda x: len(x["keys"]) >= had + 4 and not x["keys"][-1][1])["keys"][had:]
            assert log[0][0] == "Shift_L" and log[1][0] == "W" and log[-1][0].startswith("Shift") and sum(k[0] == "W" and k[1] for k in log) > 1, log
            H.key("super")
            assert "no key" in refused(H.key, "ctrl+banana")
            return f"ctrl+s {ms:.0f} ms"
    finally:
        layout("-option", "", "-layout", "us")


def check_mouse():
    with Win("gtk3", "Mouse") as w:
        X.move(w.h, Rect(200, 150, 600, 500))
        x, y = 500, 400
        ms = took(H.click, x, y)
        assert w.wait(lambda l: len(l["mouse"]) >= 2)["mouse"] == [["button-press", 1, x, y], ["button-release", 1, x, y]], w.log
        for how, want in (("double", "2button-press"), ("right", "button-press"), ("middle", "button-press")):
            had = len(w.log["mouse"])
            time.sleep(.45)
            H.click(x, y, how)
            got = w.wait(lambda l: len(l["mouse"]) >= had + (5 if how == "double" else 2))["mouse"][had:]
            assert any(m[0] in (want, "double-press", "2button-press" if how == "double" else want) and m[1] == {"right": 3, "middle": 2}.get(how, 1) for m in got), (how, got)
        had = len(w.log["mouse"])
        H.click(x, y, "hover")
        H.click(x, y, "press", seconds=.3)
        assert len(w.wait(lambda l: len(l["mouse"]) >= had + 2)["mouse"]) == had + 2
        H.drag([(300, 300), (600, 400), (500, 500)], .3)
        log = w.wait(lambda l: len(l["mouse"]) >= had + 4)
        assert log["mouse"][-2:] == [["button-press", 1, 300, 300], ["button-release", 1, 500, 500]] and log["drag"] > 10, log
        H.wheel(x, y, "down", 4)
        assert w.wait(lambda l: l["wheel"] == 4)["wheel"] == 4
        H.wheel(None, None, "up", 3)
        assert w.wait(lambda l: l["wheel"] == 1)["wheel"] == 1
        H.wheel(x, y, "right", 1)
        assert w.wait(lambda l: l["wheel"] == 101)["wheel"] == 101
        return f"click {ms:.0f} ms"


def check_stop_and_stolen_focus():
    from Xlib import display
    d = display.Display()
    with Win("gtk3", "Stop") as w, Win("gtk3", "Thief") as t:
        X.activate(w.h)
        start = time.time()

        def halt():
            if time.time() - start > .2:
                raise Halt()
        H.check = halt
        try:
            H.drag([(300, 300), (400, 400)], 5)
            raise AssertionError("it went on")
        except Halt:
            assert time.time() - start < .4 and not d.screen().root.query_pointer().mask & 0x100
        finally:
            H.check = lambda: None
        X.activate(w.h)
        threading.Timer(.25, X.activate, [t.h]).start()
        assert "came to the front" in refused(H.hold, "a", 3)
        assert not any(d.query_keymap())
        X.activate(w.h)
        threading.Timer(.05, X.activate, [t.h]).start()
        assert "came to the front" in refused(H.type, "ab" * 3000)


def check_killed_in_the_middle():
    """The helper lets go when TerpPilot is ended while it holds something."""
    from Xlib import display
    d = display.Display()
    p = subprocess.Popen([sys.executable, "-c", f"import sys; sys.path.insert(0, {str(Path(HERE).parents[1])!r}); from terp.hands.x11 import X11Hands; h = X11Hands(); h.type('漢'); h.hold('w', 20)"])
    try:
        assert soon(lambda: any(d.query_keymap()), 5)
        time.sleep(.2)
        p.kill(), p.wait()
        assert soon(lambda: not any(d.query_keymap()), 3), "a key stayed down"
        time.sleep(.2)
        assert 0x01006f22 not in [k for r in d.get_keyboard_mapping(8, 248) for k in r], "a borrowed key stayed"
    finally:
        p.poll() is None and p.kill()


# ---- keys that work everywhere ----

def check_hotkeys():
    from Xlib import display
    d = display.Display()

    def tap(*codes: int, up: bool = True):
        for c in codes:
            d.xtest_fake_input(2, c)
        for c in reversed(codes) if up else ():
            d.xtest_fake_input(3, c)
        d.sync()
        time.sleep(.08)
    got: list = []
    CTRL, ALT, L, ESC, NUM, CAPS = 37, 64, 46, 9, 77, 66
    with Win("gtk3", "Hot", "log") as w:
        k = X11Hotkeys({"ctrl+alt+l": lambda on: got.append(("l", on)), "super+space": lambda on: got.append(("s", on))}, lambda: got.append("esc"))
        try:
            assert k.watches_escape
            tap(CTRL, ALT, L)
            assert got == [("l", True), ("l", False)], got
            for lock in (NUM, CAPS):
                got.clear(), tap(lock), tap(CTRL, ALT, L), tap(lock)
                assert got == [("l", True), ("l", False)], (lock, got)
            got.clear()
            tap(CTRL, ALT, L, up=False)                     # hold to talk: longer than a key needs to repeat itself
            time.sleep(1.2)
            assert got == [("l", True)], got
            for c in (CTRL, ALT):                           # Ctrl comes up first
                d.xtest_fake_input(3, c)
            d.sync(), time.sleep(.1)
            assert got == [("l", True)], got
            d.xtest_fake_input(3, L), d.sync()
            assert soon(lambda: got == [("l", True), ("l", False)]), got
            got.clear()
            assert "already taken" in refused(lambda: X11Hotkeys({"ctrl+alt+k": print, "ctrl+alt+l": print}))
            X11Hotkeys({"ctrl+alt+k": print}).close()       # the one that did work was given back
            time.sleep(.1)
            had = len([x for x in w.log["keys"] if x[0] == "Escape" and x[1]])
            tap(ESC), tap(ESC)
            assert got == ["esc"], got
            assert len([x for x in w.wait(lambda x: len([y for y in x["keys"] if y[0] == "Escape" and y[1]]) >= had + 2)["keys"] if x[0] == "Escape" and x[1]]) == had + 2, "Escape has to reach the program too"
            got.clear(), tap(ESC), tap(L), tap(ESC), time.sleep(.6), tap(ESC), time.sleep(.6)
            assert got == [], got
            tap(ESC, up=False), time.sleep(1), d.xtest_fake_input(3, ESC), d.sync(), time.sleep(.6)
            assert got == [], ("holding it is not pressing it twice", got)
            H.key("escape"), H.key("escape"), time.sleep(.2)
            assert got == [], ("our own Escape", got)
            layout("-layout", "fr")                         # L stays, and M moves, but Ctrl+Alt+L has to go on
            tap(CTRL, ALT, L)
            layout("-layout", "us -variant dvorak".split()[0], "-variant", "dvorak")
            got.clear(), time.sleep(.2), tap(CTRL, ALT, 33)     # where Dvorak has L
            assert got == [("l", True), ("l", False)], ("dvorak", got)
        finally:
            layout("-layout", "us", "-variant", "")
            k.close()
        got.clear(), tap(CTRL, ALT, L)
        assert got == [], got


def main() -> int:
    global X, H, W, HIGH, Rect, Trouble, Halt, X11Hotkeys
    if sys.argv[1:2] == ["--window"]:
        kind, *a = sys.argv[2:]
        {"gtk3": lambda *a: gtk("3.0", *a), "gtk4": lambda *a: gtk("4.0", *a), "qt": qt, "dock": dock}[kind](*a)
        return 0
    from terp.core import Halt, Rect, Trouble
    from terp.desktops.x11 import X11, X11Hotkeys
    from terp.hands.x11 import X11Hands
    assert X11.here() and X11Hands.here()
    X, H = X11(), X11Hands()
    _, (_, _, W, HIGH), _ = X.screens()[0]
    layout("-option", "", "-layout", "us")
    bad, only = 0, sys.argv[1:] or [""]
    print("window manager:", X._text(X._d.create_resource_object("window", X._first(X._root, "_NET_SUPPORTING_WM_CHECK")), "_NET_WM_NAME"), flush=True)
    for name, f in [(n[6:].replace("_", " "), f) for n, f in globals().items() if n.startswith("check_")]:
        if not any(o.replace("_", " ") in name for o in only):
            continue
        t = time.time()
        try:
            note = f() or ""
            print(f"  ok    {name}  ({time.time() - t:.1f} s)  {note}", flush=True)
        except Exception:
            bad += 1
            print(f"  FAIL  {name}\n" + "".join("        " + l + "\n" for l in traceback.format_exc().splitlines()[-9:]), flush=True)
    H.close(), X.close()
    return bad


if __name__ == "__main__":
    sys.exit(main())

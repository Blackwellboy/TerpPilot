"""The desktop, made of a fake window manager, fake apps and fake accessibility. Nothing opens a window."""
import sys
import threading
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
from terp import desktops as D
from terp.apps import Ambiguous, App, Apps, Started
from terp.closed import Closed, Shut
from terp.core import Halt, Rect, Row, Trouble, WindowInfo


class Comp:
    name = "fake"

    def __init__(self):
        self.list, self.did, self.obeys, self.shot, self.closes = [], [], True, None, True

    def add(self, app, title=None, pid=0, front=True, at=Rect(0, 0, 100, 100), bundle=None):
        w = WindowInfo(0, app, title or app, False, bundle or app.lower(), pid or 1_000_000_000 + len(self.did) + len(self.list), f"h{len(self.did)}-{len(self.list)}", at)
        self.did.append(("add", app))
        self.list.append(w)
        if front:
            self.front(w.handle)
        return w

    def front(self, handle):
        w = next(w for w in self.list if w.handle == handle)
        for x in self.list:
            x.current = x is w
        self.list.sort(key=lambda x: x is not w)

    def windows(self): return [WindowInfo(**vars(w)) for w in self.list]
    def activate(self, handle):
        self.did.append(("activate", handle))
        if self.obeys:
            self.front(handle)
    def act(self, handle, what):
        self.did.append((what, handle))
        if what == "close" and self.closes:
            self.list = [w for w in self.list if w.handle != handle]
    def move(self, handle, to): self.did.append(("move", handle, to))
    def screens(self): return [("one", Rect(0, 0, 200, 100), 1.0)]
    def picture(self, area=None):
        if self.shot is None:
            raise Trouble("no pictures here")
        return self.shot(area)


class Mice:
    name = "fake"

    def __init__(self): self.did = []
    def __getattr__(self, n):
        if n in ("key", "type", "hold", "click", "drag", "wheel"):
            return lambda *a: self.did.append((n, *a))
        raise AttributeError(n)


class Spi:
    """Accessibility for the windows whose titles are in `speaks`."""
    speaks: dict = {}

    class AtspiScreen:
        url = host = ""

        def __init__(self, node, **more):
            self.node, self.more, self.key, self.pid, self.bundle, self.app, self.is_browser, self.rows, self.reads = node, more, 999, 1, "", node, "Fox" in node, [], 0
        @property
        def title(self): return self.node
        def read(self): self.reads += 1; self.rows = [Row(n, "text", "x") for n in range(5)]; self.url = Spi.speaks.get(self.node) or ""
        def raise_(self): raise Trouble("not here")
        def window(self, act): raise Trouble("not here")
        def twin(self): return type(self)(self.node, **self.more)

    @classmethod
    def find(cls, pid, title="", app=""): return title if title in cls.speaks else None
    @classmethod
    def windows(cls): return [(t, 1000 + n, t, t, n == 0) for n, t in enumerate(cls.speaks)]


class Store(Apps):
    """Installed: Alpha, Beta, Fox (a browser). Starting one is what the test says."""
    def __init__(self, comp):
        super().__init__()
        self.comp, self.started, self.then = comp, [], None
        self.list = [App(n.lower(), n, exec=[n.lower()], names=(n.lower(),), categories=frozenset(["WebBrowser"] if n == "Fox" else [])) for n in ("Alpha", "Beta", "Fox", "Vault")]
    def refresh(self, force=False): self._all = {a.id: a for a in self.list}
    def default(self, mime): return None
    def folder(self, name): return None
    def start(self, app, token=""): return self._go(app, None)
    def browse(self, url, app=None, token=""): return self._go(app or self.browser(), url)
    def _go(self, app, url):
        self.started.append((app.id, url))
        (self.then or (lambda a, u: self.comp.add(a.name)))(app, url)
        return Started(app)


@pytest.fixture
def desk(tmp_path, monkeypatch):
    monkeypatch.setenv("TERPPILOT_HOME", str(tmp_path))
    monkeypatch.setattr(Spi, "speaks", {})
    monkeypatch.setattr(D, "_LATE", .6)
    comp = Comp()
    return D.LinuxDesktop(comp, apps=Store(comp), hands=Mice(), closed=Closed(False), spi=Spi)


def test_chrome_is_the_installed_binary(monkeypatch):
    from types import SimpleNamespace
    # No real process or app is queried, even on a machine with Google Chrome installed.
    installed = SimpleNamespace(st_uid=0, st_mode=0o100755, st_ino=77, st_dev=4)
    fake = SimpleNamespace(st_ino=78, st_dev=4)
    files = {"/opt/google/chrome/chrome": installed, "/proc/37/exe": installed, "/proc/38/exe": fake}
    def stat(path):
        if path not in files:
            raise FileNotFoundError()
        return files[path]
    monkeypatch.setattr(D, "os", SimpleNamespace(stat=stat, path=D.os.path))
    assert D.LinuxDesktop._chrome(37) and not D.LinuxDesktop._chrome(38) and not D.LinuxDesktop._chrome(39)
    installed.st_uid = 1000
    assert not D.LinuxDesktop._chrome(37)
    installed.st_uid, installed.st_mode = 0, 0o100777
    assert not D.LinuxDesktop._chrome(37)


def test_windows_and_view(desk):
    a, b = desk.comp.add("Alpha", "one"), desk.comp.add("Beta", "two")
    assert [(w.number, w.title, w.current) for w in desk.windows()] == [(1, "two", True), (2, "one", False)]
    s = desk.view(2)
    assert s.title == "one" and desk.comp.list[0].handle == a.handle and desk.current().key == s.key
    assert desk.view(1).title == "two"                      # the numbers are those of the list that was given, not of now
    with pytest.raises(Trouble, match="there is no window 9"):
        desk.view(9)
    desk.comp.list = []
    with pytest.raises(Trouble, match="there is no window 1"):
        desk.view(1)
    assert desk.current() is None


def test_never_our_own(desk):
    import os
    mine, theirs = desk.comp.add("Alpha", pid=1), desk.comp.add("Beta")
    desk.comp.add("TerpPilot", bundle="com.onlyterp.terppilot")
    desk.comp.add("python3", pid=os.getpid())
    desk.comp.add("Shell", bundle="gnome-shell")
    assert [w.app for w in desk.windows()] == ["Beta", "Alpha"]
    assert desk.current().app == "Beta"
    desk.comp.front(mine.handle)
    assert desk.current().app == "Alpha"
    desk.comp.front(desk.comp.list[-1].handle)              # ours comes up: the one before still counts
    desk.comp.list.append(desk.comp.list.pop(0))
    assert desk.current().app in ("Alpha", "Beta")


def test_the_last_one_in_front_counts_while_ours_is(desk):
    a, b, own = desk.comp.add("Alpha"), desk.comp.add("Beta"), desk.comp.add("TerpPilot", bundle="terppilot")
    desk.comp.front(a.handle)
    assert desk.current().app == "Alpha"
    desk.comp.list = [w for w in desk.comp.list if w.handle != a.handle] + [w for w in desk.comp.list if w.handle == a.handle]
    for w in desk.comp.list:
        w.current = w.handle == own.handle
    assert desk.current().app == "Alpha"


def test_password_question_in_front(desk):
    desk.comp.add("Alpha")
    desk.comp.shot = lambda area: b""
    desk.comp.add("Agent", "Authentication Required", bundle="polkit-gnome-authentication-agent-1")
    assert desk.current() is None and desk.guarded() and [w.app for w in desk.windows()] == ["Alpha"]
    with pytest.raises(Trouble, match="asking for a password"):
        desk.picture()


def test_password_question_that_only_accessibility_knows(desk):
    desk.comp.add("Alpha")
    desk.comp.shot = lambda area: png(200, 100, 0)
    assert desk.picture()
    Spi.speaks = {"gcr-prompter": ""}
    with pytest.raises(Trouble, match="asking for a password"):
        desk.picture()


@pytest.mark.parametrize("title, off", [("Open File", False), ("Save As", False), ("Share Screen", True), ("Remote Desktop", True), ("Allow access to files", True), ("", True)])
def test_portal_windows(title, off):
    assert D.off_limits(WindowInfo(0, "Portal", title, bundle="xdg-desktop-portal-gnome")) is off


def test_speaking_and_blind(desk):
    Spi.speaks = {"one": ""}
    desk.comp.add("Alpha", "one", pid=77)
    s = desk.current()
    assert s is desk.current() and s.app == "Alpha" and s.pid == 77 and s.twin().key == s.key and not isinstance(s, D.BlindScreen)
    desk.comp.add("Beta", "two")
    b = desk.current()
    assert isinstance(b, D.BlindScreen) and b.rows == [] and b.key != s.key and b is desk.current()
    for do in (lambda: b.press(Row(1, "button", "x")), lambda: b.set(Row(1, "field", "x"), "y"), lambda: b.menu(["File"]), lambda: b.replace("x")):
        with pytest.raises(Trouble, match="does not tell me"):
            do()


def test_it_begins_to_speak_later(desk):
    desk.comp.add("Alpha", "one")
    key = desk.current().key
    Spi.speaks = {"one": ""}
    desk._made = {k: (s, at - 10) for k, (s, at) in desk._made.items()}
    assert not isinstance(desk.current(), D.BlindScreen) and desk.current().key == key


def test_a_window_without_a_process_or_a_title(desk, monkeypatch):
    monkeypatch.setattr(Spi, "windows", classmethod(lambda c: [("node", 0, "Alpha", "", True), ("other", 0, "Beta", "", False)]))
    desk.comp.add("Alpha", "one")
    assert getattr(desk.current(), "node", None) == "node"


def test_not_the_other_window_of_the_same_program(desk, monkeypatch):
    Spi.speaks = {"one": ""}
    monkeypatch.setattr(Spi, "find", classmethod(lambda c, pid, title="", app="": "one"))
    desk.comp.add("Alpha", "one", pid=77)
    desk.comp.add("Alpha", "drawing", pid=77)
    assert isinstance(desk.current(), D.BlindScreen)


def test_a_dialog_with_the_title_of_its_parent(desk, monkeypatch):
    known = [("parent", 77, "Alpha", "Notes", True)]
    monkeypatch.setattr(Spi, "windows", classmethod(lambda c: list(known)))
    monkeypatch.setattr(Spi, "find", classmethod(lambda c, pid, title="", app="": known[0][0]))
    parent = desk.comp.add("Alpha", "Notes", pid=77)
    assert desk.current().node == "parent"
    dialog = desk.comp.add("Alpha", "Notes", pid=77)
    assert isinstance(desk.current(), D.BlindScreen)            # accessibility does not know it yet: never the parent in its place
    known[:] = [("parent", 77, "Alpha", "Notes", False), ("dialog", 77, "Alpha", "Notes", True)]
    desk._made = {k: (s, at - 10) for k, (s, at) in desk._made.items()}
    assert desk.current().node == "dialog"
    desk.comp.front(parent.handle)
    assert desk.current().node == "parent"
    desk.comp.act(dialog.handle, "close")
    assert desk.current().node == "parent"


def test_two_new_windows_with_one_title(desk, monkeypatch):
    known = [("a", 77, "Alpha", "Notes", False), ("b", 77, "Alpha", "Notes", True)]
    monkeypatch.setattr(Spi, "windows", classmethod(lambda c: list(known)))
    monkeypatch.setattr(Spi, "find", classmethod(lambda c, pid, title="", app="": "a"))
    first, second = desk.comp.add("Alpha", "Notes", pid=77), desk.comp.add("Alpha", "Notes", pid=77)
    assert desk.current().node == "b" and desk.screen(desk.same(first)).node == "a"
    third = desk.comp.add("Alpha", "Notes", pid=77, front=False)
    known += [("c", 77, "Alpha", "Notes", False), ("d", 77, "Alpha", "Notes", False)]
    desk.comp.add("Alpha", "Notes", pid=77, front=False)
    assert isinstance(desk.screen(desk.same(third)), D.BlindScreen)     # c or d?
    known[1:3] = [("b", 77, "Alpha", "Notes", False), ("c", 77, "Alpha", "Notes", True)]
    desk.comp.front(third.handle)
    assert desk.current().node == "c"                           # in front it is clear, and that is not put off
    assert desk.screen(desk.same(second)).node == "b"


def test_an_app_that_makes_its_accessibility_anew(desk):
    Spi.speaks = {"one": ""}
    desk.comp.add("Alpha", "one")
    s = desk.current()
    s.lost = True
    again = desk.current()
    assert again is not s and again.key == s.key and again is desk.current()


def test_blind_keys_and_mouse(desk):
    a = desk.comp.add("Alpha", at=Rect(10, 10, 80, 80))
    s = desk.current()
    desk.comp.add("Beta")
    s.type("hello")
    assert desk.comp.list[0].handle == a.handle             # brought to the front first
    s.key_press("ctrl+s")
    s.touch({"do": "point", "x": 20, "y": 30, "how": "double"})
    s.touch({"do": "drag", "from": [11, 11], "to": [50, 50], "seconds": 1})
    s.touch({"do": "wheel", "way": "up"})
    s.touch({"do": "hold", "keys": "w", "seconds": 99})
    s.scroll("down")
    assert desk.hands.did == [("type", "hello"), ("key", "ctrl+s"), ("click", 20, 30, "double"), ("drag", [(11, 11), (50, 50)], 1.0), ("wheel", 50, 50, "up", 3), ("hold", "w", 10.0), ("wheel", 50, 50, "down", 5)]
    for act in ({"do": "point", "x": 5, "y": 5}, {"do": "point"}, {"do": "point", "x": "a", "y": 1}, {"do": "drag", "from": [20, 20], "to": [500, 20]}, {"do": "point", "x": 20, "y": 20, "how": "twice"}, {"do": "burn", "x": 20, "y": 20}):
        with pytest.raises(Trouble):
            s.touch(act)
    with pytest.raises(Trouble, match="one line"):
        s.type("rm x\n")
    desk.comp.add("Beta")
    desk.comp.obeys = False
    with pytest.raises(Trouble, match="did not come to the front"):
        s.type("lost")
    desk.comp.list = []
    with pytest.raises(Trouble, match="is gone"):
        s.read()


def test_private(desk):
    desk.closed.all = [Shut("Beta")]
    desk.comp.add("Alpha")
    desk.comp.add("Beta", "my diary")
    s = desk.current()
    assert [w.title for w in desk.windows()] == ["(private)", "Alpha"] and "diary" not in repr(desk.windows())
    assert desk.closed.is_private(desk.windows()[0])
    for do in (s.read, lambda: s.type("x"), lambda: s.key_press("a"), lambda: s.touch({"do": "point", "x": 1, "y": 1})):
        with pytest.raises(Trouble, match="private"):
            do()
    assert desk.hands.did == []
    s.window("minimize")                                    # that is allowed
    desk.view(1)
    desk.comp.add("KeePassXC", "Passwords", bundle="org.keepassxc.keepassxc")
    assert desk.windows()[0].title == "(private)"
    with pytest.raises(Trouble, match="password managers"):
        desk.current().type("x")


def test_open(desk):
    s = desk.open("the alpha app")
    assert s.app == "Alpha" and desk.apps.started == [("alpha", None)] and desk.is_running("alpha") and not desk.is_running("beta") and not desk.is_running("nothing at all")
    desk.open("Beta")
    assert desk.open("alpha").key == s.key and len(desk.apps.started) == 2 and desk.comp.list[0].app == "Alpha"
    for bad in ("nothing at all", "/bin/sh", "file:x", "", "  "):
        with pytest.raises(Trouble):
            desk.open(bad)
    assert desk.window_of("beta").app == "Beta" and desk.comp.list[0].app == "Alpha"


@pytest.fixture
def focusing(monkeypatch):
    from terp import apps
    comp = Comp()
    store = Store(comp)
    monkeypatch.setattr(apps, "_born", lambda pid: "")
    monkeypatch.setattr(store, "_defaults_stamp", lambda: ())
    monkeypatch.setattr(store, "_of_process", lambda pid: None)
    desk = D.LinuxDesktop(comp, apps=store, closed=Closed(False), spi=False)
    monkeypatch.setattr(desk, "_talks", lambda pid: False)
    return desk


def test_focused_browser_opens_once_without_a_close_reference(focusing):
    d = focusing
    screen = d.open_focused("Fox")
    assert screen.is_browser and screen is d.current()
    assert d.open_identified("Fox") == (screen, None)
    assert d.apps.started == [("fox", None)]


def test_foreground_does_not_infer_a_window_on_an_empty_workspace(focusing):
    d = focusing
    first = d.comp.add("Alpha", "Same")
    target = d.current()
    assert d.foreground(target).handle == first.handle
    first.current = False
    assert d.current() is target
    assert d.foreground(target) is None
    second = d.comp.add("Alpha", "Same", pid=first.pid)
    assert d.foreground(target) is None
    assert d.foreground(d.current()).handle == second.handle


def test_focused_default_browser_uses_the_original_app_and_wayland_handle(focusing, monkeypatch):
    from terp import apps
    d = focusing
    monkeypatch.setattr(apps, "_omarchy", lambda: False)
    browser = d.apps.find("Fox")
    d.apps.default = lambda mime: browser

    def launch(app, url):
        d.comp.add(app.name).pid = 0               # the foreign-toplevel protocol has no PID
        d.apps.default = lambda mime: pytest.fail("resolved the browser again after launch")

    d.apps.then = launch
    screen = d.open_focused("browser")
    assert screen.is_browser and screen.pid == 0 and d.apps.started == [("fox", None)]


@pytest.mark.parametrize("app", ["Alpha", "Fox"])
def test_focused_app_may_have_several_windows(focusing, app):
    d = focusing
    first = d.comp.add(app, "Same")
    d.comp.add(app, "Same", pid=first.pid, front=False)
    d.comp.add("Beta")
    screen = d.open_focused(app)
    assert screen is d.current() and screen.app == app
    assert not d.apps.started and d.comp.did[-1] == ("activate", first.handle)


@pytest.mark.parametrize("mode", ["lost focus", "two active", "replaced", "duplicate handle", "class changed", "minimized",
                                  "no handle", "inferred", "private", "stop"])
def test_focused_app_rechecks_the_actual_foreground(focusing, monkeypatch, mode):
    d = focusing
    opened = d._open

    def change(*args, **kw):
        screen, app = opened(*args, **kw)
        w = d.comp.list[0]
        if mode == "lost focus":
            w.current = False                 # current() still falls back to this window
        elif mode == "two active":
            d.comp.add("Beta", front=False).current = True
        elif mode == "replaced":
            d.comp.add("Fox", w.title, pid=w.pid)
        elif mode == "duplicate handle":
            d.comp.add("Fox", front=False).handle = w.handle
        elif mode == "class changed":
            w.bundle = "unknown"              # same cached screen key and display name
        elif mode == "minimized":
            w.minimized = True
        elif mode == "no handle":
            w.handle = None
        elif mode == "inferred":
            w.behind_terppilot = True
            monkeypatch.setattr(d.comp, "windows", lambda: [w])
        elif mode == "private":
            d.closed.add("Fox")
        elif mode == "stop":
            d.until(lambda: True)
        return screen, app

    monkeypatch.setattr(d, "_open", change)
    with pytest.raises(Halt if mode == "stop" else Trouble):
        d.open_focused("Fox")
    assert d.apps.started == [("fox", None)]


@pytest.mark.parametrize("mode", ["learned", "ambiguous", "folder"])
def test_focused_app_needs_an_installed_identity(focusing, monkeypatch, mode):
    d = focusing
    if mode == "folder":
        monkeypatch.setattr(d.apps, "folder", lambda name: Path("Fox"))
    elif mode == "learned":
        d.apps.learn("unknown", d.apps.find("Fox"))
        d.comp.add("Other", "Fox", bundle="unknown")
    else:
        d.apps.list.append(App("another", "Other", wmclass="Fox"))
        d.comp.add("Fox")
    with pytest.raises(Trouble):
        d.open_focused("Fox")
    assert not d.apps.started


@pytest.mark.parametrize("mode", ["launch", "running", "executable", "shared executable", "unrelated", "ambiguous", "class collision",
                                  "settings", "terminal profile", "steam", "steam game", "changed class", "browser", "folder"])
def test_followup_uses_the_app_resolved_at_open(monkeypatch, mode):
    from fake import FakeBrain, FakeServices
    from terp import apps
    from terp.pilot import Pilot

    comp = Comp()
    store = Store(comp)
    desk = D.LinuxDesktop(comp, apps=store, spi=False)
    monkeypatch.setattr(apps, "desktops", lambda: ["kde"])
    monkeypatch.setattr(store, "_defaults_stamp", lambda: ())
    calculator = App("org.kde.kcalc", "KCalc", exec=["kcalc"], names=("kcalc",))
    store.list.append(calculator)
    request = "the calculator"
    if mode in ("executable", "shared executable"):
        # This Store has no files to scan. Supply the program index as on GNOME,
        # where neither the desktop ID nor its suffix names this window.
        gnome = App("org.gnome.Calculator", "Calculator", exec=["gnome-calculator"], names=("calculator",))
        store.list.append(gnome)
        store._programs[gnome.program] = [gnome]
        if mode == "shared executable":
            other = App("org.example.Other", "Other", exec=["gnome-calculator", "--other"], hidden=True)
            store.list.append(other)
            store._programs[gnome.program].append(other)
        store.then = lambda a, u: comp.add("gnome-calculator", bundle="gnome-calculator")
    elif mode == "settings":
        request = "settings"
        main = App("systemsettings", "System Settings", exec=["systemsettings"], names=("system settings",))
        shortcut = App("kcm_activities", "Activities", exec=["systemsettings", "kcm_activities"], hidden=True)
        store.list.extend([main, shortcut])
        store._programs["systemsettings"] = [main, shortcut]
        store.then = lambda a, u: comp.add(a.name, bundle="systemsettings")
    elif mode == "terminal profile":
        request = "Konsole"
        main = App("konsole", "Konsole", exec=["konsole"], names=("konsole",))
        work = App("work-terminal", "Work Terminal", exec=["konsole", "--profile", "Work"], hidden=True)
        store.list.extend([main, work])
        store._programs["konsole"] = [main, work]
        comp.add("Konsole", title="Work Terminal", bundle="konsole")
    elif mode in ("steam", "steam game"):
        request = "Steam" if mode == "steam" else "Racer"
        store.list.append(App("steam", "Steam", exec=["/usr/bin/steam", "%U"], names=("steam",), wmclass="Steam"))
        store.list.append(App("racer", "Racer", exec=["steam", "steam://rungameid/42"], names=("racer",), wmclass="Racer"))
    elif mode == "running":
        comp.add("KCalc", bundle="org.kde.kcalc")
    elif mode == "unrelated":
        # A newly learned window name is not proof of a launch.
        store.learn("different", calculator)
        comp.add("Other", bundle="different")
    elif mode == "ambiguous":
        comp.add("KCalc", bundle="kcalc")
        comp.add("KCalc", bundle="org.kde.kcalc")
    elif mode == "class collision":
        store.list.append(App("other", "Another Tool", wmclass="KCalc"))
    elif mode == "browser":
        request = "Fox"
    elif mode == "folder":
        request = "Downloads"
        files = App("files", "Downloads", names=("downloads",))
        store.list.append(files)
        monkeypatch.setattr(store, "folder", lambda name: Path("Downloads"))
        monkeypatch.setattr(store, "show", lambda path, token: store.start(files))

    class CloseOnly(FakeServices):
        def serve(self, step, screen):
            assert step == dict(do="pc", act="close")
            screen.window("close")
            return super().serve(step, screen)

    brain = FakeBrain()
    p = Pilot(desk, CloseOnly(), lambda: brain, lambda web: brain)
    p._rest = lambda _: p._check()
    assert p.run("Open " + request, quick=mode == "running").status == "done"
    assert len(comp.list) >= 1
    if mode == "terminal profile":
        assert not store.started and len(comp.list) == 1
        p.approve = lambda question: pytest.fail("ask which app before offering to close the terminal")
    if mode == "changed class":
        # The desktop can reuse its cached Screen while the compositor
        # reports the same display name and a different application id.
        comp.list[0].bundle = "another-tool"
    monkeypatch.setattr(store, "find", lambda *a, **kw: pytest.fail("resolved again after open"))
    result = p.run("Shut it down")
    assert not brain.asked and not p.wrong
    if mode in ("launch", "running", "executable", "settings", "steam"):
        assert result.status == "done" and not comp.list and p.services.did == [dict(do="pc", act="close")]
    else:
        assert result.status == "ask" and comp.list and not p.services.did


def test_open_waits_for_a_slow_one(desk):
    desk.apps.then = lambda a, u: threading.Timer(.2, lambda: desk.comp.add(a.name, front=False)).start()
    desk.comp.add("Beta")
    assert desk.open("alpha").app == "Alpha" and desk.comp.list[0].app == "Alpha"


def test_a_window_manager_that_is_busy(desk):
    real, calls = desk.comp.windows, []
    def busy():
        calls.append(1)
        if len(calls) in (4, 5):
            raise Trouble("it does not answer")
        return real()
    desk.comp.windows = busy
    desk.apps.then = lambda a, u: (calls.clear(), calls.extend([1] * 3), threading.Timer(.1, lambda: desk.comp.add(a.name)).start())
    assert desk.open("alpha").app == "Alpha" and len(calls) > 5


def test_a_window_manager_that_freezes_while_the_app_starts(desk):
    """KWin 5 does with Chrome: longer than an app may take, and once more when the window is there."""
    real, began, calls = desk.comp.windows, [], []
    def windows():
        if began and (time.monotonic() - began[0] < .9 or len(calls) == 1 and calls.append(2) is None):
            time.sleep(.05)
            raise Trouble("KWin does not answer")
        if began:
            calls.append(1)
        return real()
    def then(app, url):
        began.append(time.monotonic())
        desk.comp.add("Alpha", "one", front=False)
    desk.comp.add("Beta")
    desk.apps.then, desk.comp.windows = then, windows
    assert desk.open("alpha").title == "one" and desk.current().title == "one"


def test_open_that_does_not_come(desk):
    desk.apps.then = lambda a, u: None
    with pytest.raises(Trouble, match="Alpha was started, but no window came up"):
        desk.open("alpha")


def test_open_is_given_up(desk):
    desk.apps.then = lambda a, u: None
    t = time.monotonic()
    desk.until(lambda: time.monotonic() - t > .1)
    with pytest.raises(Halt):
        desk.open("alpha")
    assert time.monotonic() - t < .4


def test_open_minimized(desk):
    w = desk.comp.add("Alpha")
    w.current, w.minimized = False, True
    desk.comp.activate = lambda h: (setattr(w, "minimized", False), desk.comp.front(h))
    assert desk.open("alpha").app == "Alpha" and desk.apps.started == []


def test_quit(desk):
    desk.open("alpha")
    desk.comp.add("Alpha", "second")
    desk.quit("Alpha")
    assert desk.comp.list == []
    with pytest.raises(Trouble, match="is not open"):
        desk.quit("Alpha")


def test_quit_that_asks(desk, monkeypatch):
    desk.open("alpha")
    desk.comp.closes = False
    real = time.monotonic
    began = real()
    monkeypatch.setattr(D.time, "monotonic", lambda: began + (real() - began) * 30)
    with pytest.raises(Trouble, match="still open. It may be asking about unsaved work"):
        desk.quit("Alpha")


def test_go(desk):
    Spi.speaks = {"Fox": "https://www.example.com/x"}
    s = desk.go("example.com/x")
    assert s.url == "https://www.example.com/x" and desk.apps.started == [("fox", "https://example.com/x")]
    for bad in ("file:///etc/passwd", "javascript:alert(1)", "--new-window", "/bin/sh"):
        with pytest.raises(Trouble, match="not a web address"):
            desk.go(bad)
    assert len(desk.apps.started) == 1


def test_go_in_an_open_browser(desk):
    Spi.speaks = {"Fox": "https://old.org"}
    desk.comp.add("Fox")
    desk.comp.add("Alpha")
    desk.apps.then = lambda a, u: Spi.speaks.update(Fox=u)          # a new tab in the window that is there, which stays behind
    s = desk.go("https://twitter.com/a")
    assert s.app == "Fox" and desk.comp.list[0].app == "Fox" and D._related(D.site(s.url), "x.com")


def png(w, h, colour):
    import gi
    gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import GdkPixbuf
    p = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, w, h)
    p.fill(colour)
    return bytes(p.save_to_bufferv("png", [], [])[1])


def pixel(data, x, y):
    from gi.repository import GdkPixbuf
    load = GdkPixbuf.PixbufLoader()
    load.write(data)
    load.close()
    p = load.get_pixbuf()
    at = y * p.get_rowstride() + x * p.get_n_channels()
    return tuple(p.get_pixels()[at:at + 3])


def test_pictures(desk):
    pytest.importorskip("gi")
    desk.comp.shot = lambda area: png(*(area[2:] if area else (200, 100)), 0xff0000ff)
    desk.comp.add("Alpha", at=Rect(50, 0, 100, 100))
    data, at = desk.picture(desk.current())
    assert at == Rect(50, 0, 100, 100) and D.size(data) == (100, 100)
    data, at = desk.picture()
    assert at == Rect(0, 0, 200, 100) and pixel(data, 5, 5) == (255, 0, 0)
    # a private window is black, except where another one lies over it
    desk.closed.all = [Shut("Beta")]
    desk.comp.add("Beta", at=Rect(0, 0, 100, 100))
    desk.comp.front(desk.comp.list[-1].handle)
    assert [w.app for w in desk.windows()] == ["Alpha", "(private)"] or desk.windows()[0].app == "Alpha"
    data, _ = desk.picture()
    assert pixel(data, 10, 10) == (0, 0, 0) and pixel(data, 60, 10) == (255, 0, 0) and pixel(data, 180, 10) == (255, 0, 0) and desk.hidden() == [Rect(0, 0, 100, 100)]
    desk.comp.front(next(w.handle for w in desk.comp.list if w.app == "Beta"))
    with pytest.raises(Trouble, match="private"):
        desk.picture(desk.current())


def test_picture_from_the_portal(desk):
    pytest.importorskip("gi")
    desk.comp.add("Alpha", at=Rect(50, 0, 100, 50))
    desk._portal = lambda: png(400, 200, 0x00ff00ff)                 # a scaled screen
    data, at = desk.picture(desk.current())
    assert at == Rect(50, 0, 100, 50) and D.size(data) == (200, 100)
    def no(): raise Trouble("the user said no")
    desk._portal = no
    with pytest.raises(Trouble, match="no pictures here"):
        desk.picture()


def test_whole_screen(desk):
    s = desk.whole(1)
    s.touch({"do": "point", "x": 199, "y": 99})
    with pytest.raises(Trouble):
        s.touch({"do": "point", "x": 200, "y": 0})
    with pytest.raises(Trouble, match="whole screen"):
        s.type("x")
    desk.comp.add("KeePassXC", bundle="keepassxc")
    with pytest.raises(Trouble, match="stay out"):
        s.touch({"do": "drag", "from": [150, 50], "to": [50, 50]})
    with pytest.raises(Trouble):
        s.touch({"do": "hold", "keys": "a"})
    assert len(desk.hands.did) == 1
    with pytest.raises(Trouble, match="no screen 2"):
        desk.whole(2)


def test_without_a_window_manager(monkeypatch, tmp_path):
    monkeypatch.setenv("TERPPILOT_HOME", str(tmp_path))
    monkeypatch.setattr(Spi, "speaks", {"Alpha": "", "Beta": ""})
    desk = D.LinuxDesktop(None, apps=Store(None), hands=Mice(), closed=Closed(False), spi=Spi)
    assert desk.name == "plain" and [(w.title, w.current) for w in desk.windows()] == [("Alpha", True), ("Beta", False)] and desk.current().title == "Alpha"
    with pytest.raises(Trouble, match="not here"):
        desk.view(2)
    desk._spi_module = False
    with pytest.raises(Trouble, match="can't see the windows"):
        desk.windows()


def test_two_that_fit(desk, monkeypatch):
    monkeypatch.setattr(desk.apps, "find", lambda n, loose=True: (_ for _ in ()).throw(Ambiguous(desk.apps.list[:2])))
    assert desk.has("editor") and not desk.is_running("editor")
    with pytest.raises(Trouble, match="Alpha and Beta. Say which one"):
        desk.open("editor")


@pytest.mark.parametrize("env, first", [
    (dict(DISPLAY=":0"), "x11"), (dict(DISPLAY=":0", XDG_CURRENT_DESKTOP="KDE", XDG_SESSION_TYPE="x11"), "x11"), (dict(WAYLAND_DISPLAY="w", DISPLAY=":0", SWAYSOCK="s"), "sway"), (dict(WAYLAND_DISPLAY="w", HYPRLAND_INSTANCE_SIGNATURE="s"), "hyprland"),
    (dict(WAYLAND_DISPLAY="w", XDG_CURRENT_DESKTOP="KDE"), "kwin"), (dict(WAYLAND_DISPLAY="w", DISPLAY=":0", XDG_CURRENT_DESKTOP="ubuntu:GNOME"), "gnome"), (dict(WAYLAND_DISPLAY="w", XDG_CURRENT_DESKTOP="COSMIC"), "wlr"), ({}, None)])
def test_which_desktop(env, first):
    assert (D.order(env) or [None])[0] == first


def test_a_broken_one_does_not_stop_the_others(monkeypatch):
    class Bad:
        here = staticmethod(lambda: 1 / 0)
    monkeypatch.setattr(D, "_class", lambda kind: {"kwin": Bad, "wlr": type("Good", (Comp,), {"here": staticmethod(lambda: True)})}.get(kind))
    assert D.compositor(dict(WAYLAND_DISPLAY="w", XDG_CURRENT_DESKTOP="KDE")).name == "fake"
    assert D.compositor({}) is None


def test_without_a_window_manager_it_says_what_is_missing(monkeypatch, tmp_path):
    monkeypatch.setattr(D, "_LATE", .3)
    monkeypatch.setattr(Spi, "speaks", {"one": ""})
    comp = Comp()
    def none(): raise Trouble("this desktop has no portal for that")
    d = D.LinuxDesktop(None, apps=Store(comp), closed=Closed(False), spi=Spi, portal=none)
    for do, words in ((lambda: d.open("beta"), "Beta was started, but I can't see its window"), (d.whole, "does not tell me about its screens"), (d.picture, "xdg-desktop-portal")):
        with pytest.raises(Trouble, match=words):
            do()
    d._spi_module = False
    for do in (d.windows, d.current, d.picture, lambda: d.open("beta"), lambda: d.quit("beta"), lambda: d.view(1)):
        with pytest.raises(Trouble, match="terppilot doctor"):
            do()


def test_a_window_that_closes_while_it_is_read(desk):
    class Reads(Spi.AtspiScreen):
        def _read(self, *a): self.rows = []
        def _gone(self): self.rows = []
        def _place(self): return self.more["frame"]()
        read = lambda self: self._read()                        # noqa: E731
    Spi.speaks = {"one": ""}
    old, Spi.AtspiScreen = Spi.AtspiScreen, Reads
    try:
        desk.comp.add("Alpha", "one")
        s = desk.current()
        s.read()                                                # empty, but there
        desk.comp.list = []
        with pytest.raises(Trouble, match="gone"):
            s.read()
    finally:
        Spi.AtspiScreen = old

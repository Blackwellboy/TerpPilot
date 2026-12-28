import importlib.util
import json
import os
import re
import shutil
from pathlib import Path

import pytest

from terp.core import Rect, Trouble, Unsure
from terp.desktops import gnome as g

EXT = g.SOURCE / g.UUID


def window(id, program="org.gnome.Calculator", **more):
    return {"id": id, "pid": 10 + id, "app_id": program, "app": program.rsplit(".", 1)[-1], "wm_class": program, "gtk_id": "", "title": f"Window {id}", "frame": [0, 0, 100, 100], "buffer": [-9, -9, 118, 118], "monitor": 0,
            "workspace": 0, "here": True, "minimized": False, "maximized": False, "fullscreen": False, "focused": False, "above": False, "parent": 0, "x11": False, **more}


class Shell:
    """A shell that answers from a list."""
    def __init__(self, *windows):
        self.windows, self.asked = list(windows), []

    def call(self, method, sig="()", *args, **_):
        self.asked.append((method, *args))
        if method == "Activate":
            for w in self.windows:
                w["focused"] = w["id"] == args[0]

    def json(self, method, sig="()", *args, **_):
        self.asked.append((method, *args))
        if method == "List":
            return self.windows
        if method == "Act" and args[1] == "minimize":
            self.windows[0]["minimized"] = True
        if method == "Act" and args[1] == "left half":
            self.windows[0]["frame"] = [0, 30, 640, 700]        # it did not want to be smaller
            return [0, 30, 500, 700]
        if method == "Act" and args[1] == "right half":
            return [500, 30, 500, 700]


@pytest.fixture
def shell(monkeypatch):
    def make(*windows):
        s = Shell(*windows)
        monkeypatch.setattr(g, "door", s)
        return s
    return make


def test_order_and_own_windows(shell):
    shell(window(1, "io.github.onlyterp.TerpPilot", focused=True), window(2, here=False), window(3, minimized=True), window(4, title="a \n b"), window(5, "", wm_class="terppilot"), window(6, "", wm_class="XTerm", app=""))
    ws = g.Gnome().windows()
    assert [(w.handle, w.number, w.current) for w in ws] == [(4, 1, True), (6, 2, False), (2, 3, False), (3, 4, False)]
    assert ws[0].behind_terppilot
    assert ws[0].title == "a b" and ws[0].bundle == "org.gnome.calculator" and ws[0].buffer == Rect(-9, -9, 118, 118) and ws[1].app == "XTerm" and ws[1].bundle == "xterm"


def test_a_page_about_terppilot_is_no_own_window(shell):
    shell(window(1, "firefox", title="TerpPilot on GitHub", focused=True))
    assert g.Gnome().windows()[0].current


def test_nothing_is_current_on_an_empty_workspace(shell):
    shell(window(1, minimized=True), window(2, here=False))
    assert not any(w.current for w in g.Gnome().windows())


def test_acts(shell):
    s = shell(window(1))
    n = g.Gnome()
    n.activate(1)
    n.act(1, "minimize")
    n.act(1, "left half")                       # its smallest size is larger, and it stands where it should
    with pytest.raises(Trouble, match="moved"):
        n.act(1, "right half")
    with pytest.raises(Trouble, match="gone"):
        n.activate(7)
    with pytest.raises(Trouble, match="maximize"):
        n.act(1, "maximize")
    n.act(1, "leave full screen")
    assert s.asked[-2] == ("Act", 1, "leave fullscreen")


@pytest.mark.parametrize("text, want", [("ctrl+alt+l", "<Control><Alt>l"), ("super+alt+space", "<Alt><Super>space"), ("ctrl+shift+f9", "<Control><Shift>F9"), ("ctrl+1", "<Control>1"), ("ctrl+pagedown", "<Control>Next")])
def test_accelerator(text, want):
    assert g.accelerator(text) == want


def test_accelerator_that_gnome_does_not_take():
    for text in ("altgr+x", "super"):
        with pytest.raises(Trouble):
            g.accelerator(text)


def test_errors_become_sentences(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))
    monkeypatch.setattr(g, "bus", lambda: "bus")
    monkeypatch.setattr(g, "state", lambda: "off")
    d = g.Door()
    with pytest.raises(Trouble, match="switched off"):              # no token
        d.call("List")
    (tmp_path / "terppilot-shell-token").write_text("abc")

    class Bus(str):
        is_closed = staticmethod(lambda: False)
    here = Bus("bus")
    monkeypatch.setattr(g, "bus", lambda: here)
    asked = []

    def ask(path, face, method, sig="()", args=(), wait=2.0, **_):
        asked.append((method, *args))
        if method == "Hello":
            return
        raise errors.pop(0) if errors else AssertionError
    monkeypatch.setattr(g, "_ask", ask)
    errors = [g.Refused(g.NAME + ".Error", "that window is gone")]
    with pytest.raises(Trouble, match="^that window is gone$"):
        d.call("Activate", "(t)", 1, acts=True)
    assert asked == [("Hello", "abc"), ("Activate", 1)]
    errors = [g.Refused("Timeout", "")]
    with pytest.raises(Unsure):
        d.call("Activate", "(t)", 1, acts=True)
    errors = [g.Refused("Timeout", "")]
    with pytest.raises(Trouble):
        d.call("List")
    asked.clear()
    errors = [g.Refused(g.NAME + ".Error", "say Hello first, with the token"), g.Refused("org.freedesktop.DBus.Error.UnknownMethod", "")]
    with pytest.raises(Trouble, match="switched off"):
        d.call("List")
    assert [a[0] for a in asked] == ["List", "Hello", "List"]


def test_install(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    monkeypatch.setenv("XDG_DATA_DIRS", str(tmp_path / "none"))
    assert not g.installed()
    for version, first in ((46, "45"), (42, "42")):
        monkeypatch.setattr(g, "_version", lambda: version)
        to = g.install()
        assert g.installed() and json.loads((to / "metadata.json").read_text())["shell-version"][0] == first
        assert sorted(p.name for p in to.parent.iterdir()) == [g.UUID] and sorted(p.name for p in to.iterdir()) == ["extension.js", "metadata.json"]


def test_there_is_advice_for_every_state():
    code = Path(g.__file__).read_text("utf-8")
    states = set(re.findall(r'return "([a-z ]+)"', code[code.index("def state()"):code.index("def enabled()")])) | {"broken", "off"}
    assert states - {"on"} == set(g._ADVICE)


def test_the_old_folder_is_up_to_date():
    spec = importlib.util.spec_from_file_location("old", g.SOURCE / "old.py")
    old = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(old)
    for name, text in old.make().items():
        assert (g.SOURCE / "old" / g.UUID / name).read_text("utf-8") == text, "run gnome-extension/old.py"


def test_what_python_calls_is_there():
    """Same names and the same kinds of values on both sides."""
    js, py = (EXT / "extension.js").read_text("utf-8"), Path(g.__file__).read_text("utf-8")
    takes = {name: "(" + "".join(re.findall(r'type="([^"]+)" direction="in"', body)) + ")" for name, body in re.findall(r'<method name="(\w+)">(.*?)</method>', js)}
    for name, sig in re.findall(r'door\.(?:call|json)\("(\w+)"(?:, "(\([^"]*\))")?', py):
        assert takes[name] == (sig or "()"), name
    for name in takes:
        assert re.search(rf"^    (?:async )?{name}\(", js, re.M), name
    assert g.PATH in js and g.NAME in js


def test_disable_gives_everything_back():
    """What extensions.gnome.org asks for, as far as a text tells: each connect has its disconnect in the same class, and nothing is left out in destroy()."""
    js = (EXT / "extension.js").read_text("utf-8")
    for part in re.split(r"\n(?=(?:export default )?class )", js)[1:]:
        assert ("connect(" in part) == ("disconnect(" in part)
        assert ("timeout_add" in part or "idle_add" in part) == ("source_remove" in part)
    for bad in ("eval(", "log(", "spawn", "St.Clipboard", "imports.", "console."):
        assert bad not in js


@pytest.mark.skipif(not shutil.which("gjs"), reason="no gjs")
def test_the_code_can_be_read(tmp_path):
    from subprocess import run
    check = tmp_path / "check.js"
    check.write_text("const {GLib} = imports.gi; new Function(new TextDecoder().decode(GLib.file_get_contents(ARGV[0])[1])); print('fine');")
    r = run(["gjs", str(check), str(g.SOURCE / "old" / g.UUID / "extension.js")], capture_output=True, text=True, timeout=20, env={**os.environ, "HOME": str(tmp_path)})
    assert r.stdout == "fine\n", r.stderr

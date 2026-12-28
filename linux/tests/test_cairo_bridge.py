"""GTK needs a Cairo context converter even when both Python modules are present."""
import json
import sys
from importlib.machinery import ModuleSpec
from types import ModuleType, SimpleNamespace

import pytest

from terp import doctor
from terp.ui import look


@pytest.fixture
def drawing(monkeypatch):
    state = SimpleNamespace(bridge=False, started=[], probes=[])

    def require(name, symbol=None):
        state.probes.append((name, symbol))
        if not state.bridge and (name, symbol) == ("cairo", "Context"):
            raise ImportError("no context converter")

    def noop(*args):
        pass

    for name in ("gi", "gi.repository", "cairo"):
        mod = ModuleType(name)
        mod.__spec__ = ModuleSpec(name, None)
        monkeypatch.setitem(sys.modules, name, mod)
    gi = sys.modules["gi"]
    gi.require_foreign = require
    gi.require_version = noop
    repo = gi.repository = sys.modules["gi.repository"]
    repo.GLib = SimpleNamespace(set_prgname=noop, set_application_name=noop)
    repo.Gdk = SimpleNamespace(set_program_class=noop)
    repo.Pango = repo.PangoCairo = object()
    settings = SimpleNamespace(get_property=lambda _: "", set_property=noop, connect=noop)

    def init_check(args):
        state.started.append(True)
        return True, []

    repo.Gtk = SimpleNamespace(init_check=init_check, Settings=SimpleNamespace(get_default=lambda: settings))
    for name in ("Gtk", "Gdk", "GLib", "Pango", "PangoCairo", "cairo"):
        monkeypatch.setattr(look, name, None, raising=False)
    monkeypatch.setattr(look, "KIND", "")
    monkeypatch.setattr(look, "choose", lambda: "x11")
    monkeypatch.setattr(look, "_style", noop)
    monkeypatch.setattr(look, "_icon_ok", lambda: False)
    monkeypatch.setenv("GDK_BACKEND", "fixture")
    monkeypatch.setenv("GTK_THEME", "fixture")
    return state


@pytest.mark.parametrize("manager,packages", enumerate((
    "python3-gi-cairo python3-cairo", "python3-cairo", "python-cairo",
    "python3-cairo python3-gobject-cairo", "py3-cairo",
)))
def test_doctor_requires_the_converter(drawing, monkeypatch, capsys, manager, packages):
    rows = [r for r in doctor.listed() if "python3-gi-cairo" in r[4].split()]
    assert len(rows) == 1 and rows[0][:2] == ["all", "must"]
    monkeypatch.setattr(doctor, "listed", lambda: rows)
    monkeypatch.setattr(doctor, "manager", lambda: manager)
    monkeypatch.setattr(doctor, "settings", lambda: {"ears": "off"})
    monkeypatch.setattr(doctor, "wayland", lambda: False)
    monkeypatch.setattr(doctor, "CHECKS", (doctor.packages,))
    assert doctor.main(["--json"]) == 1
    result = json.loads(capsys.readouterr().out)
    check, = result["checks"]
    assert not result["ok"] and check["needed"] and check["detail"].startswith(packages + " for ")
    drawing.bridge = True
    assert doctor.main(["--json"]) == 0
    assert json.loads(capsys.readouterr().out)["ok"]
    assert not drawing.started


def test_start_retries_after_converter_repair(drawing):
    with pytest.raises(RuntimeError, match="Cairo.*terppilot doctor"):
        look.start()
    assert not look.KIND and not drawing.started
    drawing.bridge = True
    assert look.start() == look.start() == "x11"
    assert drawing.started == [True]
    assert drawing.probes == [("cairo", "Context")] * 2


@pytest.mark.parametrize("missing", ["cairo", "gi", "require_foreign"])
def test_drawing_package_needs_both_modules_and_bridge_api(drawing, monkeypatch, missing):
    drawing.bridge = True
    if missing == "require_foreign":
        monkeypatch.delattr(sys.modules["gi"], missing)
    else:
        monkeypatch.setitem(sys.modules, missing, None)
    assert not doctor.there("py:cairo")
    assert doctor.there("py:json,re")

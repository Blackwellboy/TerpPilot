"""The window. What needs a desktop starts an X server of its own that nobody sees, in a program of its own: GTK is started once, and stays."""
import os
import shutil
import socket
import struct
import subprocess
import sys
import textwrap
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from terp.ui import bar, look          # noqa: E402

SCREEN = (0, 0, 1920, 1080)


@pytest.mark.parametrize("at", [(100, 900, 200, 56), (1600, 40, 200, 56), (860, 1000, 200, 56), (900, 20, 120, 56)])
def test_it_stays_where_it_was_dragged(at):
    s = bar.spot_of(at, SCREEN)
    x, y = bar.point_of(s, SCREEN, 420)
    px, py, w, h = at
    assert (x, y) == ({-1: px, 0: px + w / 2, 1: px + w}[s["side"]], py if s["top"] else py + h)


def test_a_smaller_screen_still_shows_all_of_it():
    s = bar.spot_of((1650, 30, 260, 56), SCREEN)
    x, y = bar.point_of(s, (0, 0, 800, 600), 420)
    assert 420 + 8 <= x <= 792 and 8 <= y <= 540
    x, y = bar.point_of(dict(side=-1, top=False, x=5000, y=5000), (0, 0, 800, 600), 420)
    assert x + 420 <= 792 and y >= 60


def test_spots_that_make_no_sense_are_not_used():
    assert bar.good_spot(dict(side=0, top=True, x=1, y=2))
    assert not bar.good_spot(dict(side="left")) and not bar.good_spot(None) and not bar.good_spot([1])


def test_asks_wayland_what_it_has(tmp_path):
    at = str(tmp_path / "w")
    s = socket.socket(socket.AF_UNIX)
    s.bind(at)
    s.listen(1)

    def serve():
        c, _ = s.accept()
        c.recv(100)
        name = b"zwlr_layer_shell_v1\0"
        name += b"\0" * (-len(name) % 4)
        body = struct.pack("=II", 7, 20) + name + struct.pack("=I", 4)
        msg = struct.pack("=II", 2, (8 + len(body)) << 16) + body + struct.pack("=III", 3, 12 << 16, 0)
        c.sendall(msg[:13])
        c.sendall(msg[13:])
    threading.Thread(target=serve, daemon=True).start()
    assert look.wayland_globals(at) == {"zwlr_layer_shell_v1"}
    assert look.wayland_globals(str(tmp_path / "nothing")) == set()


def test_a_wayland_that_says_nothing_does_not_hold_it_up(tmp_path):
    at = str(tmp_path / "w")
    s = socket.socket(socket.AF_UNIX)
    s.bind(at)
    s.listen(1)
    assert look.wayland_globals(at, .2) == set()


def test_which_display(monkeypatch):
    monkeypatch.setattr(look, "wayland_globals", lambda *a: {"wl_compositor"})
    monkeypatch.delenv("TERPPILOT_UI", raising=False)
    monkeypatch.setenv("WAYLAND_DISPLAY", "x")
    monkeypatch.setenv("DISPLAY", ":1")
    assert look.choose() == "x11"               # GNOME
    monkeypatch.delenv("DISPLAY")
    assert look.choose() == "wayland"
    monkeypatch.delenv("WAYLAND_DISPLAY")
    assert look.choose() == ""


def run(code: str, tmp_path) -> str:
    """`code` is the body of a function that runs beside the window. `later()` waits until all that was asked for has been done."""
    pytest.importorskip("gi")
    if not shutil.which("Xvfb"):
        pytest.skip("no Xvfb")
    r, w = os.pipe()
    x = subprocess.Popen(["Xvfb", "-displayfd", str(w), "-screen", "0", "1280x800x24", "-nolisten", "tcp"], pass_fds=(w,), stderr=subprocess.DEVNULL)
    os.close(w)
    try:
        with os.fdopen(r) as f:
            display = ":" + f.readline().strip()
        head = """
            import sys, threading, time
            sys.path.insert(0, %r)
            from terp.ui import Ui
            told, went, asked = [], [], []
            DATA = {}
            ui = Ui({"spots": {}}, lambda w: DATA.get(w), lambda w, **k: went.append((w, k)) or "")
            ui.on_submit = lambda t: told.append(("submit", t)); ui.on_stop = lambda: told.append(("stop",)); ui.on_talk = lambda: told.append(("talk",)); ui.on_setting = lambda k, v: told.append((k, v))
            def later(s=.05):
                e = threading.Event(); ui._soon(e.set); assert e.wait(10); time.sleep(s)
            def body():
        """ % str(ROOT)
        tail = """
            bad = []
            def go():
                try:
                    body()
                except BaseException:
                    import traceback; bad.append(traceback.format_exc())
                finally:
                    ui.quit()
            threading.Thread(target=go, daemon=True).start()
            ui.run()
            print(bad[0] if bad else "fine")
        """
        text = textwrap.dedent(head) + textwrap.indent(textwrap.dedent(code).strip(), "    ") + "\n" + textwrap.dedent(tail)
        env = {k: v for k, v in os.environ.items() if k not in ("WAYLAND_DISPLAY", "TERPPILOT_UI", "DBUS_SESSION_BUS_ADDRESS")} | dict(DISPLAY=display, XDG_RUNTIME_DIR=str(tmp_path), NO_AT_BRIDGE="1", GSETTINGS_BACKEND="memory", DBUS_SESSION_BUS_ADDRESS="disabled:")
        p = subprocess.run([sys.executable, "-c", text], env=env, capture_output=True, text=True, timeout=60)
        assert p.stdout.strip().endswith("fine"), p.stdout + p.stderr
        assert "Traceback" not in p.stderr, p.stderr
        return p.stderr
    finally:
        x.terminate()
        x.wait(10)


def test_questions(tmp_path):
    run("""
        ui.ask("Send this?", asked.append); later()
        assert ui.shown == "asking" and ui._bar.asked.get_text() == "Send this?"
        ui._soon(ui._bar.b_yes.clicked); later(.1)
        assert asked == [], "a click that was on its way is no yes"
        time.sleep(.5); ui._soon(ui._bar.b_yes.clicked); later(.1)
        assert asked == [True]
        ui.ask("One", asked.append); ui.ask("Two", asked.append); later(.1)
        assert asked == [True, None]
        ui._soon(ui._bar.b_no.clicked); later(.1)
        assert asked == [True, None, False], asked
        ui.answered(True); later(.1)
        assert len(asked) == 3, "nothing is open any more"
        ui.ask("Three", asked.append); ui.answered(True); later(.1)
        assert asked[-1] is True
        ui.ask("Four", asked.append); ui.clear(); later(.1)
        assert asked[-1] is None and ui.shown == "hidden"
        assert not ui._bar.has_keys
    """, tmp_path)


def test_typing_and_what_comes_meanwhile(tmp_path):
    run("""
        ui.show("typing"); later()
        ui._soon(ui._bar.entry.set_text, "write to Dana"); ui.words("something heard"); ui.show("done", text="An old job"); later()
        assert ui.shown == "typing" and ui._bar.entry.get_text() == "write to Dana", "what is being written stays"
        ui.ask("Send?", asked.append); later()
        assert ui.shown == "asking"
        ui.answered(False); ui.show("typing"); later()
        assert ui._bar.entry.get_text() == "write to Dana"
        ui._soon(ui._bar._send); later(.1)
        assert ("submit", "write to Dana") in told and ui.shown == "working"
        ui._soon(ui._bar.b_stop.clicked); later(.1)
        assert ("stop",) in told
        ui.show("typing"); ui._soon(ui._bar.leave); later()
        assert ui.shown == "hidden"
    """, tmp_path)


def test_manual_approval_keeps_the_buttons(tmp_path):
    run("""
        ui.setting("manual_approval", True)
        ui.ask("Send?", asked.append); ui.show("typing"); later()
        assert ui.shown == "asking" and not ui._bar.has_keys and not asked
        assert "Click Yes" in ui._bar.sub
        ui._soon(ui._bar.b_no.clicked); later(.1)
        assert asked == [False]
    """, tmp_path)


def test_talk_during_setup_keeps_the_current_step_until_done(tmp_path):
    run("""
        ui.first_start(); later()
        w = ui._window
        for step in (1, 2, 3):
            ui._soon(w.next.clicked); later()
            assert w.step == step
        done = w.next
        ui.first_start(); later()
        assert w.page == "welcome" and w.next is done and not ui.get("ready")
        ui._soon(w.win.close); later()
        assert not ui.settings_open
        ui.first_start(); later()
        assert ui.settings_open and w.page == "welcome" and w.step == 3
        ui._soon(w.next.clicked); ui.first_start(); later()  # queued before Done was saved
        assert w.page == "home" and w.step == 0 and ui.get("ready")
        assert ("ready", True) in told and ("talk",) not in told
    """, tmp_path)


def test_setup_for_typing_skips_the_talk_shortcut(tmp_path):
    run("""
        ui.settings["ears"] = "off"
        ui.first_start(); later()
        w = ui._window
        for _ in range(3):
            ui._soon(w.next.clicked); later()
        def labels(widget):
            if hasattr(widget, "get_text"):
                yield widget.get_text()
            if hasattr(widget, "get_children"):
                for child in widget.get_children():
                    yield from labels(child)
        assert "Type your first request" in labels(w.scroll)
    """, tmp_path)


def test_from_many_threads_and_all_pages(tmp_path):
    run("""
        DATA.update(history=[dict(at=time.time() - 90000 * i, goal="g<b>%d" % i, say="s", status="done", ms=5, used_model=False, steps=["a"]) for i in range(5)],
                    routines=[dict(name="x", goals=["a", "b"])], notes=["n & m"], private=["Slack"], health=[dict(name="Mic", ok=False, needed=True, about="", fix="Plug one in")], brains=[dict(id="claude", signed=False), dict(id="server")])
        def many():
            for i in range(200):
                ui.level(i % 10 / 10); ui.words("w" * i)
                if i % 20 == 0: ui.step("s", None); ui.show("working", text="x"); ui.numbers([(i, i, 20, 20), None]); ui.mark((5, 5, 50, 20), "m"); ui.numbers([])
        ts = [threading.Thread(target=many) for _ in range(4)]
        [t.start() for t in ts]; [t.join() for t in ts]; later()
        for p in "home brain voice screen private history routines memory health about welcome nonsense".split():
            ui.open_settings(p); later(.05)
        ui.refresh("history"); later()
        ui.clear(); time.sleep(1); later()
        assert not ui._overlay.panes and not ui._bar.win.get_visible()
    """, tmp_path)


def test_sound_check_button(tmp_path):
    run("""
        from terp.ui import look
        def find(w, name):
            kind = look.Gtk.ComboBoxText if name == "How loud Terp speaks" else look.Gtk.Button
            if isinstance(w, kind) and w.get_accessible() and w.get_accessible().get_name() == name: return w
            for c in (w.get_children() if isinstance(w, look.Gtk.Container) else []):
                if got := find(c, name): return got
        def at(name, do=lambda w: None):
            box = []; ui._soon(lambda: (box.append((lambda w: (do(w), w.get_visible()))(find(ui._window.win, name))))); later(); return box[0][1]
        real = ui._do
        def sound(w, **k):
            real(w, **k)
            if w in ("sound_check", "sound_back"):
                # Face has already saved the level. A delayed result may
                # change the display, never write it again as a user edit.
                ui.settings["voice_level"] = 80 if w == "sound_check" else 100
                return dict(say="It was too loud.", back=True, voice=80) if w == "sound_check" else dict(voice=100)
            return ""
        ui._do = sound
        levels = []
        def level(): at("How loud Terp speaks", lambda w: levels.append(int(w.get_active_id())))
        ui.open_settings("voice"); later(.1)
        assert not at("Put the microphone level back")
        at("Start the sound check", lambda w: w.clicked()); later(.1)
        level()
        assert ("sound_check", {}) in went and at("Put the microphone level back") and levels == [80]
        assert not [x for x in told if x[0] == "voice_level"]
        at("Put the microphone level back", lambda w: w.clicked()); later(.1)
        level()
        assert ("sound_back", {}) in went and not at("Put the microphone level back") and levels == [80, 100]
        assert not [x for x in told if x[0] == "voice_level"]
        for value in (80, 100):
            at("How loud Terp speaks", lambda w: w.set_active_id(str(value))); later(.1)
            assert told[-1] == ("voice_level", value)
        DATA["sound_before"] = True
        ui.open_settings("home"); ui.open_settings("voice"); later(.1)
        assert at("Put the microphone level back")
    """, tmp_path)


def test_find_models_keeps_the_choice_until_a_menu_item_is_picked(tmp_path):
    run("""
        from terp.ui.look import Gtk
        address = "https://example.invalid/v1"
        ui.settings.update(brain="server", server_address=address, server_model="xyz")
        DATA["brains"] = [dict(id="server")]
        ui.look = lambda what, then: then(DATA.get(what))
        pending = []
        ui.do = lambda what, then, **args: pending.append((what, args, then))
        ui.open_settings("brain"); later()

        def widgets(w):
            yield w
            if isinstance(w, Gtk.Container):
                for child in w.get_children():
                    yield from widgets(child)

        def exercise():
            page = list(widgets(ui._window.scroll))
            fields = {w.get_accessible().get_name(): w for w in page if isinstance(w, Gtk.Entry)}
            at, model = fields["Address"], fields["Model"]
            find = next(w for w in page if isinstance(w, Gtk.Button) and w.get_label() == "Find models")

            def search():
                find.clicked()
                what, args, reply = pending.pop()
                assert what == "find_models" and args["address"] == at.get_text()
                return lambda names, endpoint=args["address"]: reply(dict(address=endpoint, names=names))

            def menu_for(names, choice):
                before = model.get_text()
                search()(names)
                assert model.get_text() == ui.get("server_model") == before
                menu, = Gtk.Menu.get_for_attach_widget(find)
                return menu, next(item for item in menu.get_children() if item.get_label() == choice)

            for field, edit in ((at, "https://new.invalid/v1"), (model, "typing")):
                old = field.get_text()
                reply = search()
                field.set_text(edit)
                reply(["wrong", "wrong-too"])
                assert field.get_text() == edit and ui.get("server_model") == "xyz"
                assert find.get_sensitive() and not Gtk.Menu.get_for_attach_widget(find)
                field.set_text(old)

            menu, item = menu_for(["other"], "other")
            at.set_text("https://new.invalid/v1")
            item.activate()
            assert model.get_text() == ui.get("server_model") == "xyz"
            menu.destroy()
            at.set_text(address)

            menu, item = menu_for(["other-" + str(i) for i in range(45)] + ["models/xyz"], "models/xyz")
            item.activate()
            assert model.get_text() == ui.get("server_model") == "models/xyz"
            menu.destroy()
            model.set_text(""); model.emit("activate")
            assert ui.get("server_model") == ""
            search()([None, "", "invalid\\nname", "v" * 301])
            assert model.get_text() == ui.get("server_model") == "" and not Gtk.Menu.get_for_attach_widget(find)
            reply = search()
            at.set_text(address + "/changed")
            at.set_text(address)
            reply(["stale"], "https://wrong.invalid/v1")
            assert at.get_text() == ui.get("server_address") == address
            assert model.get_text() == ui.get("server_model") == ""
            at.set_text("example.invalid")
            search()(["only", "only"], address)
            assert at.get_text() == ui.get("server_address") == address
            assert model.get_text() == ui.get("server_model") == "only"

        ui._soon(exercise); later()
        saved = threading.Event()
        ui.call(saved.set)
        assert saved.wait(5)
        assert [v for k, v in told if k == "server_model"] == ["models/xyz", "", "only"], told
    """, tmp_path)


def test_no_place_grows_the_window_off_the_screen(tmp_path):
    run("""
        for t in ("a", "a b c " * 60, "x" * 400):
            for s in ("listening", "done", "trouble"):
                ui.show(s, text=t, fix="Fix it"); later()
                x, y, w, h = ui._bar.to
                assert w <= 420 and h <= 130, (s, len(t), w, h)
        ui.ask("word " * 2000, asked.append); later(.4)
        x, y, w, h = ui._bar.to
        assert w == 420 and h < 420 and ui._bar.long.get_visible() and ui._bar.asked.get_text() == "word " * 2000
        ui.ask("Send: ok", asked.append); later(.4)
        assert ui._bar.to[3] < 200 and not ui._bar.long.get_visible()
    """, tmp_path)


def test_marks_below_the_panel_of_gnome(monkeypatch):
    """A normal Wayland window cannot say where it stands: the extension does, and the drawing is moved back by that much."""
    import os
    import types
    from terp.desktops import gnome
    from terp.ui import overlay
    mine = dict(pid=os.getpid(), title="TerpPilot marks")
    monkeypatch.setattr(gnome.door, "json", lambda method: [dict(pid=1, title="TerpPilot marks", frame=[0, 5, 1600, 900]), dict(mine, frame=[0, 32, 1600, 968]), dict(mine, frame=[1600, 0, 1600, 1000])])
    monkeypatch.setattr(overlay.look, "GLib", types.SimpleNamespace(idle_add=lambda f: f()), raising=False)
    panes = [(types.SimpleNamespace(off=(0, 0), queue_draw=lambda: None), types.SimpleNamespace(x=x, y=0, width=1600, height=1000)) for x in (0, 1600)]
    overlay.Overlay(None)._find(panes)
    assert [w.off for w, _ in panes] == [(0, 32), (0, 0)]

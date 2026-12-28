import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp import clipboard as c  # noqa: E402
from terp.core import Trouble  # noqa: E402


@pytest.fixture(params=["xclip", "xsel", "wl"])
def board(request, monkeypatch, tmp_path):
    """A clipboard of its own: on a virtual X server, or on a sway without a screen."""
    tool = request.param
    if not shutil.which("wl-copy" if tool == "wl" else tool) or not shutil.which("sway" if tool == "wl" else "Xvfb"):
        pytest.skip("not installed")
    for v in ("DISPLAY", "WAYLAND_DISPLAY", "XDG_CURRENT_DESKTOP", "SWAYSOCK"):
        monkeypatch.delenv(v, raising=False)
    if tool == "wl":
        run = tmp_path / "run"
        run.mkdir(mode=0o700)
        conf = tmp_path / "conf"
        conf.write_text("xwayland disable\n")
        monkeypatch.setenv("XDG_RUNTIME_DIR", str(run))
        p = subprocess.Popen(["sway", "-c", str(conf)], env={**os.environ, "WLR_BACKENDS": "headless", "WLR_RENDERER": "pixman", "WLR_LIBINPUT_NO_DEVICES": "1"}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        end = time.monotonic() + 8
        while not (found := [f for f in run.glob("wayland-*") if f.suffix != ".lock"]) and time.monotonic() < end and p.poll() is None:
            time.sleep(.05)
        if not found:
            p.kill()
            pytest.skip("sway does not start here")
        monkeypatch.setenv("WAYLAND_DISPLAY", found[0].name)
    else:
        at = next(n for n in range(3000 + os.getpid() % 5000, 9000) if not os.path.exists(f"/tmp/.X11-unix/X{n}"))         # -displayfd takes the lowest free one, and so do all other tests
        p = subprocess.Popen(["Xvfb", f":{at}", "-screen", "0", "320x240x24", "-nolisten", "tcp", "-noreset"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        end = time.monotonic() + 8
        while not os.path.exists(f"/tmp/.X11-unix/X{at}") and time.monotonic() < end:
            time.sleep(.02)
        time.sleep(.1)
        monkeypatch.setenv("DISPLAY", f":{at}")
        monkeypatch.setattr(c, "_tool", lambda: tool)
    yield tool
    c._stop()
    c._lent = c._restored = None
    p.terminate()
    p.wait(5)


def test_text(board):
    assert c.get() == ""
    text = "Grüße 日本 🙂\nzwei\n"
    c.put(text)
    assert c.get() == text and not c.secret()


def test_lend(board):
    c.put("mine")
    taken = c.lend("lent", 30)
    assert taken() == (board != "wl")
    assert c._read(c._tool(), "UTF8_STRING") == b"lent"
    assert taken()
    c.lend("lent again", .3)
    assert c._read(c._tool(), "UTF8_STRING") == b"lent again"
    time.sleep(.8)
    assert c.get() == "mine"
    c.lend("third", 30)
    assert c.get() == "mine"                    # nobody is shown what was only lent
    c.lend("fourth", 30)
    subprocess.run(dict(wl=["wl-copy", "new"], xclip=["xclip", "-selection", "clipboard", "-i"], xsel=["xsel", "--clipboard", "--input"])[board], input=b"new" if board != "wl" else None, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(.15)
    c.give_back()
    assert c.get() == "new"                     # what the user copied meanwhile stays


def test_other_kinds(board):
    if board == "xsel":
        pytest.skip("text only")
    png = b"\x89PNG\r\n\x1a\n" + bytes(range(256)) * 300
    c._write(board, "image/png", png)
    time.sleep(.1)
    c.lend("words", 30)
    c.give_back()
    time.sleep(.1)
    assert c._read(board, "image/png") == png
    c._write(board, "x-kde-passwordManagerHint", b"secret")
    time.sleep(.1)
    assert c.secret()
    for do in (c.get, lambda: c.lend("x")):
        with pytest.raises(Trouble, match="password"):
            do()


def test_several_kinds(board):
    if board != "wl":
        pytest.skip("one kind only")
    w = c._direct()
    kept = w.clipboard_put({"text/html": b"<b>x</b>", "text/plain": b"x"})
    c.lend("words", 30)
    assert kept.content and c._kinds("wl")
    c.give_back()
    assert w.clipboard_all() == {"text/html": b"<b>x</b>", "text/plain": b"x"}
    c._at_end()
    time.sleep(.1)
    assert c._read("wl", "text/plain") == b"x"


def test_wl_tools_alone(board, monkeypatch):
    if board != "wl":
        pytest.skip("Wayland only")
    monkeypatch.setattr(c, "_direct", lambda: None)
    c.put("mine")
    c.lend("lent", 30)
    assert c._holds("wl", "lent")
    assert c.get() == "mine"


def test_empty_stays_empty(board):
    c.lend("words", 30)
    c.give_back()
    assert c.get() == ""


def test_nothing_here(monkeypatch):
    for v in ("DISPLAY", "WAYLAND_DISPLAY"):
        monkeypatch.delenv(v, raising=False)
    with pytest.raises(Trouble, match="no clipboard"):
        c.get()
    monkeypatch.setenv("WAYLAND_DISPLAY", "x")
    monkeypatch.setattr(shutil, "which", lambda n: None)
    with pytest.raises(Trouble, match="wl-clipboard"):
        c.put("a")


def test_a_tool_that_hangs_with_a_child(tmp_path):
    """Many are a small script around the real program: then that one holds the pipe."""
    f = tmp_path / "xclip"
    f.write_text("#!/bin/sh\nsleep 6\necho late\n")
    f.chmod(0o755)
    at = time.monotonic()
    assert c._run([str(f)], timeout=.2) == (-1, b"")
    assert time.monotonic() - at < 2


def test_half_a_character(board):
    c.put("a\ud83d b")                              # a brain may cut an emoji in two
    assert c.get() == "a? b"


def test_what_is_lent_is_marked(board):
    c.put("mine")
    c.lend("PIN 4812", 30)
    assert (c.secret() or board == "xsel") and c._read(c._tool(), "UTF8_STRING") == b"PIN 4812"         # xsel can't tell which kinds there are
    c.give_back()
    assert not c.secret() and c.get() == "mine"
    long = "ä" * 150_000
    c.lend(long, 30)
    assert c._read(c._tool(), "UTF8_STRING").decode() == long
    assert c.get() == "mine"

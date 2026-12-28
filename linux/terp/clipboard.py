"""The clipboard, on X11 and Wayland, through whatever program is there: wl-clipboard, xclip, xsel.

    get()        the text on it, or "". Raises Trouble when it is marked as a password, or when nothing here can reach it
    put(text)    for good: the user asked for it
    lend(text)   for a paste: what the user had there comes back by itself a moment later, unless they copied something new meanwhile
    give_back()  brings it back now
    secret()     has a password manager marked what is on it? Then nothing here reads it, and lend() leaves it alone
"""
from __future__ import annotations

import atexit
import functools
import os
import shutil
import signal
import subprocess
import threading
import time
from typing import Any, Callable

from .core import Trouble

_MARKS = ("x-kde-passwordmanagerhint", "application/x-nspasteboard-concealed-type")
_HINT = ("x-kde-passwordManagerHint",)
_TEXT = ("text/plain;charset=utf-8", "UTF8_STRING", "text/plain", "STRING", "TEXT")
_MOST = 8 << 20                             # more than this is not kept, and lend() then leaves the clipboard alone
_lock = threading.RLock()
_lent: tuple[Callable[[], bool], Callable[[], None]] | None = None         # is it still there? and: put back what was there before
_restored: Any = None                       # what was put back in several kinds. It lives only as long as this program
_timer: threading.Timer | None = None


def _tool() -> str:
    """GNOME gives other programs no way to the clipboard but a window of their own in front, which takes the focus away. Its X11 side has no such rule."""
    wayland, x = os.environ.get("WAYLAND_DISPLAY"), os.environ.get("DISPLAY")
    desk = os.environ.get("XDG_CURRENT_DESKTOP", "").lower()
    order = (["wl"] if wayland else []) + (["xclip", "xsel"] if x else [])
    if wayland and x and any(d in desk for d in ("gnome", "unity", "ubuntu")):
        order = ["xclip", "xsel", "wl"]
    for t in order:
        if shutil.which("wl-copy" if t == "wl" else t):
            return t
    if not wayland and not x:
        raise Trouble("there is no clipboard here")
    raise Trouble("the clipboard needs " + ("the package wl-clipboard" if wayland else "the package xclip") + ", which is not installed")


@functools.lru_cache(4)
def _direct_on(display: str | None, runtime: str | None) -> Any:
    if not display:
        return None
    try:
        from .desktops import wayland
        way = wayland.Wayland()
        try:
            wayland._control(way)
        finally:
            way.close()
        return wayland
    except Exception:                       # GNOME does not have this, and neither do old desktops
        return None


def _direct() -> Any:
    """The module that speaks to the desktop itself, or None."""
    return _direct_on(os.environ.get("WAYLAND_DISPLAY"), os.environ.get("XDG_RUNTIME_DIR"))


def _run(cmd: list[str], give: bytes | None = None, timeout: float = 1.5, read: bool = True) -> tuple[int, bytes]:
    """Whoever puts something on the clipboard stays there to hand it out, so its output is never waited for."""
    try:
        p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL if give is None else subprocess.PIPE, stdout=subprocess.PIPE if read else subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        return 127, b""
    try:
        out, _ = p.communicate(give, timeout=timeout)
        return p.returncode, out or b""
    except subprocess.TimeoutExpired:
        try:
            os.killpg(p.pid, signal.SIGKILL)        # it may be a script, and what it started holds the pipe
        except (ProcessLookupError, PermissionError):
            p.kill()
        try:
            p.communicate(timeout=.5)
        except subprocess.TimeoutExpired:
            pass
        return -1, b""


def _kinds(tool: str) -> list[str]:
    if tool == "xsel":                      # it knows text only
        return ["UTF8_STRING"]
    code, out = _run(["wl-paste", "--list-types"] if tool == "wl" else ["xclip", "-selection", "clipboard", "-o", "-t", "TARGETS"])
    if code == -1:
        raise Trouble("the program that owns the clipboard does not answer")
    return [k.strip() for k in out.decode("utf-8", "replace").splitlines() if k.strip()] if not code else []


def _read(tool: str, kind: str) -> bytes | None:
    cmd = dict(wl=["wl-paste", "--no-newline", "--type", kind], xclip=["xclip", "-selection", "clipboard", "-o", "-t", kind], xsel=["xsel", "--clipboard", "--output"])[tool]
    code, out = _run(cmd)
    return out if not code else None


def _write(tool: str, kind: str, data: bytes) -> None:
    text = kind in _TEXT
    cmd = dict(wl=["wl-copy"] + ([] if text else ["--type", kind]), xclip=["xclip", "-selection", "clipboard", "-i"] + ([] if text else ["-t", kind]), xsel=["xsel", "--clipboard", "--input"])[tool]
    if text and tool == "wl":
        cmd += ["--type", "text/plain;charset=utf-8"]
    code, _ = _run(cmd, data, read=False)
    if code:
        raise Trouble("the clipboard did not take it")


def _is_secret(kinds: list[str]) -> bool:
    return any(k.lower() in _MARKS for k in kinds)


def _text(kinds: list[str]) -> str | None:
    return next((k for k in _TEXT if k in kinds), None)


def secret() -> bool:
    with _lock:
        if w := _direct():
            return bool(w.clipboard_all(_HINT))         # reads the mark, never the password beside it
        return _is_secret(_kinds(_tool()))


def get() -> str:
    with _lock:
        give_back()
        if secret():
            raise Trouble("what is on the clipboard is marked as a password, and I don't read those")
        if w := _direct():
            return next(iter(w.clipboard_all(_TEXT).values()), b"").decode("utf-8", "replace")
        t = _tool()
        kind = _text(_kinds(t))
        return (_read(t, kind) or b"").decode("utf-8", "replace") if kind else ""


def _whole(text: str) -> str:
    """Half an emoji cannot be sent, and what comes back is compared with this."""
    return text.encode("utf-8", "replace").decode()


def put(text: str) -> None:
    global _lent, _restored
    text = _whole(text)
    with _lock:
        _stop()
        _lent = _restored = None            # what was there before is not wanted back any more
        if w := _direct():
            w.clipboard_set(text)
            return
        t = _tool()
        _write(t, "UTF8_STRING", text.encode("utf-8", "replace"))
        _wait(t, text)


def lend(text: str, seconds: float = 1.5) -> Callable[[], bool]:
    """Gives a way to ask whether somebody has fetched it by now. Where that can't be known it says yes."""
    global _lent, _timer
    text = _whole(text)
    with _lock:
        _stop()
        # Two in a row: the user's own is still the one from before the first.
        back = _lent[1] if _lent and _lent[0]() else None
        if back is None and secret():
            raise Trouble("a password is on the clipboard, so I leave it alone")
        _lent = (_lend_direct if _direct() else _lend_tool)(text, back)
        _timer = threading.Timer(seconds, give_back)
        _timer.daemon = True
        _timer.start()
        kept = w._kept if (w := _direct()) else None
        return lambda: kept is None or kept.given > 0 or bool(kept.way.dead)


def _lend_direct(text: str, back: Callable[[], None] | None) -> tuple[Callable[[], bool], Callable[[], None]]:
    w = _direct()
    if back is None:
        try:
            before = w.clipboard_all()
        except Trouble:
            raise Trouble("what is on the clipboard could not be kept safe, so I leave it alone") from None

        def back() -> None:
            global _restored
            _restored = None
            if any(k in _TEXT for k in before) and all(k in _TEXT for k in before):
                w.clipboard_set(next(iter(before.values())).decode("utf-8", "replace"))
            elif before:
                _restored = w.clipboard_put(before), before
            else:
                _run(["wl-copy", "--clear"], read=False)
                kept.way.close()
    raw = text.encode("utf-8", "replace")
    kept = w.clipboard_put({**dict.fromkeys(_TEXT, raw), _HINT[0]: b"secret"})      # the mark keeps it out of the clipboard's history
    return lambda: not kept.way.dead, back


def _lend_tool(text: str, back: Callable[[], None] | None) -> tuple[Callable[[], bool], Callable[[], None]]:
    t = _tool()
    if back is None:
        kinds = _kinds(t)
        before = None
        # One kind can be put back. Text is what nearly everybody wants; else a picture or files.
        kind = _text(kinds) or next((k for k in kinds if k == "image/png"), None) or next((k for k in kinds if k in ("x-special/gnome-copied-files", "text/uri-list") or k.startswith("image/")), None)
        if kind:
            data = _read(t, kind)
            if data is None or len(data) > _MOST:
                raise Trouble("what is on the clipboard could not be kept safe, so I leave it alone")
            before = kind, data

        def back() -> None:
            if before:
                _write(t, *before)
                if before[0] in _TEXT:
                    _wait(t, before[1].decode("utf-8", "replace"))
            else:
                _run(dict(wl=["wl-copy", "--clear"], xclip=["xclip", "-selection", "clipboard", "-i", "/dev/null"], xsel=["xsel", "--clipboard", "--clear"])[t], read=False)
    raw = text.encode("utf-8", "replace")
    if t != "wl":
        try:
            from .offer import Offer
            offer = Offer({**dict.fromkeys(_TEXT[:3], raw), _HINT[0]: b"secret"})        # as above
        except (Trouble, ImportError):
            pass                            # then without the mark
        else:
            def end() -> None:
                back()
                offer.close()
            return lambda: offer.there, end
    _write(t, "UTF8_STRING", raw)
    _wait(t, text)
    return lambda: _holds(t, text), back


def _wait(tool: str, text: str) -> None:
    """It is there only a moment after the program says so."""
    for _ in range(12):
        if _holds(tool, text):
            return
        time.sleep(.02)
    raise Trouble("the clipboard did not take it")


def _holds(tool: str, text: str) -> bool:
    try:
        kinds = _kinds(tool)
        kind = None if _is_secret(kinds) else _text(kinds)
        return bool(kind) and (_read(tool, kind) or b"").decode("utf-8", "replace") == text
    except Trouble:
        return False


def _stop() -> None:
    global _timer
    if _timer:
        _timer.cancel()
        _timer = None


def give_back() -> None:
    global _lent
    with _lock:
        _stop()
        if not _lent:
            return
        (there, back), _lent = _lent, None
        try:
            if there():                     # else the user copied something meanwhile, and that counts
                back()
        except Trouble:
            pass


def _at_end() -> None:
    """What this program hands out itself goes with it, so somebody else gets the best kind of it."""
    give_back()
    if _restored and not _restored[0].way.dead:
        content = _restored[1]
        kind = next((k for k in (*_TEXT, "image/png") if k in content), next(iter(content)))
        try:
            _write("wl", kind, content[kind])
        except Trouble:
            pass


atexit.register(_at_end)

"""Hands: a persistent connection to the installed Cua Driver.

One private runtime per process (cua-driver mcp), so this never touches the
shared daemon. Delivery stays in the background: no focus change, no real pointer.
"""
import json
import os
import re
import subprocess
import threading
import time
from pathlib import Path

import psutil

import gaming
import java
import native
import parts
import stage
import terminal
import tk
from native import kind

LOOKS = {"list_windows", "list_apps", "get_window_state", "set_agent_cursor_enabled"}       # these change nothing, so they can simply be asked again
GONE = re.compile(r"no reviewed risk classification|unknown tool|tool not found", re.I)            # it says so before anything has happened
NEW = dict(right_click=lambda a: ("click", dict(a, button="right")), double_click=lambda a: ("click", dict(a, count=2)), set_agent_cursor_enabled=lambda a: ("set_agent_cursor", a),
           hotkey=lambda a: ("press_key", dict({k: v for k, v in a.items() if k != "keys"}, key=a["keys"][-1], modifiers=list(a["keys"][:-1]))))        # Cua Driver 0.86 has dropped these four and does them this way
STUCK = 60              # seconds after which it is not slow any more but stuck. The longest real call takes ten
UNKNOWN = "the driver had to be started again just now, so nobody knows whether this step still ran. Look at the window before doing it again"
STALE = "the driver was started again since this window was read, so nothing was done. Look at the window again"
REST = 5                # seconds until one that does not start is tried once more
FIX = r"quit TerpPilot and run .\install.cmd -Keep in its folder."
MISSING = f"Cua Driver, which does my clicking and typing, is not on this PC. I can still talk. To add it, {FIX}"
BROKEN = f"Cua Driver, which does my clicking and typing, does not start. I can still talk. Restart the PC. If it stays like that, {FIX}"
DRIVER = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs/Cua/cua-driver/bin/cua-driver.exe"


def program(pid):
    try:
        return psutil.Process(pid).name()
    except psutil.Error:
        return ""


def barred(e):
    """Did a rule on this PC or security software keep the driver from starting? What he is told then, or ""."""
    return stage.refusal(e) or ("The security software on this PC does not let Cua Driver start, and it does the clicks and the typing. Its history says why" if parts.stopped(e) else "")


class Handless(RuntimeError):
    """There is no driver here, or something on this PC does not let it start. Whatever needs no window goes on without it."""


class Hands:
    def __init__(self, session="terppilot", driver=DRIVER, spare=False):
        """spare: it may be missing. Then lack says so and how to get it, every call gives that back, and it is looked for again now and then."""
        self.session, self.driver, self.lock, self.n = session, driver, threading.Lock(), 0
        self.begun, self.closed, self.started, self.cursor = None, False, 0.0, None        # begun: since when a call is running
        self.p, self.spare, self.lack, self.version = None, spare, "", "?"
        self.life = 0                       # how many drivers there were. Each counts its readings from 1, so the number alone can mean another control later
        threading.Thread(target=self.watch, daemon=True).start()       # first: the very first start can hang as well
        try:
            self.start()
        except (OSError, EOFError, RuntimeError, ValueError) as e:
            self.gave_up(e)
            if not spare:
                self.closed = True
                raise

    def start(self):
        self.started, self.gone, self.life = time.monotonic(), set(), self.life + 1            # gone: what this driver does not have any more
        self.p = subprocess.Popen([str(self.driver), "mcp", "--legacy-mcp"], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  creationflags=0x08000000,
                                  env=dict(os.environ, CUA_DRIVER_RS_TELEMETRY_ENABLED="false", CUA_TELEMETRY_ENABLED="false"))    # it reports usage unless told not to
        r = self.trade("initialize", dict(protocolVersion="2025-06-18", capabilities={},
                                    clientInfo=dict(name="terppilot", version=parts.version())))
        self.version = str((r.get("serverInfo") or {}).get("version") or "?")
        self.send(dict(jsonrpc="2.0", method="notifications/initialized"))
        self.lack = ""

    def gave_up(self, e):
        p, self.p = self.p, None
        if p:
            p.kill()
        self.lack = str(e) if isinstance(e, Handless) else barred(e) or (BROKEN if Path(self.driver).is_file() else MISSING)

    def there(self):
        """Is there a driver to ask? One that was put in meanwhile is started, so nobody has to start TerpPilot anew for it."""
        if not self.spare or self.closed:
            return True                         # then it is asked, and says itself what is wrong
        with self.lock:
            if self.p and self.p.poll() is None:
                return True
            if self.lack:
                if not Path(self.driver).is_file():
                    self.lack = MISSING
                    return False
                if time.monotonic() - self.started < REST:
                    return False
            try:
                self.again()
                return True
            except (RuntimeError, ValueError) as e:
                self.gave_up(e)
                return False

    def without(self, tool):
        """What a call gives while there is no driver. Which windows are open Windows itself knows, and web pages are read and pressed without the driver."""
        if tool != "list_windows":
            return dict(ok=False, text=self.lack, data={}, ms=0, image=None)
        seen, rows = native.titles(), []
        for n, (hwnd, pid, title) in enumerate(seen):
            left, top, right, bottom, small, hidden = native.shape(hwnd)
            rows.append(dict(window_id=hwnd, pid=pid, title=title, app_name=program(pid), minimized=small, is_on_screen=not small and not hidden, z_index=len(seen) - n,
                             bounds=dict(x=left, y=top, width=right - left, height=bottom - top)))
        return dict(ok=True, text="", data=dict(windows=rows), ms=0, image=None)

    def watch(self):
        """A driver that hangs would hold up everything for good. It is ended, and the next call starts a new one."""
        while not self.closed:
            time.sleep(2)
            begun = self.begun
            if begun and time.monotonic() - begun > STUCK and (p := self.p):
                p.kill()

    def again(self):
        """It ended: a crash, an update, the PC was asleep. A new one takes a tenth of a second, but not over and over."""
        if self.closed:
            raise RuntimeError("driver exited")
        time.sleep(max(0, self.started + 1 - time.monotonic()))
        try:
            self.start()
            if self.cursor:
                self.trade("tools/call", self.cursor)
        except FileNotFoundError:
            self.started = 0.0              # nothing ran, so the next one need not wait
            raise Handless(MISSING)
        except (EOFError, OSError) as e:
            if why := barred(e):
                raise Handless(why) from e
            raise RuntimeError(f"the driver does not start: {e}") from e

    def send(self, message):
        self.p.stdin.write(json.dumps(message).encode() + b"\n")
        self.p.stdin.flush()

    def rpc(self, method, params):
        with self.lock:
            if not self.p or self.p.poll() is not None:          # none: it could not be started, or this is being closed
                self.again()
            row, at, rest = str((params.get("arguments") or {}).get("element_token") or "").partition("@")
            if at:                              # see pass_on
                life, _, n = rest.partition(":")
                if life != str(self.life):
                    return dict(isError=True, content=[dict(type="text", text=STALE)])
                params = dict(params, arguments=dict(params["arguments"], element_token=f"{row}:{n}"))
            try:
                return self.trade(method, params)
            except (EOFError, OSError):
                try:
                    self.again()
                except RuntimeError:            # it is being renewed, say. The next call tries again, and what may have happened has to be told now
                    if params.get("name") in LOOKS:
                        raise
                    return dict(isError=True, content=[dict(type="text", text=UNKNOWN)])
                if params.get("name") in LOOKS:
                    try:
                        return self.trade(method, params)
                    except (EOFError, OSError):
                        raise RuntimeError("driver exited")
                return dict(isError=True, content=[dict(type="text", text=UNKNOWN)])

    def trade(self, method, params):
        """One question, one answer. A command that a newer driver has dropped is asked for the way it wants it now."""
        name = params.get("name") if method == "tools/call" else None
        if name not in NEW:
            return self.swap(method, params)
        if name not in self.gone:
            try:
                r = self.swap(method, params)
                why = " ".join(str(p.get("text")) for p in r.get("content", [])) if r.get("isError") else ""
            except RuntimeError as e:
                r, why = None, str(e)
            if not GONE.search(why):
                if r is None:
                    raise RuntimeError(why)
                return r
            self.gone.add(name)
        now, arguments = NEW[name](params["arguments"])
        return self.swap(method, dict(params, name=now, arguments=arguments))

    def swap(self, method, params):
        self.n += 1
        self.begun = time.monotonic() + len(str(params)) / 40       # a long text takes a while to type
        try:
            self.send(dict(jsonrpc="2.0", id=self.n, method=method, params=params))
            while True:
                line = self.p.stdout.readline()
                if not line.endswith(b"\n"):        # nothing, or half an answer: it ended while it was writing a long one
                    raise EOFError("driver exited")
                reply = json.loads(line)
                if reply.get("id") == self.n:
                    if "error" in reply:
                        raise RuntimeError(str(reply["error"])[:400])
                    return dict(reply["result"], life=self.life)
        finally:
            self.begun = None

    def call(self, tool, **args):
        at = args.get("window_id") or (args.get("target") or {}).get("window_id")
        shut = tool not in ("bring_to_front", "list_windows") and gaming.closed(at, look=tool == "get_window_state" and args.get("include_accessibility_tree") is False)
        if shut:                                # not read, not pictured, not touched
            return dict(ok=False, text=shut, data={}, ms=0, image=None, private=True)
        if tool in ("type_text", "press_key", "hotkey") and (terminal.WINDOW.match(kind(at)) or kind(at) == terminal.MINTTY):
            return terminal.hands(self.pass_on, tool, args)
        if java.WINDOW.match(kind(at)):
            return java.hands(self.pass_on, tool, args)
        if kind(at) == tk.KIND:
            return tk.hands(self.pass_on, tool, args)
        return self.pass_on(tool, **args)

    def pass_on(self, tool, **args):
        start, params = time.perf_counter(), dict(name=tool, arguments=dict(args, session=self.session))
        if tool == "set_agent_cursor_enabled":
            self.cursor = params                # a new driver has to be told this again
        if not self.there():
            return self.without(tool)
        result = self.rpc("tools/call", params)
        ms = round(1000 * (time.perf_counter() - start), 1)
        text = "\n".join(p.get("text", "") for p in result.get("content", []) if p.get("type") == "text")
        image = next((p["data"] for p in result.get("content", []) if p.get("type") == "image"), None)
        data = result.get("structuredContent") or {}
        if data.get("snapshot_id"):             # with the driver it came from
            data = dict(data, snapshot_id=f"{data['snapshot_id']}@{result['life']}")
        return dict(ok=not result.get("isError"), text=text, data=data, ms=ms, image=image)

    def close(self):
        self.closed = True
        if not self.p:
            return
        try:
            self.p.stdin.close()
            self.p.wait(5)
        except Exception:
            self.p.kill()


class Ready(Hands):
    """For the app itself: it starts without the driver too, see spare."""

    def __init__(self, session="terppilot", driver=DRIVER):
        super().__init__(session, driver, spare=True)

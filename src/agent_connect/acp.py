"""One Hermes ACP v1 conversation over a pair of private pipes.

There is one outstanding request. Session updates have no request id, so a
timeout retires the connection. Nothing here replays an uncertain request.
"""
from __future__ import annotations

import json
import queue
import subprocess
import threading
import time

from . import __version__
from .core import ConnectError

_LINE = 2 * 1024 * 1024
_CLOSED = "The Hermes connection closed."
_PERMISSION = "Hermes asked for permission. TerpPilot declined it. Check the session in Hermes."


class _Call:
    def __init__(self, number, session, update, deadline):
        self.number, self.session, self.update = number, session, update
        self.deadline = deadline
        self.reply = None
        self.denied = False


class ACP:
    """A Windows child owned by this connection. Call close() even after an error."""

    def __init__(self, argv, cwd, *, env=None):
        self._condition = threading.Condition()
        self._out = queue.Queue(maxsize=8)
        self._closed = False
        self._call = self._job = self._p = None
        self._number = 0
        try:
            import psutil
            import win32job

            # Even a launcher that immediately starts another program must be in
            # our own job before it gets to run. Never find or kill a PID by name.
            self._job = win32job.CreateJobObject(None, "")
            kind = win32job.JobObjectExtendedLimitInformation
            limits = win32job.QueryInformationJobObject(self._job, kind)
            limits["BasicLimitInformation"]["LimitFlags"] |= win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            win32job.SetInformationJobObject(self._job, kind, limits)
            self._p = subprocess.Popen(argv, cwd=cwd, env=env, shell=False,
                                       creationflags=subprocess.CREATE_NO_WINDOW | 0x4,  # CREATE_SUSPENDED
                                       stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            win32job.AssignProcessToJobObject(self._job, int(self._p._handle))
            psutil.Process(self._p.pid).resume()
            for target in (self._write, self._read):
                threading.Thread(target=target, daemon=True).start()
            self.info = self.rpc("initialize", {
                "protocolVersion": 1, "clientCapabilities": {},
                "clientInfo": {"name": "TerpPilot", "version": __version__},
            })
            version = self.info.get("protocolVersion")
            agent = self.info.get("agentInfo")
            caps = self.info.get("agentCapabilities")
            sessions = caps.get("sessionCapabilities") if isinstance(caps, dict) else None
            if (type(version) is not int or version != 1 or not isinstance(agent, dict)
                    or agent.get("name") != "hermes-agent" or not isinstance(sessions, dict)
                    or caps.get("loadSession") is not True or not isinstance(sessions.get("list"), dict)):
                raise ConnectError("This program did not offer Hermes ACP v1 session listing and loading.")
        except ConnectError:
            self.close()
            raise
        except Exception:
            self.close()
            raise ConnectError("Could not start the Hermes ACP helper.") from None

    def alive(self):
        return not self._closed and self._p.poll() is None

    def close(self):
        with self._condition:
            if self._closed:
                return
            self._closed = True
            self._condition.notify_all()
            try:
                self._out.put_nowait(None)
            except queue.Full:
                pass  # the writer checks _closed before each write
        if self._job is not None:
            self._job.Close()  # kills the entire job even when its launcher already exited
        if self._p is not None:
            try:
                self._p.kill()  # also covers a failed job assignment while suspended
                self._p.wait(timeout=1)
            except (OSError, subprocess.TimeoutExpired):
                pass

    def _send(self, **fields):
        try:
            raw = json.dumps(dict(jsonrpc="2.0", **fields), ensure_ascii=False, allow_nan=False).encode("utf-8") + b"\n"
        except (TypeError, ValueError, RecursionError):
            raise ConnectError("Invalid Hermes request.") from None
        if len(raw) > _LINE:
            raise ConnectError("That Hermes request is too large.")
        with self._condition:
            if self._closed:
                raise ConnectError(_CLOSED)
            try:
                self._out.put_nowait(raw)
            except queue.Full:
                self.close()
                raise ConnectError("Hermes stopped reading requests.") from None

    def _write(self):
        # A child that stops reading stdin must not hold up Stop or the RPC deadline.
        try:
            with self._p.stdin as pipe:
                while (raw := self._out.get()) is not None and not self._closed:
                    pipe.write(raw)
                    pipe.flush()
        except (OSError, ValueError):
            self.close()

    def _read(self):
        try:
            with self._p.stdout as pipe:
                while not self._closed:
                    raw = pipe.readline(_LINE + 1)
                    if len(raw) > _LINE or not raw.endswith(b"\n"):
                        return
                    message = json.loads(raw.decode("utf-8"))
                    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
                        return
                    self._receive(message)
        except (OSError, ValueError, RecursionError, ConnectError):
            pass  # no stderr, protocol payloads or tracebacks in user-facing errors
        finally:
            self.close()

    def _receive(self, message):
        method, params = message.get("method"), message.get("params")
        number = message.get("id")
        with self._condition:
            call = self._call
            if self._closed:
                return
            if call and (call.reply is not None or time.monotonic() >= call.deadline):
                call = None
            if "method" not in message:
                if call and type(number) is int and number == call.number:
                    call.reply = message
                    self._condition.notify_all()
                return
            if "id" in message:
                if type(number) not in (str, int):
                    raise ConnectError("Invalid Hermes request id.")
                if method == "session/request_permission":
                    self._send(id=number, result={"outcome": {"outcome": "cancelled"}})
                    if call:
                        call.denied = True
                        # Let Hermes acknowledge the denial, even if the original
                        # request was allowed to run for several minutes.
                        call.deadline = min(call.deadline, time.monotonic() + 1)
                        self._condition.notify_all()
                else:
                    self._send(id=number, error={"code": -32601, "message": "Method not found"})
                return
        if (call and call.update and method == "session/update" and call.session
                and isinstance(params, dict) and params.get("sessionId") == call.session
                and isinstance(params.get("update"), dict)):
            try:
                call.update(params)
            except Exception:
                raise ConnectError("Could not read a Hermes update.") from None

    def notify(self, method, params):
        """Queue a notification, including session/cancel during a running prompt."""
        self._send(method=method, params=params)

    def rpc(self, method, params, timeout=20, *, update=None, cancelled=None):
        """Return one result object. update(params) runs in order on the reader thread."""
        if not isinstance(params, dict) or type(timeout) not in (int, float) or not 0 < timeout <= threading.TIMEOUT_MAX:
            raise ConnectError("Invalid Hermes request or timeout.")
        end = time.monotonic() + timeout
        with self._condition:
            if self._closed:
                raise ConnectError(_CLOSED)
            if self._call:
                raise ConnectError("Hermes is busy with another request.")
            # Stop queues its notification under this same condition. If it
            # arrived first, the prompt must not follow it. Read only the
            # turn flag here, without taking the adapter's lock.
            if cancelled is not None and cancelled():
                raise ConnectError("Stopped before sending to Hermes.")
            self._number += 1
            call = self._call = _Call(self._number, params.get("sessionId"), update, end)
            try:
                self._send(id=call.number, method=method, params=params)
                while not self._closed and call.reply is None:
                    remaining = call.deadline - time.monotonic()
                    if remaining <= 0:
                        self.close()
                        break
                    self._condition.wait(remaining)
                if call.denied:
                    raise ConnectError(_PERMISSION)
                if call.reply is None:
                    if time.monotonic() >= end:
                        raise ConnectError("Hermes timed out. Check the session before trying again.")
                    raise ConnectError(_CLOSED)
                if "error" in call.reply:
                    raise ConnectError("Hermes could not complete the request. Check the session in Hermes.")
                if not isinstance(call.reply.get("result"), dict):
                    self.close()
                    raise ConnectError("Hermes returned an invalid reply.")
                return call.reply["result"]
            finally:
                self._call = None

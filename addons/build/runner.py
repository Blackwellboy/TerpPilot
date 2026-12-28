"""Starts one program in the background, keeps what it says, and ends it together with everything it started."""
import os
import subprocess
import threading
import time

WINDOWS = os.name == "nt"
HEAD, TAIL = 400_000, 800_000           # bytes that are kept from the beginning and from the end. What a flood says in between is let go

if WINDOWS:
    import ctypes as c
    from ctypes import wintypes as w

    class Basic(c.Structure):
        _fields_ = [("a", c.c_int64), ("b", c.c_int64), ("flags", w.DWORD), ("least", c.c_size_t), ("most", c.c_size_t), ("count", w.DWORD), ("where", c.c_size_t), ("priority", w.DWORD), ("order", w.DWORD)]

    class Limits(c.Structure):
        _fields_ = [("basic", Basic), ("io", c.c_uint64 * 6), ("process", c.c_size_t), ("job", c.c_size_t), ("peak", c.c_size_t), ("peak_job", c.c_size_t)]

    k = c.WinDLL("kernel32", use_last_error=True)
    k.CreateJobObjectW.restype, k.CreateJobObjectW.argtypes = w.HANDLE, [c.c_void_p, w.LPCWSTR]
    k.SetInformationJobObject.argtypes = [w.HANDLE, c.c_int, c.c_void_p, w.DWORD]
    k.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
    k.TerminateJobObject.argtypes = [w.HANDLE, w.UINT]
    k.CloseHandle.argtypes = [w.HANDLE]
    resume = c.WinDLL("ntdll").NtResumeProcess
    resume.argtypes = [w.HANDLE]


def surroundings(kind):
    """What the program finds around it: no colours, English, nobody to ask, and not TerpPilot's own Python."""
    env = {key: v for key, v in os.environ.items() if key.upper() not in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV", "FORCE_COLOR", "__PYVENV_LAUNCHER__", "NODE_OPTIONS", "PYTHONSAFEPATH", "PYTHONDONTWRITEBYTECODE")}
    env.update(NO_COLOR="1", TERM="dumb", CARGO_TERM_COLOR="never", PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1", DOTNET_CLI_UI_LANGUAGE="en", DOTNET_NOLOGO="1", MSBUILDDISABLENODEREUSE="1", VSLANG="1033",
               GIT_TERMINAL_PROMPT="0", npm_config_update_notifier="false", npm_config_fund="false")
    if kind == "test":
        env["CI"] = "true"                      # with it vitest and the like run once, and do not wait for changes
    return env


class Work:
    """One program and its whole family. done(work) is called at the end, from its own thread. how: "" while it runs, then "ended", "stopped" or "late"."""

    def __init__(self, argv, folder, kind, limit, done):
        self.head, self.tail, self.how, self.code = bytearray(), bytearray(), "", None
        self.begun, self.limit, self.done = time.monotonic(), limit, done
        self.halt, self.over, self.known, self.lock, self.job = threading.Event(), threading.Event(), threading.Event(), threading.Lock(), None      # known: whoever started it has written down what it is
        more = dict(creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP | 0x4) if WINDOWS else dict(start_new_session=True)
        self.p = subprocess.Popen(list(argv), cwd=folder, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=surroundings(kind), **more)
        if WINDOWS:
            self.fence()                        # it stands still until then (0x4), so nothing that it starts can be outside
            if resume(int(self.p._handle)) < 0:
                self.kill()
                raise OSError("Windows did not let it begin")
        self.reader = threading.Thread(target=self.listen, daemon=True)
        self.reader.start()
        threading.Thread(target=self.watch, daemon=True).start()

    def fence(self):
        """All that it starts lands in one job of Windows, which ends as a whole, also when TerpPilot is cut off."""
        job, limits = k.CreateJobObjectW(None, None), Limits()
        limits.basic.flags = 0x2000             # they end when the job is closed
        if job and k.SetInformationJobObject(job, 9, c.byref(limits), c.sizeof(limits)) and k.AssignProcessToJobObject(job, int(self.p._handle)):
            self.job = job
        elif job:
            k.CloseHandle(job)

    def listen(self):
        """Always reads on, because a program whose output nobody takes stands still."""
        try:
            while data := self.p.stdout.read1(65536):
                with self.lock:
                    room = HEAD - len(self.head)
                    self.head += data[:max(0, room)]
                    self.tail += data[max(0, room):]
                    if len(self.tail) > 2 * TAIL:
                        del self.tail[:-TAIL]
        except (OSError, ValueError):
            pass

    def text(self):
        with self.lock:
            head, tail = bytes(self.head), bytes(self.tail[-TAIL:])
            cut = len(self.tail) > TAIL or len(tail) == TAIL
        return (head + b"\n" * cut + tail).replace(b"\0", b"").decode("utf-8", "replace")           # without zeros, what some Windows programs write in UTF-16 can be read

    def kill(self):
        """Only what this one started: its own job, or the family of its own number."""
        if WINDOWS:
            if self.job:
                k.TerminateJobObject(self.job, 1)
            elif self.p.poll() is None:
                try:
                    subprocess.run([os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "taskkill.exe"), "/T", "/F", "/PID", str(self.p.pid)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                   timeout=10, creationflags=subprocess.CREATE_NO_WINDOW)
                except (OSError, subprocess.SubprocessError):
                    pass
        else:
            try:
                os.killpg(self.p.pid, 9)
            except (ProcessLookupError, PermissionError):
                pass
        if self.p.poll() is None:
            self.p.kill()

    def watch(self):
        how = "ended"
        while self.p.poll() is None:
            if self.halt.wait(.05):
                how = "stopped"
                break
            if time.monotonic() - self.begun > self.limit:
                how = "late"
                break
        if how == "ended":
            self.reader.join(1)                 # its last words. Helpers that stay behind would hold the line open for ever
        self.kill()
        try:
            self.code = self.p.wait(10)
        except subprocess.TimeoutExpired:
            how = "stuck"
        self.reader.join(2)
        if WINDOWS and self.job:
            k.CloseHandle(self.job)
            self.job = None
        self.how, self.took = how, time.monotonic() - self.begun
        try:
            self.done(self)
        finally:
            self.over.set()

    def stop(self, wait=0):
        """Ends it. With wait it says whether it is really gone."""
        self.halt.set()
        return self.over.wait(wait) and self.how != "stuck" if wait else None

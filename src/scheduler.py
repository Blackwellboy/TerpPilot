"""Windows' own scheduler: what has to happen also while this program is closed. It needs no administrator and nothing that keeps running.

Everything stands in one folder of its own there, TerpPilot, for him to see in Windows' Task Scheduler. Two copies of the program never touch each other's.
Windows does it while he is signed in, also with the screen locked, and makes up for it when the PC was off (late).

    pythonw scheduler.py wake        starts TerpPilot, unless it runs. That is all a planned request needs: habits.py does the rest
"""
import contextlib
import datetime as dt
import http.client
import os
import subprocess
import sys
import time
import zlib
from pathlib import Path
from _ctypes import COMError
from xml.sax.saxutils import escape

HERE, PORT = Path(__file__).resolve().parent, 47615                     # the port of app.py
LAB = os.environ.get("TERPPILOT_LAB") or os.environ.get("TERPPILOT_LAB")
DAYS = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()
FAILED = {0x41301: "", 0x41303: "", 0x41306: "it was ended before it was done", 0x80070002: "the program for it is gone", 0x800710E0: "Windows was not allowed to start it"}


def quiet():
    """The Python that opens no window."""
    python = Path(sys.executable).with_name("pythonw.exe")
    return str(python if python.is_file() else sys.executable)


def xml(command, about, days=None, at=None, late=True):
    """days: every week on these, 0 is Monday. at: the first time, a datetime. Without it only when it is asked for.
    late: work in the background, done as soon as it can be when the PC was off. Without it, it is for a moment that passes, and as quick as a program he starts."""
    when = f"<StartBoundary>{at.isoformat(timespec='seconds')}</StartBoundary><Enabled>true</Enabled>" if at else ""
    trigger = "" if not at else f"<TimeTrigger>{when}</TimeTrigger>" if not days else \
        f"<CalendarTrigger>{when}<ScheduleByWeek><WeeksInterval>1</WeeksInterval><DaysOfWeek>{''.join(f'<{DAYS[d]}/>' for d in days)}</DaysOfWeek></ScheduleByWeek></CalendarTrigger>"
    return ('<?xml version="1.0"?><Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">'
            f"<RegistrationInfo><Author>TerpPilot</Author><Description>{escape(about)}</Description></RegistrationInfo><Triggers>{trigger}</Triggers>"
            '<Principals><Principal id="Author"><LogonType>InteractiveToken</LogonType><RunLevel>LeastPrivilege</RunLevel></Principal></Principals>'
            "<Settings><MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy><DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries><StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>"
            f"<StartWhenAvailable>{'true' if late else 'false'}</StartWhenAvailable><ExecutionTimeLimit>P1D</ExecutionTimeLimit><Priority>{7 if late else 5}</Priority></Settings>"
            f'<Actions Context="Author"><Exec><Command>{escape(command[0])}</Command><Arguments>{escape(subprocess.list2cmdline(command[1:]))}</Arguments></Exec></Actions></Task>')


class Tasks:
    """The tasks of one data folder and one kind ("backup")."""

    def __init__(self, data, kind, folder=f"TerpPilot test {LAB}" if LAB else "TerpPilot"):
        self.folder, self.kind, self.mark = folder, kind, f"({zlib.crc32(str(Path(data).resolve()).casefold().encode()):08x})"

    @contextlib.contextmanager
    def there(self, make=False):
        """The folder, or None if there is none yet."""
        from page import comtypes               # it chooses how COM works in this program
        comtypes.CoInitializeEx(0)
        try:
            service = comtypes.client.CreateObject("Schedule.Service", dynamic=True)
            service.Connect()
            top = service.GetFolder("\\")
            try:
                folder = service.GetFolder("\\" + self.folder)
            except (COMError, OSError):
                folder = top.CreateFolder(self.folder) if make else None
            yield folder
            if folder and not make and not folder.GetTasks(1).Count:
                with contextlib.suppress(COMError, OSError):
                    top.DeleteFolder(self.folder, 0)
        except COMError as e:
            raise OSError(f"Windows' scheduler said {e.hresult & 0xffffffff:#x}")

    def name(self, id):
        return f"{self.kind} {id} {self.mark}"

    def mine(self, folder):
        every = folder.GetTasks(1) if folder else None
        for i in range(every.Count if every else 0):
            t = every.Item(i + 1)
            if t.Name.startswith(self.kind + " ") and t.Name.endswith(" " + self.mark):
                yield t.Name[len(self.kind) + 1:-len(self.mark) - 1], t

    def list(self):
        """{id: dict(on, next, last: datetimes or None, trouble: why the last start came to nothing)}"""
        day, out = lambda x: x if isinstance(x, dt.datetime) and x.year > 2000 else None, {}
        with self.there() as folder:
            for id, t in self.mine(folder):
                with contextlib.suppress(COMError):            # another thread took it off just now
                    out[id] = dict(on=bool(t.Enabled), next=day(t.NextRunTime), last=day(t.LastRunTime), running=t.State == 4, trouble=FAILED.get(t.LastTaskResult & 0xffffffff, ""))
        return out

    def put(self, id, text):
        with self.there(make=True) as folder:
            folder.RegisterTask(self.name(id), text, 6, None, None, 3, None)        # 6: new, or in place of the old one. 3: as him, while he is signed in

    def drop(self, id):
        """Off the list, and what runs of it ends."""
        with self.there() as folder:
            for one, t in list(self.mine(folder)):
                if one == str(id):
                    t.Stop(0)
                    folder.DeleteTask(t.Name, 0)

    def run(self, id):
        with self.there() as folder:
            for one, t in self.mine(folder):
                if one == str(id):
                    end = time.time() + 5       # the last run has written what came of it and is just ending: Windows would leave out a new one without a word
                    while t.State == 4 and time.time() < end:
                        time.sleep(.05)
                    return bool(t.Run(None))
        return False


def wake(port=PORT, start=subprocess.Popen):
    """Starts TerpPilot. If it runs, nothing happens: it does what is planned by itself, and must not come to the front for it. Nor while its packages are being replaced: start.cmd does not start it then either."""
    if (HERE.parent / ".venv/unfinished").exists():
        return False
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
    try:
        c.request("GET", "/")
        return False
    except OSError:
        first = HERE / "start.py"               # what start.cmd starts, in the public version
        start([quiet(), str(first if first.is_file() else HERE / "app.py")], cwd=HERE, close_fds=True)
        return True
    finally:
        c.close()


if __name__ == "__main__":
    sys.exit(__doc__) if sys.argv[1:] != ["wake"] else wake()

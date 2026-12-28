"""What is wrong with this PC, and putting it right: the printer, the Wi-Fi and the internet, a slow PC, updates that fail, no sound.

First the real state is read, all of it at once and without changing anything. The rules below turn it into the likely cause, in plain words. What
was not read is not claimed. Then he is asked. After his yes everything is read again: only when it is still the same is it repaired, once, and
then read once more to see whether it helped. A repair is one switch with a way back, for "undo that", or a restart of a part of Windows. It never
deletes, installs or closes anything. Where Windows wants an administrator it asks him itself, and nothing here can answer that for him.
"""
import calendar
import ctypes as c
import os
import re
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.request
import uuid
import winreg
from pathlib import Path

import native
import parts
import pc
import privacy
import reflex
import stage
import system
import tongue
import undo
import words
from pc import Trouble
from pulse import LEFT, once
from system import Sound, listed, procs, program, simple, size, until

HIDE, DAY, HKLM, HKCU = 0x08000000, 86400, winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER
CARDS = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e972-e325-11ce-bfc1-08002be10318}"
PROXY = r"Software\Microsoft\Windows\CurrentVersion\Internet Settings"
BALANCED, SAVER = "381b4222-f694-41f0-9685-ff5bb260df2e", "a1841308-3541-4fab-bc81-f71556f20b4a"
LATER = 16384                                   # the priority below normal: whatever else wants the processor gets it first
FILES = re.compile(r"(?i)\b(?:pdf|xps|onenote|fax)\b")          # these "printers" make files, not paper
# What a printer or a waiting document says is wrong, by the bits Windows has for it: (printer, document, words). The first that fits is told.
SAYS = [(0x58, 0x40, "is out of paper or has a paper jam"), (0x400000, 0, "has an open door"), (0x40000, 0, "is out of toner or ink"), (0x800, 0, "has a full output tray"), (0x100000, 0x400, "is waiting for somebody to press something on it")]
OWN = {"msmpeng": "is scanning for viruses", "tiworker": "is installing updates", "trustedinstaller": "is installing updates", "mousocoreworker": "is looking for updates", "searchindexer": "is indexing your files for the search",
       "compattelrunner": "is checking your programs"}         # Windows' own work, which ends by itself
WINDOWS = {"system", "registry", "csrss", "wininit", "winlogon", "lsass", "services", "smss", "dwm", "svchost", "explorer", "fontdrvhost", "sihost", "memory compression", "memcompression", "audiodg", "wudfhost", "spoolsv"}
CLEAR = {0x80070002, 0x80070003, 0x8007000D, 0x80240034, 0x80246002, 0x80246007}          # what was downloaded is broken, or only half there
ROOM = {0x80070070, 0x80240036}
WHY = {**dict.fromkeys(CLEAR, "what Windows downloaded for it is broken or incomplete"), **dict.fromkeys(ROOM, "there was not enough free space"),
       **dict.fromkeys((0x800F081F, 0x80073712, 0x800F0831), "some of Windows' own files are damaged, which takes its repair tool DISM"), 0x800F0922: "Windows' small start partition is full, or a VPN was in the way",
       0x80070643: "its own installer gave up; for a recovery update that means the recovery partition is too small", 0x80070020: "another program held one of its files, often a virus scanner", 0x80070005: "Windows was not allowed to change one of its files",
       **dict.fromkeys((0x80072EE2, 0x80072EFD, 0x80072EFE, 0x80072EE7, 0x8024402C, 0x8024401C, 0x80244022), "Windows did not reach the update server")}


def nice(exe):
    return LEFT if privacy.names.hides(exe) else system.nice(exe)


def com():
    c.WinDLL("ole32").CoInitializeEx(None, 0)   # once for every thread that asks Windows' own parts; again does no harm


def value(path, name, root=HKLM):
    """A registry value, or None."""
    try:
        with winreg.OpenKey(root, path) as key:
            return winreg.QueryValueEx(key, name)[0]
    except OSError:
        return None


def under(path):
    with winreg.OpenKey(HKLM, path) as key:
        return [winreg.EnumKey(key, i) for i in range(winreg.QueryInfoKey(key)[0])]


def folder():
    """Windows' own system folder, from Windows itself and not from a variable that any program can set."""
    at = c.create_unicode_buffer(260)
    c.WinDLL("kernel32").GetSystemDirectoryW(at, 260)
    return at.value


def knock(host, port, wait):
    """Is somebody there? One who says no is there as well."""
    try:
        socket.create_connection((host, port), wait).close()
        return True
    except ConnectionRefusedError:
        return True
    except OSError:
        return False


class Stay(urllib.request.HTTPRedirectHandler):
    """Being sent on is all there is to know: the sign-in page it leads to can have a certificate that nobody trusts, or not open for a program."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


CHANGED = "What I asked about changed while I waited, so I left it as it is. Ask me again to check."


def queue_stamp(info, jobs):
    """A printer and its complete queue. No document titles or user names."""
    device = tuple(info.get(k) for k in ("pPrinterName", "pPortName", "pDriverName"))
    if not all(device) or info.get("cJobs") != len(jobs):
        return None
    if any(not j.get("JobId") or not j.get("Submitted") for j in jobs):
        return None
    queue = tuple((j["JobId"], j["Submitted"], j["Status"]) for j in jobs)
    return device, queue, info["Status"], bool(info["Attributes"] & 0x400)


def check_printer(now, approved, do):
    # Undo may pause a printer after the approved documents have already printed.
    if not now or not approved or now[0] != approved[0] or (do == "resume" or do is False) and now != approved:
        raise Trouble(CHANGED)


class Pc:
    """The PC itself. Everything is read and changed through here, so a test puts a stand-in in its place and touches nothing."""
    halted, aside = False, ""

    def __init__(self):
        self.asking, self.sound = None, Sound()         # asking: Windows' own question about administrator rights, while it is open

    # ---- reading: nothing here changes anything
    def service(self, name):
        """(is it running, how it starts), or None if there is none."""
        import psutil
        try:
            s = psutil.win_service_get(name)
            return s.status() == "running", s.start_type()
        except psutil.NoSuchProcess:
            return None

    def printing(self):
        import win32print as p
        service, out, default = self.service("Spooler"), [], ""
        if service and service[0]:
            for x in p.EnumPrinters(6, None, 2):
                h = p.OpenPrinter(x["pPrinterName"])
                try:
                    entries = p.EnumJobs(h, 0, 50, 1)
                    jobs = [(j["Status"], (time.time() - calendar.timegm(j["Submitted"].utctimetuple())) / 60) for j in entries]
                finally:
                    p.ClosePrinter(h)
                out.append(dict(name=x["pPrinterName"], paper=not FILES.search(x["pDriverName"] + " " + x["pPrinterName"]), status=x["Status"], offline=bool(x["Attributes"] & 0x400), jobs=jobs, stamp=queue_stamp(x, entries), there=self.there(x["pPortName"])))
            try:
                default = p.GetDefaultPrinter()
            except RuntimeError:                # there is none
                pass
        return dict(service=service, printers=out, default=default)

    @staticmethod
    def there(port):
        """Does the printer behind this port answer? None: that cannot be told."""
        if re.fullmatch(r"USB\d+", port):
            top = r"SYSTEM\CurrentControlSet\Enum\USBPRINT"
            try:
                every = [f"{a}\\{b}" for a in under(top) for b in under(f"{top}\\{a}")]
            except OSError:
                return None
            mine = [x for x in every if value(f"{top}\\{x}\\Device Parameters", "PortName") == port]
            return any(c.WinDLL("cfgmgr32").CM_Locate_DevNodeW(c.byref(c.c_ulong()), "USBPRINT\\" + x, 0) == 0 for x in mine) if mine else None
        at = rf"SYSTEM\CurrentControlSet\Control\Print\Monitors\Standard TCP/IP Port\Ports\{port}"
        host = value(at, "HostName") or value(at, "IPAddress")
        return any(once({n: lambda n=n: knock(host, n, .9) for n in {value(at, "PortNumber") or 9100, 80, 631}}, 1.5).values()) if host else None

    @staticmethod
    def cards():
        """The real network cards. One Wi-Fi card can stand in Windows several times, and the best of those counts. One that is off may not say what it is; its driver wrote that down."""
        import win32com.client
        com()
        out = {}
        for a in win32com.client.GetObject("winmgmts:root/StandardCimv2").ExecQuery("select * from MSFT_NetAdapter"):
            if not a.HardwareInterface or a.Virtual:
                continue
            kind = {9: "wifi", 1: "wifi", 14: "cable"}.get(a.NdisPhysicalMedium or value(Pc.card(a.InterfaceGuid.casefold()) or "", "*PhysicalMediaType"))
            if kind:
                state = 0 if a.InterfaceAdminStatus == 2 else 2 if a.MediaConnectState == 1 else 1            # off, on, connected
                if a.PnPDeviceID not in out or state > out[a.PnPDeviceID]["state"]:
                    out[a.PnPDeviceID] = dict(kind=kind, state=state, index=int(a.InterfaceIndex), id=a.InterfaceGuid.casefold())
        return list(out.values())

    def network(self):
        got = once(dict(cards=self.cards, web=self.web, router=self.router, radio=self.radio, proxy=self.proxy, out=lambda: self.home() if self.stays() else knock("1.1.1.1", 443, 3),
                        names=lambda: self.stays() or bool(socket.getaddrinfo("www.msftconnecttest.com", 80))), 5)
        return dict(got, service=self.service("WlanSvc"), plane=value(r"SYSTEM\CurrentControlSet\Control\RadioManagement\SystemRadioState", "") == 1)

    @staticmethod
    def stays():
        return parts.stays(parts.shown())       # everything is on this PC: then this does not reach out either, and takes what Windows knows

    @staticmethod
    def home():
        import win32com.client
        com()
        return bool(win32com.client.Dispatch("{DCB00C01-570F-4A9B-8D69-199FDBA5723B}").IsConnectedToInternet)

    def web(self):
        """"ok", "login" when the network shows a page of its own first, or "none". It asks the address that Windows itself asks for this."""
        if self.stays():
            return "ok" if self.home() else "none"
        try:
            with urllib.request.build_opener(Stay).open("http://www.msftconnecttest.com/connecttest.txt", timeout=4) as r:
                return "ok" if r.read(60).startswith(b"Microsoft Connect Test") else "login"
        except urllib.error.HTTPError as e:         # Microsoft never says no to this, so somebody on the way did. 511 even means "sign in first"; these others are a proxy that gets no further
            return "none" if e.code in (407, 500, 502, 503, 504) else "login"
        except OSError:
            return "none"

    @staticmethod
    def router():
        """(does the router answer, the number of the card that leads to it), or (None, 0) without a way out."""
        ip, row = c.WinDLL("iphlpapi"), (c.c_uint32 * 14)()
        if ip.GetBestRoute(0x01010101, 0, row) or not row[3]:
            return None, 0
        ip.IcmpCreateFile.restype = c.c_void_p
        h, back = c.c_void_p(ip.IcmpCreateFile()), c.create_string_buffer(256)
        try:
            return any(ip.IcmpSendEcho(h, c.c_uint32(row[3]), b"hello", 5, None, back, 256, 700) and back.raw[4:8] == bytes(4) for _ in range(2)), row[4]
        finally:
            ip.IcmpCloseHandle(h)

    @staticmethod
    def radio():
        """Is the Wi-Fi switched on, by its key and in Windows? None: nobody says. Names of networks are not asked for."""
        d, h, n, p = c.WinDLL("wlanapi"), c.c_void_p(), c.c_ulong(), c.c_void_p()
        if d.WlanOpenHandle(2, None, c.byref(n), c.byref(h)):
            return None
        try:
            if d.WlanEnumInterfaces(h, None, c.byref(p)):
                return None
            on = []
            for i in range(c.cast(p, c.POINTER(c.c_ulong))[0]):
                size_, got = c.c_ulong(), c.c_void_p()
                if not d.WlanQueryInterface(h, c.create_string_buffer(c.string_at(p.value + 8 + i * 532, 16), 16), 4, None, c.byref(size_), c.byref(got), None):
                    x = c.cast(got, c.POINTER(c.c_ulong))
                    on += [x[2 + 3 * j] == 1 and x[3 + 3 * j] == 1 for j in range(x[0])]
            return any(on) if on else None
        finally:
            d.WlanCloseHandle(h, None)

    @staticmethod
    def proxied():
        return value(PROXY, "ProxyEnable", HKCU) or 0

    def proxy(self):
        """The proxy on this PC that everything is sent through although nobody is there, or "". """
        m = self.proxied() and re.search(r"(?:^|=|//)(127\.0\.0\.1|localhost):(\d+)", str(value(PROXY, "ProxyServer", HKCU)))
        if not m:
            return ""
        try:
            socket.create_connection((m[1], int(m[2])), 2.5).close()
            return ""
        except OSError:
            return f"{m[1]}:{m[2]}"

    @staticmethod
    def events(log, query):
        r = subprocess.run([os.path.join(folder(), "wevtutil.exe"), "qe", log, "/q:" + query, "/f:xml", "/c:200", "/rd:true"], capture_output=True, timeout=5, creationflags=HIDE)
        if r.returncode:
            raise Trouble("Windows' log cannot be read")
        return [(calendar.timegm(time.strptime(at, "%Y-%m-%dT%H:%M:%S")), body) for body in r.stdout.decode("utf-8", "replace").split("</Event>") for at in re.findall(r"SystemTime=['\"]([\dT:-]{19})", body)[:1]]

    def drops(self):
        """When the Wi-Fi was lost in the last week. Not when he switched it himself, and not when the PC went to sleep or shut down."""
        week = "TimeCreated[timediff(@SystemTime) <= 604800000]"
        lost = [at for at, x in self.events("Microsoft-Windows-WLAN-AutoConfig/Operational", f"*[System[EventID=8003 and {week}]]") if (re.search(r"'ReasonCode'>(\d+)", x) or [0, "0"])[1] not in ("2", "3", "11")]
        down = [at for at, _ in self.events("System", f"*[System[Provider[@Name='Microsoft-Windows-Kernel-Power'] and (EventID=42 or EventID=109 or EventID=506) and {week}]]")]
        return [at for at in lost if not any(abs(at - x) < 90 for x in down)]

    @staticmethod
    def card(id):
        """Where the driver of this network card keeps its settings."""
        return next((f"{CARDS}\\{n}" for n in under(CARDS) if re.fullmatch(r"\d{4}", n) and str(value(f"{CARDS}\\{n}", "NetCfgInstanceId")).casefold() == id), None)

    def saving(self, id):
        """The number that says whether Windows may switch this card off to save power: not when it has the 8 in it. -1: not set, so it may. None: this PC has no such switch."""
        able, at = c.create_string_buffer(256), self.card(id)
        if not at or not c.WinDLL("powrprof").GetPwrCapabilities(able) or able.raw[20]:         # 20: it only naps, and does this another way
            return None
        now = value(at, "PnPCapabilities")
        return -1 if now is None else now

    def load(self):
        import psutil
        a, t = procs(), time.perf_counter()
        time.sleep(.6)
        b, real = procs(), (time.perf_counter() - t) * 1e5 * os.cpu_count()
        old, used, held, pids = {p[0]: p[2] for p in a}, {}, {}, {}
        for pid, name, busy, mem, _ in b:
            if pid:
                used[name] = used.get(name, 0) + (busy - old.get(pid, busy)) / real
                held[name] = held.get(name, 0) + mem
                pids.setdefault(name, []).append(pid)
        m, disk, state = psutil.virtual_memory(), psutil.disk_usage(folder()), c.create_string_buffer(12)
        top, big = max(used, key=used.get), max(held, key=held.get)
        c.WinDLL("kernel32").GetSystemPowerStatus(state)
        return dict(cpu=min(100, sum(used.values())), top=(top, used[top], pids[top]), memory=(m.percent, m.total, big, held[big]), disk=(disk.free, disk.total), front=self.front(), plan=self.plan(), saver=state.raw[3] == 1, days=(time.time() - psutil.boot_time()) / DAY)

    @staticmethod
    def front():
        """The file name of the program in front of him."""
        u, pid = c.WinDLL("user32"), c.c_ulong()
        u.GetForegroundWindow.restype = c.c_void_p
        u.GetWindowThreadProcessId(c.c_void_p(u.GetForegroundWindow()), c.byref(pid))
        return program(pid.value)

    @staticmethod
    def plan():
        at = c.c_void_p()
        c.WinDLL("powrprof").PowerGetActiveScheme(None, c.byref(at))
        return str(uuid.UUID(bytes_le=c.string_at(at, 16))) if at else ""

    @staticmethod
    def born(pids):
        """With when each one started, because Windows gives the number of one that ended to another. Without this program itself."""
        import psutil
        out = []
        for pid in pids:
            try:
                if pid != os.getpid():
                    out.append((pid, psutil.Process(pid).create_time()))
            except psutil.Error:
                pass
        return out

    @staticmethod
    def pace(who):
        """The priority of each of these. None: that one has ended. -1: Windows does not tell, because it runs as an administrator."""
        import psutil
        out = []
        for pid, born in who:
            try:
                x = psutil.Process(pid)
                out.append(int(x.nice()) if x.create_time() == born else None)
            except psutil.NoSuchProcess:
                out.append(None)
            except psutil.AccessDenied:
                out.append(-1)
        return tuple(out)

    def updates(self):
        import psutil
        import win32com.client
        state = self.service("wuauserv")
        if state and state[1] == "disabled":    # Windows switches it on again by itself as soon as anybody asks for the updates, and that is his to decide
            return dict(service=state, restart=False, past=[], free=psutil.disk_usage(folder()).free, paused=0)
        find = win32com.client.Dispatch("Microsoft.Update.Session").CreateUpdateSearcher()          # what Windows has written down on this PC, nothing is looked up
        n = find.GetTotalHistoryCount()
        past = [(calendar.timegm(h.Date.timetuple()), h.ResultCode, h.HResult & 0xFFFFFFFF, str(h.Title)) for h in (find.QueryHistory(0, min(n, 120)) if n else ()) if h.Operation == 1]        # the newest first
        end = str(value(r"SOFTWARE\Microsoft\WindowsUpdate\UX\Settings", "PauseUpdatesExpiryTime") or "")[:19]
        return dict(service=state, restart=bool(win32com.client.Dispatch("Microsoft.Update.SystemInfo").RebootRequired), past=past, free=psutil.disk_usage(folder()).free,
                    paused=calendar.timegm(time.strptime(end, "%Y-%m-%dT%H:%M:%S")) if end > time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()) else 0)

    def playing(self):
        """Where the sound comes out, how loud, and how loud the program in front is."""
        every, exe = self.sound.all(), self.front()
        endpoint = next((id for id, _, on in every if on), None)
        now = self.volume(endpoint) if endpoint else None
        _, sessions, levels = self.mixer(exe)
        return dict(services={n: self.service(n) for n in ("AudioEndpointBuilder", "Audiosrv")}, devices=[(name, on) for _, name, on in every], endpoint=endpoint, volume=now, front=exe, sessions=sessions, levels=levels, peak=self.peak() if now else 0)

    @staticmethod
    def output(endpoint):
        """Check and use the same endpoint. Looking up the default again can unmute another device."""
        system.page.client()
        from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
        device = AudioUtilities.GetDeviceEnumerator().GetDefaultAudioEndpoint(0, 1)
        if not endpoint or device.GetId() != endpoint:
            raise Trouble(CHANGED)
        return device.Activate(IAudioEndpointVolume._iid_, 23, None).QueryInterface(IAudioEndpointVolume)

    @staticmethod
    def volume(endpoint=None):
        if endpoint is None:
            return pc.volume()
        v = Pc.output(endpoint)
        return round(100 * v.GetMasterVolumeLevelScalar()), bool(v.GetMute())

    @staticmethod
    def peak():
        """The loudest that went to the speakers in the last moment, from 0 to 1. Only this number is read, never the sound."""
        from comtypes import CLSCTX_INPROC_SERVER, CoCreateInstance
        from pycaw.api.endpointvolume import IAudioMeterInformation
        from pycaw.api.mmdeviceapi import IMMDeviceEnumerator
        from pycaw.constants import CLSID_MMDeviceEnumerator
        d = CoCreateInstance(CLSID_MMDeviceEnumerator, IMMDeviceEnumerator, CLSCTX_INPROC_SERVER).GetDefaultAudioEndpoint(0, 1)
        meter, top = d.Activate(IAudioMeterInformation._iid_, 23, None).QueryInterface(IAudioMeterInformation), 0
        for _ in range(12):
            top = max(top, meter.GetPeakValue())
            time.sleep(.03)
        return top

    def voices(self, exe):
        return [v for pid, v in self.sound.apps() if exe and program(pid) == exe]

    def mixer(self, exe):
        from pycaw.api.audiopolicy import IAudioSessionControl2
        voices = self.voices(exe)
        levels = tuple((round(v.GetMasterVolume(), 2), bool(v.GetMute())) for v in voices)
        try:
            ids = tuple(v.QueryInterface(IAudioSessionControl2).GetSessionInstanceIdentifier() for v in voices)
        except Exception:
            ids = ()
        return voices, ids if len(set(ids)) == len(voices) and all(ids) else None, levels

    def levels(self, exe, sessions):
        _, ids, levels = self.mixer(exe)
        if not sessions or ids != sessions:
            raise Trouble(CHANGED)
        return levels

    # ---- changing: only from Fixit.repair, after his yes, and from "undo that"
    @staticmethod
    def trusted():
        return bool(c.WinDLL("shell32").IsUserAnAdmin())

    @staticmethod
    def borrows():
        """Is this an account without administrator rights? Then Windows wants the name and password of somebody who has them, where others only click Yes. "never": a rule has Windows say no without asking."""
        kind = c.c_ulong()                      # 1: these are all the rights there are. An administrator has 3 here, as long as he has not said yes to anything
        if not c.WinDLL("advapi32").GetTokenInformation(c.c_void_p(-4), 18, c.byref(kind), 4, c.byref(c.c_ulong())) or kind.value != 1 or c.WinDLL("shell32").IsUserAnAdmin():
            return ""
        return "never" if value(r"SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System", "ConsentPromptBehaviorUser") == 0 else "asks"

    def admin(self, *commands):
        """Runs these as an administrator, one after the other. Windows asks him first, on a screen that no program can click on. What stands in them is a constant or a number, never a name from outside."""
        import pywintypes
        from win32com.shell import shell
        if self.asking and self.asking.is_alive():
            raise Trouble("Windows is still asking for your permission for the last repair. Answer that first")
        got = {}

        def run():
            com()
            try:
                p = shell.ShellExecuteEx(fMask=0x540, lpVerb="open" if self.trusted() else "runas", lpFile=os.path.join(folder(), "cmd.exe"), lpParameters=f'/d /s /c "{" & ".join(commands)}"', lpDirectory=folder(), nShow=0)["hProcess"]
                c.WinDLL("kernel32").WaitForSingleObject(c.c_void_p(int(p)), 60000)
            except pywintypes.error as e:
                got["no"] = e.winerror
        self.asking = threading.Thread(target=run, daemon=True)
        self.asking.start()
        end = time.time() + 150
        while self.asking.is_alive():
            if self.halted or time.time() > end:
                raise Trouble("Windows may still be showing its own question. Say no there if you do not want this any more")
            time.sleep(.05)
        if "no" in got:
            raise Trouble("Windows asked for your permission and got no yes, so nothing was changed" if got["no"] == 1223 else native.RULE if got["no"] in stage.RULED else f"Windows did not let me do it, error {got['no']}")

    def put_service(self, name, to):
        now, (runs, start), line = self.service(name), to, []
        if now[1] != start:
            line.append(f"{folder()}\\sc.exe config {name} start= {dict(automatic='auto', manual='demand', disabled='disabled')[start]}")
        if now[0] != runs:
            line.append(f"{folder()}\\net.exe {'start' if runs else 'stop'} {name}{'' if runs else ' /y'}")
        if line:
            self.admin(*line)

    def again(self, name, *between):
        """Stops a part of Windows and starts it again, with those that hang on it."""
        import win32service as s
        top = s.OpenSCManager(None, None, 1)
        mine = s.OpenService(top, name, 8)
        with_it = [x[0] for x in s.EnumDependentServices(mine, 1) if re.fullmatch(r"\w+", x[0])]
        s.CloseServiceHandle(mine)
        s.CloseServiceHandle(top)
        self.admin(f"{folder()}\\net.exe stop {name} /y", *between, *(f"{folder()}\\net.exe start {x}" for x in (name, *with_it)))

    @staticmethod
    def on_card(index, do):
        return f"{folder()}\\WindowsPowerShell\\v1.0\\powershell.exe -NoProfile -NonInteractive -Command \"Get-NetAdapter -InterfaceIndex {int(index)} | {do}-NetAdapter -Confirm:$false\""

    def put_card(self, index, on):
        self.admin(self.on_card(index, "Enable" if on else "Disable"))

    def new_card(self, index):
        self.admin(self.on_card(index, "Restart"))

    def put_saving(self, id, index, to):
        at = self.card(id)
        self.admin(f"{folder()}\\reg.exe " + (f'delete "HKLM\\{at}" /v PnPCapabilities /f' if to < 0 else f'add "HKLM\\{at}" /v PnPCapabilities /t REG_DWORD /d {int(to)} /f'), self.on_card(index, "Restart"))

    def put_printer(self, name, do, approved):
        """do: "resume" or "pause", or whether it counts as offline."""
        import pywintypes
        import win32print as p
        try:
            h = p.OpenPrinter(name, dict(DesiredAccess=12))             # to use and to manage it
            try:
                x = p.GetPrinter(h, 2)
                check_printer(queue_stamp(x, p.EnumJobs(h, 0, 50, 1)), approved, do)
                if self.halted:
                    raise Trouble("I left it as it is")
                if do in ("resume", "pause"):
                    p.SetPrinter(h, 0, None, 2 if do == "resume" else 1)
                else:
                    p.SetPrinter(h, 2, dict(x, Attributes=x["Attributes"] | 0x400 if do else x["Attributes"] & ~0x400, pSecurityDescriptor=None), 0)
            finally:
                p.ClosePrinter(h)
        except pywintypes.error:
            raise Trouble("only an administrator may change this printer here")

    @staticmethod
    def put_default(name):
        import win32print
        win32print.SetDefaultPrinter(name)

    @staticmethod
    def flush():
        if not c.WinDLL("dnsapi").DnsFlushResolverCache():
            raise Trouble("Windows did not let me do it")

    @staticmethod
    def put_proxy(on):
        with winreg.OpenKey(HKCU, PROXY, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, "ProxyEnable", 0, winreg.REG_DWORD, int(on))
        for tell in (39, 37):                   # so that the browsers that are open notice
            c.WinDLL("wininet").InternetSetOptionW(None, tell, None, 0)

    @staticmethod
    def put_plan(to):
        if c.WinDLL("powrprof").PowerSetActiveScheme(None, uuid.UUID(to).bytes_le):
            raise Trouble("Windows did not switch to it")

    def put_pace(self, who, to):
        import psutil
        for (pid, _), was, want in zip(who, self.pace(who), to):
            if was not in (None, want) and want is not None:
                try:
                    psutil.Process(pid).nice(want)
                except psutil.AccessDenied:
                    raise Trouble("it runs as an administrator, so I cannot change it")
                except psutil.NoSuchProcess:
                    pass

    def put_levels(self, exe, to, sessions, expected):
        voices, ids, levels = self.mixer(exe)
        if not sessions or ids != sessions or levels != expected or len(to) != len(voices):
            raise Trouble(CHANGED)
        for v, (level, mute) in zip(voices, to):
            if self.halted:
                raise Trouble("I left it as it is")
            v.SetMasterVolume(level, None)
            v.SetMute(mute, None)

    def put_volume(self, to, endpoint, expected):
        v = self.output(endpoint)
        if (round(100 * v.GetMasterVolumeLevelScalar()), bool(v.GetMute())) != expected:
            raise Trouble(CHANGED)
        if self.halted:
            raise Trouble("I left it as it is")
        if to[0] != expected[0]:
            v.SetMasterVolumeLevelScalar(to[0] / 100, None)
        if to[1] != expected[1]:
            v.SetMute(to[1], None)

    def fresh_downloads(self):
        """What Windows has downloaded of its updates goes to a folder next to it, and it fetches them again. Gives the name of that folder."""
        top, new = Path(folder()).parent / "SoftwareDistribution", f"Download.old-{time.strftime('%Y%m%d-%H%M%S')}"
        self.again("wuauserv", f"{folder()}\\net.exe stop bits /y", f'ren "{top}\\Download" {new}', f"{folder()}\\net.exe start bits")
        if not (top / new).exists():
            raise Trouble("Windows still held those files, so they are where they were")
        return str(top / new)


# ---- from what was read to the cause -------------------------------------------
class Found:
    """One thing that was found. kind and which: what it is and where, to know it again on the next look. text: the same for him.
    do: what would repair it, as he is asked. Nothing: only he can.
    change: (what it is called, how to read it, how to set it, what to set, and what counts as the same if that is not plain), for a switch, which goes back with "undo that". run: for a restart, which has nothing to go back to.
    done: what he hears when it is gone. helps: how to see that it is; a restart always has one, because something else in the way would hide the trouble as well. settle: what has to come back by itself before the next look.
    leaves: what the next look finds instead, and he knows already.
    then: what is left to try if it did not help. more: what else he has to know before he says yes."""

    def __init__(self, kind, text, do="", change=None, run=None, done="", helps=None, settle=None, leaves=(), then="", admin=False, more="", wait=12, which="", stamp=(), before=None):
        self.stamp, self.before = stamp, before
        self.key, self.kind, self.text, self.do, self.change, self.run, self.done, self.helps, self.settle, self.leaves, self.then, self.admin, self.more, self.wait = (kind, which), kind, text, do, change, run, done, helps, settle, leaves, then, admin, more, wait


def service(p, name, state, called, so, start="automatic", settle=None):
    """A part of Windows that has to run and does not."""
    return Found("service", f"Windows' {called} is {'switched off' if state[1] == 'disabled' else 'not running'}, so {so}.", f"Start Windows' {called}",
                 (f"Windows' {called}", lambda: p.service(name), lambda to: p.put_service(name, to), (True, start if state[1] == "disabled" else state[1])),
                 done=f"Windows' {called} runs again.", then="Something keeps ending it. A restart of the PC is the next thing to try.", admin=True, wait=20, settle=settle, which=name, before=state)


def day(at):
    return time.strftime("%B ", time.localtime(at)) + str(time.localtime(at).tm_mday)


def ago(minutes):
    return f"{minutes:.0f} minutes" if minutes < 120 else f"{minutes / 60:.0f} hours" if minutes < 2880 else f"{minutes / 1440:.0f} days"


def documents(n):
    return f"{n} document" + "s" * (n != 1)


def stuck(x):
    """For how many minutes the oldest document waits that is neither printing, printed nor held on purpose. 0: none is stuck."""
    return max([m for s, m in x["jobs"] if not s & 0x1181 and (m > 1 and s & 0x226 or m > 5 and not s & 0x18)], default=0)


def ill(x):
    return bool(x["there"] is False or x["offline"] or x["status"] & 0x83 or stuck(x) or any(x["status"] & a or any(s & b for s, _ in x["jobs"]) for a, b, _ in SAYS))


def about(p, name):
    """One printer, fresh. One that went away meanwhile is an error, and not "fine"."""
    x = next((x for x in p.printing()["printers"] if x["name"] == name), None)
    if x is None:
        raise Trouble(f"{name} is not there any more")
    return x


KINDS = set("new old home office work wireless wifi network usb laser inkjet color colour photo main only stupid damn bloody goddamn goddamned damned darn freaking frigging fricking effing fucking shitty crappy crap silly dumb poor little wretched blasted lousy useless ancient".split())


def printer(p, f, name=""):
    if not f["service"]:
        return [Found("none", "This Windows has no print service at all, so it cannot print.")]
    if not f["service"][0]:
        return [service(p, "Spooler", f["service"], "print service", "no printer shows up and nothing prints")]
    paper, want = [x for x in f["printers"] if x["paper"]], set(simple(name).split())
    named = lambda want: [x for x in paper if want <= set(simple(x["name"]).split())]
    real = named(want) or named(want - KINDS)           # "my office printer" is a name only where one is called so
    if not real and paper:
        return [Found("unknown", f"Windows has no printer called {name} on this PC, only {listed(x['name'] for x in paper)}. Switch it on and connect it, then say open printer settings to add it.")]
    if not real:
        return [Found("empty", "Windows has no real printer on this PC right now" + (", only what prints into a file" if f["printers"] else "") + ". Its print service runs. Switch the printer on and connect it, then say open printer settings to add it.")]
    x = next((x for x in real if x["name"] == f["default"]), None) or next((x for x in real if ill(x)), real[0])
    n, waits = x["name"], documents(len(x["jobs"]))
    stamp = x.get("stamp")
    write = lambda to: p.put_printer(n, to, stamp)
    if x["there"] is False:
        return [Found("away", f"{n} is set up in Windows but does not answer: it is off, not plugged in or on another network. Switch it on and ask me again.")]
    if x["offline"] and x["there"]:
        return [Found("offline", f"{n} answers, but Windows treats it as offline, so it sends nothing there.", f"Set {n} back to online", (f"whether {n} counts as offline", lambda: about(p, n)["offline"], write, False), done=f"{n} is online again.", more=f"{waits} would then print." * bool(x["jobs"]), which=n, stamp=stamp, before=True)]
    if x["offline"] or x["status"] & 0x80:
        return [Found("silent", f"Windows gets no answer from {n}. It is off, asleep or on another network. Switch it off and on again, then ask me again.")]
    if x["status"] & 1:
        return [Found("paused", f"{n} is paused in Windows, so everything waits.", f"Let {n} print again", (f"the pause of {n}", lambda: "pause" if about(p, n)["status"] & 1 else "resume", write, "resume"), done=f"{n} is not paused any more.", more=f"{waits} would then print." * bool(x["jobs"]), which=n, stamp=stamp, before="pause")]
    for a, b, says in SAYS:
        if x["status"] & a or any(s & b for s, _ in x["jobs"]):
            return [Found("itself", f"{n} {says}. That has to be done at the printer.")]
    if stuck(x):
        def restart():
            if about(p, n).get("stamp") != stamp or not stamp:
                raise Trouble(CHANGED)
            if p.halted:
                raise Trouble("I left it as it is")
            return p.again("Spooler")
        return [Found("stuck", f"A document has been stuck at {n} for {ago(stuck(x))} and holds up {'the others' if len(x['jobs']) > 1 else 'the printer'}.", "Start the print service again", run=restart, helps=lambda: not stuck(about(p, n)), done=f"{n} is not stuck any more.",
                      then="Open the printer's list in Windows and cancel the first document there; I do not throw documents away.", admin=True, more="What waits stays in the list and is tried again.", wait=25, which=n, stamp=stamp)]
    if x["status"] & 2:
        return [Found("error", f"{n} reports an error and does not say which. Look at its display.")]
    if len(paper) == 1 and any(y["name"] == f["default"] for y in f["printers"]) and n != f["default"]:
        return [Found("default", f"{n} looks fine, but Windows sends everything to {f['default']}, which only makes files.", f"Make {n} the usual printer", ("the usual printer", lambda: p.printing()["default"], p.put_default, n), done=f"{n} is the usual printer now.", which=n)]
    others = [y["name"] for y in paper if y is not x and ill(y)]
    return [Found("fine", f"I see nothing wrong with {n}: the print service runs, {'the printer answers' if x['there'] else 'Windows reports no error'} and {f'{waits} on the way' if x['jobs'] else 'nothing is waiting'}." +
                  (f" If you mean {' or '.join(others[:2])}, say its name: something is wrong there." if others else ""))]


def way(f, on):
    """The card that leads to the internet."""
    return next((x for x in on if f["router"] and x["index"] == f["router"][1]), on[0])


def network(p, f, wifi):
    if f["cards"] is None:
        raise Trouble("Windows did not tell me about its network cards")
    ok, on = f["web"] == "ok", [x for x in f["cards"] if x["state"] == 2]
    if f["proxy"]:
        return [Found("proxy", f"Windows sends the internet through a proxy on this PC, {f['proxy']}, and nothing answers there. A VPN or filter that was closed can leave that behind.", "Switch that proxy off", ("the proxy", p.proxied, p.put_proxy, 0), done="The proxy is off.")]
    air = max((x for x in f["cards"] if x["kind"] == "wifi"), key=lambda x: x["state"], default=None)
    back = lambda: p.web() == "ok"
    online = " You are online without it." if ok else ""
    if air and air["state"] < 2 and (wifi or not on and not ok):
        if f["plane"]:
            return [Found("plane", f"Airplane mode is on, and that switches the Wi-Fi off.{online} Say open airplane mode settings to end it.")]
        if f["service"] and not f["service"][0]:
            return [service(p, "WlanSvc", f["service"], "Wi-Fi service", "it cannot see or join any network", settle=back)]
        if not air["state"]:
            return [Found("off", f"The Wi-Fi card of this PC is switched off in Windows.{online}", "Switch the Wi-Fi card on", ("the Wi-Fi card", lambda: any(x["id"] == air["id"] and x["state"] > 0 for x in p.cards()), lambda to: p.put_card(air["index"], to), True),
                          done="The Wi-Fi card is on.", settle=back, admin=True, wait=25, which=air["id"])]
        return [Found("radio", f"The Wi-Fi is switched off, in Windows or with a key on the PC.{online} Say open Wi-Fi settings to switch it on.") if f["radio"] is False else
                Found("apart", f"The Wi-Fi is on, but not connected to any network.{online} Say open Wi-Fi settings and choose yours.")]
    if wifi and not air:
        return [Found("no card", "Windows sees no Wi-Fi card in this PC: it has none, or its driver is missing." + online)]
    if ok:
        return dropping(p, air) if wifi else [Found("fine", f"The internet works right now{', over the ' + ('Wi-Fi' if way(f, on)['kind'] == 'wifi' else 'cable') if on else ''}: names are found and pages load.")]
    if not on:
        return [Found("cable", "No network cable is connected, and this PC has no Wi-Fi card. Check the cable at both ends.")]
    if f["web"] == "login":
        return [Found("login", "This network wants you to sign in first. Open any page in the browser, and its sign-in page comes up.")]
    if f["out"]:
        return [Found("web", "The internet answers and names are found, but pages do not load. A VPN, a firewall or a virus scanner can do that. Close the VPN if you use one, and look in the list of the other two for what they have stopped.") if f["names"] else
                Found("names", "The internet itself answers, but Windows cannot look up the names of websites.", "Empty the list of names Windows keeps", run=p.flush, helps=back, done="Websites are found again.", then="Then it is the router or the provider: switch the router off for ten seconds.")]
    answers, x = (f["router"] or (None, 0))[0], way(f, on)
    if answers:
        return [Found("line", "This PC reaches the router, but the router does not reach the internet. Switch the router off for ten seconds. If it stays like that, it is the provider.")]
    called = "Wi-Fi" if x["kind"] == "wifi" else "cable"
    return [Found("router", f"The {called} is connected, but " + ("the router does not answer." if answers is False else "there is no way out through it: the router gave this PC no address."), f"Start the {called.replace('cable', 'network')} card again", run=lambda: p.new_card(x["index"]), helps=back, done="The internet is back.",
                  then="Switch the router off for ten seconds.", admin=True, more="The connection is gone for a few seconds.", wait=30, which=x["index"])]


def dropping(p, x):
    """The Wi-Fi is up right now. Did it stay up?"""
    try:
        lost, saves = p.drops(), p.saving(x["id"])
    except (Trouble, OSError, subprocess.SubprocessError):
        return [Found("fine", "The Wi-Fi is connected and the internet works right now. Windows' own log, where drops would stand, cannot be read here.")]
    if not lost:
        return [Found("fine", "The Wi-Fi is connected and the internet works right now. Windows wrote down no drop in the last seven days.")]
    text = f"The Wi-Fi works right now, but Windows lost it {({1: 'once', 2: 'twice'}.get(len(lost)) or f'{len(lost)} times')} in the last seven days, last on {time.strftime('%A at %H:%M', time.localtime(max(lost)))}."
    if saves is None or saves >= 0 and saves & 8:
        return [Found("drops", text + " Windows does not switch the card off to save power, so it is not that. The distance to the router, the router and the card's driver are left.")]
    good = lambda: (p.saving(x["id"]) or 0) & 8 and any(y["id"] == x["id"] and y["state"] == 2 for y in p.cards())
    return [Found("saving", text + " Windows may switch the card off to save power, and that is a usual reason.", "Stop Windows from switching the Wi-Fi card off", ("the power saving of the Wi-Fi card", lambda: p.saving(x["id"]), lambda to: p.put_saving(x["id"], x["index"], to), max(saves, 0) | 24),
                  done="Windows leaves the Wi-Fi card on now. Only the next days can show whether that was it; ask me again then.", helps=good, leaves=("drops",), then="The Wi-Fi has not come back by itself yet. Choose your network again, or say undo that.", admin=True, more="The connection is gone for a few seconds.", wait=30, which=x["id"])]


def slow(p, f):
    out, (exe, much, pids), (full, total, big, held), (free, room) = [], f["top"], f["memory"], f["disk"]
    if full >= 90:
        out.append(Found("memory", f"The memory is {full:.0f} percent full, most of it {nice(big)} with {held / 2**30:.1f} of {total / 2**30:.0f} gigabytes. Closing it, or some of what is open in it, helps most."))
    if f["cpu"] >= 70 and much >= 25:
        out.append(hog(p, f, exe, pids, f"{undo.big(nice(exe))} takes {much:.0f} percent of the processor"))
    elif f["cpu"] >= 70:
        out.append(Found("many", f"The processor is at {f['cpu']:.0f} percent, and that is many programs at once: even {nice(exe)}, the busiest, takes only {much:.0f}. Closing what you do not need helps."))
    if free < 5e9 or free < room * .03:
        out.append(Found("disk", f'The disk with Windows on it has only {size(free)} of {size(room)} free, and Windows needs room to work. Say "free up space" and I look for what can go.'))
    if f["plan"] == SAVER:
        out.append(Found("plan", "Windows is set to its power saver plan, which holds the processor back.", "Switch to the balanced plan", ("the power plan", p.plan, p.put_plan, BALANCED), done="The balanced plan is on."))
    if f["saver"]:
        out.append(Found("battery", "Battery saver is on, which holds everything back. Plug the PC in, or say open battery settings."))
    if f["days"] >= 14:
        out.append(Found("days", f"The PC has not been restarted for {f['days']:.0f} days. That often helps; say restart the PC when it suits you."))
    return out or [Found("fine", f"Nothing holds the PC back right now: the processor is at {f['cpu']:.0f} percent, the memory at {full:.0f}, and {size(free)} are free on the disk. The busiest is {nice(exe)} with {much:.0f} percent. Ask me again while it is slow.")]


def hog(p, f, exe, pids, text):
    """A program that takes most of the processor. In the background it can stand behind everything else; what he works in, and Windows, cannot."""
    name = simple(exe)
    if nice(exe) == LEFT:
        return Found("private", f"{text}.")
    if name in OWN:
        return Found("own", f"{text}: Windows {OWN[name]}. That ends by itself.")
    if name in WINDOWS:
        return Found("windows", f"{text}. That is a part of Windows. If it stays like that, restart the PC.")
    if exe == f["front"]:
        return Found("front", f"{text}, and that is the program in front of you.")
    who = p.born(pids)
    now = p.pace(who)
    if not who or -1 in now:
        return Found("locked", f"{text}. I cannot hold it back" + (", because it runs as an administrator." if who else ": that is my own work."))
    low = lambda every: all(x in (None, 64, LATER) for x in every)         # 64: even lower
    if low(now):
        return Found("polite", f"{text}, but lets everything else go first already. Close it if you do not need it.")
    return Found("hog", f"{text}, in the background.", f"Let {nice(exe)} go behind everything else", (f"how much {nice(exe)} may take", lambda: p.pace(who), lambda to: p.put_pace(who, to), tuple(x if x in (None, 64) else LATER for x in now), lambda a, b: all(x == y or None in (x, y) for x, y in zip(a, b))),       # one that has ended meanwhile is neither
                 done=lambda: f"{nice(exe)} lets everything else go first now. The processor was at {f['cpu']:.0f} percent and is at {p.load()['cpu']:.0f}.", helps=lambda: low(p.pace(who)), leaves=("polite",), more="It goes on working, only slower.", which=exe)


def update(p, f):
    same = lambda title: re.sub(r"\(.*?\)|[\d.\-]+", " ", title).split()        # next month's version of the same update
    out, past = [], f["past"]
    failed = next(((at, code, title) for i, (at, how, code, title) in enumerate(past) if how in (4, 5) and time.time() - at < 30 * DAY and not any(h in (2, 3) and same(t) == same(title) for _, h, _, t in past[:i])), None)
    if f["service"] and f["service"][1] == "disabled":
        out.append(service(p, "wuauserv", f["service"], "update service", "nothing can be installed", "manual"))
    if f["restart"]:
        return out + [Found("restart", "An update is waiting for a restart, and until then the next ones can fail. Say restart the PC when it suits you.")]
    if failed:
        at, code, title = failed
        text = f'"{undo.short(title, 70)}" failed on {day(at)} ' + (f"because {WHY[code]}." if code in WHY else f"with the error {code:X}, which I cannot explain.")
        if code in CLEAR:
            out.append(Found("broken", text, "Have Windows download it again", run=p.fresh_downloads, helps=lambda: True, admin=True, more="The old download is only set aside.",
                             done=lambda: f"The old download is out of the way, in {p.aside}. Say open Windows update settings and check for updates there; whether it installs now shows then."))
        else:
            out.append(Found("failed", text + (f" {size(f['free'])} are free now." if code in ROOM else "")))
    elif f["free"] < 10e9:
        out.append(Found("room", f"Only {size(f['free'])} are free on the disk with Windows on it, and a big update needs more than that."))
    if f["paused"]:
        out.append(Found("paused", f"Updates are paused until {day(f['paused'])}. Say open Windows update settings to go on with them."))
    good = next((x for x in past if x[1] in (2, 3)), None)
    return out or [Found("fine", "No update has failed in the last 30 days, and none waits for a restart." + (f" The last one went in on {day(good[0])}." if good else ""))]


def sound(p, f):
    for name, called in (("AudioEndpointBuilder", "speaker service"), ("Audiosrv", "sound service")):
        if (s := f["services"][name]) and not s[0]:
            return [service(p, name, s, called, "nothing can play")]
    on = next((n for n, now in f["devices"] if now), "")
    if not on or not f["volume"]:
        return [Found("nothing", "Windows has nothing to play sound on: no speakers or headphones are connected, or they are switched off. Say open sound settings to see.")]
    level, mute = f["volume"]
    endpoint, before = f.get("endpoint"), f["volume"]
    def volume(want):
        return ("the volume", lambda: p.volume(endpoint), lambda to: p.put_volume(to, endpoint, before if to == want else want), want)
    if mute:
        return [Found("mute", f"The sound of the PC is muted. It was at {level} percent, on {on}.", "Switch the sound on", volume((level, False)), done="The sound is on.", stamp=endpoint, before=before)]
    if level < 5:
        return [Found("low", f"The volume of the PC is at {level} percent.", "Set the volume to 30 percent", volume((30, False)), done="The volume is at 30 percent.", stamp=endpoint, before=before)]
    if f["levels"] and all(m or v < .05 for v, m in f["levels"]):
        exe, sessions, levels = f["front"], f.get("sessions"), f["levels"]
        want = tuple((v if v >= .05 else .5, False) for v, _ in levels)
        write = lambda to: p.put_levels(exe, to, sessions, levels if to == want else want)
        return [Found("app", f"{undo.big(nice(exe))}, the program in front, is turned off in Windows' volume mixer. The rest of the PC is not.", f"Turn {nice(exe)} up again", (f"{nice(exe)}'s sound", lambda: p.levels(exe, sessions), write, want),
                      done=f"{undo.big(nice(exe))} is turned up again.", which=exe, stamp=sessions, before=levels)]
    other = [n for n, now in f["devices"] if not now]
    return [Found("fine", (f"Windows is playing sound right now, on {on} at {level} percent." if f["peak"] > .001 else f"Windows is not muted, on {on} at {level} percent, but no program makes a sound right now. A video can be muted in its own player; say unmute for the one in front.") +
                  (f" There is also {listed(other[:3])}; to hear it there, say switch the sound to, and its name." if other else " Check that it is switched on and turned up."))]


# ---- what he says --------------------------------------------------------------
MY, NOT = r"(?:(?:my|the|our) )?", r"(?:doesn't|does not|don't|do not|won't|will not|can't|cannot|isn't|is not|aren't|are not|didn't|not)"
WIFI, NET = r"(?:wi ?-?fi|wireless)", r"(?:internet|network)"
THINGS = dict(printer=MY + r"(?:(?!(?:my|the|our|why|fix|this|a|does|is)\b)(?P<name>[\w-]+(?: [\w-]+)?) )??printer", wifi=MY + WIFI + "(?: connection| network)?", internet=MY + NET + "(?: connection)?",
              sound=MY + "(?:sound|audio|speakers?|headphones|headset)", update="(?:(?:my|the|this|a|every) )?(?:windows )?updates?")
GONE = rf"gone|missing|offline|broken|stuck|dead|down|disappeared|vanished|{NOT} (?:work|working|there|show up|showing up|respond|responding)"
CUT = rf"off|out|dropping(?: out| off)?|drops(?: out)?|disconnecting|disconnects|cutting out|cuts out|{NOT} (?:connect|connecting|connected|stay connected|load|loading)"
ILL = dict(printer=rf"{GONE}|jammed|paused|{NOT} (?:print|printing|connect|connecting|found)", wifi=f"{GONE}|{CUT}", internet=f"{GONE}|{CUT}", sound=rf"{GONE}|off|out|{NOT} (?:play|playing|come out|coming out)",
           update=rf"fail|fails|failed|failing|stuck|broken|{NOT} (?:work|working|install|installing|download|downloading|finish|finishing|go through|going through)")
IS = r"(?:(?:is|are|has|have|was|keeps?|just|still|always|suddenly|all|again|been|be|seems?|to) )*"
STILL = r"(?: (?:any ?more|at all|again|now|today|properly|right|suddenly|all of a sudden|all the time|constantly|every few minutes|with an error|for me))*"
PLACE, SLOW = r"(?:my|the|this) (?:pc|computer|laptop|machine|windows|system)", r"(?:(?:so|very|really|super|running) )*(?:slow|slowly|sluggish|laggy|lagging|slowed down)"
I_HAVE, CANNOT = r"(?:(?:i (?:have|get|got|hear)|there(?:'s| is)|why (?:is there|do i have)) )?", r"i (?:can't|cannot|can not|don't)"
SAID = [(what, re.compile(rf"(?:{thing}(?:'s|'re)? {IS}(?:{ILL[what]})|why (?:(?:is|are|does|do|did|has|have|won't|can't|doesn't|don't|isn't|aren't) )?{thing.replace('<name>', '<other>')} {IS}(?:{ILL[what]}|print|work|working|connect|install|play|drop)|"
                          rf"(?:(?:fix|repair|troubleshoot|diagnose)|what(?:'s| is) wrong with|(?:something(?:'s| is)|there(?:'s| is) something) wrong with|(?:i have|i've got|i got|i'm having) (?:problems|trouble|issues) with) "
                          rf"{'(?:(?:my|the) )?windows updates?' if what == 'update' else thing.replace('<name>', '<third>')}){STILL}")) for what, thing in THINGS.items()]
SAID += [(what, re.compile(f"(?:{rule}){STILL}")) for what, rule in dict(
    printer=f"{CANNOT} print(?: anything)?|nothing (?:prints|is printing|gets printed)", wifi=f"{I_HAVE}no {WIFI}(?: connection)?|{CANNOT} (?:connect|get) (?:to|on) {MY}{WIFI}", internet=f"{I_HAVE}no {NET}(?: connection)?|{CANNOT} (?:get online|connect to {MY}internet)|(?:i am|i'm) {IS}offline",
    sound=f"{I_HAVE}no (?:sound|audio)|{CANNOT} hear (?:anything|any sound|a thing)|nothing (?:plays|is playing|makes) any sound",
    slow=rf"why (?:is|are) (?:{PLACE}|it|everything) {IS}{SLOW}|(?:{PLACE}|everything)(?:'s)? {IS}{SLOW}|(?:make|get) {PLACE} (?:run )?(?:fast|faster)|speed (?:up {PLACE}|{PLACE} up)|fix {PLACE}|what(?:'s| is) (?:slowing (?:down )?{PLACE}(?: down)?|making {PLACE} {SLOW}|wrong with {PLACE})").items()]
HEAD = re.compile(r"^(?:(?:hey|hi|hello|ok|okay|so|well|oh|um|uh|help|please|and|terp|terppilot) )+")
ORDER = re.compile(rf"(?:my |the |our )?(?:{WIFI}|{NET}|sound|audio|speakers?|headphones|headset)(?: connection| network)? (?:off|out)")       # "sound off" is what he wants, not what is wrong
TAIL = re.compile(r" (?:why|(?:(?:can|could|will|would) you )?(?:please )?(?:(?:fix|repair) (?:it|this|that)|help(?: me)?|(?:have|take) a look))(?: please)?")         # what often comes behind it
CALLED = {"wi fi": "wifi", "wi-fi": "wifi", "network": "internet", "pc": "slow", "computer": "slow", "speed": "slow", "performance": "slow", "audio": "sound", "updates": "update", "windows update": "update", "printing": "printer"}
RULES = dict(printer=("the printer", "printing", printer), wifi=("the Wi-Fi", "network", lambda p, f, _: network(p, f, True)), internet=("the internet", "network", lambda p, f, _: network(p, f, False)),
             slow=("why the PC is slow", "load", lambda p, f, _: slow(p, f)), update=("Windows' updates", "updates", lambda p, f, _: update(p, f)), sound=("the sound", "playing", lambda p, f, _: sound(p, f)))


class Fixit:
    DO, WHOLE = {"fix"}, True                   # quick() gets his words as they came: "no sound" is not "sound"
    PROMPT = '{"do":"fix","what":"printer"}  or wifi, internet, sound, update, slow: finds why, repairs, asks and reports itself'

    def __init__(self, host, real=None):
        self.host, self.pc = host, real or Pc()

    def quick(self, text, window):
        if len(text) > 120:
            return None
        every = [HEAD.sub("", t) for t in (" ".join(words.clean(text)), reflex.plain(text))]
        if any(ORDER.fullmatch(t) for t in every):
            return None
        for t in dict.fromkeys(every + [t[:m.start()] for t in every for m in TAIL.finditer(t) if m.end() == len(t)]):
            for what, rule in SAID:
                if m := rule.fullmatch(t):
                    if text in tongue.parts(getattr(getattr(self.host, "terppilot", None), "goal", None) or "")[:-1]:
                        return None             # "fix my printer and open Chrome": it says more than a word or two, and what comes behind that would be left out. The planner does both
                    name = next((x for x in m.groupdict().values() if x), "")
                    return dict(do="fix", what=what, **(dict(name=name) if name else {}))
        return None

    def look(self, what, name=""):
        """What is wrong, from a fresh look at the PC. The first one matters most."""
        called, read, rule = RULES[what]
        live = what == "slow" and getattr(getattr(self.host, "system", None), "pulse", None)          # a window that hangs, the drives and the graphics card are seen there
        facts, more = once(dict(it=getattr(self.pc, read), more=live.held if live else list), 12).values()
        if facts is None:
            raise Trouble(f"Windows does not tell me anything about {called.removeprefix('why ')} right now. A restart of the PC is the next thing to try")
        found = rule(self.pc, facts, name)
        return [Found(kind, text) for kind, text in more] + [x for x in found if x.kind != "fine"] if more else found

    def serve(self, step, window):
        what = str(step.get("what") or "").casefold().strip()
        what, name = CALLED.get(what, what), str(step.get("name") or "")
        if what not in RULES:
            raise Trouble(f"I can look at {listed(x[0] for x in RULES.values())}, not at {step.get('what')!r}")
        self.pc.halted, said, tried = False, [], set()
        found = self.look(what, name)
        while fix := next((x for x in found if x.do and x.key not in tried), None):
            if self.pc.halted:
                said.append("I left it as it is.")
                break
            tried.add(fix.key)
            lacks = fix.admin and self.pc.borrows()
            if lacks == "never":                # no use to ask him for a yes that cannot do anything
                said += [fix.text, "Only an administrator can repair that, and this PC is set up so that Windows does not even ask for one here. Whoever manages it has to do it."]
                break
            also = "Windows then asks for the password of an administrator, because this account has no such rights." if lacks else "Windows then asks for your permission as well." if fix.admin and not self.pc.trusted() else ""
            yes = self.host.approve(fix.do, " ".join(x for x in (fix.text, fix.more, also) if x).rstrip("."))
            self.host.log("fix", what=what, found=fix.kind, yes=yes)
            if yes is not True or self.pc.halted:
                said += [fix.text, "I left it as it is."]
                break
            try:
                found = self.look(what, name)
                same = next((x for x in found if (x.key, x.do) == (fix.key, fix.do)), None)
                if not same:                    # the yes was for what is not there any more
                    said.append("That went away by itself while I asked, so I changed nothing.")
                    continue
                if (fix.stamp is None or (same.stamp, same.before) != (fix.stamp, fix.before)
                        or fix.kind in ("paused", "offline", "mute") and (same.text, same.more) != (fix.text, fix.more)):
                    said.append(CHANGED)
                    break
                fix = same
                self.repair(fix)
            except Exception as e:              # Windows' own errors are numbers and names of its functions: those go into the log
                if not isinstance(e, Trouble):
                    self.host.log("note", text=f"fix {fix.kind}: {e!r}"[:200])
                    e = "Windows did not let me do it"
                said += [fix.text, undo.big(str(e)) + "."]
                break
            well = until(lambda: self.pc.halted or self.helped(fix, what, name), fix.wait, .5)
            if self.pc.halted or not well:
                said.append("I did it and stopped there, so I have not seen whether it helped." if self.pc.halted else f"I did that, but it did not help. {fix.then or 'It is as it was before.'}")
                break
            said.append(fix.done() if callable(fix.done) else fix.done)
            tried |= {(kind, "") for kind in fix.leaves}
            fix.settle and until(lambda: self.pc.halted or fix.settle(), 20, 1)
            try:
                found = self.look(what, name)
            except Trouble as e:                # what was done has to be said all the same
                said.append(undo.big(str(e)) + ".")
                break
        else:
            left = [x for x in found if x.key not in tried]
            said += [x.text for x in left if not (x.kind == "fine" and said and what in ("slow", "update", "sound"))][:3]
        now, L = " ".join(said), self.host.terppilot
        L.report = " ".join(x for x in (L.report if any(s["do"] == "fix" for s in L.steps) else "", now) if x)          # he hears this, and not what the brain expected. Of the sound and the printer he hears both
        return now

    def helped(self, fix, what, name):
        try:
            return fix.helps() if fix.helps else all(x.key != fix.key for x in self.look(what, name))
        except Exception:                       # a card that is just starting again cannot be read for a moment
            return False

    def repair(self, fix):
        """Once, and read back. How it was before goes on the list for "undo that"."""
        def warn():
            if fix.admin and not self.pc.trusted():
                self.host.push(t="note", text=f"Windows asks for {'the password of an administrator' if self.pc.borrows() else 'your permission'} now. It may wait in the taskbar.")
        warn()
        if fix.run:
            if self.pc.halted:
                raise Trouble("I left it as it is")
            self.pc.aside = fix.run()
            return undo.note(self.host, "setting", "", undo.gone("That only started a part of Windows again, so there is nothing to put back."))
        said, read, write, to, *same = fix.change
        same = same[0] if same else lambda a, b: a == b

        def now():
            try:
                return read()
            except Exception:                   # a card or a service that is just starting cannot be read for a moment
                return None

        def came(to):
            return until(lambda: (x := now()) is not None and same(x, to), 8, .2)

        def back(to):
            self.pc.halted = False              # a "stop" from before is not about this
            warn()
            write(to)
            came(to)
        was = read()
        if self.pc.halted:                      # a second look at the printer can take seconds
            raise Trouble("I left it as it is")
        if fix.before is not None and not same(was, fix.before):
            raise Trouble(CHANGED)
        try:
            write(to)
            changed = came(to)
        finally:
            left = now()
            last = to if left is None else left             # not readable yet: "undo that" looks again before it touches anything
            if not same(last, was):             # also when only a part of it was done
                undo.setting(self.host, "setting", said, was, read, back, same, last)
        if not changed:
            if left is None:
                raise Trouble("I could not check whether Windows changed it")
            if same(left, was):
                raise Trouble("Windows took it, but it did not change")
            if not same(left, to):
                raise Trouble("Windows made only part of the change")

    def told(self, step):
        what = str(step.get("what") or "").casefold()
        return f"Checked {RULES.get(CALLED.get(what, what), ['the PC'])[0]}"

    def around(self):
        return ""

    def stop(self):
        self.pc.halted = True

    def close(self):
        self.pc.halted = True

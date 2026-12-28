"""The stand-in for Windows (lab/elsewhere.py): does it ever let a test pass that has shown nothing? Small programs are run in it, and each has to come out as what it is.

    python lab/elsewhere_test.py          a few seconds, and not on Windows: there is nothing to stand in for
"""
import os, shutil, subprocess, sys, tempfile
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
if os.name == "nt": print("SKIP  this is Windows, and the stand-in does nothing here"); sys.exit(0)
sys.path.insert(0, str(Path(__file__).resolve().parent))
import elsewhere
from elsewhere import FAILED, LATE, NEEDS, PASSED
T, bad = Path(tempfile.mkdtemp()), []


def check(name, ok, more=""): print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"   {more!r}"[:900]), flush=True); ok or bad.append(name)


def comes_out(name, want, code, reason="", limit=20):
    """Runs this as a program of its own, and says whether it was taken for what it is."""
    at = T / "it.py"; at.write_text("import contextlib, ctypes as c, os, subprocess, sys, threading\n" + code, "utf-8"); what, why, _, text, rows = elsewhere.run([str(at)], limit, folder=T)
    check(f"{want}: {name}", what == want and reason in why, (what, why, text[-500:], rows))


# ---- what a pass is, and what is none -------------------------------------------
SWALLOWED = "with contextlib.suppress(Exception): c.windll.user32.SendInput(1, None, 40)\n"
comes_out("all is well", PASSED, "print('PASS  one and one')")
comes_out("something is wrong", FAILED, "assert 1 == 2, 'no'", "AssertionError")
comes_out("it says FAIL and ends as if nothing was", FAILED, "print('FAIL  one and one')", "one and one")
comes_out("it does not end", LATE, "import time\ntime.sleep(60)", limit=2)
comes_out("page can import its second PostMessageW", PASSED, "send = c.PyDLL('user32').PostMessageW; print('PASS  loaded')")
comes_out("as usual there is no such window", PASSED, "assert c.PyDLL('user32').PostMessageW(17, 258, 65, 0) == 0 and c.get_last_error() == 1400")
comes_out("broadcast to every window still needs Windows", NEEDS, "c.PyDLL('user32').PostMessageW(65535, 258, 65, 0)", "user32.PostMessageW")
comes_out("it breaks off where it needs Windows", NEEDS, "c.windll.user32.SendInput(1, None, 40)", "user32.SendInput")
comes_out("the program caught that and went on", NEEDS, SWALLOWED + "print('PASS  he typed it')", "user32.SendInput")
comes_out("so did a thread", NEEDS, "def f():\n    " + SWALLOWED + "t = threading.Thread(target=f); t.start(); t.join(); print('PASS  typed')", "SendInput")
comes_out("it ends without ending Python", NEEDS, SWALLOWED + "print('PASS  typed', flush=True); os._exit(0)", "SendInput")
comes_out("it empties its temp folder", NEEDS, SWALLOWED + "import shutil; shutil.rmtree(os.environ['TEMP']); print('PASS  typed')", "SendInput")
for how, words, more in (("as usual", "", ""), ("told not to look around", "'-I', '-S', ", ""), ("with little in its surroundings", "", ", env=dict(PATH=os.environ['PATH'])"), ("without a window", "", ", creationflags=0x08000000")):
    comes_out(f"a Python that it starts, {how}", NEEDS, f"subprocess.run([sys.executable, {words}'-c', {'import contextlib, ctypes as c' + chr(10) + SWALLOWED!r}]{more}, check=True); print('PASS  typed')", "SendInput")
comes_out("a script in a Python that was told not to look around", NEEDS, f"open('{T}/other.py', 'w').write({'import contextlib, ctypes as c, sys' + chr(10) + SWALLOWED + 'print(sys.argv[1:])'!r})\nassert subprocess.run([sys.executable, '-I', '{T}/other.py', 'a'], capture_output=True, text=True).stdout == \"['a']\\n\"", "SendInput")

# ---- nothing that does something may seem to have done it ------------------------
ACTS = {"user32": "SendInput keybd_event mouse_event SetCursorPos MessageBoxW RegisterHotKey CreateWindowExW SetClipboardData SetWindowsHookExW BlockInput LockWorkStation ExitWindowsEx SwitchDesktop SystemParametersInfoW",
        "kernel32": "CreateProcessW CreateFileW DeleteFileW MoveFileExW CopyFileExW TerminateProcess SetFileAttributesW CreateMutexW DeviceIoControl", "shell32": "ShellExecuteW SHFileOperationW SHEmptyRecycleBinW Shell_NotifyIconW",
        "crypt32": "CryptProtectData CryptUnprotectData", "wintrust": "WinVerifyTrust", "gdi32": "BitBlt", "advapi32": "RegLoadAppKeyW"}
TRIES = [f"c.WinDLL({d!r}).{f}(1, 2, 3)" for d, fs in ACTS.items() for f in fs.split()] + [
    "os.startfile('a')", "__import__('winsound').PlaySound('a', 1)", "__import__('win32com.client').client.Dispatch('Word.Application')", "__import__('comtypes.client').client.CreateObject('SAPI.SpVoice')", "__import__('win32gui').SetForegroundWindow(1)",
    "__import__('pycaw.pycaw').pycaw.IAudioEndpointVolume(1)", "bool(__import__('win32api').GetKeyState)", "__import__('msvcrt').getwch()", "c.WinDLL('some.dll')", "sys.getwindowsversion()", "subprocess.run(['powershell', '-Command', 'exit 0'])", "subprocess.run('dir /b')",
    "subprocess.run([sys.executable, '-c', ''], creationflags=4)", "__import__('shutil').which('powershell')", "__import__('winreg').CreateKey(0x80000002, 'SOFTWARE\\\\x')", "__import__('page').client().GetRootElement()"]
comes_out(f"{len(TRIES)} things that only Windows can do say so, each of them", NEEDS, "import windows; sys.path.append(" + repr(str(elsewhere.TOP / "src")) + ")\n" + "".join(
    f"try: {x}\nexcept windows.NeedsWindows as e: assert str(e).startswith('needs Windows: '), e\nelse: print('FAIL ', {x!r}, 'went through')\n" for x in TRIES) + "print('PASS  all')", "went on without: 1 check held")

# ---- what it does know is what Windows says of such a PC ----------------------------
comes_out("a window that is not there: nothing can be done with it", PASSED, """
import windows
k = c.WinDLL('kernel32')
for name in 'IsWindow IsWindowVisible GetWindowRect GetWindowTextW SetForegroundWindow ShowWindow SetWindowPos PostMessageW SendMessageTimeoutW DestroyWindow GetWindowThreadProcessId'.split():
    c.set_last_error(0); f = getattr(c.windll.user32, name); assert f(77, None, None, None, None, None, None) == 0 and c.get_last_error() == 1400, name
assert c.windll.dwmapi.DwmGetWindowAttribute(77, 9, None, 16) < 0
h = k.CreateEventW(None, 0, 0, None); assert k.WaitForSingleObject(h, 20) == 0x102; k.SetEvent(h); assert (k.WaitForSingleObject(h, 20), k.WaitForSingleObject(h, 20)) == (0, 0x102)
assert k.CloseHandle(h) == 1 and k.CloseHandle(h) == 0 and k.OpenProcess(0x1000, False, 2 ** 22 + 5) == 0
from ctypes import wintypes as w; assert (c.sizeof(w.DWORD), c.sizeof(c.c_long), c.sizeof(w.RECT)) == (4, 4, 16)""")
comes_out("the registry forgets nothing and makes nothing up", PASSED, r"""
import winreg as r
def fails(what, f, *a):
    try: f(*a)
    except what: return
    raise AssertionError((f, a))
fails(FileNotFoundError, r.OpenKey, r.HKEY_CURRENT_USER, 'Software\\Lab'); fails(FileNotFoundError, r.OpenKey, r.HKEY_LOCAL_MACHINE, 'SOFTWARE\\Microsoft')
with r.CreateKey(r.HKEY_CURRENT_USER, 'Software\\Lab\\Deep') as k: r.SetValueEx(k, 'Name', 0, r.REG_SZ, 'x'); r.SetValueEx(k, 'N', 0, r.REG_DWORD, 7); fails((ValueError, TypeError), r.SetValueEx, k, 'N', 0, r.REG_DWORD, 'seven')
with r.OpenKey(r.HKEY_CURRENT_USER, 'software\\LAB\\deep') as k: assert r.QueryValueEx(k, 'name') == ('x', r.REG_SZ) and r.QueryInfoKey(k)[:2] == (0, 2); fails(FileNotFoundError, r.QueryValueEx, k, 'other'); fails(PermissionError, r.SetValueEx, k, 'a', 0, r.REG_SZ, 'b')
fails(PermissionError, r.DeleteKey, r.HKEY_CURRENT_USER, 'Software\\Lab'); fails(OSError, r.OpenKey, k, 'x'); r.DeleteKey(r.HKEY_CURRENT_USER, 'Software\\Lab\\Deep'); fails(FileNotFoundError, r.OpenKey, r.HKEY_CURRENT_USER, 'Software\\Lab\\Deep')""")
comes_out("a lock holds, also against another program", PASSED, """
import msvcrt
def locked(f):
    try: msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
    except PermissionError: return True
one, two = open('%s', 'w+b'), open('%s', 'r+b'); assert not locked(one) and locked(two)
assert subprocess.run([sys.executable, '-c', "import msvcrt; msvcrt.locking(open('%s', 'r+b').fileno(), 2, 1)"], stderr=-3).returncode == 1
one.close(); assert not locked(two)""" % ((T / "lock",) * 3))
comes_out("a command line is taken apart as Windows does it", PASSED, r"""
from ctypes import wintypes as w
f = c.windll.shell32.CommandLineToArgvW; f.restype = c.POINTER(w.LPWSTR)
for line, want in ((r'"C:\Program Files\a.exe" /x "say \"hi\"" c\\d "e\\"', [r'C:\Program Files\a.exe', '/x', 'say "hi"', r'c\\d', 'e\\']), ('a.exe  b ""', ['a.exe', 'b', ''])):
    n = c.c_int(); got = f(line, c.byref(n)); assert [got[i] for i in range(n.value)] == want, [got[i] for i in range(n.value)]""")

r = subprocess.run([sys.executable, str(elsewhere.LAB / "elsewhere.py"), str(T / "it.py")], capture_output=True, text=True); check("one test by hand: it says what came of it", r.returncode == 0 and "passed, after" in r.stderr, (r.returncode, r.stderr))
(T / "it.py").write_text("import ctypes; ctypes.windll.user32.SendInput()"); r = subprocess.run([sys.executable, str(elsewhere.LAB / "elsewhere.py"), str(T / "it.py")], capture_output=True, text=True); check("and 77 is needs Windows", r.returncode == 77 and "user32.SendInput" in r.stderr, (r.returncode, r.stderr))
shutil.rmtree(T, ignore_errors=True)
print(f"{len(bad)} wrong: {', '.join(bad)}" if bad else "all good"); sys.exit(bool(bad))

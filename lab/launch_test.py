"""Which program a Start menu entry means, and what it is given. Nothing is started: a stand-in takes the place of Windows.
    python lab/launch_test.py"""
import ctypes as c, os, sys, tempfile
from pathlib import Path
TOP = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(TOP / "src"), str(TOP)]
import native
sys.argv[0] = "stand-in"; os.environ.pop("TERPPILOT_LAB", None)          # launch() opens no address for a test. Here nothing is opened at all, so it may tell what it would have opened
failed = []


def check(name, ok, more=""):
    print(("ok    " if ok else "FAIL  ") + name + (f"   {more}" if more != "" else ""), flush=True); ok or failed.append(name)


class Shell:
    """Windows, as far as launch() asks it for something. It tells the words of a command apart for real."""
    CommandLineToArgvW = c.WinDLL("shell32").CommandLineToArgvW

    def __init__(self, code=42):
        self.got = None

        def start(_, verb, exe, rest, *more):
            self.got, self.home = (exe, rest), more[0]; return code
        self.ShellExecuteW = start


def began(command):
    """The folder it begins in."""
    started(command); return Shell.last.home


def started(command, code=42):
    shell = Shell.last = Shell(code); real, native.c = native.c, type("C", (), dict(WinDLL=lambda s, *a, **k: shell, __getattr__=lambda s, k: getattr(c, k)))()
    try:
        native.launch(command)
    finally:
        native.c = real
    return shell.got


with tempfile.TemporaryDirectory() as t:
    home = Path(t, "Program Files", "Two Words"); home.mkdir(parents=True)
    exe, plain, short = home / "fire fox.exe", Path(t, "plain.exe"), Path(t, "Program")
    for f in (exe, plain): f.write_bytes(b"")
    check("a path with spaces and no quotes is the program, all of it", started(str(exe)) == (str(exe), None), started(str(exe)))
    check("what stands behind it is given to it", started(f"{exe} -new-tab a b") == (str(exe), "-new-tab a b"))
    check("also when that names a program or a folder as well", started(f"{plain} --start plain.exe") == (str(plain), "--start plain.exe") and started(f"{plain} {t}") == (str(plain), t))
    def refused(command):
        try: return started(command)
        except OSError as e: return str(e)
    odd = Path(t, "plain.exe help.exe"); odd.write_bytes(b""); check("where a file is called like both of them, neither is started", refused(f"{plain} help.exe") == "its path could mean two programs", refused(f"{plain} help.exe")); os.remove(odd)
    tools = Path(t, "plain.exe Tools"); tools.mkdir(); view = tools / "view.exe"
    check("nor beside a folder that is called like it and more, when the program in there is gone", refused(str(view)) == "its path could mean two programs", refused(str(view)))
    view.write_bytes(b""); check("  or when it is there", refused(str(view)) == "its path could mean two programs", refused(str(view)))
    check("  in quotes it is clear", started(f'"{view}"') == (str(view), None)); os.remove(view); tools.rmdir()
    check("with quotes it is as before", started(f'"{exe}"') == (str(exe), None) and started(f'"{exe}" -a "b c"') == (str(exe), '-a "b c"'))
    check("a path without a space is as before", started(str(plain)) == (str(plain), None) and started(f"{plain} -x") == (str(plain), "-x"))
    check("it begins in its own folder, where it finds its files, and not in ours", began(f'"{exe}" -a') == str(home) and began(str(plain)) == t and began("https://example.com") is None, began(str(plain)))
    root = os.environ.get("SystemRoot"); os.environ["SystemRoot"] = t
    try: check("one of Windows' own begins in his folder", began(str(plain)) == os.path.expanduser("~"))
    finally: os.environ.pop("SystemRoot") if root is None else os.environ.__setitem__("SystemRoot", root)
    short.write_bytes(b"")
    check("a file called Program beside Program Files is not taken for it", started(f"{exe} -x") == (str(exe), "-x"))
    check("a folder with a space in its name opens", started(str(home)) == (str(home), None))
    os.remove(exe)
    for x in (str(exe), f"{exe} -x"):
        try: got = started(x)
        except OSError as e: got = str(e)
        check("a program that is gone: it says so, and nothing else is started", got == "that program is not on this PC any more", got)
    os.remove(short); check("a path without a space that is gone is left to Windows", started(str(Path(t, "gone.exe"))) == (str(Path(t, "gone.exe")), None))
    here = os.getcwd(); os.chdir(t); Path("tool.exe").write_bytes(b"")
    try: check("a bare name is left to Windows, whatever lies in this folder", native.program("tool.exe") is None and started("tool.exe -x") == ("tool.exe", "-x"))
    finally: os.chdir(here)
    for x in ("shell:AppsFolder\\Some.App_1234!App", "https://example.com/a b", "http://example.com"): check(f"{x[:16]} goes as it is", started(x) == (x, None))
    for x in ("ms-settings:display", "steam://run/10"): check(f"{x} goes as it is", started(x) == (x, None))
    try: started(str(plain), 2); check("a no from Windows is an error", False)
    except OSError as e: check("a no from Windows is an error", "code 2" in str(e))
print("\nFAILED: " + ", ".join(failed) if failed else "\nall ok"); sys.exit(bool(failed))

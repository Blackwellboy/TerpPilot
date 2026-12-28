"""Lets an add-on be written and checked on a Mac or Linux PC, where TerpPilot itself does not run.

    import nowindows        before anything of TerpPilot. On Windows it does nothing

The kit only has to read TerpPilot: which steps exist, what an add-on may do, how it is loaded. For that, the parts of Python that only Windows has
are stood in for by things that can be named but do nothing. An add-on that uses Windows itself still has to be checked on Windows, and `check` says so.
"""
import ctypes
import importlib.abc
import importlib.machinery
import mimetypes                                # noqa: F401  these three ask whether msvcrt or winreg is there to find out whether this is Windows, so they come before the stand-ins
import shutil                                   # noqa: F401
import subprocess                               # noqa: F401
import sys
import types

WINDOWS = sys.platform == "win32"
# What only Windows has, or what TerpPilot installs there and the kit has no use for
ABSENT = set("aiohttp anthropic anyio comtypes cv2 faster_whisper httpx mcp numpy openai PIL psutil pynvml pypdf msvcrt pycaw pythoncom pywintypes win32api win32clipboard win32com win32con win32event win32gui win32job win32pipe win32process win32ui winreg winrt winsound _winapi".split())


class Nothing(types.ModuleType):
    """Has every name, can be called, and is nothing."""
    __path__ = []

    def __init__(self, name="nothing"):
        super().__init__(name)

    def __getattr__(self, what):
        if what.startswith("__"):
            raise AttributeError(what)
        if what == "_handle":                   # where a library lies in memory: ctypes takes only a number for it
            return 0
        made = type(what, (Exception,), {}) if what.endswith(("Error", "error")) else Nothing(f"{self.__name__}.{what}")
        setattr(self, what, made)
        return made

    def __call__(self, *a, **k):
        return Nothing(self.__name__)

    def __mro_entries__(self, bases):
        return (object,)

    def __getitem__(self, what):
        return Nothing(self.__name__)

    def __setitem__(self, what, value):
        pass

    def __contains__(self, what):
        return False

    def __iter__(self):
        return iter(())

    def __len__(self):
        return 0

    def __int__(self):
        return 0
    __index__ = __int__

    def __or__(self, other):
        return 0
    __ror__ = __and__ = __rand__ = __or__

    def __add__(self, other):                   # a table that is worked out while a file is read
        return Nothing(self.__name__)
    __radd__ = __sub__ = __rsub__ = __mul__ = __rmul__ = __truediv__ = __rtruediv__ = __pow__ = __add__


class Finder(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    """Comes last, so whatever is really there is taken first."""

    def find_spec(self, name, path=None, target=None):
        return importlib.machinery.ModuleSpec(name, self, is_package=True) if name.split(".")[0] in ABSENT else None

    def create_module(self, spec):
        return Nothing(spec.name)

    def exec_module(self, module):
        pass


def shape(back, *args, **more):
    """A function of Windows, as a type. A field can have it; the function itself is not there."""
    known = lambda x: x is None or isinstance(x, type)
    real = ctypes.CFUNCTYPE(back if known(back) else None, *(x if known(x) else ctypes.c_void_p for x in args))
    return type("Shape", (real,), dict(_flags_=real._flags_, _restype_=real._restype_, _argtypes_=real._argtypes_, __new__=lambda cls, *a: Nothing("function") if a and isinstance(a[0], tuple) else real.__new__(cls, *a)))


def pointer(to):
    try:
        return POINTER(to)
    except TypeError:                           # to something that is not there
        return ctypes.c_void_p


if not WINDOWS:
    sys.meta_path.append(Finder())
    import _ctypes
    if not hasattr(_ctypes, "COMError"):
        _ctypes.COMError = type("COMError", (Exception,), {})
    for name in ("WinDLL", "OleDLL", "windll", "oledll", "WinError", "get_last_error", "set_last_error", "GetLastError"):
        if not hasattr(ctypes, name):
            setattr(ctypes, name, Nothing(name))
    # Follow lab/elsewhere/windows.py. Only the Windows library that page
    # asks for is absent. Keep the real class for Python and its extensions.
    class PyDLL(ctypes.PyDLL):
        def __new__(cls, name=None, *a, **k):
            if str(name).lower().removesuffix(".dll") == "user32":
                return Nothing(str(name))
            return super().__new__(cls)

    ctypes.PyDLL = PyDLL
    if not hasattr(ctypes, "WINFUNCTYPE"):
        ctypes.WINFUNCTYPE = shape
    if not hasattr(ctypes, "HRESULT"):
        ctypes.HRESULT = ctypes.c_long
    POINTER, ctypes.POINTER = ctypes.POINTER, pointer

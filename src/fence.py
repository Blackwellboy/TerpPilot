"""What the Python of an add-on can reach. extras.py uses it twice: when it reads the code, and in what the running code gets.

Python's own modules hold more than their names say: random has os in it, json opens files through codecs, a method knows the object it belongs to.
So one rule holds in both places. A module gives what TerpPilot allows, whatever name it is reached by; anything else in it needs the permission
that it would need when it is imported; and names that lead from a thing to what is behind it are not there.

This stops tricks that are common, careless code and simple hiding. It is no cage. What it knowingly does not catch stands in kit/GUIDE.md.
"""
import ast
import builtins
import functools
import importlib
import importlib.util
import io
import os
import re
import sys
from pathlib import Path, PurePath
from types import BuiltinFunctionType, FunctionType, ModuleType


class Bad(RuntimeError):
    """Refused while the add-on runs, in plain words."""


# From a thing to what is behind it: the object of a method, the globals of a function, the frames of an error, the real host of a lent one.
LEADS = set("""__self__ __func__ __globals__ __closure__ __code__ __dict__ __class__ __base__ __bases__ __mro__ __subclasses__ __builtins__ __getattribute__ __setattr__ __delattr__
    __traceback__ __context__ __cause__ __wrapped__ __loader__ __spec__ __import__ __reduce__ __reduce_ex__ __getstate__ __setstate__ __match_args__ __annotations__ __annotate__
    __instancecheck__ __subclasscheck__ __prepare__ __objclass__ __array_interface__ __array_struct__ __defaults__ __kwdefaults__ __thisclass__ __self_class__ __weakref__ mro cell_contents exc_traceback tb_frame tb_next f_globals f_locals f_builtins f_back f_code
    gi_frame gi_code gi_yieldfrom cr_frame cr_code cr_await ag_frame ag_code ag_await _ctypes _host _sites obj""".split())
# Inside a module that is allowed, these are something else: {module.name: what it needs}. For every module below the same one as well.
GIVES = {f"{top}.{x}": need for top, need, names in (
    ("numpy", "files", "load save savez savez_compressed loadtxt savetxt genfromtxt recfromtxt recfromcsv fromfile tofile dump memmap open_memmap fromregex DataSource"),
    ("logging", "files", "FileHandler handlers"),
    ("logging", "network", "SocketHandler DatagramHandler SysLogHandler SMTPHandler HTTPHandler"),
    ("numpy", "programs", "as_strided DummyArray"),              # these take an address in the memory
    ("urllib", "files", "urlretrieve FileHandler"),
    ("os", "programs", "system popen startfile kill killpg abort _exit putenv unsetenv fork forkpty posix_spawn posix_spawnp add_dll_directory " + " ".join(f"{a}{b}" for a in ("exec", "spawn") for b in "l le lp lpe v ve vp vpe".split())),
    ("asyncio", "programs", "create_subprocess_exec create_subprocess_shell subprocess"),
    ("webbrowser", "programs", "get register GenericBrowser BackgroundBrowser"),
    ("mcp", "programs", "StdioServerParameters stdio_client stdio"),
    ("PIL", "windows", "ImageGrab")) for x in names.split()}
BARRED = {f"{top}.{x}": why for top, names, why in (
    ("typing", "get_type_hints ForwardRef evaluate_forward_ref", "which runs text as code. For the fields of a class use dataclasses.fields"),
    ("string", "Formatter", "which reaches into things by text. Use an f-string or \"...\".format"),
    ("logging", "Formatter BufferingFormatter PercentStyle StrFormatStyle StringTemplateStyle", "which reaches into things by text. Use host.log"),
    ("logging", "basicConfig config disable shutdown", "which changes the log of all of TerpPilot. Use host.log"),
    ("threading", "settrace setprofile settrace_all_threads setprofile_all_threads", "which watches other people's code"),
    ("traceback", "walk_stack walk_tb StackSummary TracebackException", "which looks into other people's code. traceback.format_exc() gives the text of an error"),
    ("locale", "setlocale", "which changes the language of all of TerpPilot")) for x in names.split()}
KINDS = {x.__name__: x for x in (int, str, dict, list, tuple, float, bool, bytes, set)}        # what a pattern may ask for: case str(x)
SUBS = re.compile(r"collections\.abc|json\.(?:decoder|encoder)|html\.(?:parser|entities)|numpy\.(?:random|linalg|fft|ma|polynomial|char|strings|typing|dtypes|exceptions|emath|lib|lib\.stride_tricks|lib\.scimath)(?:\.[a-z]\w*)?")
PATHS = {"posixpath", "ntpath", "genericpath"}         # what os.path is really called


def hidden(name):
    return name in LEADS


def telling(text):
    """A text that is nothing but such a name, or that fetches one in "{0.name}".format: {name} or nothing."""
    plain = [text] if len(text) < 200 and re.fullmatch(r"[\w.]+", text) else re.findall(r"\{([^{}]*)", text)
    return next((x for t in plain for x in re.split(r"[.\[\]]+", t) if "_" in x and hidden(x)), "")


# ---- modules ---------------------------------------------------------------------
def module(name, via=""):
    """What it takes to have this module: ("", "") when anybody may, or (permission, ""), or ("never", why)."""
    from extras import PLAIN, WANTS             # they stand there, where people look for them
    top = name.split(".")[0]
    if top in WANTS or top in PATHS:
        return WANTS.get(top, "files"), ""
    if top in PLAIN and (name == top or SUBS.fullmatch(name)):
        return "", ""
    if via in WANTS and top not in sys.stdlib_module_names:        # a package with its own helpers
        return "", ""
    return "never", f"which leads to {name}. Add-ons cannot use that" + (f"; import what you need by its own name" if via else "")


def a_module(x):
    return isinstance(x, ModuleType) and (type(x) is ModuleType or x.__name__ in sys.modules)       # not what kit/elsewhere.py puts in the place of a package that this PC does not have


def judge(inside, name, got=None):
    """The same for one name in a module. inside: that module's name. got: what stands there, where that is known."""
    from extras import PLAIN, WANTS
    top = inside.split(".")[0]
    if (key := f"{top}.{name}") in BARRED:
        return "never", BARRED[key]
    if key in GIVES:
        return GIVES[key], ""
    if hidden(name):
        return "never", "which leads to what is behind it"
    if WANTS.get(top) == "programs":            # with that it can do anything already
        return "", ""
    if a_module(got) and (said := module(got.__name__, top))[0]:
        return said
    if top in PLAIN and name.startswith("_") and not name.startswith("__"):
        return "never", f"an inner part of {top}. Import what you need by its own name"
    return "", ""


def there(name):
    """Is there a file for this module?"""
    spec = importlib.util.find_spec(name)
    return bool(spec and spec.origin)


@functools.lru_cache(4096)
def found(dotted):
    """What stands under such a name, for reading code: only in Python's own modules and numpy, and only as far as anybody may go. Else None."""
    from extras import WANTS
    before, _, name = dotted.rpartition(".")
    if not before:
        if module(dotted)[0] == "never" or WANTS.get(dotted) == "programs" or dotted not in sys.stdlib_module_names | {"numpy"}:
            return None
        try:
            return importlib.import_module(dotted)
        except Exception:                       # not on this PC
            return None
    at = found(before)
    if at is None or hidden(name):
        return None
    got = getattr(at, name, None)
    if got is None and hasattr(at, "__path__") and module(dotted)[0] != "never":
        try:
            got = importlib.import_module(dotted) if there(dotted) else None
        except Exception:
            got = None
    return got


def read(dotted):
    """judge, for a name as it is written in the code: "random._os". Nothing to say about what is no part of a module."""
    before, _, name = dotted.rpartition(".")
    if not before:
        return module(dotted)
    at = found(before)
    if at is not None and not isinstance(at, ModuleType):
        return "", ""
    got, inside = found(dotted), at.__name__ if at is not None else before
    if got is None and at is not None and not hasattr(at, name) and hasattr(at, "__path__") and there(f"{inside}.{name}"):
        said = judge(inside, name)
        return said if said[0] else module(f"{inside}.{name}", inside)
    return judge(inside, name, got)


class Shut(type):
    """For classes whose things an add-on holds: through type(x) it could give all of them another inside."""

    def __setattr__(cls, name, value):
        raise Bad(f"an add-on tried to change {cls.__name__}")

    def __delattr__(cls, name):
        raise Bad(f"an add-on tried to change {cls.__name__}")


class Sealed(Shut):
    """And for those that stand in front of something real: what they do is done by them, and not by their class with something else in their place."""

    def __getattribute__(cls, name):
        if name == "__getattr__" or not name.startswith("__"):
            raise AttributeError(f"add-ons do not get {name} of a class")
        return super().__getattribute__(name)


KEPT = {"__builtins__", "__dict__", "__class__"}


class File(ModuleType, metaclass=Shut):
    """A file of an add-on, as a module. Which builtins it runs with is not for the add-on to say, so what is asked for all of its names gets a copy."""

    @property
    def __dict__(self):
        them = dict(inside(self))
        return {**them, "__builtins__": dict(them.get("__builtins__") or {})}

    def __setattr__(self, name, value):
        if name in KEPT or not str.isidentifier(name):
            raise Bad(f"add-ons cannot change {name} of a file")
        super().__setattr__(name, value)

    def __delattr__(self, name):
        if name in KEPT:
            raise Bad(f"add-ons cannot change {name} of a file")
        super().__delattr__(name)


def inside(module):
    """The names of a file themselves, for the one that loads it."""
    return vars(ModuleType)["__dict__"].__get__(module)


OPENED = Path.open
SEALED = []                                     # something in it: all of ours are there, see the end of extras.py


class Closed(metaclass=Sealed):
    """For what stands in front of something real. Its inside is in no __dict__ (each of these has __slots__) and in no copy: functools and copy would hand it on."""
    __slots__ = ()

    def __init_subclass__(cls):
        if SEALED:
            raise Bad("an add-on tried to make its own kind of something that TerpPilot lent it")

    def __reduce_ex__(self, how):
        raise Bad(f"an add-on tried to copy {type(self).__name__}")


class Module(Closed):
    """A module as an add-on has it. What it puts into it stays with it: TerpPilot and other add-ons go on with the real one."""
    __slots__ = ("_host", "__dict__")

    def __init__(self, real, room):
        object.__setattr__(self, "_host", (real, room))

    def __getattr__(self, name):
        real, room = self._host
        if hidden(name):                        # no more than "it has no such name": Python itself looks for some of them
            raise AttributeError(f"add-ons cannot use {name}")
        got = getattr(real, name)
        need, why = judge(real.__name__, name, got)
        if need == "never":
            raise Bad(f"add-ons cannot use {real.__name__}.{name}, {why}")
        if need and not {need, "programs"} & room.may:
            raise Bad(f"{real.__name__}.{name} needs \"{need}\" in addon.toml, under may")
        if a_module(got):
            return room.module(got)
        top = real.__name__.split(".")[0]
        made = CAREFUL.get(f"{top if top == 'numpy' else real.__name__}.{name}")          # its parts have the same ones
        return made(got, room) if made else got


def getter(real, room):
    def careful(*names, **more):
        names = [flat(n) for n in names]        # the very letters that are looked at
        if real.__name__ == "methodcaller" and names[:1] and names[0] in WRITES:
            room.writes(names[0])
        for n in names[:1] if real.__name__ == "methodcaller" else names:
            for x in str(n).split("."):
                room.leads(fair(x))
        return real(*names, **more)
    return careful


def copied(real, room):
    """functools.wraps and update_wrapper take over whatever name they are given."""
    first = 2 if real.__name__ == "update_wrapper" else 1

    def names(them, also):
        return tuple(x if (x := flat(n)) in also else fair(x) for n in them)

    def careful(*a, **k):
        if any(isinstance(x, Closed) for x in (*a, *k.values())):
            raise Bad("an add-on tried to copy what is behind a thing")
        also = functools.WRAPPER_ASSIGNMENTS, functools.WRAPPER_UPDATES
        a = [*a[:first], *map(names, a[first:], also)]
        k = {n: names(x, also[n == "updated"]) if n in ("assigned", "updated") else x for n, x in k.items()}
        return real(*a, **k) if first == 2 else lambda f: real(*a, **k)(f)           # not what wraps gives: update_wrapper itself is in there
    return careful


class Variables(type(os.environ)):
    """The environment variables to read. They belong to all of TerpPilot: in them stands where the user's own server is, see sites.py."""

    def __setitem__(self, name, value):
        raise Bad("changing an environment variable needs \"programs\" in addon.toml, under may")

    def __delitem__(self, name):
        self[name] = ""


def variables(real, room):
    return real if "programs" in room.may else Variables(dict(real._data), real.encodekey, real.decodekey, real.encodevalue, real.decodevalue)


def opened(real, room):
    def careful(url, *a, **k):
        url = flat(str(url))
        if not re.match(r"(?i)https?://|mailto:", url) and "programs" not in room.may:       # to Windows this is "open it with whatever fits", a program as well
            raise Bad("webbrowser opens addresses that begin with https:// or http://. Anything else needs \"programs\" in addon.toml, under may")
        return real(url, *a, **k)
    return careful


def asked(real, room):
    def careful(url, *a, **k):
        url = flat(url)
        if re.match(r"(?i)\s*(?:url:)?\s*(?:local_)?file:", str(getattr(url, "full_url", url))) and not {"files", "programs"} & room.may:
            raise Bad("an address that begins with file: is a file, and needs \"files\" in addon.toml, under may")
        return real(url, *a, **k)
    return careful


def loaded(real, room):
    """What numpy reads a table with takes an address as well as a file."""
    def careful(*a, **k):
        def plain(x):                           # looked at once, so that numpy gets the same text
            x = os.fspath(x) if hasattr(x, "__fspath__") else x
            x = flat(x) if isinstance(x, (str, bytes)) else x
            if isinstance(x, (str, bytes)) and "://" in re.sub(r"\s", "", x if isinstance(x, str) else x.decode("latin-1")) and not {"network", "programs"} & room.may:
                raise Bad("numpy reads an address from the internet, and that needs \"network\" in addon.toml, under may")
            return x
        return real(*map(plain, a[:1]), *a[1:], **{n: plain(x) if n in ("fname", "file") else x for n, x in k.items()})
    return careful


def source(real, room):
    if not {"network", "programs"} & room.may:
        raise Bad("numpy.DataSource fetches addresses, and that needs \"network\" in addon.toml, under may")
    return real


class Thread(Closed):
    """A thread that is not the add-on's. The real one carries what TerpPilot is working with."""
    __slots__ = ("name", "ident")

    def __init__(self, real):
        object.__setattr__(self, "name", str(real.name))
        object.__setattr__(self, "ident", real.ident)

    def __eq__(self, other):
        return type(other) is Thread and other.ident == self.ident

    def __hash__(self):
        return hash(self.ident)


def threads(real, room):
    def whose(t):
        does = getattr(t, "_target", None) or getattr(t, "function", None)
        while isinstance(does, functools.partial):
            does = does.func
        return t if any(str(getattr(x, "__module__", "")).split(".")[0] == room.package for x in (type(t), does)) else Thread(t)

    def careful():
        got = real()
        return [*map(whose, got)] if isinstance(got, list) else whose(got)
    return careful


def fields(real, room):
    """make_dataclass writes the names into code and runs it."""
    def careful(name, fields, **more):
        made = real(flat(name), [flat(f) if isinstance(f, str) else (flat(f[0]), *f[1:]) for f in fields], **more)
        made.__module__ = room.package
        return made
    return careful


CAREFUL = {**{f"numpy.{x}": loaded for x in "loadtxt genfromtxt recfromtxt recfromcsv fromregex".split()}, "numpy.DataSource": source, **{f"threading.{x}": threads for x in ("current_thread", "main_thread", "enumerate")}, "dataclasses.make_dataclass": fields, "os.environ": variables, "os.environb": variables, "functools.wraps": copied, "functools.update_wrapper": copied, "operator.attrgetter": getter, "operator.methodcaller": getter, "webbrowser.open": opened, "webbrowser.open_new": opened, "webbrowser.open_new_tab": opened, "urllib.request.urlopen": asked}


# ---- what the running code gets ---------------------------------------------------
OWN, TEXT, MADE, KIND = "what it changes", "what it fills in", "what it makes", "the kind "        # more builtins, under names that no code can write. See watched()
WRITES = {"tofile", "dump"}                     # of the lists of numpy
ROOMS = {}                                      # {name of the add-on's package: Room}


def fair(name):
    name = str.__str__(name) if isinstance(name, str) else name
    if hidden(name):
        raise Bad(f"add-ons cannot use {name}, which leads to what is behind a thing")
    return name


def asks(what, n):
    return ast.copy_location(ast.Call(ast.copy_location(ast.Name(what, ast.Load()), n), [n], []), n)


def watched(tree):
    """The code of an add-on, with two questions in it that nobody can answer by reading. x.name = 1: is x its own to change?
    x.format(...): does the text fetch what is behind a thing?"""
    for n in ast.walk(tree):
        if isinstance(n, ast.Attribute) and (ask := OWN if not isinstance(n.ctx, ast.Load) else TEXT if n.attr in ("format", "format_map") and not isinstance(n.value, ast.Constant) else ""):
            n.value = asks(ask, n.value)
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "super" and n.args:       # what a class of ours inherits is not the add-on's to call
            n.args[0] = asks(OWN, n.args[0])
        elif isinstance(n, ast.Call) and (len(n.args) > 2 or any(isinstance(a, ast.Starred) for a in n.args)):       # type(name, bases, names) makes a class
            n.func = asks(MADE, n.func)
        elif isinstance(n, ast.MatchClass):     # Python's own kind, also where the add-on has something else of that name
            if not plain(n):
                raise Bad(f"add-ons cannot use the pattern {ast.unparse(n)[:60]}")
            n.cls.id = KIND + n.cls.id
    return tree


def plain(n):
    """Is this pattern only one of Python's own kinds: case str(), case str(x)?"""
    return isinstance(n.cls, ast.Name) and n.cls.id in KINDS and len(n.patterns) < 2 and not n.kwd_attrs


def bound(n):
    """The names that a piece of code gives to something without a plain x = 1 or x.name: def, class, import, except, case, a word in a call."""
    if not isinstance(n, (ast.Name, ast.Attribute, ast.Constant)):
        for _, v in ast.iter_fields(n):
            yield from (x for x in (v if isinstance(v, list) else [v]) if isinstance(x, str))


def lasting(name):
    """What a class or a file may not have, however it comes to it. Three that a class may have for itself are left."""
    return name.startswith("__") and hidden(name) and name not in ("__setattr__", "__delattr__", "__getattribute__")


class Text(Closed):
    """str, for str.format(text, ...)."""
    __slots__ = ()

    def format(self, text, *a, **k):
        return str.format(filled(flat(text)), *a, **k)

    def format_map(self, text, them):
        return str.format_map(filled(flat(text)), them)


def filled(x):
    """A text whose places are about to be filled in, as it came."""
    if isinstance(x, type) and issubclass(x, str):
        return Text()
    text = x.__self__ if type(x) is super else x
    if isinstance(text, str) and (lead := telling(flat(text))):
        raise Bad(f"add-ons cannot use {lead}, which leads to what is behind a thing")
    return x


class Room:
    """The builtins and the modules of one add-on, the same ones for all of its files."""

    def __init__(self, package, may, without):
        self.may, self.modules, self.package = set(may), {}, package
        keep = {k: v for k, v in vars(builtins).items() if k not in without and k not in ("help", "license", "copyright", "credits") and (k != "open" or {"files", "programs"} & self.may)}

        def get(thing, name, *other):
            name = self.leads(fair(name))
            if name in WRITES and (np := sys.modules.get("numpy")) and isinstance(thing, (np.ndarray, np.generic)):
                self.writes(name)
            return getattr(filled(thing) if name in ("format", "format_map") else thing, name, *other)

        def has(thing, name):
            return hasattr(thing, fair(name))

        def put(thing, name, value):
            setattr(self.own(thing), fair(name), value)

        def drop(thing, name):
            delattr(self.own(thing), fair(name))
        self.builtins = dict(keep, getattr=get, hasattr=has, setattr=put, delattr=drop, __import__=self.bring, **{OWN: self.own, TEXT: filled, MADE: self.made}, **{KIND + k: v for k, v in KINDS.items()})

    def made(self, does):
        """What is about to be called with three things or more. Where that makes a class, the names in it are looked at."""
        if not (isinstance(does, type) and issubclass(does, type)):
            return does

        def careful(*a, **k):
            if len(a) == 3 and isinstance(a[2], dict):
                them = {flat(n): v for n, v in dict.items(a[2])}
                if lead := next(filter(lasting, them), ""):
                    raise Bad(f"add-ons cannot make a class with {lead}")
                a = *a[:2], {"__module__": self.package, **them}
            return does(*a, **k)
        return careful

    def leads(self, name):
        """The way from a list of numpy to the memory it lies in."""
        if name == "ctypes" and "programs" not in self.may:
            raise Bad("ctypes needs \"programs\" in addon.toml, under may")
        return name

    def own(self, thing):
        if isinstance(thing, type) and str(thing.__module__).split(".")[0] != self.package:
            raise Bad(f"an add-on tried to change {thing.__name__}, which others use too")
        if isinstance(thing, (ModuleType, FunctionType, BuiltinFunctionType)) and "programs" not in self.may and str(thing.__name__ if isinstance(thing, ModuleType) else thing.__module__).split(".")[0] != self.package:
            raise Bad(f"an add-on tried to change {thing.__name__}, which others use too")
        return thing

    def writes(self, name):
        if not {"files", "programs"} & self.may:
            raise Bad(f"{name} writes a file, and needs \"files\" in addon.toml, under may")

    def module(self, real):
        return self.modules.setdefault(real.__name__, Module(real, self))

    def bring(self, name, globals=None, locals=None, fromlist=(), level=0):
        name = flat(name)
        if level:                               # a file of its own
            if str(flat((globals or {}).get("__package__"))).split(".")[0] != self.package:
                raise Bad("add-ons cannot import from the inside of others")
            return builtins.__import__(name, globals, locals, fromlist, level)
        if isinstance(fromlist, list):          # not the add-on: Python itself fetches a part it needs, for strptime for one, and looks it up afterwards
            builtins.__import__(name, globals, locals, fromlist, level)
            return None
        need, why = module(name)
        if need == "never":
            raise Bad(f"add-ons cannot use {name}")
        if need and not {need, "programs"} & self.may:
            raise Bad(f"{name} needs \"{need}\" in addon.toml, under may")
        real = importlib.import_module(name)
        if need == "programs" or name == "__future__":
            return real if fromlist else sys.modules[name.split(".")[0]]
        return self.module(real if fromlist else sys.modules[name.split(".")[0]])


def flat(x):
    """The same as plain data. A dict or text of a class of its own could be one thing when it is checked and another when it is used."""
    if isinstance(x, dict):
        return {flat(k): flat(v) for k, v in dict.items(x)}
    if isinstance(x, (list, tuple)):
        return [flat(v) for v in list.__iter__(x)] if isinstance(x, list) else tuple(flat(v) for v in tuple.__iter__(x))
    if isinstance(x, bool):
        return x
    if x is None or type(x) is bytes:
        return x
    for kind, plain in ((str, str.__str__), (int, int.__int__), (float, float.__float__)):
        if isinstance(x, kind):
            return plain(x)
    raise Bad(f"only plain data can be handed over: texts, numbers, lists and dicts, not a {type(x).__name__}")


@functools.lru_cache(64)
def folder(root):
    """A Path that stays in this folder, for an add-on that did not ask for files."""
    real = os.path.realpath(root)
    tops = {os.path.normcase(os.path.abspath(x)) for x in (root, real)}

    def inside(p):
        at = os.path.normcase(os.path.abspath(p))
        if not any(at == t or at.startswith(t.rstrip(os.sep) + os.sep) for t in tops):
            raise Bad("host.data is a folder of its own. What lies outside needs \"files\" in addon.toml, under may")
        return p

    def fixed(p):                               # asked once: a thing of its own could say another place the second time
        return inside(Path(flat(os.fspath(p))))

    class Raw(io.FileIO, metaclass=Shut):
        """What is behind an open file. Its class opens files as well."""

        def __init__(self, at, *a, **k):
            super().__init__(inside(flat(str(at))), *a, **k)

        def __init_subclass__(cls):
            raise Bad("an add-on tried to make its own kind of file")

    class Folder(type(Path()), metaclass=Shut):
        def __init_subclass__(cls):
            raise Bad("an add-on tried to make its own kind of path")

        def open(self, mode="r", buffering=-1, encoding=None, errors=None, newline=None):
            mode = flat(mode)
            if Path.open is not OPENED:         # a test put a disk that is full in its place
                return super().open(mode, buffering, encoding, errors, newline)
            plain, how = "b" in mode, mode.replace("b", "").replace("t", "")
            if "t" in mode and plain or not plain and buffering == 0 or plain and (encoding or errors or newline) is not None:
                raise ValueError(f"a file cannot be opened that way: {mode}")
            raw = Raw(self, how)
            if buffering == 0:
                return raw
            f = (io.BufferedRandom if "+" in how else io.BufferedReader if how == "r" else io.BufferedWriter)(raw, buffering if buffering > 1 else io.DEFAULT_BUFFER_SIZE)
            if plain:
                return f
            f = io.TextIOWrapper(f, encoding, errors, newline, buffering == 1)
            f.mode = mode
            return f

        def __init__(self, *parts):
            super().__init__(*(parts if sys.version_info >= (3, 12) else ()))
            inside(self)

        def __str__(self):                      # what is really opened, also when somebody wrote into its inside
            return inside(flat(super().__str__()))
        __fspath__ = __str__

        def __truediv__(self, other):           # up to Python 3.11 a new path does not come by __init__
            return inside(super().__truediv__(other))

        def joinpath(self, *parts):
            return inside(super().joinpath(*parts))

        def with_name(self, name):
            return inside(super().with_name(name))

        @property
        def parent(self):
            return inside(super().parent)

        @property
        def parents(self):
            return PurePath(self).parents

        def relative_to(self, *other, **more):
            return PurePath(self).relative_to(*other, **more)      # only a text then: opened from here it would be another file

        def glob(self, pattern, **more):
            return map(Folder, Path(str(self)).glob(self.down(pattern), **more))

        def rglob(self, pattern, **more):
            return map(Folder, Path(str(self)).rglob(self.down(pattern), **more))

        def down(self, pattern):
            pattern = flat(pattern)
            inside(os.path.join(self, pattern))
            return pattern

        def rename(self, to):
            return super().rename(fixed(to))

        def replace(self, to):
            return super().replace(fixed(to))

        def copy(self, to, **more):
            return super().copy(fixed(to), **more)

        def move(self, to):
            return super().move(fixed(to))

        def copy_into(self, to, **more):
            return super().copy_into(fixed(to), **more)

        def move_into(self, to):
            return super().move_into(fixed(to))

        def symlink_to(self, *a, **k):
            raise Bad("a link to somewhere else needs \"files\" in addon.toml, under may")
        hardlink_to = link_to = symlink_to
    return Folder(root)

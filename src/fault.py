"""Where in TerpPilot something went wrong, in a line that can be shown to anybody: `Stop pilot.act:1556 < Trouble strokes.put:812`.

What an exception says is made of his windows, files and words, so it is never looked at here: not its text, not its values, not the paths. What is left are the names of
functions and of kinds of exceptions, which stand in the program itself, and the numbers of lines. An add-on may be his own, so all of it is only called "add-on".
"""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
LINKS = 4               # so many exceptions of a chain are told: the first ones and the one it all began with
MOST = 300              # characters


def code(e):
    """The exception, what it came from, and so on back to the first: each with the place in src/ where it was raised. "" for what is no exception."""
    if not isinstance(e, BaseException):
        return ""
    try:
        chain, met = [], set()
        while e is not None and id(e) not in met:           # a chain can bite its own tail
            met.add(id(e))
            chain.append(e)
            e = e.__cause__ or e.__context__                # also behind "from None": that is about what he is told
        cut = len(chain) > LINKS
        told = [told_of(x) for x in (chain[:LINKS - 1] if cut else chain[:-1])]
        return " < ".join([*told, *["..."] * cut, told_of(chain[-1], 2)])[:MOST]
    except Exception:                                       # it is only for finding a fault, and must never be one
        return "a fault that cannot be read"


def told_of(e, most=1):
    """Its kind, and the innermost places. Of the exception it all began with also who called: a KeyError in a small helper says little by itself."""
    return " ".join([kind(type(e)), " via ".join(places(e.__traceback__)[:most])]).strip()


def kind(cls):
    """The name of its class, if that stands in a module that is no add-on. One made on the way can be called after anything, so the class it is made from counts."""
    for c in cls.__mro__:
        module = sys.modules.get(c.__module__)
        if module and not foreign(c.__module__) and vars(module).get(c.__name__) is c:
            return c.__name__
    return "Exception"


def foreign(module):
    return str(module).startswith("addon_")                 # extras.py calls every add-on that, with its folder behind it


def places(tb):
    """The functions of src/ it went through, the innermost first. One that calls itself counts once."""
    out = {}
    while tb is not None:
        f = tb.tb_frame
        where = f.f_code
        at = None
        if foreign(f.f_globals.get("__name__")):
            at = "add-on"
        elif (file := Path(where.co_filename)).parent == HERE:
            at = f"{file.stem}.{where.co_name}"
        if at:
            out.pop(at, None)                               # the last time it was in there is the one that counts
            out[at] = "" if at == "add-on" else f":{tb.tb_lineno}"
        tb = tb.tb_next
    return [at + line for at, line in reversed(out.items())]

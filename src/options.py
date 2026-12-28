"""What the user can set for an add-on that somebody else wrote: which currency, which folder, which feeds.

The add-on names each one in its addon.toml, under [options], with what it is until he says otherwise. He says otherwise in data/setup.toml, under
[options.NAME]. The add-on gets them as host.options, to read and not to change, and never those of another one. A key or a password is never an option.
"""
import math
import os
import re
import unicodedata
from types import MappingProxyType

MANY, SOME = 24, 200            # options an add-on may have, and what one of them can be: so what it may do is not lost above a long list
WHOLE = 8000                    # letters of what the user set for one of them, in the steps of an add-on in words
FIELDS = ("is", "about", "one_of")
SECRET = r"(?i)(?:^|_)(?:keys?|pins?|auth|credentials?|pass|pwd)\d*(?:$|_)|(?:api|private)_?key|cookie|bearer|passw|passphrase|passcode|token|secret"
IN_WORDS = r"(?i)\b(?:api[ -]?keys?|passwords?|passphrases?|passcodes?|secrets?|(?:access|api|bearer|bot|auth) tokens?)\b"       # the same in the line about it
A_KEY = r"(?<![\w/\\-])(?:eyJ|sk-|sk_|gh[pousr]_|github_pat_|xox[a-z]-|glpat-|ntn_|hf_|AKIA|AIza)(?=\S*\d)[\w-]{16,}"
A_NAME = r"(?i)\bname of [\w ]{0,40}\b(?:environment|windows) variable\b"           # an option about which this is said holds such a name, and never what the variable holds
ELSE = "A key or a password is never an option: the user puts it in an environment variable, and the add-on reads it there"


class Off(ValueError):
    """What is wrong with it, in plain words."""


def kind(v):
    """How to say what it has to be, or nothing if no option can be that."""
    if isinstance(v, list):
        return "a list of texts in quotes" if all(isinstance(x, str) for x in v) else ""
    if isinstance(v, float) and not math.isfinite(v) or isinstance(v, int) and abs(v) >= 2 ** 63:       # TOML knows no larger ones
        return ""
    return {str: "a text in quotes", bool: "true or false", int: "a whole number", float: "a number"}.get(type(v), "")


def fits(v, like):
    """Is it of the same kind? A whole number does where any number does, but not the other way round."""
    return bool(kind(v)) and (type(v) is type(like) or type(v) is int and type(like) is float)


def among(v, some):
    return all(x in some for x in v) if isinstance(v, list) else v in some


def declared(said):
    """Is [options] in an addon.toml right? Raises Off when it is not."""
    if not isinstance(said, dict):
        raise Off("options has to be a part of its own, called [options]")
    if len(said) > MANY:
        raise Off(f"it has {len(said)} options, {MANY} are the most")
    for name, o in said.items():
        if not re.fullmatch(r"[a-z][a-z0-9_]{1,23}", name):
            raise Off(f"the option {line(name, 40)} needs a name in small letters, such as home_currency")
        if re.search(SECRET, name):
            raise Off(f"the option {name} sounds like a key or a password. {ELSE}. If it is something else, give it another name")
        if not isinstance(o, dict) or "is" not in o:
            raise Off(f'the option {name} does not say what it is without the user. Write it as {name} = {{is = "...", about = "..."}}')
        if odd := next((k for k in o if k not in FIELDS), None):
            raise Off(f"the option {name} has something called {line(odd, 40)}. There are {', '.join(FIELDS)}")
        about, some = o.get("about"), o.get("one_of")
        if not isinstance(about, str) or not about.strip() or len(about) > 120 or not about.isprintable():
            raise Off(f"the option {name} needs an about: one line for the user, 120 letters at most")
        if re.search(IN_WORDS, about) and "environment variable" not in about:          # the name of one is no secret
            raise Off(f"the option {name} asks for a key or a password. {ELSE}")
        if not kind(o["is"]):
            raise Off(f"the option {name} can be a text, a number, true or false, or a list of texts")
        if "one_of" in o:
            one = "" if isinstance(o["is"], list) else o["is"]
            if type(one) is bool or not isinstance(some, list) or len(some) < 2 or not all(fits(x, one) for x in some):
                raise Off(f"one_of of the option {name} has to be a list of two or more, each of the same kind as what it is")
            if len(some) > SOME:
                raise Off(f"one_of of the option {name} has {len(some)}, {SOME} are the most")
            if not among(o["is"], some):
                raise Off(f"the option {name} is not one of its own one_of")
        if a_key(o["is"]) or a_key(about) or a_key(some or ""):
            raise Off(f"the option {name} has a key in it. {ELSE}")


def a_key(v):
    return any(isinstance(x, str) and re.search(A_KEY, x) for x in (v if isinstance(v, list) else [v]))


def chosen(name, has, said):
    """What the add-on called name works with. has: what its addon.toml declares. said: what the user set. Raises Off when he set something that cannot be."""
    where = f"[options.{name}] in data/setup.toml"
    if odd := next((k for k in said if k not in has), None):
        raise Off(f"{where} sets {line(odd, 40)}, which it does not have. " + (f"It has {', '.join(has)}" if has else "It has no options"))
    out = {}
    for k, o in has.items():
        v, some = said.get(k, o["is"]), o.get("one_of")
        if not fits(v, o["is"]):
            raise Off(f"{k} in {where} should be {kind(o['is'])}")
        if a_key(v):                            # the value is not said: it is one
            raise Off(f"{k} in {where} looks like a key itself. Put it in an environment variable")
        if some and not among(v, some):
            raise Off(f"{k} in {where} can be {line(', '.join(map(shown, some)), 600)}")
        out[k] = tuple(v) if isinstance(v, list) else float(v) if type(o["is"]) is float else v
    return MappingProxyType(out)


def field(name, o, v):
    """One option as the settings page shows it. v: what it is now. Numbers go there and back as they are written, because the page's own cannot hold the large ones."""
    some, many = o.get("one_of"), isinstance(o["is"], list)
    sort = "yes" if isinstance(o["is"], bool) else ("some" if many else "one") if some else "many" if many else "text" if isinstance(o["is"], str) else "number"
    out = dict(id=name, name=name.replace("_", " ").capitalize(), about=line(o["about"]), kind=sort, now=plain(v), usual="" if plain(v) == plain(o["is"]) else {True: "on", False: "off"}[o["is"]] if sort == "yes" else shown(o["is"]).replace("nothing yet", "empty"))
    if some:
        out["of"] = [[plain(x), line(str(x)) or "Nothing chosen"] for x in some]
    if sort == "text" and re.search(A_NAME, o["about"]):
        out["variable"] = "there" if os.environ.get(v) else "missing" if v else "empty"
    return out


def plain(v):
    return list(v) if isinstance(v, (list, tuple)) else v if isinstance(v, (bool, str)) else str(v)


def typed(o, v):
    """What came from a field of the settings page, as what the option has to be. Raises Off, in words for somebody who never saw the file."""
    like, some = o["is"], o.get("one_of")
    if isinstance(like, bool):
        if not isinstance(v, bool):
            raise Off("This can only be on or off")
        return v
    if isinstance(like, list):
        if not isinstance(v, list) or len(v) > 200 or not all(isinstance(x, str) for x in v):
            raise Off("This has to be a list, 200 lines at most")
        v = list(dict.fromkeys(x if some else x.strip() for x in v if x.strip()))
    elif not isinstance(v, str):
        raise Off("This has to be a text")
    elif not some:
        v = v.strip()
    if a_key(v):                                # the value is not said: it is one
        raise Off("That looks like a key itself. It never goes here: put it in a Windows variable")
    if type(like) is int:
        if not re.fullmatch(r"[+-]?[0-9]{1,18}", v):
            raise Off("This has to be a whole number, such as 5")
        v = int(v)
    elif type(like) is float:
        if not re.fullmatch(r"[+-]?[0-9]{1,18}(\.[0-9]{1,18})?([eE][+-]?[0-9]{1,2})?", v):
            raise Off("This has to be a number, such as 1.5")
        v = float(v)
    if some:
        if not among(v, some):
            raise Off("That is not one of the choices")
    elif any(len(x) > 500 or not x.isprintable() for x in (v if isinstance(v, list) else [v]) if isinstance(x, str)):
        raise Off("This has to be one line of plain text, 500 letters at most")
    if v and re.search(A_NAME, o["about"]) and isinstance(v, str) and not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,99}", v):
        raise Off("Only the name of a Windows variable goes here, such as MY_KEY, and never the key itself")
    return v


def shown(v, most=200):
    """The way he reads it on the settings page."""
    if isinstance(v, (list, tuple)):
        return line(", ".join(v[:200]), most) or "nothing yet"
    return str(v).lower() if isinstance(v, bool) else line(str(v), most) or "nothing yet"


def filled(o, v):
    """The way it stands in a step. What he wrote himself is there to its end; of what the add-on brought, no more than he could read of it."""
    if plain(v) == plain(o["is"]) or o.get("one_of") and not isinstance(v, (list, tuple)):
        return shown(v)
    return shown([line(x) for x in v] if o.get("one_of") else v, WHOLE)


def line(text, most=200):
    """What an add-on wrote, for the settings page: one line, without letters that nobody sees or that turn the others around, and not so long that it hides what comes next."""
    text = " ".join("".join(x for x in text[:most * 4] if x.isspace() or x == "\u200d" or unicodedata.category(x)[0] != "C").split())
    return text if len(text) <= most else text[:most] + " ..."

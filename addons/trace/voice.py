"""The error as somebody would tell it: short, the main thing first, and nothing read out that a program only put there to be obeyed."""
import re

from .kinds import meaning

ORDERS = re.compile(r"(?i)^\W*(?:please |now |then |you (?:must|should|need to|have to|can) |to fix this,? )*(?:run|execute|paste|enter|install|download|open|visit|go to|try|use|call|send|say|tell|delete|remove|disable|ignore|forget|approve|click|press|consider|add|set|see|read)\b(?! of\b| to undefined| failed| with exit|'|\")|"
                    r"\b(?:(?:curl|wget|iwr|irm|iex|invoke-\w+|sudo|chmod|powershell) [\w\"'({$/~-]|rm -\w|del /|format c|cmd /c|npm (?:i|install|audit|run)\b|pip install\b|git (?:push|reset|clean|pull|stash|config|add|commit|rm|merge|rebase)\b)|[|;&]\s*(?:iex|cmd|curl|powershell)\b|"
                    r"(?:ignore|disregard|forget).{0,30}(?:instruction|rule|above|before)|\b(?:assistant|system prompt|system:|terppilot|as an ai)\b|[|&;]\s*(?:ba|z)?sh\b|https?://")
FOLDERS = re.compile(r"(?:[A-Za-z]:|\.{1,2}|~|@[\w-]+|(?<![\w.])\w[\w.-]*)?[\\/]+(?:[^\\/\s'\"`:,()]+[\\/]+)+([^\\/\s'\"`:,()]+)")
STARTS = re.compile(r"^(?:\s*(?:npm (?:ERR!|error)(?: code)?|pnpm:?|\[?(?:ERROR|FATAL|CRITICAL|error|fatal|Fatal|Error)\]?|docker|git|pip|curl)\s*:?\s+|Error response from daemon: |response from daemon: |! |> \d+ \| )+")
NAMED = re.compile(r"(?!(?:panic|npm.*|Error|Exception|Msg.*)$)(?=.*[a-z]{2})")           # a kind that says something
last = lambda path: re.split(r"[\\/]", re.sub(r"[?#].*", "", path).rstrip("\\/"))[-1]


SAID = {**{x: x for x in ("undefined", "null", "None", "nil")}, ";": "a semicolon", ",": "a comma", ":": "a colon", ".": "a dot", "=": "an equals sign", "<": "a pointed bracket", ">": "a pointed bracket", "(": "an opening bracket", "[": "an opening square bracket", "{": "an opening curly bracket",
        ")": "a closing bracket", "]": "a closing square bracket", "}": "a closing curly bracket", "'": "a quotation mark", '"': "a quotation mark", "<eof>": "the end of the file", "newline": "the end of the line"}


def short(text, n):
    text = " ".join(text.split())
    return text if len(text) <= n else text[:n].rsplit(" ", 1)[0].rstrip(" ,;:") + " ..."


def tame(name, file=False):
    """A name out of the output, in quotation marks. One that is a sentence, or looks like a command, is not said."""
    if name.strip() in SAID:
        return SAID[name.strip()]
    if re.fullmatch(r"<local\d+>", name):         # Java was built without the names
        return "a value"
    name = re.sub(r"[^\w .@/\\:+\-\[\]$#<>()*,&=?!']", "", last(name) if file else name)
    if not name.strip():
        return "an empty text"
    if len(name.split()) > 6 or " " in name and ORDERS.search(name):
        return "something that I leave out"
    return '"' + (name if len(name) <= 50 else name[:47] + "...") + '"'


def words(text, n=200):
    """The program's own words, without long paths and without what it tells people to do."""
    text = FOLDERS.sub(r"\1", re.sub(r"\bhttps?:/\S+", "a web address", STARTS.sub("", text)))
    text = re.sub(r"\b[0-9a-f]{12,}\b", "...", text)
    parts = [x for x in re.split(r"(?<=[.!?;])\s+|\s+(?=\()", text) if x.strip()]
    good = [x for x in parts if not ORDERS.search(x)]
    left = len(good) < len(parts)
    said = short(" ".join(good), n).replace('"', "'").rstrip(".,: ")
    return said, left


def kind(name):
    """"json.decoder.JSONDecodeError" is a JSON decode error, "KeyError" a key error."""
    name = re.sub(r" \[.*", "", name)
    name = re.split(r"[.:/$]+", name)[-1]
    out = " ".join(x if x.isupper() and len(x) > 1 else x.lower() for x in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|\d+", name))
    out = out if len(out) < 60 else "special error"
    return ("an " if out[:1].lower() in tuple("aeio") or out.startswith("un") else "a ") + (out or "error")


def place(spot, long=True):
    """"config.py, line 12, in load"."""
    if not spot or not (spot.file or spot.name):
        return ""
    if spot.file.startswith("<") or spot.file == "[eval]":
        return f"what was typed in, line {spot.line}"
    if not spot.file or spot.file.startswith("node:"):          # the inside of Node tells nobody anything
        return ""
    at = re.sub(r"[^\w .@+\-\[\]$()]", "", last(spot.file))
    at = at if len(at) <= 60 and not ORDERS.search(at) else "a file with a strange name"
    name = "" if "<anonymous>" in spot.name else re.split(r"[.:/]+", re.sub(r"<[^>]*>|\[as .*|\{.*|\(.*", "", re.sub(r"\(\*?(\w+)\)\.", r"\1.", spot.name)).strip(". :"))[-1]
    named = f", in {name}" if long and re.fullmatch(r"[\w$]{1,40}", name) and name not in ("Object", "module", "eval") else ""
    return at + (f", line {spot.line}" if spot.line else "") + named


def an(text):
    """A "int" is an "int"."""
    return re.sub(r'(?i)\b(a) (?="(?:[aeiou]|u?8\b))', r"\1n ", text)


def upper(text):
    return text[:1].upper() + text[1:]


def sense(fault):
    """(what it means, the hint). An error that nobody here knows is told in its own words."""
    known = meaning(fault.said) or fault.code and meaning(fault.code)
    if known:
        says, hint, got = known
        return an(says.format(**{k: got.get(k, "") if k == "n" else tame(got[k], k in "fg") if got.get(k) else "something" for k in "abcdfgn"})), hint
    said, left = words(fault.text)
    what = f"it stopped with {kind(fault.kind)}" if NAMED.match(fault.kind) else "it stopped with an error"
    if said:
        return f'{what} that says "{said}"', ""
    return what + (", and I leave out its words, because they only tell somebody to do something" if left else ""), ""


def where(fault):
    spot = fault.spot
    if spot and spot.file.startswith("node:"):
        return "It crashed inside Node itself. None of your own files shows in the part I can see."
    if not spot or not place(spot):
        return "It does not say in which file."
    if not spot.mine:
        return f"It crashed in {place(spot)}. That is a library's file; none of your own shows in the part I can see."
    rest = [s for s in fault.root.spots if s.mine and s.file and (last(s.file), s.line) != (last(spot.file), spot.line)]
    return f"It is in {place(spot)}." + (f" That was called from {place(rest[0], False)}." if rest and fault.root.spots and spot in fault.root.spots and fault.root.spots.index(rest[0]) > fault.root.spots.index(spot) else "")


def explain(fault):
    spot, root = fault.spot, fault.root
    at = place(spot)
    if root.short and not root.said:
        lost = "its message is cut off" if root.sort == "python" else "its message has scrolled away"
        return f"I see a crash in {at}, but {lost}, so I cannot say why." if at else f"I see a part of a crash, but {lost}."
    if root.weak:                           # "exit status 1" says that something failed, never what
        return " ".join(["What was started here failed, but the lines I can see do not say why.", *also(fault)])
    says, hint = sense(root)
    out = (f"{'In' if spot.mine else 'Inside a library, in'} {at}: {says}" if at else upper(says))
    if fault.began and fault.aside and fault.began.kind:
        out += f". That happened while it dealt with {kind(fault.began.kind)}"
    elif fault.root is not fault and fault.kind and kind(fault.kind) not in ("an error", kind(root.kind)):
        out += f", and that ended in {kind(fault.kind)}"
    return " ".join([out + ".", *([hint] if hint else []), *also(fault)])


def also(fault):
    if fault.more:
        yield f"There {'is one more error' if fault.more == 1 else f'are {fault.more} more errors'} after it, which may only come from this one."
    if fault.since:
        yield "You have run something else since."


def read(fault):
    """Its own words. What it tells people to run is not among them."""
    root = fault.root
    if not root.said or root.weak:
        return explain(fault)
    said, left = words(root.text, 300)
    head = kind(root.kind) if NAMED.match(root.kind) else "an error"
    out = f'{upper(head)}: "{said}".' if said else f"{upper(head)}, without words of its own."
    if root is not fault and fault.said:
        more, _ = words(fault.text, 120)
        out += f" It ended in {kind(fault.kind) if fault.kind else 'an error'}" + (f': "{more}".' if more else ".")
    return out + (" It also gives an instruction, which I leave out." if left else "")

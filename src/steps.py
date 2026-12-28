"""How a model writes down what to do, and how that is read.

Every step can be written as JSON. The ones that come up most also have a short form, because every word a model writes takes time:
`click 5` is four tokens, {"do":"click","id":5} is ten. Both are always understood, also mixed. brief() writes a step the short way.
Claude and ChatGPT are asked for the short form and finish sooner. A local 27B model made more mistakes with it, so it stays with JSON.
"""
import ast
import json
import re
import threading

JSON = json.JSONDecoder(strict=False)
FORMS = "click|set|add|menu|key|point|scroll|type|look|done|ask|fail|answer|think|tab|go|open|window"
HOLD = r"(?i)\b(ctrl|control|alt|shift|win|cmd)\s*[+-]\s*(?=\S)"
KEY = re.compile(r"(?i)(?:(?:ctrl|control|alt|shift|win|cmd)\+)*(?:enter|return|tab|esc|escape|space(?: ?bar)?|backspace|delete|del|home|end|insert|(?:page|pg)[_ ]?(?:up|down|dn)|(?:arrow[_ ]?)?(?:up|down|left|right)(?:[_ ]?arrow)?|f\d{1,2}|plus|minus|\S)")
LINE = re.compile(rf"^[ \t`>*-]*({FORMS})(?:\b(?!\s*[:,.'’]?\s*$|['’-])(?=\s)|:(?=[ \t]*[\"“\[\d]))|^[ \t`>*-]*(look|done)[ \t`.]*$", re.M)
OBJECT = re.compile(r"""[ \t`>*-]*\{\s*(["']?)(?:do|action)\1\s*:""")          # a step as JSON begins here
UNQUOTED = re.compile(r'(?:[^"\n]++|"(?:[^"\\]|\\.)*+")*', re.S)              # up to the end of the line, not counting line breaks inside quotes
TOKEN = re.compile(r""""(?:[^"\\]|\\.)*+"?|'(?:[^'\\\n]|\\.)*+'(?=\s*[\]},:])|[\[\]{}]|\n\s*""", re.S)
DRIVE = re.compile(r'[c-hC-H]:\\(?![nrt](?:[^a-z\d]|$))[^\\"]')               # a path whose backslashes were not doubled. A capital behind \n makes it a line break after all
RUNG = re.compile(r"(?<!\\)((?:\\\\)*)\\(?=[bf])")         # \bword\b, \frac: nobody wants a backspace or a new page in a text, and typed, the first one takes letters away
OPENS = re.compile(r"(?:[ (\n]|(?<!\\)(?:\\\\)*\\[nt])$")      # what stands in front of a quote that opens a word


def quoted(raw):
    """What stands behind an opening quote: where it ends, if it does, and the text. Models forget the backslash before quotes inside it, "He said "hi" to me":
    one with a space or a new line before it and a letter behind it opens a word inside."""
    out, at, within = "", 0, False
    for m in re.finditer(r'\\.|"', raw, re.S):
        n = m.start()
        if m[0] != '"':
            continue
        if not within and not (re.match(r"\w", raw[n + 1:n + 2]) and OPENS.search(raw[max(0, n - 9):n])):
            return n, out + raw[at:n]
        within, out, at = not within, out + raw[at:n] + '\\"', n + 1
    return None, out + raw[at:]


def spelled(body):
    """The text that is written with these letters. In a path like C:\\new each backslash is one, not the beginning of a line break, and one that means nothing in JSON is only itself."""
    every = lambda: JSON.decode('"' + re.sub(r'\\(?!")', r"\\\\", body) + '"')
    if DRIVE.match(body):
        return every()
    body = RUNG.sub(r"\1\\\\", body)
    try:
        return JSON.decode('"' + body + '"')
    except ValueError:
        if re.match(r"\\\\[\w.-]+\\\w", body):           # \\server\share
            return every()
        return JSON.decode('"' + re.sub(r'\\(\\|["/bfnrt]|u[0-9a-fA-F]{4})|\\', lambda m: m[0] if m[1] else "\\\\", body) + '"')


def respelled(text):
    """The same JSON with every text in it written as it should be."""
    out = ""
    while '"' in text:
        before, _, text = text.partition('"')
        end, body = quoted(text)
        if end is None:
            return out + before + '"' + text
        out, text = out + before + json.dumps(spelled(body), ensure_ascii=False), text[end + 1:]
    return out + text


def text_at(s):
    """The quoted text that s begins with, and what stands behind it."""
    if s[:1] == '"':
        end, body = quoted(s[1:])
        if end is None:
            raise ValueError(s)
        return spelled(body), s[end + 2:].strip()
    if s[:1] in "“”":                                       # some models put curly ones
        end = re.search(r"[“”]", s[1:])
        return s[1:end.start() + 1], s[end.end() + 1:].strip()
    value, size = JSON.raw_decode(s)
    if not isinstance(value, str):
        raise ValueError(s)
    return value, s[size:].strip()


def checks(s):
    """What stands behind "done": checks that show it worked, and what to say."""
    out, say = [], None
    while s:
        s = re.sub(r"^(?:[,;]|and\b)\s*", "", s)
        if not s:                           # a comma too many at its end, or it goes on in the next line
            if out:
                break
            raise ValueError(s)
        if m := re.match(r"(shows|gone|address)\s*:?\s*(?=[\"“])", s):
            value, s = text_at(s[m.end():])
            out.append({m[1]: value})
        elif m := re.match(r"changed \[?(\d+)\]?", s):
            out.append(dict(changed=int(m[1])))
            s = s[m.end():].strip()
        elif m := re.match(r"\[?(\d+)\]?\s*(?:is\s+)?(not selected|unselected|selected)", s):
            out.append(dict(id=int(m[1]), selected=m[2] == "selected"))
            s = s[m.end():].strip()
        elif m := re.match(r"\[?(\d+)\]?\s*(?:=|is|has|shows)\s*(?=[\"“])", s):
            value, s = text_at(s[m.end():])
            out.append(dict(id=int(m[1]), value=value))
        elif m := re.match(r"\[?(\d+)\]?\s*=\s*(-?\d+(?:[.,:]\d+)*%?)(?=[\s,]|$)", s):
            out.append(dict(id=int(m[1]), value=m[2]))
            s = s[m.end():].strip()
        elif s[0] == "[":
            value, size = JSON.raw_decode(s)
            out, s = out + value, s[size:].strip()
        elif say is None and (m := re.match(r"(?:say\s*)?(?=[\"“])", s)):       # some say it first and give the checks behind it
            say, s = text_at(s[m.end():])
        else:
            raise ValueError(s)
    return out, say


def short(line):
    """A step from its short form. ValueError if it is not one."""
    line = line.strip().strip("`").strip()
    try:
        return shortest(line)
    except ValueError:
        if not re.search(r"[\w\"”\]]\s*[.,;]$", line):            # click 5. is click 5
            raise
        return shortest(line[:-1].strip())


def shortest(line):
    do, _, rest = line.partition(" ")
    do, rest = do.removesuffix(":"), rest.strip()
    if do == "click" and (m := re.fullmatch(r"\[?(\d+)\]?(?:\s*(?:#|//|\(|\").*)?", rest)):
        return dict(do=do, id=int(m[1]))
    if do in ("click", "set", "add") and rest[:1] in ("\"", "\u201c", "\u201d"):       # what is not on the screen yet, by its name
        name, rest = text_at(rest)
        value, more = text_at(re.sub(r"^(?:=|:|,|to\b)\s*", "", rest)) if do != "click" else ("", rest)
        if not name.strip() or more:
            raise ValueError(line)
        return dict(do="click", name=name) if do == "click" else dict(do="set", name=name, value=value, **(dict(add=True) if do == "add" else {}))
    if do in ("set", "add") and (m := re.match(r"\[?(\d+)\]?\s*(?:=|:|,(?=\s*[\"“„'])|to\b)?\s*", rest)) and rest[m.end():]:
        value = rest[m.end():]
        if other := re.fullmatch(r"'((?:[^'\n]|(?<=\w)'(?=\w))*)'|„([^“”\"\n]*)[“”]", value):       # quotes of another kind are not part of the text either
            return dict(do="set", id=int(m[1]), value=other[1] if other[1] is not None else other[2], **(dict(add=True) if do == "add" else {}))
        if value[0] in "\"“":
            value, more = text_at(value)
            if more:
                raise ValueError(more)
        return dict(do="set", id=int(m[1]), value=value, **(dict(add=True) if do == "add" else {}))
    if do == "menu" and rest:
        m = re.match(r"\[?(\d+)\]?\s*[:,]\s*", rest)         # the menu of a control
        names = rest[m.end() if m else 0:]
        if names[:1] == "[":
            names = JSON.decode(names)
            if not all(isinstance(p, str) for p in names):
                raise ValueError(line)
        return dict(do=do, **(dict(id=int(m[1])) if m else {}), path=[p.strip().strip('"') for p in (re.split("[>→]", names) if isinstance(names, str) else names)])
    if do == "key" and KEY.fullmatch(keys := re.sub(HOLD, r"\1+", rest.strip('"'))):          # "Ctrl-S" and "ctrl + s" as well
        return dict(do=do, keys=keys)
    if do == "scroll" and (m := re.fullmatch(r"(up|down|top|bottom)(?: (?:at )?\[?(\d+)\]?)?", rest)):
        return dict(do=do, way=m[1], **(dict(id=int(m[2])) if m[2] else {}))
    if do == "scroll" and (m := re.fullmatch(r"to (?:the )?(top|bottom)", rest)):
        return dict(do=do, way=m[1])
    if do == "scroll" and re.match(r"to |[\"“]", rest):
        value, more = text_at(rest.removeprefix("to ").strip())
        if value and not more:
            return dict(do=do, to=value)
    if do == "look" and not rest:
        return dict(do=do)
    if do == "look" and rest == "wait":
        return dict(do=do, wait=True)
    if do == "done":
        expect, say = checks(rest)
        return dict(do=do, expect=expect, **(dict(say=say) if say is not None else {}))
    if do == "think" and (rest := rest.strip('"')) in ("nothing", "window", "picture", "web"):
        return dict(do=do, needs=rest)
    if do == "point" and (m := re.search(r"[\"”]\s*(?:(?:at\s*)?[\[(]?(\d+)\s*,\s*(\d+)[\])]?|\[?(\d+)\]?)$", rest)):      # with its number, or its place in the picture
        value, _ = text_at(rest[:m.start() + 1])
        return dict(do=do, target=value, **(dict(id=int(m[3])) if m[3] else dict(at=[int(m[1]), int(m[2])])))
    if do in ("type", "point", "ask", "fail", "answer"):
        value, more = text_at(rest)
        if not more:
            return {"do": do, dict(type="text", point="target").get(do, "say"): value}
    if do in ("go", "open", "tab", "window"):
        step = dict(do=do)
        if do in ("go", "open"):
            if do == "go" and (m := re.match(r"(?:to\s+)?(?:(https?://[^\s\"“”]+)(?=\s|$)|(?=[\"“]))", rest)):        # an address is one also without quotes
                rest = (json.dumps(m[1]) if m[1] else "") + rest[m.end():]
            step["url" if do == "go" else "app"], rest = text_at(rest)
        elif m := re.match(r"\[?(\d+)\]?(?:\s*(?:of|in)\s+(?:window\s+)?(\d+))?\s*", rest):
            step.update(dict(window=int(m[1])) if do == "window" else dict(id=int(m[1]), **(dict(window=int(m[2])) if m[2] else {})))
            rest = rest[m.end():]
        else:
            raise ValueError(rest)
        if rest:
            step["say"], rest = text_at(re.sub(r"^say\s*", "", rest))
        if not rest:
            return step
    raise ValueError(line)


def brief(step):
    """The same step, written as short as it goes. What has no short form stays JSON."""
    q, do, have = lambda t: json.dumps(t, ensure_ascii=False), step.get("do"), set(step) - {"do"}
    say = " " + q(step["say"]) if step.get("say") else ""
    out = None
    if do == "click" and have == {"id"}:
        out = f"click {step['id']}"
    elif do == "click" and have == {"name"}:
        out = f"click {q(step['name'])}"
    elif do == "set" and have <= {"name", "value", "add"} and {"name", "value"} <= have:
        out = f"{'add' if step.get('add') else 'set'} {q(step['name'])} {q(str(step['value']))}"
    elif do == "set" and have <= {"id", "value", "add"} and {"id", "value"} <= have:
        out = f"{'add' if step.get('add') else 'set'} {step['id']} {q(str(step['value']))}"
    elif do == "menu" and have == {"path"} and isinstance(step["path"], list):
        out = "menu " + " > ".join(map(str, step["path"]))
    elif do == "menu" and have == {"id", "path"} and isinstance(step["path"], list):
        out = f"menu {step['id']}: " + " > ".join(map(str, step["path"]))
    elif do == "key" and have == {"keys"}:
        out = f"key {step['keys']}"
    elif do == "scroll" and have in ({"way"}, {"way", "id"}):
        out = f"scroll {step['way']}" + (f" at {step['id']}" if "id" in step else "")
    elif do == "scroll" and have == {"to"}:
        out = f"scroll to {q(str(step['to']))}"
    elif do in ("type", "point") and len(have) == 1:
        out = f"{do} {q(str(step[have.pop()]))}"
    elif do == "point" and have in ({"target", "id"}, {"target", "at"}):
        out = f"point {q(str(step['target']))} " + (str(step["id"]) if "id" in have else ",".join(map(str, step["at"])))
    elif do == "look" and not have:
        out = "look"
    elif do == "look" and have == {"wait"} and step["wait"] is True:
        out = "look wait"
    elif do in ("ask", "fail", "answer") and have == {"say"}:
        out = do + say
    elif do == "think" and have == {"needs"}:
        out = f"think {step['needs']}"
    elif do == "done" and have <= {"expect", "say"}:
        said = []
        for c in step.get("expect") or []:
            if not isinstance(c, dict):
                said = None
                break
            said.append(f"{c['id']} {'' if c['selected'] else 'not '}selected" if set(c) == {"id", "selected"} else f"{c['id']} = {q(str(c['value']))}" if set(c) == {"id", "value"} else
                        f"changed {c['changed']}" if set(c) == {"changed"} else f"{next(iter(c))} {q(str(next(iter(c.values()))))}" if len(c) == 1 else q([c]))
        out = None if said is None else "done" + (" " + ", ".join(said) if said else "") + say
    elif do in ("go", "open") and have <= {"url", "app", "say"}:
        out = f"{do} {q(str(step.get('url') or step.get('app')))}{say}"
    elif do == "tab" and "id" in have and have <= {"id", "window", "say"}:
        out = f"tab {step['id']}" + (f" of {step['window']}" if step.get("window") else "") + say
    elif do == "window" and have <= {"window", "say"} and "window" in have:
        out = f"window {step['window']}{say}"
    try:
        if out and short(out) == {**(dict(expect=[]) if do == "done" else {}), **{k: str(v) if k == "value" else v for k, v in step.items()}}:
            return out
    except (ValueError, KeyError, TypeError):
        pass
    return json.dumps(step, ensure_ascii=False, separators=(",", ":"))


def proper(step):
    """JSON lets a model write 42 where a sentence belongs, [3] for 3, and one check without the list around it. Put right in place, because everything after this counts on it.
    A check that says nothing, like true, is left out: then it proves nothing."""
    def number(of, k):                                      # the window writes its numbers as [3]
        if isinstance(v := of.get(k), (list, dict)):
            of[k] = v[0] if isinstance(v, list) and len(v) == 1 and not isinstance(v[0], (list, dict)) else json.dumps(v, ensure_ascii=False)
    do = step.get("do")
    if do in ("click", "set", "menu", "point", "scroll", "tab", "window"):
        number(step, "id")
        number(step, "window")
    if do == "menu":                                        # always a list of names. Left out, or "File" for ["File"], is put right further on, and until then everybody looks at its last one
        path = step.get("path")
        step["path"] = [str(x) for x in path] if isinstance(path, list) else [] if path in (None, "") else [str(path)]
    if do in ("done", "ask", "fail", "answer", "tab", "window", "go", "open") and "say" in step and not isinstance(say := step["say"], str):
        if say is None:                                     # nothing to say
            del step["say"]
        else:                                               # true stays true, as he would write it: "is seven a prime number"
            step["say"] = " ".join(map(str, say)) if isinstance(say, list) else json.dumps(say, ensure_ascii=False)
    if do == "done" and "expect" in step:
        expect = step["expect"]
        step["expect"] = [x for x in (expect if isinstance(expect, list) else [expect]) if isinstance(x, (str, dict))]
        for x in step["expect"]:
            if isinstance(x, dict):
                number(x, "id")
                number(x, "changed")
    return step


def wording(text, brief):
    """The instructions hold both ways to write a step: ⟦as JSON¦short⟧. Takes one of them."""
    return re.sub(r"⟦(.*?)¦(.*?)⟧", lambda m: m[2 if brief else 1], text, flags=re.S)


def is_step(line):
    """Can this line of a text be a step, because the quote before it was forgotten? "- add milk" and "look at the sea" are only text."""
    try:
        return bool(LINE.search(line) and short(line.strip(" \t`>*-")))
    except (ValueError, AttributeError, IndexError, TypeError):
        return False


class Flow:
    """A long text that is still being written. It can be typed while it comes in, instead of a silence and then all of it at once."""
    LONG = 50                               # letters; anything shorter is finished before the box is ready for it

    def __init__(self, text):
        self.text, self.over, self.bad, self.news = text, False, "", threading.Condition()
        self.may = None                         # looks at all of it up to the last whole word, before that goes in. It raises when it must not

    def more(self, text):
        with self.news:
            self.text = text
            self.news.notify_all()

    def end(self, bad=""):
        with self.news:
            self.over, self.bad = True, bad
            self.news.notify_all()

    def pieces(self, check=lambda: None):
        """What is new, again and again, until it is over. check raises when nobody wants it any more."""
        at = seen = 0
        while True:
            with self.news:
                if len(self.text) == seen and not self.over:
                    self.news.wait(.05)
                text, over = self.text, self.over
            seen, piece = len(text), text[at:]
            if self.may and piece:
                piece = piece if over else re.sub(r"[\w.%+@-]+\Z", "", piece, flags=re.A)          # languages without spaces need not wait
                if piece:
                    self.may(text[:at + len(piece)])
            check()
            if piece:
                at += len(piece)
                yield piece
            elif over:
                if self.bad:
                    raise ValueError(self.bad)
                return

    def whole(self, check=lambda: None):
        return "".join(self.pieces(check))

    __str__ = whole


def inside(raw, last=False):
    """The text behind an opening quote, as far as it can be read already, and where it ends, if it does."""
    end = quoted(raw)[0]
    if end is not None and end == len(raw) - 1 and not last and OPENS.search(raw[-10:-1]):
        raw, end = raw[:-1], None                           # it can also open a word inside: the next letter tells
    body, end = raw[:end], None if end is None else end + 1
    lines = body.split("\n")                                # a forgotten quote: the text is over where the next step begins
    for n in range(1, len(lines)):
        if n == len(lines) - 1 and end is None and not last:
            body = "\n".join(lines[:n])                     # the line is not whole yet, so nobody knows what it is
        elif is_step(lines[n]) or re.match(r'\{\s*"\w+"\s*:', lines[n].strip()) or n == len(lines) - 1 and (lines[n].strip() == "{" or re.search(r"\w\s+$", lines[n]) and is_step(lines[n] + '"x"')):
            body = "\n".join(lines[:n])
            end = len(body)
            break
        elif lines[n].strip() == "{":                       # the first key may look like a quoted word inside the text to quoted()
            behind = raw[len("\n".join(lines[:n + 1])):].lstrip()
            named = re.match(r'"\w+"\s*:', behind)
            if named or not last and re.fullmatch(r'(?:"(?:\w+(?:"\s*)?)?)?', behind):     # or can still come
                body = "\n".join(lines[:n])
                end = len(body) if named else None
                break
    body = quoted(body)[1]
    if end is None:
        body = re.sub(r"(?<!\\)((?:\\\\)*)\\(?:u[0-9a-fA-F]{0,3})?$", r"\1", body)
    text = spelled(body)
    return text[:-1] if end is None and "\ud800" <= text[-1:] <= "\udbff" else text, end


def whole_object(text):
    """The JSON that text begins with, and how long it is."""
    step, size = JSON.raw_decode(text)
    return JSON.decode(respelled(text[:size])) if DRIVE.search(text[:size]) or RUNG.search(text[:size]) else step, size


def mend(line):
    """The slips that local models make in JSON, put right: ["shows": "x"] for [{"shows": "x"}], and brackets that are missing or too many at the end."""
    out, open_, i = [], [], 0               # open_: what has to be closed. A set stands for an object that was left out, with the names it has so far
    while i < len(line):
        ch = line[i]
        if ch == '"':
            end = i + 1
            while end < len(line) and line[end] != '"':
                end += 2 if line[end] == "\\" else 1
            word, i = line[i:end + 1], end + 1
            if re.match(r"\s*:", line[i:]):
                if open_ and open_[-1] == "]":
                    out.append("{")
                    open_.append({word})
                elif open_ and isinstance(open_[-1], set):
                    if word in open_[-1]:                   # the same name again: that is the next one
                        out[-1 if out[-1].strip() else -2] = "},{"
                        open_[-1].clear()
                    open_[-1].add(word)
            out.append(word)
            continue
        if ch in "[{":
            open_.append("]" if ch == "[" else "}")
        elif ch in "]}":
            if ch == "]" and open_ and isinstance(open_[-1], set):
                open_.pop()
                out.append("}")
            if not open_ or open_[-1] != ch:
                i += 1
                continue
            open_.pop()
        out.append(ch)
        i += 1
        if not open_ and ch == "}":
            break
    return "".join(out) + "".join("}" if isinstance(o, set) else o for o in reversed(open_))


def loosely(text):
    """An object that is not JSON but means the same: single quotes, names without quotes, True, a comma too many."""
    names = dict(true="True", false="False", null="None")
    text = re.sub(r'("(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\')|\b([A-Za-z_]\w*)\b(\s*:)?', lambda m: m[1] or (f'"{m[2]}"{m[3]}' if m[3] else names.get(m[2], m[2])), text, flags=re.S)
    try:
        return ast.literal_eval(text)
    except (TypeError, RecursionError) as e:                # a list as a name, or too many brackets
        raise ValueError(str(e)) from None


class Steps:
    """The steps in what a model writes, each as soon as it is complete. Models put words in front of one, two on a line, one over several
    lines, or all of them in a list. A step that cannot be read is passed on as one, so that nothing after it runs: a step that is left out
    without a word turns "select the row, delete it" into "delete whatever is selected"."""
    START = re.compile(r'\{\s*(?:(["\'])\w+\1|do|action)\s*:')
    POUR = re.compile(r'^[ \t`>*-]*(?:(set|add):?\s+\[?(\d+)\]?\s*(?:=|:|,|to\b)?|type:?)\s*"', re.M)
    POUR_JSON = re.compile(r'\{\s*"do"\s*:\s*"(?:(set)"\s*,(?:\s*"name"\s*:\s*(?P<name>"(?:[^"\\]|\\.)*")\s*,)?\s*"id"\s*:\s*(\d+)\s*,\s*"value"|type"\s*,\s*"text")\s*:\s*"')

    def __init__(self):
        self.text, self.all = "", []            # all: every step so far, as it was understood
        self.flow, self.rest, self.late = None, False, False      # the step whose text is still coming in; is the end of its line still to come

    def add(self, text):
        self.text += text.replace("\r", "")
        if self.flow and not self.poured():
            return []
        if self.rest:
            if "\n" not in self.text:
                return []
            self.text, self.rest = self.text.partition("\n")[2], False
        out = self.take(False) if "\n" in text or "}" in text else []
        m = len(self.text) > Flow.LONG and (self.POUR.search(self.text) or self.POUR_JSON.search(self.text))
        if m and any(ahead and ahead.start() < m.start() for ahead in (self.START.search(self.text), LINE.search(self.text))):
            m = None                            # a step before it is not over yet, or this one is a part of it: first things first, or that one is lost
        if m and not out and len(self.text) - m.end() > Flow.LONG and '"' not in re.sub(r"\\.", "", self.text[m.end():]):
            self.text, self.late = self.text[m.end():], m.re is self.POUR_JSON
            flow = Flow(inside(self.text)[0])
            named = dict(name=inside(m["name"][1:])[0]) if self.late and m["name"] else {}
            self.flow = dict(do="set", **named, id=int(m[m.lastindex]), value=flow, **(dict(add=True) if m[1] == "add" else {})) if m[1] else dict(do="type", text=flow)
            if self.late and m[1]:
                self.flow["late"] = True        # "add" can still follow behind the text, so until then nobody may empty the box
            self.all.append(self.flow)
            return [self.flow]
        return out

    def poured(self, last=False):
        """Pass on what is new of a long text. Says whether that was the end of it."""
        key = "text" if self.flow["do"] == "type" else "value"
        flow, (text, end) = self.flow[key], inside(self.text, last)
        flow.more(text)
        if end is None and not last:
            return False
        rest = self.text[end:] if end is not None else ""
        shut = end is not None and self.text[end - 1:end] == '"'
        whole = self.late and shut
        after = self.following(rest, last) if whole else None                       # its bracket is forgotten, and the next step begins
        if shut and ("}" if whole else "\n") not in rest and after is None and not last:
            return False
        more = shut and not re.match(r"\s*(?:[,}\]]|$)" if whole else r"[ \t`.,;]*(?:\n|$)", rest)      # a 6" pipe: that quote was not the end, and half a text must not be sent as if it were all of it
        if whole:
            tail, _, rest = rest.partition("}") if after is None else (rest[:after], "", rest[after:])
            if re.search(r'"add"\s*:\s*true', tail):
                self.flow["add"] = True
        self.flow.pop("late", None)
        flow.end("the text stopped at a quote in the middle of it. Look at how far it came, and write \\\" for a quote inside a text" if more else "")
        self.flow[key], self.flow = text, None
        self.text = rest
        self.rest = not whole and not rest.startswith("\n")
        return True

    def end(self):
        if self.flow:
            self.poured(True)
        if self.rest:
            self.text, self.rest = self.text.partition("\n")[2], False
        return self.take(True)

    def cut(self):
        """The answer broke off."""
        if self.flow:
            self.flow["text" if self.flow["do"] == "type" else "value"].end("the text broke off in the middle")
            self.flow = None

    @staticmethod
    def following(rest, last):
        """Where the line break is behind which another step begins, before any closing bracket."""
        at = rest.find("\n")
        while 0 <= at and "}" not in rest[:at]:
            line, whole, _ = rest[at + 1:].partition("\n")
            if OBJECT.match(rest, at + 1) or (whole or last) and LINE.match(line):
                return at
            at = rest.find("\n", at + 1)

    @staticmethod
    def reach(body):
        """How far an object goes that is not proper JSON: to the end of the line with its last bracket, or to where something else begins,
        if that is forgotten. None: the next line has to tell."""
        open_, start = [], 0
        for t in TOKEN.finditer(body):
            ch = t[0][0]
            if ch in "[{":
                open_.append("]" if ch == "[" else "}")
            elif ch in "]}" and open_[-1] == ch:
                open_.pop()
                if not open_:
                    return body.find("\n", t.end()) + 1 or len(body)
            elif ch == "\n":
                if t.end() == len(body):
                    return None
                end = body.find("\n", t.end())
                line, before = body[t.end():end if end >= 0 else None], body[start:t.start()].rstrip()[-1:]
                start = t.end()
                named = re.match(r"\w+\s*:", line)
                if before in "{[,:":                         # it goes on, if that is not plainly a step of its own
                    over = LINE.match(line) and not named or before == "," and open_[-1] == "}" and OBJECT.match(body, t.end())
                else:
                    over = not re.match(r"""[,\]}:]|(["'])\w+\1\s*:""", line)
                if over:
                    return t.start() + 1

    @staticmethod
    def depth(text):
        """How many brackets are still open."""
        bare = re.sub(r'"(?:[^"\\]|\\.)*"', "", text, flags=re.S)
        return sum(map(bare.count, "[{")) - sum(map(bare.count, "]}"))

    def take(self, last):
        out = []
        while True:
            done = self.text if last else self.text[:self.text.rfind("\n") + 1]         # whole lines only, until the answer is over
            m, plain = self.START.search(done), LINE.search(done)
            if plain and (not m or plain.start() < m.start()):
                rest = done[plain.start():]
                line = UNQUOTED.match(rest)[0]
                unclosed = rest[len(line):len(line) + 1] == '"'
                if not last and unclosed:
                    self.text = self.text[plain.start():]
                    self.all += out
                    return out
                line = rest if unclosed else line
                self.text = self.text[plain.start() + len(line) + 1:]
                try:
                    out.append(short(line.strip(" \t`>*-")))
                except (ValueError, AttributeError, IndexError, TypeError):
                    out.append(dict(do="unreadable " + " ".join(line.split())[:80]))
                continue
            if not m and not last:                  # a whole object needs no end of the line: it is run a word earlier
                m = self.START.search(self.text)
                if m and not LINE.search(self.text[:m.start()]):
                    try:
                        step, size = whole_object(self.text[m.start():])
                    except (ValueError, RecursionError):
                        step = None
                    if isinstance(step, dict) and "do" in step:
                        self.text = self.text[m.start() + size:]
                        out.append(step)
                        continue
                m = None
            if not m:
                half = re.search(r"\{\s*$", done)
                self.text = "" if last else self.text[half.start() if half else len(done):]
                self.all += out
                return out
            body = done[m.start():]
            try:
                step, size = whole_object(self.text[m.start():])       # also over several lines, the last bracket is enough
            except (ValueError, RecursionError):            # the second: a model that writes nothing but brackets
                size = self.reach(body)
                if not last and size is None:
                    self.text = self.text[m.start():]
                    self.all += out
                    return out
                size = len(body) if size is None else size
                raw, step = body[:size].strip().strip("`").strip(), None
                cut = last and size == len(body) and re.search(r":\s*\d+$", raw)         # it broke off in a number: that was 1, or 12
                for way in () if cut else (lambda: whole_object(mend(raw))[0], lambda: whole_object(mend(respelled(raw)))[0], lambda: loosely(mend(raw))):
                    try:
                        step = way()
                        json.dumps(step)                    # {{"shows": "x"}} is a set to Python, and nothing after this could write that down
                        break
                    except (ValueError, SyntaxError, MemoryError, TypeError, RecursionError):
                        step = None
            self.text = self.text[m.start() + size:]
            if isinstance(step, dict) and "do" not in step:         # {"steps": [...]}
                inner = next((v for v in step.values() if isinstance(v, list) and v and all(isinstance(s, dict) and "do" in s for s in v)), None)
                if inner:
                    out += inner
                    continue
            out.append(step if isinstance(step, dict) else dict(do="unreadable " + " ".join(body[:size].split())[:80]))

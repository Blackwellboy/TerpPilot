"""The steps in what a model writes, each as soon as it is complete.

A step can be JSON, {"do":"click","id":5}, or a short line, `click 5`, which takes a model half the time to write. Both are always understood, also mixed.
Models put words in front of a step, two on a line, one over several lines, or all of them in a list.

A step that cannot be read is passed on as "unreadable", and nothing after it is read: a step that is left out without a word turns "select the row,
delete it" into "delete whatever is selected". An answer that broke off runs nothing that might have gone on: "click 1" may have been "click 12".

A long text can be written into the window while the model is still writing it: then "value" or "text" of the step is a Flow, and what is behind it follows.
"""
from __future__ import annotations

import ast
import json
import re
import threading
import time
from typing import Callable, Iterator

from .core import Step, cut, flat, quote

JSON = json.JSONDecoder(strict=False)
FORMS = "click|set|add|menu|key|scroll|type|replace|mark|look|see|done|ask|fail|answer|think|go|open|window"
SHORT = re.compile(rf"(?:{FORMS})(?=[ \t]+\S)|(?:look|see|done)(?=[ \t`.]*(?:\r?\n|$))")
LEAD = re.compile(r"[\s`\[\],\-*}>]*")               # blanks and the marks of a list or a code block
HARMLESS = {"done", "answer", "ask", "fail", "look", "see"}      # can be cut off in the middle and still do no harm
KEY = re.compile(r"(?i)(?:(?:ctrl|control|alt|shift|super|win|cmd|meta)\+)*(?:[a-z][a-z0-9_]*|\S)")


class Broken(ValueError):
    pass


# ---- the short form ----

def text_at(s: str) -> tuple[str, str]:
    """The quoted text that s begins with, and what stands behind it."""
    if s[:1] in ("“", "”"):                             # some models put curly ones
        end = re.search(r"[“”]", s[1:])
        if not end:
            raise Broken(s)
        return s[1:end.start() + 1], s[end.end() + 1:].strip()
    value, size = JSON.raw_decode(s)
    if not isinstance(value, str):
        raise Broken(s)
    return value, s[size:].strip()


def checks(s: str) -> tuple[list, str | None]:
    """What stands behind "done": checks that show it worked, and what to say."""
    out, say = [], None
    while s:
        s = re.sub(r"^(?:[,;]|and\b)\s*", "", s)
        if not s:
            break
        if m := re.match(r"(shows|gone|address)\s*(?=[\"“])", s):
            value, s = text_at(s[m.end():])
            out.append({m[1]: value})
        elif m := re.match(r"changed \[?(\d+)\]?", s):
            out.append({"changed": int(m[1])})
            s = s[m.end():].strip()
        elif m := re.match(r"\[?(\d+)\]?\s*(?:is\s+)?(not selected|unselected|selected)", s):
            out.append({"id": int(m[1]), "selected": m[2] == "selected"})
            s = s[m.end():].strip()
        elif m := re.match(r"\[?(\d+)\]?\s*(?:=|is|has|shows)\s*(?=[\"“])", s):
            value, s = text_at(s[m.end():])
            out.append({"id": int(m[1]), "value": value})
        elif s[0] == "[":
            value, size = JSON.raw_decode(s)
            out, s = out + value, s[size:].strip()
        elif m := re.match(r"(?:say\s*)?(?=[\"“])", s):
            say, s = text_at(s[m.end():])
            if s:
                raise Broken(s)
        else:
            raise Broken(s)
    return out, say


def short(line: str) -> dict:
    """A step from its short form. ValueError if it is not one."""
    do, _, rest = line.strip().strip("`").strip().partition(" ")
    do, rest = do.rstrip("."), rest.strip()
    if do in ("click", "mark") and (m := re.fullmatch(r"\[?(\d+)\]?(?:\s*(?:#|//|\(|\").*)?", rest)):
        return dict(do=do, id=int(m[1]))
    if do in ("set", "add") and (m := re.match(r"\[?(\d+)\]?\s*(?:=|:|to\b)?\s*", rest)) and rest[m.end():]:
        value, more = text_at(rest[m.end():])
        if more:
            raise Broken(more)
        return dict(do="set", id=int(m[1]), value=value, **(dict(add=True) if do == "add" else {}))
    if do == "menu" and rest:
        return dict(do=do, path=[p.strip().strip('"') for p in rest.split(">")])
    if do == "key" and KEY.fullmatch(rest.strip('"')):
        return dict(do=do, keys=rest.strip('"'))
    if do == "scroll" and (m := re.fullmatch(r"up|down|top|bottom", rest)):
        return dict(do=do, way=m[0])
    if do in ("look", "see") and not rest:
        return dict(do=do)
    if do == "see" and (m := re.fullmatch(r"(?:of )?\"?(screen(?: \d)?)\"?", rest)):
        return dict(do=do, of=m[1])
    if do == "done":
        expect, say = checks(rest)
        return dict(do=do, expect=expect, **(dict(say=say) if say is not None else {}))
    if do == "think" and rest in ("nothing", "window", "picture", "web"):
        return dict(do=do, needs=rest)
    if do in ("type", "replace", "ask", "fail", "answer"):
        value, more = text_at(rest)
        if not more:
            return {"do": do, "text" if do in ("type", "replace") else "say": value}
    if do in ("go", "open", "window"):
        step = dict(do=do)
        if do != "window":
            step["url" if do == "go" else "app"], rest = text_at(rest)
        elif m := re.match(r"\[?(\d+)\]?\s*", rest):
            step["window"], rest = int(m[1]), rest[m.end():]
        else:
            raise Broken(rest)
        if rest:
            step["say"], rest = text_at(re.sub(r"^say\s*", "", rest))
        if not rest:
            return step
    raise Broken(line)


def brief(step: dict) -> str:
    """The same step, written as short as it goes. What has no short form stays JSON."""
    do, have, out = step.get("do"), set(step) - {"do"}, None
    say = " " + quote(step["say"]) if step.get("say") else ""
    if do in ("click", "mark") and have == {"id"}:
        out = f"{do} {step['id']}"
    elif do == "set" and {"id", "value"} <= have <= {"id", "value", "add"}:
        out = f"{'add' if step.get('add') else 'set'} {step['id']} {quote(str(step['value']))}"
    elif do == "menu" and have == {"path"} and isinstance(step["path"], list):
        out = "menu " + " > ".join(map(str, step["path"]))
    elif do in ("key", "scroll", "think") and len(have) == 1:
        out = f"{do} {step[have.pop()]}"
    elif do in ("type", "replace") and have == {"text"}:
        out = f"{do} {quote(str(step['text']))}"
    elif do in ("ask", "fail", "answer") and have == {"say"}:
        out = do + say
    elif do in ("go", "open", "window") and have <= {"url", "app", "window", "say"}:
        out = f"{do} {step['window'] if do == 'window' else quote(str(step.get('url') or step.get('app')))}{say}" if have - {"say"} else None
    try:
        if out and short(out) == {k: str(v) if k == "value" else v for k, v in step.items()}:
            return out
    except (ValueError, KeyError, TypeError):
        pass
    return json.dumps(step, ensure_ascii=False, separators=(",", ":"))


# ---- JSON that is not quite JSON ----

def mend(s: str) -> str:
    """The slips that local models make, put right: ["shows": "x"] for [{"shows": "x"}], and brackets that are missing or too many."""
    out: list[str] = []
    open_: list[tuple[str, set | None]] = []        # what has to be closed. With a set: an object that was left out, and the names it has so far
    i = 0
    while i < len(s):
        c = s[i]
        if c == '"':
            end = i + 1
            while end < len(s) and s[end] != '"':
                end += 2 if s[end] == "\\" else 1
            if end >= len(s):
                return s                            # the quotes never end: nobody knows what was meant
            word, i = s[i:end + 1], end + 1
            if open_ and re.match(r"\s*:", s[i:]):
                close, names = open_[-1]
                if close == "]":
                    out.append("{")
                    open_.append(("}", {word}))
                elif names is not None:
                    if word in names:               # the same name again: that is the next one
                        while out and out[-1].strip() in ("", ","):
                            out.pop()
                        out.append("},{")
                        names.clear()
                    names.add(word)
            out.append(word)
            continue
        i += 1
        if c in "[{":
            open_.append(("]" if c == "[" else "}", None))
        elif c in "]}":
            if c == "]" and open_ and open_[-1][1] is not None:
                open_.pop()
                out.append("}")
            at = next((n for n in range(len(open_) - 1, -1, -1) if open_[n] == (c, None)), None)
            if at is None:
                continue
            while len(open_) > at + 1:
                out.append(open_.pop()[0])
            open_.pop()
        out.append(c)
        if not open_:
            break
    return "".join(out) + "".join(close for close, _ in reversed(open_))


def loosely(text: str) -> object:
    """An object that is not JSON but means the same: single quotes, names without quotes, True, a comma too many."""
    names = dict(true="True", false="False", null="None")
    text = re.sub(r'("(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\')|\b([A-Za-z_]\w*)\b(\s*:)?', lambda m: m[1] or (f'"{m[2]}"{m[3]}' if m[3] else names.get(m[2], m[2])), text, flags=re.S)
    return ast.literal_eval(text)


def read(body: str) -> list[dict] | None:
    """One step, or several in a list. None if it cannot be read."""
    for how in (lambda: json.loads(body, strict=False), lambda: json.loads(mend(body), strict=False), lambda: loosely(body), lambda: loosely(mend(body))):
        try:
            o = how()
        except (ValueError, SyntaxError, MemoryError, RecursionError, TypeError):
            continue
        if not isinstance(o, dict):
            continue
        if "do" in o:
            return [o] if isinstance(o["do"], str) and all(isinstance(k, str) for k in o) else None
        for v in o.values():                        # {"steps": [...]}
            if isinstance(v, list) and v and all(isinstance(s, dict) and isinstance(s.get("do"), str) for s in v):
                return v
        return None
    return None


# ---- a long text that is still coming in ----

class Flow:
    """A long text that is still being written. It can go into the window while it comes in, instead of a silence and then all of it at once."""
    LONG = 60                                       # letters; anything shorter is finished before the box is ready for it
    QUIET = 170                                     # seconds: a brain that has gone silent is not waited for

    def __init__(self, text: str = ""):
        self.text, self.over, self.bad, self.news = text, False, "", threading.Condition()

    def more(self, text: str) -> None:
        with self.news:
            self.text = text
            self.news.notify_all()

    def end(self, bad: str = "") -> None:
        with self.news:
            self.over, self.bad = True, self.bad or bad
            self.news.notify_all()

    def pieces(self, check: Callable[[], None] = lambda: None) -> Iterator[str]:
        """What is new, again and again, until it is over. `check` raises when nobody wants it any more. Broken if the text broke off."""
        at, since = 0, time.monotonic()
        while True:
            with self.news:
                if len(self.text) == at and not self.over:
                    self.news.wait(.05)
                piece, over = self.text[at:], self.over
            check()
            if piece:
                at += len(piece)
                yield piece
                since = time.monotonic()
            elif over:
                if self.bad:
                    raise Broken(self.bad)
                return
            elif time.monotonic() - since > self.QUIET:
                raise Broken("the rest of the text never came")

    def whole(self, check: Callable[[], None] = lambda: None) -> str:
        return "".join(self.pieces(check))


ENDS = re.compile(r'(?:[^"\\]|\\.)*', re.S)
TAIL = re.compile(r'\s*(?:,\s*"add"\s*:\s*(true|false)\s*)?\}')


def inside(raw: str) -> tuple[str, int | None]:
    """The text behind an opening quote, as far as it can be read already, and where it ends, if it does."""
    body = ENDS.match(raw)[0]
    end = len(body) + 1 if raw[len(body):len(body) + 1] == '"' else None
    if end is None:                                 # half an escape, and a new line, which may be the next step behind a forgotten quote
        body = re.sub(r"(?<!\\)((?:\\\\)*)\\u[0-9a-fA-F]{0,3}$", r"\1", re.sub(r"\r?\n[\s\[{,]*$", "", body))
    try:
        text = JSON.decode('"' + body + '"')
    except ValueError:
        text = JSON.decode('"' + re.sub(r'\\(\\|["/bfnrt]|u[0-9a-fA-F]{4})|\\', lambda m: m[0] if m[1] else "\\\\", body) + '"')
    return text[:-1] if end is None and "\ud800" <= text[-1:] <= "\udbff" else text, end


class Steps:
    """add() takes what comes in, end() says that the answer is over, cut() that it broke off. Each step goes to `put`, once."""
    POUR = re.compile(r'\{\s*"do"\s*:\s*"(?:set"\s*,\s*"id"\s*:\s*(\d+)\s*,\s*"value"|type"\s*,\s*"text")\s*:\s*"')
    POUR_SHORT = re.compile(r'(?:(set|add)\s+\[?(\d+)\]?\s*(?:=|:|to\b)?|type)\s*"')

    def __init__(self, put: Callable[[Step], None], pour: bool = False):
        self.put, self.pour = put, pour             # pour: hand out a long text while it is still coming in
        self.text, self.over = "", False
        self.flow: Step | None = None               # the step whose text is still coming in
        self.brief = False                          # that one is a short line
        self.ended = False                          # the brain says that the answer is whole, so its last line is too
        self.lock = threading.Lock()

    def add(self, text: str) -> None:
        with self.lock:
            if self.over:
                return
            self.text += text
            out = [] if self.flow and not self._poured(False) else self._take(False)
        for s in out:
            self.put(s)

    def end(self, whole: bool = False) -> None:
        """`whole`: the brain says that the answer came to its end by itself."""
        with self.lock:
            if self.over:
                return
            self.ended = whole
            if self.flow:
                self._poured(True)
            out = self._take(True)
            self.over = True
        for s in out:
            self.put(s)

    def cut(self) -> None:
        """The answer broke off: nothing of what is left runs."""
        with self.lock:
            self.over = True
            if self.flow:
                self._key_flow().end("the text broke off in the middle")
                self.flow = None

    # -- one after the other

    def _take(self, last: bool) -> list[Step]:
        out: list[Step] = []
        while not self.over:
            what, at = self._start(last)
            if what == "none":
                self.text = ""
                return out
            self.text = self.text[at:]
            if what == "wait":
                return out
            if what == "odd":
                size, found = len(self.text), None
            else:
                done = self._line(last) if what == "short" else self._body(last)
                if done is None:
                    if flow := self._pouring(what == "short"):
                        out.append(flow)
                    return out
                size, found = done
            if found is None:
                out.append(self._bad(self.text[:size]))
                self.over = True
            else:
                out += map(Step, found)
                self.text = self.text[size:]
        return out

    @staticmethod
    def _bad(t: str) -> Step:
        return Step({"do": "unreadable " + cut(flat(t[:400]), 80)})

    def _start(self, last: bool) -> tuple[str, int]:
        """Where the next step begins: a brace, a name and a colon, or the first word of a short line. A brace in the middle of a sentence is just a brace;
        one that begins a line was meant as a step."""
        at = 0
        while at < len(self.text):
            nl = self.text.find("\n", at)
            end = nl if nl >= 0 else len(self.text)
            lead = LEAD.match(self.text, at, end).end()
            if SHORT.match(self.text, lead, end + 1):
                return "short", lead
            i = self.text.find("{", at, end)
            while i >= 0:
                opens = self._opens(i + 1)
                if opens:
                    return "step", i
                if opens is None:
                    if not last:
                        return "wait", at           # with what stands before it on that line
                    return ("odd", i) if i <= lead else ("none", 0)
                if i <= lead:
                    return "odd", i
                i = self.text.find("{", i + 1, end)
            if nl < 0:
                return ("none", 0) if last else ("wait", at)      # what stands on this line has to be known when the next piece comes
            at = nl + 1
        return "none", 0

    def _opens(self, i: int) -> bool | None:
        """None: more has to come before anybody can tell."""
        rest = self.text[i:i + 200]
        if re.match(r"""\s*(?:"\w+"|'\w+'|\w+)\s*:""", rest):
            return True
        return None if re.fullmatch(r"""\s*(?:"\w*(?:"\s*)?|'\w*(?:'\s*)?|\w+\s*)?""", rest) else False

    def _line(self, last: bool) -> tuple[int, list[dict] | None] | None:
        """A short step at the beginning of the text."""
        n = self.text.find("\n")
        while n >= 0 and self._quoted(self.text[:n]):       # a line break inside the quotes
            n = self.text.find("\n", n + 1)
        if n < 0 and not last:
            return None
        whole, size = n >= 0 or self.ended, n + 1 if n >= 0 else len(self.text)
        line = self.text[:size].strip().strip("`").strip()
        try:
            step = short(line)
        except (ValueError, IndexError):
            return size, None
        # The answer broke off for all we know, and this line has no end: "click 1" may have been "click 12", and "menu File > Save" may have been "Save As".
        if not whole and step["do"] not in HARMLESS and line[-1:] not in '"”':
            return size, None
        return size, [step]

    @staticmethod
    def _quoted(t: str) -> bool:
        return len(re.sub(r"\\.", "", t).split('"')) % 2 == 0

    def _body(self, last: bool) -> tuple[int, list[dict] | None] | None:
        """The step at the beginning of the text, put right if it has to be, and how much of the text it takes. Without a step: it cannot be read.
        None: it goes on."""
        t, open_, q, i = self.text, [], "", 0
        single = re.match(r"\{\s*'", t) is not None         # written with ' throughout. Elsewhere that is an apostrophe
        if not last and "}" not in t and "\n" not in t:
            return None
        while i < len(t):
            c = t[i]
            if q:
                if c == "\\":
                    i += 1
                elif c == q:
                    q = ""
                else:                                       # to the next one that matters, in one go
                    m = re.compile(r"[^\\" + q + "]*").match(t, i)
                    i = max(i, m.end() - 1)
            elif c == '"' or c == "'" and single:
                q = c
            elif c in "{[":
                open_.append("}" if c == "{" else "]")
            elif c in "}]":
                if c in open_:
                    del open_[len(open_) - 1 - open_[::-1].index(c):]
                if not open_:
                    return i + 1, read(t[:i + 1])
            elif c == "\n":                                 # broken off at the end of a line, or does it go on in the next one?
                before, after = t[:i].rstrip()[-1:], t[i:].lstrip()[:1]
                if before not in "{[,:":
                    if not after:
                        if last:
                            break
                        return None
                    if after not in ']},:"' and not (single and after == "'"):
                        return i, read(t[:i])
            i += 1
        if not last:
            return None
        # The answer is over and the step is not. "Write a" may have been "Write a letter", so only what presses and writes nothing is put right here.
        rest = t.strip("` \t\r\n")
        found = None if q else read(rest)
        return len(t), found if found and len(found) == 1 and found[0]["do"] in HARMLESS else None

    # -- a long text

    def _key_flow(self) -> Flow:
        return self.flow["text" if self.flow.act == "type" else "value"]

    def _pouring(self, brief_: bool) -> Step | None:
        """Is this a long text that is still being written? Then its step goes out now."""
        if not self.pour or len(self.text) < Flow.LONG:
            return None
        m = (self.POUR_SHORT if brief_ else self.POUR).match(self.text)
        if not m or len(self.text) - m.end() < Flow.LONG or ENDS.match(self.text, m.end()).end() != len(self.text):
            return None
        self.text, self.brief = self.text[m.end():], brief_
        flow = Flow(inside(self.text)[0])
        id_ = m[2] if brief_ else m[1]
        self.flow = Step({"do": "set", "id": int(id_), "value": flow} if id_ else {"do": "type", "text": flow})
        if brief_ and m[1] == "add":
            self.flow["add"] = True
        elif id_ and not brief_:
            self.flow["late"] = True                # "add" can still follow behind the text, so until then nobody may empty the box
        return self.flow

    def _poured(self, last: bool) -> bool:
        """Pass on what is new of a long text. Says whether that was the end of it."""
        flow, (text, end) = self._key_flow(), inside(self.text)
        known = re.sub(r"\r?\n[\s\[{,]*$", "", text)     # this end may be the quote of the next step, if this one's was forgotten
        if end is None:
            if not last:
                flow.more(known)
                return False
            bad, rest = True, ""
        elif self.brief:
            n = self.text.find("\n", end)
            if n < 0 and not last:
                flow.more(known)
                return False
            bad, rest = bool(self.text[end:n if n >= 0 else None].strip(" \t\r`")), self.text[n + 1:] if n >= 0 else ""
        else:
            tail = TAIL.match(self.text, end)
            if not tail and not last and re.fullmatch(r'\s*(?:,\s*(?:"[ad]*(?:"\s*(?::\s*[a-z]*\s*)?)?)?)?', self.text[end:]):
                flow.more(known)
                return False
            bad, rest = not tail, self.text[tail.end():] if tail else ""
            if tail and tail[1] == "true":
                self.flow["add"] = True
        self.flow.pop("late", None)
        if bad:                                     # a forgotten quote, or the answer broke off. Nothing after it is read
            flow.end("the text broke off in the middle" if end is None else "the end of the text could not be read")
            self.over = True
        else:
            flow.more(text)
            flow.end()
        self.flow, self.text = None, rest
        return True


def steps(text: str) -> list[Step]:
    """All steps of an answer that is there as a whole."""
    out: list[Step] = []
    s = Steps(out.append)
    s.add(text)
    s.end()
    return out

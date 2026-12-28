"""Takes a command line apart the way PowerShell, cmd and bash do it, as far as that is needed to know which programs it starts, with what, and where
the output goes. Nothing is run and nothing is looked up. What it is not sure about it does not guess: it raises Unclear, and that counts as dangerous.
"""
import re

SHELLS = ("powershell", "cmd", "bash")
ESCAPE = dict(powershell="`", cmd="^", bash="\\")
CLOSE = {"(": ")", "{": "}"}


class Unclear(Exception):
    """Why it cannot be told what this line does, in plain words."""


class Word:
    """One word of a command. text: without its quotes. moving: a variable or another command decides about part of it. quoted: it began with a quote."""

    def __init__(self):
        self.text, self.moving, self.quoted, self.bare = "", False, False, ""

    def add(self, x, bare=False):
        self.text += x
        self.bare += x if bare else "\0" * len(x)       # what counts as a pattern or a brace, and what is only a letter

    def __repr__(self):
        return repr(self.text) + "~" * self.moving


def word(text, moving=False):
    w = Word()
    w.add(text, True)
    w.moving = moving
    return w


class Command:
    """words, where its output goes, and what is run inside it first: $(...), (...), {...}. then: what stands between it and the next one."""

    def __init__(self):
        self.words, self.into, self.inner, self.fed, self.called, self.then = [], [], [], [], False, ""

    def __bool__(self):
        return bool(self.words or self.into or self.inner)


def closing(text, at, shell):
    """Where the bracket that opens at this place is closed. Brackets in quotes do not count."""
    stack, i = [CLOSE[text[at]]], at + 1
    while i < len(text):
        c = text[i]
        if c == ESCAPE[shell]:
            i += 1
        elif c == "'" and shell != "cmd":
            i = text.find("'", i + 1)
            if i < 0:
                break
        elif c == '"':
            i += 1
            while i < len(text) and text[i] != '"':
                if text[i] == ESCAPE[shell] and shell != "cmd":
                    i += 1
                elif text[i] == "$" and text[i + 1:i + 2] == "(" and shell != "cmd":
                    i = closing(text, i + 1, shell)
                i += 1
            if i >= len(text):
                break
        elif c in CLOSE:
            stack.append(CLOSE[c])
        elif c in ")}":
            if c != stack.pop():
                break
            if not stack:
                return i
        if len(stack) > 40:
            break
        i += 1
    raise Unclear("a bracket or a quote in it is never closed")


class Reader:
    def __init__(self, text, shell):
        self.text, self.shell, self.i = text, shell, 0
        self.out, self.now, self.word, self.goes = [], Command(), None, ""

    def put(self, x, bare=False, quoted=False):
        if self.word is None:
            self.word = Word()
            self.word.quoted = quoted
        self.word.add(x, bare)
        return self.word

    def end(self):
        """The word is over."""
        w, self.word = self.word, None
        if w is None:
            return
        if self.goes:
            self.now.into.append((self.goes, w))
            self.goes = ""
        else:
            self.now.words.append(w)

    def next(self, by):
        """The command is over."""
        self.end()
        if self.goes:
            raise Unclear("it sends its output somewhere and does not say where")
        if self.now:
            self.now.then = by
            self.out.append(self.now)
        elif by in ("|", "&&", "||") or self.out and self.out[-1].then == "|":
            raise Unclear("a part of it is missing beside a sign")
        self.now = Command()

    def inside(self, inner, shows, bare=False):
        self.now.inner.append(inner)
        self.put(shows, bare).moving = True

    def dollar(self):
        """A variable, or the output of another command."""
        t, i, shell = self.text, self.i, self.shell
        if t.startswith("$((", i) and shell == "bash" and (end := t.find("))", i)) > 0 and not re.search(r"\$\(|`", t[i + 3:end]):
            self.put("$(())").moving = True
            self.i = end + 2
        elif t.startswith("$(", i):
            end = closing(t, i + 1, shell)
            self.inside(t[i + 2:end], "$()")
            self.i = end + 1
        elif t.startswith("${", i):
            end = closing(t, i + 1, shell)
            if re.search(r"\$\(|`", t[i + 2:end]):
                raise Unclear("a command is hidden inside a variable")
            self.put(t[i:end + 1]).moving = True
            self.i = end + 1
        else:
            m = re.compile(r"\$(?:(?:env|global|script|local|using|private):\w+|[A-Za-z_]\w*|[0-9?$#@*!^-])" if shell == "powershell" else r"\$(?:[A-Za-z_]\w*|[0-9?$#@*!-])").match(t, i)
            self.put(m[0] if m else "$").moving = bool(m) or bool(self.word and self.word.moving)
            self.i += len(m[0]) if m else 1

    def percent(self):
        m = re.compile(r"%%?~?[A-Za-z](?!\w*%)|%[^%\s]+%|![^!\s]+!").match(self.text, self.i)
        self.put(m[0] if m else self.text[self.i], not m).moving |= bool(m)
        self.i += len(m[0]) if m else 1

    def ticks(self):
        """`...` in bash is the output of another command."""
        end = self.i + 1
        while end < len(self.text) and self.text[end] != "`":
            end += 1 + (self.text[end] == "\\")
        if end >= len(self.text):
            raise Unclear("a backtick in it is never closed")
        self.inside(self.text[self.i + 1:end].replace("\\`", "`"), "$()")
        self.i = end + 1

    def single(self):
        t, out, i = self.text, "", self.i + 1
        while True:
            end = t.find("'", i)
            if end < 0:
                raise Unclear("a quote in it is never closed")
            out += t[i:end]
            if self.shell == "powershell" and t[end + 1:end + 2] == "'":
                out, i = out + "'", end + 2
                continue
            self.put(out, quoted=True)
            self.i = end + 1
            return

    def double(self):
        t, shell = self.text, self.shell
        self.put("", quoted=True)
        self.i += 1
        while self.i < len(t):
            c, after = t[self.i], t[self.i + 1:self.i + 2]
            if c == '"':
                if shell != "bash" and after == '"':            # two of them are one that belongs to the text
                    self.put('"')
                    self.i += 2
                    continue
                self.i += 1
                return
            if c == "\\" and shell == "bash" or c == "`" and shell == "powershell":
                self.put(after if shell == "powershell" or after in '$`"\\' else "" if after == "\n" else c + after)
                self.i += 2
            elif c == "$" and shell != "cmd":
                self.dollar()
            elif c == "`" and shell == "bash":
                self.ticks()
            elif c in "%!" and shell == "cmd":
                self.percent()
            elif c == "!" and shell == "bash" and re.match(r"[\w!?$*^-]", after):
                raise Unclear("it repeats something from the history, and I cannot see what")
            else:
                self.put(c)
                self.i += 1
        raise Unclear("a quote in it is never closed")

    def redirect(self):
        """> file, 2>&1, < file. Gives False if there is none here."""
        t, bash = self.text, self.shell == "bash"
        m = re.compile(r"&>>?|<<<|<<-?|<>|>>|>\||>&|>|<&|<").match(t, self.i)
        if not m or m[0][0] == "&" and not bash:
            return False
        how, after = m[0], t[m.end():m.end() + 1]
        if how in ("<<", "<<-"):
            raise Unclear("the text that belongs to it comes in further lines")
        if bash and how in "<>" and after == "(":               # <(...) is a file that another command writes
            end = closing(t, m.end(), self.shell)
            self.now.fed.append(t[m.end() + 1:end])
            self.inside(t[m.end() + 1:end], "<()")
            self.i = end + 1
            return True
        if self.word and re.fullmatch(r"\d|\*", self.word.bare):       # 2> and *>
            self.word = None
        self.end()
        self.i = m.end()
        if how in (">&", "<&") or how in (">", ">>") and after == "&":
            if to := re.compile(r"&?\s*(?:\d+|-)(?!\w)").match(t, self.i):
                self.i = to.end()
                return True
            how = ">"
        self.goes = {"&>": ">", ">|": ">", ">&": ">", "&>>": ">>", "<>": ">"}.get(how, how)
        return True

    def read(self):
        t, shell = self.text, self.shell
        ps, cmd, bash = (shell == x for x in SHELLS)
        while self.i < len(t):
            c, after = t[self.i], t[self.i + 1:self.i + 2]
            if c == ESCAPE[shell]:
                if not after:
                    raise Unclear("the line is not finished: it goes on in the next one")
                if after != "\n":
                    self.put(after)
                self.i += 2
            elif c == "\n":
                self.next("\n")
                self.i += 1
            elif c.isspace() or cmd and (c in ",;" or c == "=" and self.word is None and not self.now.words):       # cmd takes a comma for a space
                self.end()
                self.i += 1
            elif c == "#" and self.word is None and not cmd:
                self.i = t.find("\n", self.i) if "\n" in t[self.i:] else len(t)
            elif c == "'" and not cmd:
                self.single()
            elif c == '"':
                if ps and self.word and self.word.text == "@":
                    raise Unclear("the text that belongs to it comes in further lines")
                self.double()
            elif c == "$" and not cmd:
                if bash and after == "'":
                    raise Unclear("a part of it is written in a code instead of plain letters")
                self.dollar()
            elif c == "`":                                      # only bash comes here with it
                self.ticks() if bash else self.put(c)
                self.i += not bash
            elif c in "%!" and cmd:
                self.percent()
            elif c == "!" and bash and self.word is None and re.match(r"[\w!?$*^-]", after):
                raise Unclear("it repeats something from the history, and I cannot see what")
            elif c in "<>" or c == "&" and after == ">" and bash:
                if not self.redirect():
                    self.put(c)
                    self.i += 1
            elif c in "&|":
                if ps and c == "&" and after != "&" and not self.now.words and self.word is None:
                    self.now.called = True                      # & "a program"
                    self.i += 1
                    continue
                two = after == c or bash and c == "|" and after == "&"
                self.next("|" if c == "|" and after != "|" else c + c if two else "&")
                self.i += 1 + two
            elif c == ";":
                if after == ";":
                    raise Unclear("it has a structure that I cannot follow")
                self.next(";")
                self.i += 1
            elif c == "(" and ps and self.word and not self.now.words and not self.word.quoted and re.fullmatch(r"[A-Za-z][\w-]*", self.word.text):
                self.end()                                      # iex(...) is iex with something behind it
            elif c == "(" and cmd and self.word is None and self.now.words and self.now.words[0].text.casefold().lstrip("@") in ("if", "for", "else"):
                end = closing(t, self.i, shell)
                if self.now.words[-1].text.casefold() == "in":
                    self.put(t[self.i:end + 1])                 # the list that a loop goes through
                else:
                    self.inside(t[self.i + 1:end], "()")
                self.i = end + 1
            elif c == "(" and (ps or self.word is None and not self.now.words):
                end = closing(t, self.i, shell)
                self.inside(t[self.i + 1:end], "()")
                self.i = end + 1
            elif c == "(" and bash:
                raise Unclear("it makes a command of its own")
            elif c == "{" and ps:
                end = closing(t, self.i, shell)
                self.inside(t[self.i + 1:end], "{}")
                self.i = end + 1
            elif c in ")}" and not cmd and not (c == "}" and bash):
                raise Unclear("a bracket in it is closed that was never opened")
            else:
                self.put(c, True)
                self.i += 1
        self.next("")
        if self.out and self.out[-1].then in ("|", "&&", "||"):
            raise Unclear("the line is not finished: it goes on in the next one")
        return self.out


def split(text, shell):
    """The commands in it, one after the other."""
    return Reader(text, shell).read()


def braces(w):
    """bash makes "x a" and "x b" out of x{a,b}, also of the name of a program."""
    m = re.search(r"\{([^{}\0]*,[^{}\0]*)\}", w.bare)
    if not m:
        return [w]
    out = []
    for x in m[1].split(","):
        one = word(w.text[:m.start()] + x + w.text[m.end():], w.moving)
        out += braces(one) if len(out) < 40 else []
    return [x for x in out if x.text]

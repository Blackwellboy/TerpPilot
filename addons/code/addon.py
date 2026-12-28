"""Names, marks and single lines of code by voice: "camel case user name", "x equals open bracket one comma two close bracket".

What was said becomes code in spoken.py, by rules and without a model. It is typed where the cursor is, with TerpPilot's own step, so in a terminal the user sees the line and says yes first.
More than one line is pasted, after a yes: the key that TerpPilot types a new line with, shift+enter, runs the line in a Python file in VS Code. clipboard.py is the one of the add-on snippets.
"""
import re
import time

from . import clipboard, spoken

CASE = r"(?:camel|lower camel|upper camel|pascal|snake|screaming snake|screaming|upper snake|kebab|constant|title|dot|path|flat)"
OPENING = r"^(?:(?:hey|ok|okay|terp|please|now|and|um|uh|just|can you|could you)[ ,]+)*"
CUE = re.compile(OPENING + rf"(?:(?:type|write|insert|dictate)(?: in| out)? )?(?P<say>{CASE} case[ ,:]+(?P<rest>.+))$")
LINE = re.compile(OPENING + r"(?P<cue>(?:type|write|dictate)(?: in| out)? code|code)[ ,:]+(?P<say>.+)$")
WISH = re.compile(OPENING + rf"(?:how (?:would|do|should|can) (?:you|i|we) (?:write|spell|type|say|put)|what(?:'s| is| would be)) (?P<say>.+) in (?P<case>{CASE}) case$")
# He talks about it, or means something that stands there already: that is for the planner
CHAT = re.compile(r"^(?:is|was|are|were|or|and|vs|versus|to|than|a|an|for(?! each)|in|on|of|at|by|as|if|when|because|with|but|not|isn't|aren't|looks?|sucks?|works?|means?|makes?|sounds?|seems?|would|should|could|can|can't|will|won't|does|doesn't|has|have|everything|all|everywhere|always|only|names?|naming|variables?|"
                  r"conventions?|style|closed|dismissed|sensitive|convert(?:er|ers|ing)|explained|meaning|(?:current |selected )?selection|selected|every|each|any|please|here|rules?|instead|again|everybody|people|function names?|class names?|file names?|one|it's|its)\b")
TALK = re.compile(r"\b(?:the|this|that|these|those|it|my|your|our|them|please|instead|you|me|i'm|we|(?<!greater )(?<!less )than)\b|"
                  r"\b(?:and|then) (?:then |also )?(?:press|hit|save|run|open|close (?:the|this|it)|send|go|click|copy|paste|delete|type|write|scroll|switch|tell|show|undo|make|put|commit|stop|new)\b|\b(?:in|into|on) (?:a|line|every|all|python|javascript|typescript|java|go|rust|sql)\b|\bhere$|\bpress enter\b|\?$|"
                  r"\band (?:then )?(?:tab|call|explain|look|search|find|replace|rename|add (?:a|an|some))\b|\b(?:hit enter|no wait|scratch that|undo that|never mind|everywhere|only|are weird|stop|wait|enter|hold on)$")            # "stop" at the end is far more often meant for TerpPilot than for the name
# "Title case dismissed", "path case study": these are words of every day too
CASES = re.compile(r"(?:title|path|dot|flat|constant) case[ ,:]+(?:law|laws|study|studies|load|loads|backlog|went|agreed|settled|pending|files?|(?:first |last |next )?(?:paragraph|sentence|line))\b")
# "Write code with less than ten lines": code he wants thought up. "with open open paren" and "for x in" begin code
WANTED = re.compile(r"(?:using|where|to|so|which|whether|checking|comparing|like|with(?! open (?:open )?paren)|for(?! (?:each |open paren|const |let |var |int )|(?: \w+){1,3} (?:in|of)\b))\b")
# "Code quality equals speed": said without "type", these are about code
ABOUT = re.compile(r"(?:is|smells?|names?|words?|signing|review|reviews|quality|coverage|red|blue|camp|style|monkey|freeze)\b")
# "Codex equals five people": a number, true or none has to be the whole value, or a mark goes on behind it
WHOLE = re.compile(r"x (?:(?:double |plus |minus )?equals|is equal to) (?:(?:\d[\d.,]*|true|false|none|null|and|point|hundred|thousand|million|" + "|".join([*spoken.ONES, *spoken.TENS]) + r")\b ?)+(?P<next>\w+)?")
GOES = set("plus minus times divided dash star slash percent modulo comma semicolon semi colon close dot point double triple greater less equals not and or if else is for in new newline caret pipe question space".split())
CODEX = re.compile(OPENING + r"(?:type )?code(?=x (?:(?:double |plus |minus )?equals|is equal to) (?:\d|(?:open|string|quote|true|false|none|null|new|" + "|".join([*spoken.ONES, *spoken.TENS]) + r")\b))")
SIGNS = re.compile(r"(?!^)\b(?:equals|(?:open|close|left|right) (?:paren|bracket|brace|curly|square|angle|parenthes[ie]s)\w*|semi ?colon|under ?score|dunder|end string|fat arrow|dash dash|(?:greater|less) than|not equal|back ?tick|plus plus|(?:camel|pascal|snake|kebab) case)\b")
SHELL_BOX = re.compile(r"\bterminal\b|powershell|\bpwsh\b|command prompt", re.I)
BOTTOM = re.compile(r"[ ,.!]+(?:please|thanks|thank you|terp)?[ ,.!]*$")
MOST = 2000


class Addon:
    DO, WHOLE = {"code"}, True                  # WHOLE: "now" and "please" can be part of a name, and a text keeps its capitals
    PROMPT = """
    Code he dictates: names, symbols, one line. "say" is his own words, unchanged: names of marks are turned into marks here, never by you.
    {"do":"code","act":"type","say":"if user dot is active colon","lang":"python"}   types it where the cursor is. "lang" only if he names it, else the file in the title says it
    {"do":"code","act":"type","say":"user name","case":"camel"}   one name. "case": camel, pascal, snake, kebab, constant, dot, path, flat or title
    {"do":"code","act":"say","say":"user name","case":"snake"}   only tells him how it is written, for "how would you write"
    Not for ordinary text, for code you have to think up, or for changing what stands there already. End with done and no expect.
    """

    def __init__(self, host):
        self.host, self.wait = host, 1.5

    def serve(self, step, window):
        act, said = str(step.get("act") or "type"), str(step.get("say") or step.get("text") or "")
        if act not in ("type", "say"):
            raise RuntimeError(f"code cannot {act[:30]}")
        if len(said) > MOST:
            raise RuntimeError("that is too much for one go. Say it line by line")
        lang = spoken.language(step.get("lang"), "" if self.terminal(window) else getattr(window, "title", ""))
        if self.terminal(window) and not step.get("lang"):
            lang = "shell"
        try:
            code = spoken.convert(said, lang, step.get("case") or "")
        except ValueError as e:
            raise RuntimeError(str(e))
        if not code:
            raise RuntimeError("I did not hear what to write")
        return f"That is {code}" if act == "say" else self.type(code, window)

    @staticmethod
    def inside(window):
        """Is the cursor in the terminal of an editor? Its box says so. "terminal.py, Editor Group 1" is a file."""
        ask, rows = getattr(window, "cursor", None), getattr(window, "rows", None) or {}
        try:
            box = str(((ask() if callable(ask) else next((r for r in rows.values() if r.get("focused")), None)) or {}).get("label") or "")
        except Exception:                       # a window that cannot say it right now
            return False
        return bool(SHELL_BOX.search(box) and not spoken.FILE.match(box) and not re.match(r"[^\s,]+\.[a-z]\w{0,9}\b", box, re.I))

    def terminal(self, window):
        return bool(window and (getattr(window, "term", None) or self.inside(window) or re.search(r"(?i)windowsterminal|wezterm|alacritty|putty|mintty", str(getattr(window, "app", "") or ""))))

    def type(self, code, window):
        if window is None:
            raise RuntimeError("there is no window to type in")
        if "\n" in code and not self.terminal(window):
            return self.paste(code, window)
        before = self.count(code, window)
        step = dict(do="type", text=code)
        if "\n" in code:                        # a new line is the Enter key: it sends a message, and runs a command in the terminal of an editor, which looks like the rest of it
            step["careful"] = True
        self.host.step(step, window)            # asks where it has to, and raises when he says no or nothing was typed
        name = code if len(code) <= 60 and "\n" not in code else "the code"
        for wait in (0, .08, .2):
            time.sleep(wait)
            if before is not None and (now := self.count(code, window)) is not None and now > before:
                return f"Typed {name}"
        return f"Sent {name}, but I cannot see it in this window. Have a look before you go on"           # many editors do not tell what is in them. No error: then it would be typed a second time

    def paste(self, code, window):
        """More than one line. The clipboard is his again as soon as the window has taken it."""
        title, had = window.title, self.count(code, window)
        if not self.host.approve(f"Paste {len(code.split(chr(10)))} lines of code where the cursor is", code):
            return "Left as it was."
        window.read()
        if window.title != title or self.terminal(window):
            raise RuntimeError("something else is in front of the cursor now than when I asked, so I wrote nothing")
        with clipboard.Lent(code, (getattr(window, "at", None) or {}).get("window_id")) as lent:
            lent.press(lambda: self.host.step(dict(do="key", keys="ctrl+v"), window))
            end = time.monotonic() + self.wait
            while not lent.seen and time.monotonic() < end:
                time.sleep(.05)
                lent.seen = had is not None and (self.count(code, window) or 0) > had
        gone = " What you had copied before is gone, because another program was holding the clipboard." * lent.lost
        if lent.late:
            return f"I pasted the code, but the window has not taken it yet. What you had copied before comes back as soon as it has, or in {lent.TAKES} seconds. Have a look before you go on"
        return ("Typed the code" if lent.seen else "Pasted the code, but I cannot see it in this window. Have a look before you go on") + "." * bool(gone) + gone

    def count(self, code, window):
        """How often it stands in the window, without the spaces: editors move those by themselves. Nothing when the window cannot be read."""
        bare = "".join(code.split())
        try:
            return "".join(str(window.read().text).split()).count(bare) if bare else None      # only a new line: nothing to look for
        except Exception:                       # TerpPilot's own Stop is no RuntimeError. Raised after the typing it would look as if nothing was typed, and it would be typed twice
            return None

    def quick(self, text, window):
        if len(text) > 400 or not re.search(r"(?i)cased?\b|\bcode", text):
            return None
        said = " ".join(text.split())
        for wrong, right in spoken.MISHEARD[:7]:
            said = wrong.sub(right, said)
        said = BOTTOM.sub("", said)
        low = said.casefold().replace("’", "'")
        if len(low) != len(said):               # a letter that is two when it is small: then the places do not fit
            return None
        cut = lambda m: said[m.start("say"):m.end("say")]
        if m := WISH.match(low.rstrip("?")):
            return None if CHAT.match(m["say"]) and not re.match("is|has|can", m["say"]) or re.match(r"(?:wrong|used|better|best|allowed|written|common|different|possible|spaces|acronyms|abbreviations|numbers|ids)$", m["say"]) or TALK.search(m["say"]) else dict(do="code", act="say", say=cut(m), case=m["case"])
        if m := CUE.match(low):
            rest = m["rest"]
            return None if CHAT.match(rest) or CASES.match(m["say"]) or TALK.search(rest) or not re.match(r"\w", rest) else self.step(said[m.start("say"):])
        if m := CODEX.match(low):          # TerpPilot's ears make "Codex" of "code x"
            value = WHOLE.match(low, m.end())
            return None if TALK.search(low[m.end() + 2:]) or value and value["next"] and value["next"] not in GOES or re.search(r"equals new (?!.*\b(?:paren|parens|brace|bracket)\b)", low) else self.step(said[m.end():])
        if m := LINE.match(low):
            if (WANTED if m["cue"] != "code" else ABOUT).match(m["say"]):
                return None
            return self.step(cut(m)) if (SIGNS.search(m["say"]) or CUE.match(m["say"])) and not TALK.search(m["say"]) else None
        return None

    def step(self, said):
        return dict(do="code", act="type", say=said, more=True)          # more: he may not be through. A line of code has no clear end

    def told(self, step):
        return "Showed how it is written" if step.get("act") == "say" else "Sent code to the cursor"

    def close(self):
        clipboard.close()                       # what is still borrowed goes back now

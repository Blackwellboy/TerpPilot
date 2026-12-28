"""How big TerpPilot itself is, and how clearly it stands out: "make your text bigger", "make the bar 150 percent", "normal size again", "stronger contrast on the bar".

Only its own words are meant: the bar, its panel, and what it writes over the screen. "Make the text bigger" is the page he reads, and "make everything bigger" is Windows.
So each of these sentences names the bar or TerpPilot, but for "normal size again" shortly after he had it changed here. The choice itself belongs to access.py and is
the one on the settings page. No model is asked for any of it.
"""
import re
import time

import access
import reflex
import undo
import words
from pc import Trouble

SIZES = access.CHOICES["size"]
AFTER = 600             # seconds in which "normal size again" still means what was changed here
NAME = r"(?:terp|terp ?pilot|yourself)"
BAR = r"(?:(?:the|your|this|terp(?: ?pilot)?'?s|the terp(?: ?pilot)?|the talk) (?:little |talk )?bar)"
TEXT = r"(?:text|words|letters|writing|font|print|type)(?: size)?"
MINE = rf"(?:(?:your|terp(?: ?pilot)?'?s|the bar's|your bar's) {TEXT}(?: (?:on|in) (?:the|your) bar| on (?:the|my) screen)?|the {TEXT} (?:on|in|of) {BAR}|{BAR}|{NAME})"
MORE, LESS = r"(?:bigger|larger|big|large)", r"(?:smaller|small)"
BIT = r"(?:(?:a (?:little |tiny )?bit|a little|a lot|much|even|slightly|some) )?"
MOST = r"(?:(?:as (?:big|large) as (?:possible|you can|it goes|it gets|it can be))|(?:the )?(?:biggest|largest)(?: size)?|huge)"
USUAL = r"(?:(?:the |its |your )?(?:normal|usual|regular|standard|original|default|old)(?: size)?)"
AGAIN = r"(?: again)?"
STEP = [(re.compile(f"(?:{p}){AGAIN}"), way) for p, way in (
    (rf"make {MINE} {BIT}{MORE}|(?:enlarge|grow) {MINE}|(?:increase|raise) (?:the size of {MINE}|{MINE} size)|increase {MINE}|{MINE} (?:is|are) (?:too|very|so|way too|much too) (?:small|tiny|little)", "bigger"),
    (rf"make {MINE} {BIT}{LESS}|shrink {MINE}|(?:decrease|reduce|lower) (?:the size of {MINE}|{MINE} size)|{MINE} (?:is|are) (?:too|way too|much too) (?:big|large|huge)", "smaller"),
    (rf"make {MINE} {MOST}", "most"),
    (rf"(?:make|put|set|turn|bring) {MINE} (?:back )?(?:to )?{USUAL}|(?:back to )?{USUAL} (?:for|on|of) {MINE}|(?:reset|restore) (?:the size of )?{MINE}(?: size)?|{MINE} back to {USUAL}", "normal"))]
EXACT = re.compile(rf"(?:make|put|set|turn|zoom|scale) (?:the size of )?{MINE}(?: size)? (?:to |at )?(\d{{2,3}}) ?(?:%|percent)(?: (?:big|size))?{AGAIN}")
HUNDRED = re.compile(r"\b([12]) hundred(?:(?: and)? (\d\d))?\b")
TWICE = re.compile(rf"(?:make {MINE} (?:twice as (?:big|large)|double(?: the)? size)|double (?:the size of )?{MINE}(?: size)?)")
BARE = re.compile(rf"(?:(?:go |put it )?back to )?(?:the )?(?:normal|usual) size{AGAIN}")
SHOWS = r"(?:on|for|in|of|to)"
STRONG = re.compile(rf"(?:(?:turn on |switch on |use |give me |i want |i need )?(?:a )?(?:strong|stronger|high|higher|more|better|extra) contrast {SHOWS} {MINE}|give {MINE} (?:a )?(?:strong|stronger|high|higher|more|better) contrast|"
                    rf"(?:make|turn|set) (?:the )?contrast {SHOWS} {MINE} (?:to )?(?:strong|stronger|high|higher|better|up)|(?:increase|raise|turn up) (?:the )?contrast {SHOWS} {MINE}){AGAIN}")
WEAK = re.compile(rf"(?:(?:turn off |switch off )(?:the )?(?:strong|high|extra) contrast {SHOWS} {MINE}|(?:use |back to |go back to )?(?:the )?(?:usual|normal|less|lower|weaker|regular) contrast {SHOWS} {MINE}|"
                  rf"(?:make|turn|set) (?:the )?contrast {SHOWS} {MINE} (?:back )?(?:to )?(?:usual|normal|lower|weaker|down)|(?:decrease|reduce|lower|turn down) (?:the )?contrast {SHOWS} {MINE}){AGAIN}")
ASKS = re.compile(rf"(?:how (?:big|large) (?:is|are)|what size (?:is|are)) {MINE}(?: now)?")
NAMES = re.compile(r"\b(?:your|terp|bar|size)")         # one of these is in everything that is understood here. The rules themselves are long, and most talk needs none of them
ABOUT = re.compile(r"(?i)\b(?:your|the bar|terp ?\w*)\b.*\b(?:text|letters?|words|bar|size|contrast|read|see)\b|\b(?:bar|size|contrast)\b.*\b(?:your|terp ?\w*)\b")


class Barsize:
    DO, PROMPT = {"barsize"}, ""        # no words for the planner: around() has them for a request that sounds like it

    def __init__(self, host):
        self.host, self.changed, self.outcome = host, -1e9, ""

    def quick(self, text, window):
        t = reflex.plain(text)
        if len(t) > 150 or not NAMES.search(t):
            return None
        if m := EXACT.fullmatch(HUNDRED.sub(lambda m: str(100 * int(m[1]) + int(m[2] or 0)), " ".join(words.numbers(t)))):
            return dict(do="barsize", size=int(m[1])) if SIZES[0] <= int(m[1]) <= SIZES[-1] else None
        if TWICE.fullmatch(t):
            return dict(do="barsize", size=200)
        for rule, way in STEP:
            if rule.fullmatch(t):
                return dict(do="barsize", size=way, more=True)         # more: he may go on, "so that more fits in"
        for rule, way in ((STRONG, "strong"), (WEAK, "usual")):
            if rule.fullmatch(t):
                return dict(do="barsize", contrast=way)
        if ASKS.fullmatch(t):
            return dict(do="barsize", act="tell")
        if BARE.fullmatch(t) and time.monotonic() - self.changed < AFTER and access.wants["size"] != 100:
            return dict(do="barsize", size="normal")
        return None

    def around(self):
        if not ABOUT.search(getattr(self.host, "said", "") or ""):
            return ""
        return ('If he means the size or contrast of TerpPilot itself (its bar, its panel, what it writes on the screen), not of the page or of Windows: '
                f'{{"do":"barsize","size":"bigger"}} (or "smaller", "normal", {", ".join(map(str, SIZES))}) or {{"do":"barsize","contrast":"strong"}} (or "usual").')

    def serve(self, step, window=None):
        self.outcome = self.do(step)
        return self.outcome if step.get("act") == "tell" else None

    def do(self, step):
        now = access.wants["size"]
        if step.get("act") == "tell":
            return f"My bar and my text are at {now} percent{', with strong contrast' if access.wants['contrast'] == 'strong' else ''}."
        if want := step.get("contrast"):
            if want not in access.CHOICES["contrast"]:
                raise Trouble('contrast can be "usual" or "strong"')
            if want == access.wants["contrast"]:
                return f"My contrast is {want} already."
            self.keep("contrast", want)
            return "My contrast is strong now." if want == "strong" else "My contrast is as usual again."
        to = self.size(step.get("size"), now)
        if to == now:
            return {SIZES[0]: "I am at the normal size, and it goes no smaller.", SIZES[-1]: f"I am at {now} percent, and it goes no bigger."}.get(now, f"I am at {now} percent already.")
        self.keep("size", to)
        self.changed = time.monotonic()
        return "I am back to the normal size." if to == 100 else f"My bar and my text are set to {to} percent."

    @staticmethod
    def size(want, now):
        """One of the four, or an error for whoever wrote something else."""
        if want in ("bigger", "smaller"):
            i = SIZES.index(now) + (1 if want == "bigger" else -1)
            return SIZES[max(0, min(len(SIZES) - 1, i))]
        want = {"most": SIZES[-1], "normal": 100}.get(want, want)
        try:
            return min(SIZES, key=lambda x: abs(x - float(want)))
        except (TypeError, ValueError):
            raise Trouble(f'size can be "bigger", "smaller", "normal" or one of {", ".join(map(str, SIZES))}')

    def keep(self, what, to):
        """The same way in as the settings page: checked, kept, and told to every window."""
        was, read, write = access.wants[what], lambda: access.wants[what], lambda x: self.host.push(t="limit", what=what, to=x)
        write(to)
        if read() != to:
            raise Trouble("I could not change that setting")
        undo.setting(self.host, "setting", f"my {what}", was, read, write)

    def told(self, step):
        return "Changed how I look" if step.get("act") != "tell" else "Told you my size"

    def stop(self):
        pass

    close = stop

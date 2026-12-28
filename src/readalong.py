"""Being read to: which words mean the next paragraph, that sentence again or a slower voice, and where in the text that is.

Only words and places are here, nothing of Windows and no voice, so all of it can be tried on any PC. listen.py does the reading. Every rule has to match
all he said: "read the next paragraph" is an order, "I read the next paragraph" is talk.
"""
import re

import words

SOON = 120                  # seconds after a reading in which "next paragraph" still goes on from there, and not from the cursor
LONG = 900                  # and in which "go on" and "read that again" mean the reading
SPEED, LOUD = (50, 300), (20, 250)          # percent, from the slowest to the fastest and from the softest to the loudest
WAYS = {f"{way} {unit}" for way in ("next", "previous", "this", "last") for unit in ("paragraph", "sentence")} | {"again", "again paragraph"}

UNIT = r"(paragraph|sentence)"
TAIL = r"(?: (?:out loud|aloud|out|to me|for me))*"
READ = r"read(?: me)?(?: out)?(?: loud)?"
MARK = r"(?:selected|marked|highlighted)"
MARKED = re.compile(rf"{READ}(?: out)? (?:(?:only |just )?(?:what|the (?:text|part|bit)|the (?:text|part|bit) that|everything)(?: is|'s| i| i have| i've| i just)? {MARK}|(?:the|my|this) selection|(?:the|this|that|my) {MARK} (?:text|part|bit|words?|lines?|sentences?|paragraphs?)){TAIL}")
HERE = re.compile(rf"(?:{READ}|start reading|begin reading)(?: on)?(?: from)? (?:here|(?:the|my) cursor|this point|where (?:i am|i clicked|(?:the|my) cursor is))(?: on(?:wards?)?)?{TAIL}")
STEP = re.compile(rf"{READ} (?:the |that )?(next|previous|last) {UNIT}{TAIL}")
THIS = re.compile(rf"{READ} (?:this|the current) {UNIT}{TAIL}")
BARE = re.compile(rf"(?:(?:go |skip |jump )?(?:on |back |ahead )?to )?(?:the )?(next|previous) {UNIT}|(?:go |jump |skip )?back (?:a|one) {UNIT}|skip (?:this |that |the |a |one ){UNIT}")       # only while it reads, or just did
AGAIN = re.compile(rf"(?:{READ}|go over) (?:that|it|this)(?: (?:last )?(part|bit|{UNIT}))? (?:again|once more|one more time){TAIL}|repeat (?:that|this|the)(?: last)? (part|bit|{UNIT}){TAIL}")
SAY = re.compile(r"(?:say|repeat) (?:that|it)(?: (?:again|once more))?|(?:once more|one more time)|what was that")         # only while it reads
OVER = re.compile(rf"(?:{READ}|start)(?: reading)?(?: (?:it|this|that))?(?: again| over)? from the (?:very )?(?:start|beginning|top){TAIL}")
ON = re.compile(r"(?:go on|continue|carry on|keep going|resume|unpause)(?: (?:from )?where (?:you|we) (?:left off|stopped|were))?")
LEFT = re.compile(r"how (?:much|long|far)(?: (?:more|longer))?(?: of (?:it|this|that))? (?:is|'s|do we have|is there)(?: still)?(?: there)? (?:left|to go)(?: to read| of (?:it|this|that|the (?:page|article|text)))?|how (?:much|long)(?:'s| is) left|"
                  r"how (?:much|many) (?:more|(?:more )?(?:paragraphs|sentences|minutes)(?: are)?)(?: is| are)?(?: there)?(?: left| to go)|how far (?:are we|are you|along are (?:we|you)|in are (?:we|you))")

# ---- how it talks ------------------------------------------------------------
BIT = r"(?:a (?:little bit|tiny bit|little|bit|touch)|slightly)"
MUCH = r"(?:much|way|a lot|a whole lot|far)"
HOW = rf"(?:(?P<bit>{BIT}) |(?P<much>{MUCH}) |even |still )?"
FAST = {"faster": "faster", "quicker": "faster", "more quickly": "faster", "slower": "slower", "slowly": "slower", "more slowly": "slower"}
LOUDER = {"louder": "louder", "more loudly": "louder", "quieter": "quieter", "quietly": "quieter", "more quietly": "quieter", "softer": "quieter", "softly": "quieter", "more softly": "quieter"}
WAY = "|".join(sorted([*FAST, *LOUDER], key=len, reverse=True))
STAYS = r"(?: (?:from now on|to me|than that|again))*"
TALK = r"(?:speak|talk|read)"
VOICE = re.compile(rf"(?:{TALK}(?: to me| it| this)?|say (?:it|things)|make your voice|(?:i want|i need) you to {TALK}) {HOW}(?P<way>{WAY})(?: (?P<bit2>{BIT}))?{STAYS}")
TURN = re.compile(rf"(?P<up>speak up|(?:raise|turn up) your voice|turn your voice up)(?: (?P<bit>{BIT}))?|(?P<down>(?:lower|turn down) your voice|turn your voice down)(?: (?P<bit2>{BIT}))?|"
                  r"(?P<slow>slow (?:down your voice|your voice down))|(?P<fast>speed (?:up your voice|your voice up))")
TOO = re.compile(rf"(?:you(?:'re| are)? (?:speak|talk|read|speaking|talking|reading)|your voice is|that voice is) (?:(?P<bit>{BIT}) |(?P<much>{MUCH}) )?too (?P<way>fast|slow|loud|quiet|soft)(?: for me)?")
USUAL = r"(?: (?:at|with|in))?(?: (?:your|a|the))? (?:normal|usual|regular)(?: (?:talking|speaking|reading))?"
OF = r"(?:speed|pace|volume|loudness|voice)"
NORMAL = re.compile(rf"{TALK}{USUAL}(?: (?P<of>{OF}))?{STAYS}|(?:go )?back to your{USUAL} (?P<of2>{OF}){STAYS}|{TALK} (?:normally|like (?:before|normal|usual)){STAYS}")
TIMES = {"half": 50, "double": 200, "twice": 200}
EXACT = re.compile(rf"(?:{TALK}(?: at| with)?|set your (?P<of>speed|voice|volume|(?:speaking|talking|reading) speed) (?:to|at)) (?P<n>[a-z0-9 ]+?) percent(?: (?P<of2>speed|volume))?|{TALK} (?:at )?(?P<by>half|double)(?: the| your)? speed|{TALK} (?P<as>half|twice) as fast")
SHORT = re.compile(rf"{HOW}(?P<way>slower|faster|quicker)(?: (?P<bit2>{BIT}))?|(?P<slow>slow(?: it)? down)(?: (?P<bit3>{BIT}))?|(?P<fast>speed(?: it)? up)(?: (?P<bit4>{BIT}))?|(?P<normal>(?:at )?normal speed)")         # only while it reads: else it can be a video, or how it scrolls


def voice(text, reading=False):
    """How he wants to be talked to, as the fields of a step, or nothing: "a bit slower" gives dict(speed="slower", by="little")."""
    m = VOICE.fullmatch(text) or TURN.fullmatch(text) or TOO.fullmatch(text) or reading and SHORT.fullmatch(text)
    if m:
        g = m.groupdict()
        by = dict(by="little") if any(g.get(k) for k in ("bit", "bit2", "bit3", "bit4")) else dict(by="much") if g.get("much") else {}
        way = "louder" if g.get("up") else "quieter" if g.get("down") else "slower" if g.get("slow") else "faster" if g.get("fast") else "normal" if g.get("normal") else g["way"]
        if m.re is TOO:                         # what is too fast becomes slower
            way = dict(fast="slower", slow="faster", loud="quieter").get(way, "louder")
        return {**(dict(loud=LOUDER[way]) if way in LOUDER else dict(speed=FAST.get(way, way))), **by}
    if m := NORMAL.fullmatch(text):
        of = m["of"] or m["of2"] or "voice"
        return {**(dict(speed="normal") if of in ("speed", "pace", "voice") else {}), **(dict(loud="normal") if of in ("volume", "loudness", "voice") else {})}
    if m := EXACT.fullmatch(text):
        n = TIMES.get(m["by"] or m["as"]) or percent(m["n"])
        return dict([("loud" if "volume" in (m["of"], m["of2"]) else "speed", n)]) if n else None
    return None


def percent(text):
    """"80", "eighty", "a hundred and twenty"."""
    x = [t for t in words.numbers(text or "") if t not in ("a", "and")]
    if x[-2:-1] == ["hundred"] or x[-1:] == ["hundred"]:
        at = x.index("hundred")
        if at > 1 or not all(t.isdigit() for t in x[:at] + x[at + 1:]):
            return None
        return int(x[0] if at else 1) * 100 + int((x[at + 1:] or ["0"])[0])
    return int(x[0]) if len(x) == 1 and x[0].isdigit() else None


def level(now, want, by="", usual=100, ends=SPEED):
    """The new percentage, or None for the usual one. now: what it is; want: a direction, "normal" or a percentage of the usual."""
    if want == "normal":
        return None
    if want in ("faster", "slower", "louder", "quieter"):
        step = dict(little=1.1, much=1.5).get(by, 1.2)
        step = step if ends is SPEED else step ** 1.5           # a fifth more sound is hardly heard
        new = now * step if want in ("faster", "louder") else now / step
    else:
        try:
            new = usual * float(str(want).strip("% ")) / 100
        except ValueError:
            raise ValueError(f"{want!r} is no speed and no loudness") from None
        if not new > 0:                         # also what is no number at all
            raise ValueError(f"{want!r} is no speed and no loudness")
    if abs(new - usual) < 2.5:
        return None
    new = max(ends[0], min(ends[1], 5 * round(min(new, 1000) / 5)))
    return None if new == usual else new


def asks(text, reading=False, since=1e9, there=True):
    """The step for what he said about a reading, or nothing. since: how many seconds ago it last read something; there: is a window in front that could be read."""
    go = lambda **more: dict(do="listen", act="read", **more)
    if MARKED.fullmatch(text):
        return go(**{"from": "marked"}) if there else None
    if HERE.fullmatch(text):
        return go(**{"from": "here"}) if there else None
    if m := THIS.fullmatch(text):
        return go(to="this " + m[1])
    if (m := STEP.fullmatch(text)) and (there or since < LONG):
        if m[1] == "last" and m[2] == "paragraph":          # the one before, or that at the very end? Only sure right after a reading
            return go(to="previous paragraph") if reading or since < SOON else None
        return go(to=f"{m[1]} {m[2]}")
    if not reading and since > LONG:
        return None
    if m := AGAIN.fullmatch(text):
        unit = next((x for x in m.groups() if x in ("paragraph", "sentence")), None)
        return go(to=dict(paragraph="again paragraph", sentence="last sentence").get(unit, "again"))
    if OVER.fullmatch(text):
        return go(**{"from": "start"})
    if LEFT.fullmatch(text):
        return dict(do="listen", act="left", aloud=True)
    if (reading or since < SOON) and (m := BARE.fullmatch(text)):
        return go(to=f"{m[1]} {m[2]}" if m[1] else f"previous {m[3]}" if m[3] else f"next {m[4]}")
    if reading and SAY.fullmatch(text):
        return go(to="again")
    if reading and text == "pause":
        return dict(do="listen", act="stop")
    return None


def on_after(text):
    """Was that only about how it reads? Then it reads on by itself."""
    return bool(voice(text, True) or LEFT.fullmatch(text))


# ---- places in a text ----------------------------------------------------------
def units(book):
    """Where each paragraph begins. A heading belongs to what comes below it."""
    return [s for n, s in enumerate(book.starts) if not n or book.starts[n - 1] not in book.heads]


def holds(book, at):
    """The paragraph this sentence is in, as (its first sentence, the one after its last)."""
    marks = units(book)
    n = max((n for n, s in enumerate(marks) if s <= at), default=0)
    return marks[n], marks[n + 1] if n + 1 < len(marks) else len(book.rows)


def goto(book, way, going=False):
    """Where to read, as (first sentence, the one after the last). book.last is the sentence he heard last, and book.at the one that comes next: the same while that is only half said.
    going: it is reading the whole page, so it goes on from there. Nothing, if there is no such place."""
    last, half = max(0, min(book.last, len(book.rows) - 1)), book.at == book.last
    here = holds(book, last)
    if way == "again" and not going and book.span:
        spot = book.span
    elif way in ("again", "again paragraph", "this paragraph"):
        spot = here
    elif way == "next paragraph":
        spot = holds(book, here[1]) if here[1] < len(book.rows) else None
    elif way == "previous paragraph":
        spot = holds(book, here[0] - 1) if here[0] else None
    else:
        n = dict(next=last + 1, previous=last - 1, this=last, last=max(0, last - 1) if going and half else last)[way.split()[0]]
        spot = (n, n + 1) if 0 <= n < len(book.rows) else None
    return spot and (spot[0], len(book.rows) if going else spot[1])


def around(before, after, rows, sure=True):
    """A text with the cursor in it, as (its paragraphs, which one the cursor is in, how many letters of that one are in front of it).
    rows: makes paragraphs of raw text and may leave some out. sure: he put the cursor there, so that paragraph is never left out."""
    cut = re.split(r"[\r\n]", before)[-1]
    line = re.split(r"[\r\n]", after, maxsplit=1)
    para = " ".join((cut + line[0]).replace("\ufffc", " ").split())
    top = rows(before[:len(before) - len(cut)])
    if not sure:
        return top + rows(cut + after), len(top), 0
    return top + [(False, para)] * bool(para) + (rows(line[1]) if len(line) > 1 else []), len(top), len(" ".join(cut.replace("\ufffc", " ").split())) + cut[-1:].isspace() if para else -1


def sentence(book, n, letters):
    """The sentence the cursor is in, and the last one that begins before it: (this, the one he has just written or read). letters: see around."""
    at = book.starts[n] if n < len(book.starts) else len(book.rows)
    if letters < 0 or n >= len(book.starts):
        return at, max(0, at - 1)
    end, begins = book.starts[n + 1] if n + 1 < len(book.starts) else len(book.rows), 0
    for i in range(at, end):
        if letters <= begins:                   # right in front of it
            return i, max(0, i - 1)
        begins += len(book.rows[i]) + 1
        if letters < begins:
            return i, i
    return end, end - 1


def beside(book, way, at):
    """The next or previous one from a place that is in none of them, such as an empty line: the one right below it or right above it. at: the first sentence below."""
    at -= way.startswith("previous")
    return (holds(book, at) if way.endswith("paragraph") else (at, at + 1)) if 0 <= at < len(book.rows) else None


def left(book, end, rate, timed=True):
    """How much is still to come, in words. rate: words a second."""
    rows = book.rows[book.at:end]
    if not rows or not book.at and book.last == len(book.rows) - 1 > 0:
        return "Nothing, that was all of it."
    minutes = sum(len(r.split()) for r in rows) / rate / 60
    marks = [s for s in units(book) if book.at < s < end]
    many = len(marks) + 1
    time = "Less than a minute" if minutes < .75 else "About a minute" if minutes < 1.5 else f"About {round(minutes)} minutes"
    more = f"{many} paragraphs" if many > 1 else "the last paragraph" if end == len(book.rows) else "the rest of this paragraph"
    done = round(100 * book.at / len(book.rows))
    return (f"{time}, {more}." if timed else f"{more[0].upper()}{more[1:]}.") + (f" {done} percent is done." if done else "")

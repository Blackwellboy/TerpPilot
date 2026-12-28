"""Steps of a routine that are no request: "wait ten seconds", "wait until it says Ready", "if OBS is open, mute Discord, otherwise open OBS", "repeat three times: press refresh", "ask me if the mic is on", "run podcast setup", "say we are live".

    parse(step, names)       what the step is, or None for an ordinary request. In doubt it is one: the model decides then
    tree(steps, routines)    [(step, what it is)] with other routines and repeats written out, and in an "if" both sides written out the same way: this is what a run needs
    flatten(steps, routines) only the steps of that, one plain list
    holds(cue, text, programs)   is it so now, by the text of the window and the programs that run

What stands in a window only decides whether something is so. It never says what is done: that is in the step, in his words.
A quoted text counts as it is. Without quotes it has to be certain where it ends and that it is a text and not a thing: "until the spinner is gone" is for the model.
"""
import re
import unicodedata

import reflex
import when
import words

MOST_WAIT, PATIENCE, TIMES, DEEP = 86400, 600, 20, 20       # the longest wait; how long a text is waited for if he does not say; the most repeats; routines within routines

# ---- pieces ----------------------------------------------------------------
QUOTED = re.compile("\"([^\"]+)\"|\u201c([^\u201c\u201d]+)\u201d|\u201e([^\u201c\u201d\u201e]+)[\u201c\u201d]|\u00ab([^\u00ab\u00bb]+)\u00bb|(?<!\\w)'([^']+)'(?!\\w)")
Q = "\x02\\d+\x03"                              # a quoted text while the sentence around it is read, so that nothing in it is taken for the sentence
LEAD = re.compile(r"(?i)^(?:(?:and|then|now|next|please|okay|ok|also|just|first|finally|after that|can you|could you),? )+")
SPAN = r"(?:for |about |around |another |like |roughly |some )*(?P<span>[\w.]+(?: [\w.]+){0,9})(?: more| longer)?"
LOOSE = {"a moment": 3, "a few seconds": 3, "a couple of seconds": 2, "a couple seconds": 2, "a few minutes": 180, "a couple of minutes": 120, "a couple minutes": 120, "half a minute": 30, "a bit": 5, "a little": 5, "a little bit": 5}
WAIT = re.compile(rf"(?:wait|pause|hold on|give it) {SPAN}|(?:a |an )?(?P<front>[\w.]+(?: [\w.]+)?) (?P<unit>second|minute|hour) (?:wait|pause|break)")
LIMIT = re.compile(r"(?i),? (?:but )?(?:for )?(?:at (?:the )?most|up to|(?:no|not) (?:longer|more) than|max(?:imum)?(?: of)?|(?:and |but )?(?:give up|stop waiting) after) (?=[\w. ]+$)")
FRONT = re.compile(r"(?i)^wait (?:for )?(?:at (?:the )?most|up to|(?:no|not) (?:longer|more) than) ([\w. ]{1,60}?),? (?=until |till |for )")
UNTIL = re.compile(r"(?i)(?:(?:keep )?wait(?:ing)?|hold on|pause|(?:don't|do not) (?:go on|continue)) (?:until|till) (?P<rest>.+)")
FOR = re.compile(rf"(?i)wait for (?:(?P<what>.+?) to (?P<how>appear|show up|come up|pop up|disappear|vanish|go away|be gone)|(?P<bare>{Q}|the (?:words?|text) .+))")

# ---- is it so --------------------------------------------------------------
IT = r"(?:it|(?:the|this|that|my) (?:page|window|screen|title|app|program|site|website|tab|status|terminal|console|dialog|box))"
SAYS = re.compile(rf"(?i)(?:{IT} (?:(?P<no>does not|doesn't|no longer) )?(?:says?|reads?|shows?|displays?)|{IT} (?P<ends>stops) (?:saying|showing|displaying)|you (?:(?P<not>no longer|do not|don't|can't|cannot|can no longer) |can )?see) (?P<x>.+)")
COMES = re.compile(r"(?i)(?P<x>.+?) (?:(?P<no>(?:does not|doesn't) appear|(?:is not|isn't|is no longer) (?:visible|shown|displayed|on (?:the|my) screen)|disappears|vanishes|is gone|has (?:disappeared|gone))"
                   r"|appears|has appeared|is (?:visible|shown|displayed|on (?:the|my) screen)|(?P<loose>shows up|comes up|pops up|is there|(?P<away>goes away|is not there|isn't there|is no longer there)))")
THERE = re.compile(r"(?i)there(?:'s| is| are|(?P<no> isn't| is not)) (?P<none>no )?(?P<x>.+?) (?:left )?(?:any ?more )?on (?:the |my )?(?:screen|page)")
STATUS = re.compile(r"[A-Z]\w*ing(?: (?:in|out|up|on|off|to))?|(?!The |An? |My |Your )[A-Z]\w*(?: \w+)? (?:complete|completed|finished|successful|failed|succeeded)|Welcome back|(?:Try|Start|Check|Play) again|(?:Log|Logged|Sign|Signed|Logging|Signing) (?:in|out|up|on|off)")          # what a program writes of itself, and hardly a person or a thing
NO_STATUS = re.compile(r"(?i)(?:king|ring|string|spring|wing|sing|ping|bing|thing|boeing|sting|ding|ming|ling|xi?ng|morning|evening|meeting|building|recording|painting|drawing|wedding|ceiling|lightning|beijing|sterling|irving|viking|training|briefing)\b|\w+ (?:has|have|is|was|had|not) ")
OPEN = re.compile(r"(?i)(?P<x>.+?) (?:is|(?P<no>is not|isn't|is no longer)) (?:already |still |currently )?(?:open|running|(?P<shut>closed))(?: already| yet| right now)?")
HAVE = re.compile(r"(?i)(?:i have|i've got|i have got|i've) (?P<x>.+?) (?:already )?(?:open|running)")
WORD = re.compile(r"(?i)the (?:words?|text) (?!(?:from|of|in|on|at|by|with|i|he|she|they|we|you|documents?|files?|messages?|box|field|editor|cursor|window)\b)(?P<x>.+)")
LABEL = re.compile(r"(?i)(?:the|a|an) (?P<x>.+) (?:button|link|label|option|heading|message|menu|banner)")
VAGUE = re.compile(r"(?i)(?:the|an?|my|your|his|her|its|our|their|some|any|every|all|no|this|that|these|those|it|it's|its|they|they're|he|he's|she|she's|i|i'm|we|we're|me|us|him|them|what|who|how|when|where|why|which|whether|if|something|anything|nothing|everything|someone|"
                   r"somebody|anyone|anybody|nobody|everyone|one|there|there's|up|(?:less|more|fewer|other) than|at (?:least|most)|over (?=\d)|under (?=\d)|about (?=\d))(?= |$|\d)")
NEWS = re.compile(r"(?i)\w's |(?:^| )(?:messages?|mails?|emails?|texts?|repl(?:y|ies)|comments?|notifications?|answers?|pop ?-?ups?|dialogs?|buttons?|spinners?|icons?|ads?|bars?|errors?)$")          # something that comes, and what stands there then has other words
JOINED = re.compile(r"(?i)\b(?:and|then|but|or|before|unless|otherwise|because|so that|when|while|after|until)\b|[,;:] ")
LASTS = re.compile(r"(?i) (?:for|in|within) [\w. ]*\b(?:seconds?|minutes?|mins?|hours?|secs?)$")
THINGS = re.compile(r"(?i)(?:^| )(?:door|window|page|tab|file|folder|chat|call|stream|recording|music|timer|video|song|game|meeting|download|render|report|document|menu|website|site|store|shop|app|program|server|one)s?$")

# ---- orders ----------------------------------------------------------------
MORE = re.compile(r"(?i)(?:start|stop|set|click|switch|go|wait|say|ask|read|check|hide|bring|lower|raise|pause|play|launch|begin|end|quit|restart|focus|tell|text|email|call|repeat|do|make|enable|disable|run|join|leave|message|post|enter|choose|pick|clear|empty|show|press|hit|take|put|add|remove|give|find|look|get|create|export|import|log|sign|connect|disconnect|lock|zoom|undo|redo|try|if|next|previous)(?= \S|$)")
AFTER = re.compile(r",? then,? |, |; ")
BUILT = re.compile(r"(?i)(?:.*?(?:is|isn't|is not) (?:open|running|gone)|[^\x03]*\x03(?: (?:appears|disappears))?|.*? (?:appears|disappears)) ")
ELSE = re.compile(r"(?i)(?:[,;.] (?:or )?(?:else|if not)|[,;.]? (?:and )?(?:otherwise|or else)|(?<!thing)(?<!one)(?<!body)(?<!what)(?<!who)(?<!where)(?<!how) else(?= \S+ \S)),? ")
LAST = re.compile(r"(?i)(?!if |unless )(?P<then>.+?),? (?P<if>if|unless) (?P<so>.+)")
ENDS = re.compile(r"(?:(?:then|and) )?(?:stop|end|quit|exit|cancel|abort)(?: (?:here|there|it|this|everything|all of it|(?:the|this|my) (?:whole )?routine))?(?: (?:and|then) (?:tell|warn) me)?|do nothing more|(?:don't|do not) (?:go on|continue|carry on)")          # what ends the routine, where a condition stands before it
DOES = re.compile(r"(?i)(?:press|click|hit|open|close|start|stop|quit|exit|restart|mute|unmute|pause|minimi[sz]e|maximi[sz]e|refresh|reload|launch)(?: on)? (?=\S)")
LOOSELY = re.compile(r"(?i)\b(?:it|that|this|them|those|these|one|only|even|ask|what|as)\b")
NOTHING = re.compile(r"(?i)(?:do nothing|nothing|(?:just )?(?:go on|carry on|continue|move on)|skip (?:it|this)|leave it)")
COUNT = r"(?:(?P<n>[\w]+(?:[ -]\w+)?) times|(?P<word>once|twice|thrice))"
REPEAT = [re.compile("(?i)" + x) for x in (rf"(?:(?:repeat|do|run)(?: (?:this|that|the following))? )?{COUNT}(?::|,| -) (?P<x>.+)", rf"(?:repeat|do)(?: (?:this|the following))? {COUNT}[:,]? (?P<x>.+)", rf"(?P<again>repeat) (?P<x>.+),? {COUNT}", rf"(?P<x>.+) {COUNT}")]
GO_ON = r"(?:(?:go|going|carry|carrying|move|moving) on|continue|continuing|proceed|proceeding|the next (?:step|one)|you (?:go on|continue|do the rest))"
ASK = re.compile(rf"(?:stop and |pause and |wait and )?(?:ask|check with) me(?: first| (?:first )?(?:before {GO_ON}|(?:if|whether) (?:you (?:should|can|may)|to) {GO_ON}|for (?:my )?(?:ok|okay|go ahead)|to confirm))?|(?:wait|pause|stop|hold on|(?:don't|do not) (?:go on|continue)) (?:for (?:me|my (?:ok|okay|go|go ahead|signal|word))|(?:until|till) i (?:say (?:go|go on|so|okay|ok|yes|continue)|tell you(?: to {GO_ON})?)|for me to (?:say (?:go|go on|so|okay|ok|yes|continue)|{GO_ON}))|pause (?:the|this) routine")
ASK_THIS = re.compile(rf"(?i)(?:(?:stop|pause|wait) and )?ask me(?: first(?= ?:| if | whether | \x02))?(?:(?P<colon>:)? (?P<x>{Q})| ?: (?P<free>.+)| (?:if|whether) (?P<if>.+))")
TILL_I = re.compile(r"(?i)(?:wait|pause|hold on|(?:don't|do not) (?:go on|continue)) (?:until|till) (?P<x>i(?:'m| am) (?:ready|done|finished|back|logged in|signed in|seated)|(?:i(?:'ve| have) (?:\w+ed|done|finished|put|set|made|chosen|got|read|found|written|sent)(?: (?!and |then |before )[\w']+){0,8}))")
IS = re.compile(r"(?i)(?P<who>(?!and |or |then )[\w'{}]+(?: (?!and |or |then |if )[\w'{}]+){0,5}?) (?P<is>is|are|am|was|were|has|have|can|should|will|did) (?P<rest>.+)")

TELL = re.compile(r"(?i)tell me (?:that )?(?=(?:we are|we're|everything (?:is|has)|(?:the|my|our) (?!(?:one|other|same|only|rest|best|most|first|last)\b)[\w{}]+ (?:is|are|has|have)) (?!(?:(?:called|named|in|at|from|by|for|of|about|to|worth|made|due|like)\b))\S)")          # "tell me the stream is ready", but not "tell me the time it is in Berlin"
SAY = re.compile(r"(?i)say(?P<loud> out loud| aloud)?(?:(?P<colon>:)| the words?)? (?P<x>.+)")
YES = {"yes", "no", "ok", "okay", "stop", "cancel", "go", "go on", "sure", "yep", "nope", "yeah", "continue", "please", "less", "more"}          # an answer to somebody, and never one that this gives
AIMED = re.compile(r"(?i) (?:to|in|on|into|via|through|over|as|at|with)(?= (?!(?:a|an|one|two|three|five|ten|\d+) (?:\w+ )?(?:seconds?|minutes?|hours?)\b)\S)")
STATES = re.compile(r"(?i)\b(?:is|are|was|were|has|have|will|can|started|starts|begins|stopped|ended|it's|that's|we're|you're)\b")
INFO = re.compile(r"(?i)\b(?:time|date|day|weather|temperature|price|score|forecast|news|title|name|battery|status|number|results?|headlines?|messages?|mails?|emails?|appointments?|calendar|alarms?|timers?|reminders?|summary|definition)\b")
OWN = re.compile(r"(?i)\w+'s(?= )")
RUN = re.compile(r"(?:start|run|do|launch|activate|begin)(?: up)? (?:the |my )?")
SURE = re.compile(r"run |.* routine$")


def orders(text, names=()):
    """Does it begin like something he wants done? "Go" in "if it says ready, set, go" is only one with something behind it."""
    return bool(words.has_order(text) or reflex.VERBS.match(plain(text)) or MORE.match(text)) or bool(names) and bool(run(text, names))


def plain(text):
    return " ".join(words.clean(text))


def lasts(text):
    """"Ten seconds", "1 minute, 30 seconds", "10s", "a few minutes": how many seconds. None if that is not all of it."""
    text = " ".join(re.sub(r",|(?<=\w)-(?=\w)", " ", text.casefold()).split())
    if text in LOOSE:
        return LOOSE[text]
    text = re.sub(r"\b(\d+(?:\.\d+)?) ?(s|m|h|sec|secs|min|mins|seconds?|minutes?|hours?)\b", lambda m: f"{m[1]} {dict(s='second', m='minute', h='hour').get(m[2], m[2])}", text)
    if len(text) > 80 or not re.fullmatch(reflex.SPANS, text):
        return None
    try:
        n = reflex.seconds(text)
    except (ValueError, OverflowError):
        return None
    return (round(n, 1) if n % 1 else int(n)) if n and .1 <= n <= MOST_WAIT else None


def status(text):
    return bool(STATUS.fullmatch(text) and not NO_STATUS.match(text))


class Said:
    """One sentence with its quoted texts put aside."""
    def __init__(self, step):
        self.kept = []
        text = " ".join(re.sub(r"[\x00-\x1f]", " ", str(step or "")).replace("\u2019", "'").replace("\u2018", "'").split())
        text = QUOTED.sub(lambda m: self.kept.append((m[0], next(g for g in m.groups() if g is not None).strip())) or f"\x02{len(self.kept) - 1}\x03", text)
        self.text = LEAD.sub("", text.strip()).rstrip(" .!")

    def whole(self, text):
        """With the quoted texts back in their places, quotes and all."""
        return re.sub("\x02(\\d+)\x03", lambda m: self.kept[int(m[1])][0], text).strip()

    def quote(self, text):
        m = re.fullmatch("\x02(\\d+)\x03", text.strip())
        return self.kept[int(m[1])][1].rstrip(",") if m else ""

    def shown(self, text, loose=False):
        """The words that are to stand on the screen, or nothing if it is a thing, or not certain where they end."""
        text = text.strip()
        if m := WORD.fullmatch(text):
            text, loose = m["x"].strip(), False
        if got := self.quote(text):
            return got
        if m := LABEL.fullmatch(text):
            x = m["x"]
            return self.quote(x) or (x if "\x02" not in x and all(w[0].isupper() or w[0].isdigit() for w in re.sub(r"\{\w+(?: \w+){0,2}\}", "1", x).split()) and not JOINED.search(x) else "")
        if loose or "\x02" in text or len(text) > 100 or len(text.split()) > 10 or VAGUE.match(text) or JOINED.search(text) or LASTS.search(text) or not re.search(r"\w", text):
            return ""
        return text

    def so(self, text):
        """The condition in these words: shows, gone, open or shut."""
        text = text.strip().rstrip(",")
        if m := SAYS.fullmatch(text):
            x = self.shown(m["x"])
            return {"gone" if m["no"] or m["ends"] or m["not"] else "shows": x} if x else None
        if m := HAVE.fullmatch(text) or OPEN.fullmatch(text):
            has, x = m.groupdict(), re.sub(r"(?i)^the (.+) (?:app|program)$", r"\1", m["x"].strip())
            x = self.quote(x) or x
            if "\x02" in x or len(x.split()) > 5 or VAGUE.match(x) or JOINED.search(x) or THINGS.search(x):
                return None
            return {"shut" if bool(has.get("no")) != bool(has.get("shut")) else "open": x}
        if m := THERE.fullmatch(text):
            x = self.quote(m["x"]) or (m["x"] if status(m["x"]) else "")
            return {"gone" if bool(m["no"]) != bool(m["none"]) else "shows": x} if x and not (m["no"] and m["none"]) else None
        if (m := COMES.fullmatch(text)) and (x := self.shown(m["x"], not status(m["x"]) and bool(m["loose"] or NEWS.search(m["x"]) or THINGS.search(m["x"])))):
            return {"gone" if m["no"] or m["away"] else "shows": x}
        return None


# ---- the kinds -------------------------------------------------------------
def wait(said):
    text = re.sub(r",|(?<=\w)-(?=\w)", " ", said.text.casefold())
    m = len(text) < 100 and WAIT.fullmatch(re.sub(r" please$", "", re.sub(r" more(?= (?:second|minute|hour)s?\b)", "", " ".join(text.split()))))
    seconds = m and lasts(m["span"] if m["span"] else f"{m['front']} {m['unit']}{'s' * (m['front'] not in ('a', 'an', 'one', '1'))}")
    return dict(kind="wait", seconds=seconds) if seconds else None


def until(said):
    text, most = said.text, PATIENCE
    if m := FRONT.match(text):
        text, most = "wait " + text[m.end():], lasts(m[1])
    elif m := next(LIMIT.finditer(text), None):
        text, most = text[:m.start()], lasts(text[m.end():])
    if not most:
        return None
    if m := UNTIL.fullmatch(text):
        got = said.so(m["rest"])
        return dict(kind="until", **got, most=most) if got and set(got) <= {"shows", "gone"} else None
    if m := FOR.fullmatch(text):
        how = m["how"] or ""
        x = said.shown(m["bare"] or m["what"], loose=not status(m["what"] or "") and how.casefold() in ("show up", "come up", "pop up", "go away") or bool(how and (NEWS.search(m["what"]) or THINGS.search(m["what"]))))
        return x and dict(kind="until", **{"gone" if how.casefold() in ("disappear", "vanish", "go away", "be gone") else "shows": x}, most=most) or None
    return None


def turned(text):
    """"Press Skip if it says Skip intro" with the condition in front. Only where the order is a plain one: "type yes if it says so" may be all to type, and "it" may be anything."""
    m = LAST.fullmatch(text)
    if not m or JOINED.search(m["then"]) or LOOSELY.search(m["then"]) or not DOES.match(m["then"]) and not ENDS.fullmatch(" ".join(words.clean(m["then"]))):
        return text
    end = ELSE.search(m["so"])
    return f"{m['if']} {m['so'][:end.start()] if end else m['so']}, {m['then']}{m['so'][end.start():] if end else ''}"


def choice(said, names):
    text = turned(said.text)
    m = re.match(r"(?i)(if|unless) ", text)
    if not m:
        return None
    text = text[m.end():]
    cut = AFTER.search(text)
    so = said.so(text[:cut.start()]) if cut else None
    if not cut and (cut := BUILT.match(text)) and not re.match(r"(?i)(?:if|say|go|leave|end|focus)$", text[cut.end():]):       # "if OBS is open mute Discord": the condition itself says where it ends
        so = said.so(text[:cut.end()])
    if not so:
        return None
    parts = ELSE.split(re.sub(r"(?i)^then,? ", "", text[cut.end():]), maxsplit=1)
    parts = [x.strip(" ,;.") for x in parts] + [""] * (2 - len(parts))
    if len(parts[0].split()) < 1 or any(x and not NOTHING.fullmatch(x) and not ENDS.fullmatch(" ".join(words.clean(x))) and not orders(said.whole(x), names) for x in parts):
        return None
    program = so.get("open") or so.get("shut")
    then, other = ("" if NOTHING.fullmatch(x) else said.whole(re.sub(r"(?i)^(\w+(?: up| down)?) it(?= |$)", lambda m: f"{m[1]} {program}", x) if program else x) for x in parts)
    if m[1].casefold() == "unless":
        then, other = other, then
    if "shut" in so:                        # there is one question about programs, "is it open", so what he wants if it is not stands on the other side
        so, then, other = dict(open=so["shut"]), other, then
    return dict(kind="if", **so, then=then, other=other) if then or other else None


def times(m):
    n = dict(once=1, twice=2, thrice=3).get(m["word"].casefold()) if m["word"] else reflex.number(m["n"].casefold().replace("-", " "))
    return n if n and 1 <= n <= TIMES else None


def repeat(said, names):
    for k, rule in enumerate(REPEAT):
        if not (m := rule.fullmatch(said.text)):
            continue
        what, n = m["x"].strip(" ,"), times(m)
        if k > 1 and n and m["n"] and (n < 10 and m["x"].casefold().split()[-1] in reflex.TENS or re.search(r"(?i)\bhundred(?: and)?$", m["x"])):
            return None                         # "click Next twenty five times" is not five clicks on "Next twenty"
        whole = said.quote(what) or said.whole(what)
        if k > 1 and re.search(r"(?i)\bevery\b", what) or k == 2 and " " not in whole:
            return None
        if n and (run(whole, names) if k == 3 else orders(whole, names)):        # "scroll down three times" is one request, and "repeat the song twice" is about music
            return dict(kind="repeat", times=n, what=whole)
    return None


def ask(said):
    text = said.text
    if ASK.fullmatch(re.sub(r" please$", "", plain(text))) and "\x02" not in text:
        return dict(kind="ask", text="Shall I go on?")
    if m := TILL_I.fullmatch(text):
        return dict(kind="ask", text=f"Say yes when {when.yours(m['x'])}.")
    if not (m := ASK_THIS.fullmatch(text)):
        return None
    if m["x"] or m["free"]:
        return dict(kind="ask", text=said.quote(m["x"] or m["free"]) or said.whole(m["free"]))
    x = re.sub(r"(?i)^i'm ", "I am ", re.sub(r"(?i)^i've ", "I have ", said.whole(m["if"])).rstrip("?"))
    if JOINED.search(x):
        return None
    if to := re.fullmatch(r"(?i)(?:to|you should) (.+)", x):
        return dict(kind="ask", text=f"Shall I {when.yours(to[1])}?")
    if i := re.fullmatch(r"(?i)i (want|need|like) (.+)", x):
        return dict(kind="ask", text=f"Do you {i[1].casefold()} {when.yours(i[2])}?")
    if not (is_ := IS.fullmatch(x)):
        return None
    who, verb = when.yours(is_["who"]), is_["is"].casefold()
    return dict(kind="ask", text=f"{'Are' if verb == 'am' else verb.capitalize()} {who} {when.yours(is_['rest'])}?")


def run(text, names):
    """"Run focus" and "the focus routine" are sure. "Start recording" and "focus" may be about a program, so without either word the name has to have two."""
    known = {plain(n): n for n in names}
    said = plain(LEAD.sub("", text)) if known else ""
    started = RUN.sub("", said, count=1) if RUN.match(said) else re.sub(r"^(?:the|my) (?=.* routine$)", "", said)
    bare = re.sub(r"^(?:start|run|do|launch|activate|begin)(?: up)? (?=(?:the|my) )", "", said)         # one can be called "my clicks"
    for want in dict.fromkeys((said, bare, started, bare.removesuffix(" routine"), started.removesuffix(" routine"))):
        if want in known and (" " in want or SURE.match(said)):
            return dict(kind="run", name=known[want])
    return None


def speech(said):
    if not (m := SAY.fullmatch(TELL.sub("say ", said.text, count=1))):
        return None
    x = m["x"].strip()
    if got := said.quote(x):
        return dict(kind="say", text=got) if plain(got) not in YES or m["loud"] else None
    if "\x02" in x and not m["colon"]:
        return None                             # "say "hi" to Sam"
    x = said.whole(x)
    if m["colon"]:
        return dict(kind="say", text=x) if plain(x) not in YES else None
    first = re.match(r"(?i)(?:it's|it is|that's|the|my|your|our|this|there is|there are)(?= )", x)
    if plain(x) in YES or not re.search(r"\w", x) or re.search(rf"(?i)(?:^| ){COUNT}(?:$|:)|\b(?:again|out loud|aloud)$", x):
        return None
    if first and not STATES.search(x) or not first and (VAGUE.match(x) and not re.match(r"(?i)(?:we|we're|i|i'm|all|everyone|everything (?:is|has)|there's|no) ", x)):
        return None                             # "say the time", "say what the weather is"
    if AIMED.search(x) or re.search(r"(?i)\b(?:then|before|after|when|if|until|every|while)\b", x) or re.search(r"(?i)(?: and|,) (?=\w)", x) and any(orders(y) for y in re.split(r"(?i),? and |, ", x)[1:]):
        return None                             # "say hi to Sam", "say hello in Discord", "say hello and open OBS"
    if not STATES.search(x) and (INFO.search(x) or OWN.match(x) and not re.match(r"(?i)(?:let|what|here|there|that|it)'s ", x)):
        return None                             # "say today's weather"
    return dict(kind="say", text=x)


def parse(step, names=()):
    """What this step of a routine is, or None for an ordinary request. names: the routines there are."""
    said = Said(step)
    text = said.text
    if not text or len(text) > 4000 or text.endswith("?") and not text.casefold().startswith(("ask", "stop and ask", "pause and ask")):
        return None
    return run(said.whole(text), names) or wait(said) or until(said) or ask(said) or choice(said, names) or repeat(said, names) or speech(said)


# ---- written out -----------------------------------------------------------
def tree(steps, routines, most=60, shown=()):
    """[(step, cue or None)] with nested routines and repeats written out. "then" and "other" of an "if" are such lists too. The words still have their blanks.

    shown: the names of routines that were shown by hand, which cannot be a step. ValueError has a sentence for the user, also for a circle through an "if".
    """
    routines, done = {n: list(s) for n, s in dict(routines).items()}, {}
    steps = list(steps)
    top = next((n for n in routines if routines[n] == steps), None)
    known, blanks = [*routines, *shown], lambda some: set(re.findall(r"\{\w+(?: \w+){0,2}\}", " ".join(map(str, some)).casefold()))

    def many(n):
        if n > most:
            raise ValueError(f"That would be more than {most} steps, and that is too many for one routine.")
        return n

    def write(some, chain, deep):
        """The list, and how many steps it can become with what its ifs do."""
        if deep > DEEP:
            raise ValueError("Those routines are nested too deep for me.")
        out, weight = [], 0
        for step in some:
            cue = parse(step, known) or {}
            if cue.get("kind") == "run" and not (chain and cue["name"] == chain[-1] and not SURE.match(plain(LEAD.sub("", str(step))))):       # the step "mute Discord" in a routine of that name is the thing itself
                name = cue["name"]
                if name not in routines:
                    raise ValueError(f"{name[:1].upper() + name[1:]} was shown by hand, and such a routine cannot be a step of another one yet.")
                if name in chain:
                    raise ValueError(f"{name[:1].upper() + name[1:]} would start itself again and never end." if chain[-1] == name else f"{' and '.join(dict.fromkeys(chain[chain.index(name):]))} start each other, and that would never end.")
                if name not in done:
                    done[name] = write(routines[name], chain + [name], deep + 1)
                got, n = done[name]
                if blanks(x for x, _ in got) - blanks(steps):
                    raise ValueError(f"{name[:1].upper() + name[1:]} needs to know what for, so I can't run it inside another routine like that.")
            elif cue.get("kind") == "repeat":
                got, n = write([cue["what"]], chain, deep + 1)
                many(n * cue["times"])
                got, n = got * cue["times"], n * cue["times"]
            elif cue.get("kind") == "if":
                (then, a), (other, b) = (write([x], chain, deep + 1) if x else ([], 0) for x in (cue["then"], cue["other"]))
                got, n = [(step, dict(cue, then=then, other=other))], 1 + max(a, b)
            else:
                got, n = [(step, None if cue.get("kind") == "run" else cue or None)], 1
            weight = many(weight + n)
            out += got
        return out, weight
    return list(write(steps, [top] if top else [], 0)[0])


def flatten(steps, routines, most=60):
    return [step for step, _ in tree(steps, routines, most)]


# ---- is it so now ----------------------------------------------------------
ALIAS = {"vs code": "code", "visual studio code": "code", "edge": "msedge", "microsoft edge": "msedge", "google chrome": "chrome", "file explorer": "explorer", "word": "winword", "microsoft word": "winword", "powerpoint": "powerpnt", "microsoft excel": "excel",
         "obs studio": "obs", "paint": "mspaint", "terminal": "windowsterminal", "teams": "ms teams", "microsoft teams": "ms teams", "calculator": "calculatorapp", "task manager": "taskmgr"}          # by the name of their file, as in system.py
JOINS = "\u0e00-\u0eff\u1000-\u109f\u1780-\u17ff\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff"          # writing without spaces has no whole words to go by


def flat(text):
    text = str(text or "")
    if not text.isascii():
        text = unicodedata.normalize("NFKC", words.shown(text)).replace("\u2019", "'").replace("\u2212", "-")
    return re.sub(r"(?<=\d) ?(?:percent\b|per cent\b|%)", "%", " ".join(text.split()).casefold())


def within(want, text):
    """These words, as whole words, as in habits.py: "done" is not in "abandoned". And 50 is not in "1.50", "50,000" or "-50"."""
    want = flat(want)
    if not want:
        return False
    edge = lambda c: "" if not re.match(r"\w", c) or re.match(f"[{JOINS}]", c) else "digit" if c.isdigit() else "word"
    front = dict(word=r"(?<!\w)", digit=r"(?<!\w)(?<!\d[.,:])(?<!\s[-])(?<!^[-])").get(edge(want[0]), "")
    back = dict(word=r"(?![\w\u0300-\u036f])", digit=r"(?!\w|[.,:]\d)").get(edge(want[-1]), "")
    return bool(re.search(front + re.escape(want) + back, flat(text)))


def is_open(name, programs):
    bare = lambda x: re.sub(r"[-_ ]+", " ", re.sub(r"(?:(?<=\D)(?:32|64))?\.exe$", "", flat(x))).strip()
    want = bare(name)
    some = {want, ALIAS.get(want, want)}
    return bool(want) and any(x in some or ALIAS.get(x) in some or x.replace(" ", "") == want.replace(" ", "") for x in map(bare, programs))


def holds(cue, text, programs=()):
    """Is the condition of an "until" or an "if" true now? text: all the window shows. programs: the names of those that run, "obs64.exe" or "OBS Studio".

    A window that gave no text at all is one that could not be read: nothing has appeared there, and nothing is known to be gone.
    """
    if cue.get("open"):
        return is_open(cue["open"], programs)
    if cue.get("shows"):
        return within(cue["shows"], text)
    return bool(cue.get("gone") and flat(text) and not within(cue["gone"], text))

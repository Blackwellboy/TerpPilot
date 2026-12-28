"""What counts as a spoken yes, no or stop, and small things about words. Decided here, never by a model."""
from __future__ import annotations

import datetime as dt
import difflib
import functools
import re
import unicodedata

from . import tongues
from .core import KINDS, PRESSABLE, Row

# ---- how words are compared ----


@functools.lru_cache(8192)
def words(text: str) -> tuple[str, ...]:
    """Without capitals, accents and marks. "Café, Größe!" is cafe, grosse."""
    text = unicodedata.normalize("NFD", unicodedata.normalize("NFKC", text or "").replace("\u2019", "'").replace("\u02bc", "'").casefold())
    text = unicodedata.normalize("NFC", re.sub(r"[\u0300-\u036f]", "", text))
    if text.isascii():
        text = re.sub(r"[^a-z0-9' ]", " ", text)
    else:
        text = "".join(c if c == "'" or unicodedata.category(c)[0] in "LNM" else " " for c in text)
    return tuple(w for w in text.split() if w.strip("'"))


def clean(text: str) -> str:
    return " ".join(words(text))


def original(want: str, text: str) -> str:
    """These words as they were written before `clean`, with their accents and capitals."""
    need, all_ = words(want), text.split()
    for i in range(len(all_) - 1, -1, -1) if need else ():
        for j in range(i + 1, min(len(all_), i + len(need)) + 1):       # "Lo-Fi" is one word here and two there
            if words(" ".join(all_[i:j])) == need:
                return " ".join(all_[i:j]).strip(" .,;:!?…\"“”()")
    return want


# Names that listeners get wrong in the same few ways, mended before anything else looks at the words.
_NAMES = [(re.compile(p, re.I), n) for p, n in (
    (r"\b(?:terp|turp|turb|terb|tarp|tirp|turk) ?pilot\b", "TerpPilot"), (r"\bhey,? (?:turp|tarp|derp|turf|terb|turk|tirp)\b", "Hey Terp"),
    (r"\b(?:ex)?cal(?:i|a)?[ -]?draw\b", "Excalidraw"), (r"\bo ?b ?s\b", "OBS"), (r"\bfire ?(?:fogs|folks|fax|foxes)\b", "Firefox"), (r"\blib(?:er|re|ra) ?office\b", "LibreOffice"),
    (r"\bkay ?den ?live\b", "Kdenlive"), (r"\bg ?edit\b", "gedit"), (r"\bv ?s ?code\b", "VS Code"))]


def mend(text: str) -> str:
    for wrong, right in _NAMES:
        text = wrong.sub(right, text)
    return text.strip()


def alike(a: str, b: str) -> float:
    """0 to 1: twice what they share, divided by both lengths."""
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


# ---- stop ----

_SIGHS = r"(?:ah|uh+|um+|uhm|er+|erm|ugh|oops|whoops|whoa|yo|well|right|alright|all right|man|bro|dude|(?:oh )?(?:my )?(?:god|gosh)|jesus|shit|crap|damn|dammit|fuck|yeah no|hang on|hold up)"
_STOP = re.compile(rf"(?:(?:no|nah|nope|wait|okay|ok|hey|oh|terp ?pilot|terp|please|just|now|sorry|actually|{_SIGHS}) )*(?:"
                   r"hold on|cancel|abort|(?:(?:yeah|yep|yes) )?(?:never ?mind|forget it)|cancel (?:it|that|everything)|forget (?:about )?(?:it|that)|"
                   r"(?:(?:yeah|yep|yes|i said|i told you to|i (?:need|want) you to|you (?:need|have) to|(?:can|could|would|will) you(?= (?:please |just |now )*stop(?: (?!it$|that$|this$)|$))) (?:(?:please|just|now) )*)?"
                   r"stop(?: (?:it|that|everything|all of (?:it|that)|right there|(?:for )?a (?:second|sec|minute|moment)|doing (?:it|that|this)|what (?:you're|you are) doing|working(?: on (?:it|that|this))?))?)"
                   r"(?: (?:please|terp ?pilot|terp|thanks|thank you|now|it|that|stop|cancel|right now|right away|immediately|at once|already|here|no|wait|man|bro|dude))*")


_MANDARIN_STOP = re.compile(r"(?:[请請]\s*[,，]?\s*)?(停\s*止|取\s*消)\s*[。.！!]*")


def mandarin_stop(text: str) -> str:
    """Only a complete command, keeping quotes and questions distinct from punctuation."""
    m = _MANDARIN_STOP.fullmatch(text.strip()) if len(text) <= 160 else None
    return "".join(m[1].split()) if m else ""


def is_stop(text: str) -> bool:
    """The stop of every language works in every language."""
    if len(text) > 160 or re.search(r"""[¿？"“”«»「」『』]|^\s*['‘]""", text):
        return False
    # A pause can leave both sentences in one transcript. "Can you cancel"
    # without a break may still be the beginning of "Can you cancel the timer?".
    if m := re.search(r"(?i)[.,!?…–—-]+\s*(?:please\s+)?(?:stop|cancel(?:\s+(?:it|that))?|never ?mind)[.!… ]*$", text):
        if waiting_for_more(text[:m.start()]):
            return True
    if "?" in text and not re.search(r"(?i)\bstop\W*\?\W*$", text):
        return False
    return bool(mandarin_stop(text) or _STOP.fullmatch(clean(text))) or _foreign_stop(text)


_ENOUGH = re.compile(r"(?:(?:ok|okay|alright|all right|yeah|yep|terp ?pilot|terp|right|perfect|nice|cool|and|just|you can|please) )*(?:stop (?:the )?scroll(?:ing)?|stop there|(?:right )?there|that's (?:good|enough|fine|it|perfect)|"
                     r"enough|hold it|hold up|pause|pause it|pause (?:the )?scroll(?:ing)?|wait|good|quit scrolling|don't scroll)(?: (?:please|now|there|terp ?pilot|terp|for now|thanks|thank you))*")


def is_enough(text: str) -> bool:
    """While a page scrolls by itself, more words end it."""
    return len(text) < 160 and (bool(_ENOUGH.fullmatch(clean(text))) or is_stop(text) or english(text) == "that's enough")


# ---- yes and no ----

FILLER = frozenset("uh um er please terp terppilot pilot hey oh well man bro thanks thank you just so and".split())
YES = frozenset(("yes", "yeah", "yep", "yup", "yea", "aye", "sure", "sure thing", "absolutely", "definitely", "certainly", "confirm", "confirmed", "approved", "do it", "go ahead", "go for it", "send it", "delete it", "yes do it", "of course", "affirmative",
                 "ok do it", "okay do it", "ok yes", "okay yes", "please do", "by all means", "yes please", "make it so", "i'm sure", "i am sure", "i confirm"))
AFTER_YES = frozenset("yes yeah yep yup do it go ahead for that that's thats fine right correct i'm im i am sure delete send remove them this one now ok okay absolutely definitely of course".split())
AGAINST = frozenset("no nope nah naw not don't dont stop cancel never nevermind wait hold actually but leave skip forget abort undo instead can't cannot shouldn't won't isn't".split())
_DOUBTS = re.compile(r"(?:(?:wait|uh|um|oh|hey) )*(?:are |is |will |did |do )?(?:you|it|that) (?:really )?(?:sure|right|correct)\b")
_DEEDS = [frozenset(x.split()) for x in ("send post share publish submit reply", "delete remove erase trash discard clear empty", "buy pay order purchase")]
_NOT_NO = re.compile(r"^(?:(?:oh|yes|yeah|sure|well|um|uh) )*(?:why not|no problem|not a problem|no worries|don't see why not)$")


def _fits(said: tuple, question: str) -> bool:
    """"Send it" is no yes to a question about deleting. What stands in the message itself does not count."""
    about = set(words(question if "in the dialog" in question else re.split(r"[:“\"]", question)[0]))
    return all(not deed & set(said) or deed & about for deed in _DEEDS)


# Inspect punctuation before words() strips it, including on multilingual replies.
_QUESTION_MARK = re.compile(r"[?？﹖¿؟;՞፧⁇⁈⁉‽⸮❓❔︖]")
_QUOTE = re.compile(r"""(?<!\w)['‘’]|['‘’](?!\w)|["“”«»‹›「」『』]""")


def verdict(text: str, question: str = "") -> str | None:
    """"yes" for a clear yes to this question, "no" for a clear no, None for anything else."""
    all_ = words(text)
    if not all_ or len(text) > 400 or _DOUBTS.match(" ".join(all_)):
        return None
    marks = unicodedata.normalize("NFKC", text)  # fullwidth quotes and ellipses, before words() loses them
    if _QUESTION_MARK.search(text) or _QUOTE.search(marks) or ".." in marks or _NOT_NO.match(" ".join(all_)):
        return None
    said = tuple(w for w in all_ if w not in FILLER)
    if not said:
        return None
    if len(said) > 8:                               # "no, send it to ... instead"
        return "no" if said[0] in ("no", "nope", "nah", "don't", "dont", "stop", "cancel") else None
    if AGAINST & set(said):
        return "no"
    for part in (all_, said):                       # "please do" is one, and "oh yes please" too
        for n in (3, 2, 1):
            if len(part) >= n and " ".join(part[:n]) in YES and set(part[n:]) <= AFTER_YES | FILLER:
                return "yes" if not question or _fits(said, question) else None
    return _foreign_verdict(text, question)


_ANSWERS = FILLER | AGAINST | AFTER_YES | frozenset("alone be yet later today all really want to i mind is wrong good".split())


def only_answer(text: str) -> bool:
    """Nothing in it but an answer. "No, delete the lamp order instead" is an answer and a new request."""
    said = words(text)
    return bool(said) and (set(said) <= _ANSWERS or _foreign_verdict(text, "") is not None and len(said) < 4)


# ---- ways of listening ----

_LEAD = r"(?:(?:okay|ok|alright|all right|hey|yo|bro|dude|man|actually|now|and|so|please|well|terp ?pilot|terp|hang on|can you|could you|just|i need you to|i want you to|for now|oh|wait) )*"
_HUSH = re.compile(_LEAD + r"(?:(?:be|stay|keep) (?:quiet|silent)|(?:stop|quit|no more) talking|shut up|hush|(?:turn on )?(?:quiet|silent) mode|don't (?:talk|say anything)|mute yourself|talk less)\b(?! about)(?! off)")
_LOUD = re.compile(_LEAD + r"(?:(?:you can|start) (?:talk|speak|talking|speaking)(?: again)?|unmute yourself|talk to me(?: again)?|(?:quiet|silent) mode off|(?:turn off|end|stop|leave|exit) (?:quiet|silent) mode|you can unmute)\b")
_DICTATE = re.compile(_LEAD + r"(?:type (?:everything|what|whatever) i say|(?:start|take|begin) (?:a )?dictat\w+|dictation(?: mode)?\b(?! (?:mode )?off)|write down everything i say|let me dictate|i'm (?:gonna|going to) dictate)\b")
_DONE = re.compile(r"(?:(?:okay|ok|alright|and|now|yeah|terp ?pilot|terp) )*(?:(?:i'm |we're |that's it |all )?done(?: (?:dictating|typing|with that))?|(?:stop|end|finish) (?:dictating|dictation|typing)|dictation off|that's (?:it|all))")
_SCRATCH = re.compile(r"(?:(?:um|uh|no|wait|okay|oh|actually) )*(?:scratch|delete|erase|undo|remove|forget) (?:that|the last (?:one|bit|part|sentence|line)|that last (?:one|bit|part|sentence|line))")


def mode(text: str) -> str | None:
    """The way of listening that is asked for: "dictate", "loud", "hush", or nothing."""
    if len(text) > 200 or re.fullmatch(r'\s*["“][^"”]+["”]\W*', text) or "?" in text and not re.match(r"(?i)\W*(?:can|could) you\b", text):
        return None
    said = clean(text)
    for name, rule in (("dictate", _DICTATE), ("loud", _LOUD), ("hush", _HUSH)):
        if (m := rule.match(said)) and len(said[m.end():].split()) < 8:
            return name
    return {"type everything i say": "dictate", "you can talk again": "loud", "be quiet": "hush"}.get(english(text) or "")


def ends_dictation(text: str) -> bool:
    return bool(_DONE.fullmatch(clean(text))) or english(text) == "done"


def dictated(text: str) -> str | None:
    """One spoken phrase as it should be written, or None for "scratch that"."""
    if _SCRATCH.fullmatch(clean(text)) or english(text) == "scratch that":
        return None
    t = re.sub(r"(?i),? \b(?:um+|uh+|uhm)\b,?", "", re.sub(r"(?i)^(?:um+|uh+|uhm)[,.]? +", "", text.strip()))
    return re.sub(r"(?i)[ ,.]*\b(?:new|next) line\b[,.]? *", "\n", re.sub(r"(?i)[ ,.]*\bnew paragraph\b[,.]? *", "\n\n", t))


# Each word of thanks fits in one place only, or many of them in a row would take minutes.
_BYE = re.compile(r"(?:(?:okay|ok|alright|all right|cool|great|perfect|thanks|thank|you|terp ?pilot|terp|well|now|so|that's (?:it|all)(?: for (?:now|today))?|we're done|i'm done|please|just|and|can|may|go ahead and|bye|goodbye) )*"
                  r"(?:turn (?:yourself|your self) off|turn off yourself|shut (?:yourself|your self) (?:off|down)|hang up|end (?:the|this) call|stop listening|go to sleep|sign off|"
                  r"(?:good ?bye|bye bye|bye|see you later|see you|talk to you later|good night)(?: terp ?pilot| terp)?)(?: (?:now|please|terp ?pilot|terp|thanks|thank you|bro|man))*")


def is_goodbye(text: str) -> bool:
    """Done, and the microphone should close. "Turn it off" is about something else."""
    return len(text) < 160 and (bool(_BYE.fullmatch(clean(text))) or english(text) == "hang up")


# ---- when is a sentence over ----

_HALF = re.compile(r"(?i)(?:\.\.+|…)\W*$|\b(?:and|or|but|so|because|then|to|the|a|an|some|of|with|for|like|um+|uh+|uhm+|hm+|erm)\W*$")
_WISH = re.compile(r"(?i)^\W*i(?:['’]d like| want| need| would like)\b")
_TELLING = re.compile(r"(?i)^\W*(?:(?:so|well|okay|ok|and|hey|um|also|but)\W+)*(?:i|i['’]m|i['’]ve|i['’]ll|we|we['’]re|we['’]ve|my|our|there['’]s|there|it|it['’]s|he|she|they|this|that|the|actually|basically)\b")
_INTRO = r"(?:hey|ok|okay|please|terp ?pilot|terp|and|then|now|so|just)"
_FRAME = r"(?:(?:can|could|would|will) you|are you able to|would you mind|i (?:want|need) you(?: to)?|how about)"
_STARTER = re.compile(rf"(?:{_INTRO} )*{_FRAME}(?: (?:please|just))*")
_PAUSED_LEAD = re.compile(r"^(?:let me|(?:i|we|you|they) should|(?:what|how|why|when|where|who|which) (?:is|are|was|were|do|does|did))$")
_RESTART = re.compile(rf"^(?:{_INTRO} )*(?:{_FRAME}|are you (?:still )?there$|what|who|which|where|when|why|how|do not|don't|no|yes|wait|actually|instead|sorry|i mean(?:t)?|stop|cancel|type|write)\b")
_BEFORE_VERB = rf"(?:(?:{_INTRO}|{_FRAME}|i want to|i need to|i(?:['’]d| would) like(?: you)? to|let me|let's|(?:i|we|you|they) should) )*"
# Only an artist or reminder still missing. "Who is it by?" and "Play As Time Goes By" are complete.
_MISSING = re.compile(_BEFORE_VERB + r"play (?:me |us )?(?:a |an |the |some )?(?:song|songs|music|track|album|something) by")
_REMINDER = re.compile(_BEFORE_VERB + r"remind me (.+)")
_LOOKUP = re.compile(_BEFORE_VERB + r"(?:find(?: me| us)?|locate|look (?:up|for)|search for|show me)\b")
# Parallel articles distinguish "a lake and a ..." from "vitamin B and A".
_DIFFERENCE = re.compile(rf"(?:{_INTRO} )*(?:what(?: is|'s)|(?:{_FRAME} )?(?:explain|tell me|show me)) "
                         r"the difference between (?:a|an|the) .+ and (?:a|an|the)")
_LOOKUP_QUESTION = re.compile(rf"^(?:{_INTRO} )*(?:(?:is|are|was|were|does|did) |do (?:i|we|you|they|the|any)\b|"
                              r"(?:can|could|would|should|will|have|has) (?:i|we|you|they|he|she|it|that|this|there|the|a|an|any)\b)")
_NEEDS_NOUN = re.compile(r"\b(?:(?:a|an|the) (?:specific|particular|certain|different|basic|simple)"
                         r"|(?:instead of|rather than) (?:just doing|doing(?: just)?) (?:a|an|the)"
                         r"|(?P<comparison>\w+ than(?: (?:a|an|the))?))$")
_POSTPONE = re.compile(r"\bbut not (?:(?:right |just )?now|today|tonight|this time|at the moment)(?: please| thanks)?$")
# After an unfinished search these can begin a noun phrase. A standalone
# Copy or an explicit change of mind still starts a separate request.
_SEARCH_TERM = re.compile(r"(?:copy|print|open)$|(?:copy|print) (?:shops?|cent(?:er|re)s?|stores?|services?|paper|machines?)\b|open source\b")
_OTHER_ORDER = re.compile(rf"^(?:{_INTRO} )*(?:next|back|resume|skip|unmute|quiet|send|forward|email|save|lock|shut (?:it )?down|summari[sz]e|take|copy|paste|print|redo|call|reply)\b")
_REMINDER_ACTIONS = frozenset.union(*_DEEDS) | {"cancel", "stop", "type", "write"}
_BEGUN = re.compile(_BEFORE_VERB + r"(open(?: up)?|launch|go(?: (?:back )?to)?|click(?: on)?|press|tap(?: on)?|hit|select|choose|pick|switch(?: (?:over )?to)?|"
                    r"type(?: in)?|write|search(?: for)?|look for|find|show me|tell me|turn(?: (?:on|off|up|down))?|set|put|add|delete|remove|move|drag|scroll to|bring up|remind me(?: to| in| at)?|close the|open the|go to the|click the|click on the|press the)(?: (?:the|a|an|my))?")
_TINY = frozenset("hi no ok up go on in so do yo ya me we it ai tv pc hm x ja si oui".split())
_HUMS = re.compile(r"(?:(?:u+h*m+|u+h+|h+m+|e+r+m*|a+h+)(?: |$))+")
_LINKS = frozenset("and or but so because then to the a an some of with for like um uh".split())
_ANEW = re.compile(r"^(?:(?:please|terp|no|okay|ok|hey|can you|could you) )*(?:open|launch|go|click|press|tap|hit|select|choose|pick|switch|type|write|search|look|find|show|tell|turn|set|put|add|delete|remove|move|drag|scroll|bring|close|quit|play|pause|stop|"
                   r"cancel|never ?mind|forget|what|who|where|when|why|how|yes|no|mute|read|undo|remind|remember)\b")


def settles(text: str) -> float:
    """How many seconds of quiet mean that this is all. After half a sentence more is likely to come."""
    if _HALF.search(text) or stump(text):
        return 1.8
    if "?" in text or _WISH.search(text):
        return .7
    return 1.4 if _TELLING.search(text) else .75


def starter(text: str) -> bool:
    """A lead-in without the request itself. A quote or a longer sentence isn't one."""
    if re.fullmatch(r"i(?: (?:want|need|would like)|['’]d like)(?: you)?(?: to)?[ .,…!?:;]*", text.strip(), re.I):
        return True
    if _QUOTE.search(text):
        return False
    line = clean(text)
    return bool(_STARTER.fullmatch(line) or _PAUSED_LEAD.fullmatch(line))


def _unhummed(line: str) -> str:
    """Ignore hesitations for matching only. Keep the transcript, including a slow "a" heard as "uh"."""
    tail = line.split()
    while tail and tail[-1] != "er" and _HUMS.fullmatch(tail[-1]):  # "find the ER" is complete
        tail.pop()
    return " ".join(tail)


def search_fragment(text: str) -> bool:
    """An empty search or a qualifier whose noun is still to come."""
    line = clean(text)
    lookup = _LOOKUP.match(line)
    if _QUOTE.search(text):
        return False
    if _DIFFERENCE.fullmatch(line):
        return True
    line = _unhummed(line)
    if lookup:
        # A third speech segment may supply the noun in “find … copy … shops”.
        line = re.sub(r" (?:copy|print|open)$", "", line)
    if lookup and line[lookup.end():] in ("", " a", " an", " the"):
        return True
    missing = _NEEDS_NOUN.search(line)
    if lookup and not missing:
        missing = re.search(r"\b(?:instead of|rather than|versus|vs)(?: just(?: doing)?| doing(?: just)?)?(?: (?:a|an|the))?$", line)
        if missing and not any(w not in ("a", "an", "the") and not _HUMS.fullmatch(w)
                               for w in words(line[lookup.end():missing.start()])):
            return False
    if not missing or re.search(r"\b(?:named|called|titled) $", line[:missing.start()]):
        return False
    # A separate recognition can start mid-comparison. Don't treat the
    # content of another order (notably typing or reminders) as a search.
    if lookup or (not missing.start() and not missing["comparison"]):
        return True
    comparison = re.search(r"\b(?:instead of|rather than) ", line)
    return bool(comparison and not (_ANEW.match(line) or _OTHER_ORDER.match(line) or _RESTART.match(line)))


def reminder_start(text: str) -> bool:
    """A dated reminder whose action is still missing, even after 'to'."""
    m = _REMINDER.fullmatch(clean(text))
    if not m or _QUOTE.search(text):
        return False
    # Consume the entire schedule. Once there is a subject the reminder
    # is complete, and an unrelated next command must stay separate.
    from . import when
    schedule = m[1].removesuffix(" to")
    return bool(when.read(schedule) or when.IN_SPAN.fullmatch(when.dashed(schedule)))


def waiting_for_more(text: str) -> bool:
    """A lead-in or a request still waiting for its subject, even after a full stop."""
    return starter(text) or search_fragment(text) or reminder_start(text) or bool(_MISSING.fullmatch(clean(text)) and not _QUOTE.search(text))


def continuable(text: str) -> bool:
    """A phrase that whole() can join to the next one."""
    return waiting_for_more(text) or bool(_BEGUN.fullmatch(clean(text)) and not _QUOTE.match(text.lstrip()))


def typing_start(text: str) -> str | None:
    """The complete verb at a typing pause. 'In' belongs to 'type in'."""
    m = _BEGUN.fullmatch(clean(text))
    return m[1] if m and m[1] in ("type", "type in", "write") else None


def stump(text: str) -> str | None:
    """Only the start of a request: "Open", "Click on". Gives what to ask back. A scrap of a word, such as "Sc", is one too."""
    w = words(text)
    t = " ".join(w)
    if m := _BEGUN.fullmatch(t):
        return m[1][0].upper() + m[1][1:] + " what?"
    if waiting_for_more(text):
        return "Go on?"
    if _HALF.search(text) and len(w) < 3 and set(w) <= _LINKS or _HUMS.fullmatch(t):
        return "Say that again?"
    if len(w) == 1 and len(t) < 3 and t not in _TINY and not t.isdigit() and t.isascii():
        return f"I only caught “{' '.join(text.split())}”. Say it again?"
    return None


def _scheduled_subject(lead: str) -> bool:
    """A search subject with its own hours, not a time to do the search."""
    schedule = re.search(r" (?:open|closed|available|showing|running|leaving|arriving) ", lead)
    if not schedule:
        return False
    # A noun phrase can have its own relative clause ("trains that are
    # running"). A separate sentence about waiting or availability cannot.
    subject = re.sub(r" (?:that|which)(?:'s| (?:is|are|will be))?$", "", lead[:schedule.start()])
    if not subject or subject.partition(" ")[0] in _ANSWERS:
        return False
    if re.search(r"\b(?:i|we|you|they|he|she|it|let|maybe|wait|later|until|when|am|is|are|can|could|should|would|will)\b", subject):
        return False
    from . import when
    return bool(when.read(lead[schedule.end():]))


def _new_order_after_search(line: str) -> bool:
    """Distinguish a new instruction from a subject like 'rename tools' or 'alarm clocks'."""
    line = re.sub(rf"^(?:{_INTRO} )+", "", line)
    if re.fullmatch(r"rename .+ to .+", line):
        return True
    if not line.startswith(("start ", "wake me ", "snooze ", "in ")):
        return False
    from . import when
    if line.startswith("snooze "):
        return bool(re.fullmatch(rf"snooze(?: (?:it|that|this|the (?:alarm|timer|reminder)))? for {when.SPANS}", line))
    if line.startswith("in ") and " remind me " not in line:
        return False
    return bool(when.clock(line) or when.asked(line))


def whole(begun: str, rest: str) -> str:
    """"Open", a pause, "the browser": one request. What begins anew stands by itself."""
    before, after = clean(begun), clean(rest)
    first = begun.strip().strip(" .,…!?:;-–—")
    if waiting_for_more(begun):
        lookup = search_fragment(begun)
        missing = _MISSING.fullmatch(before)
        if lookup and re.fullmatch(r'["“][^"”]+["”][.?!]?', rest.strip()):
            return first + " " + rest.strip()       # a title can start with "What" or "No"
        if not after or is_stop(rest) or is_goodbye(rest):
            return rest
        # A future action can sound like an answer ("send it") or a new
        # command ("please type hello"). Never hand it to the quick path.
        reminder = reminder_start(begun)
        if reminder:
            link = " " if before.endswith(" to") else " to "
            action = re.sub(r"^(?:(?:please|just) )+", "", after)
            if action == "to" or action.startswith("to "):
                return re.sub(r"(?i)\s+to$", "", first) + " " + rest.strip()
            verb, _, tail = action.partition(" ")
            if verb in ("stop", "cancel"):
                # "Stop. Open Files" is separate, "Stop at the next stop." isn't.
                if not tail or re.match(r"(?i)\s*(?:(?:please|just)\W+)*(?:stop|cancel)(?:\s+(?:that|it|this))?\s*[,.;:!?…–—]", rest):
                    return rest
            if verb in _REMINDER_ACTIONS:
                return first + link + rest.strip()
        # A separate yes/no question starts over. Keep noun phrases such
        # as "can opener" and quoted search strings above intact.
        if lookup or missing:
            # A speaker can hesitate more than once before switching tasks.
            # Inspect only the lead here. Keep rest intact for literal text.
            parts = after.split()
            for i, part in enumerate(parts):
                if part not in ("well", "oh") and not _HUMS.fullmatch(part):
                    after = " ".join(parts[i:])
                    break
        if lookup and (_LOOKUP_QUESTION.match(after) or _new_order_after_search(after)):
            return rest
        # "But not now" postpones the search unless it qualifies a schedule
        # like "restaurant open tomorrow". New orders and refusals still win below.
        if lookup and (delay := _POSTPONE.search(after)):
            if re.search(r"[.!?;]\s+", rest.strip()) or not _scheduled_subject(after[:delay.start()].rstrip()):
                return rest
        answer = verdict(rest)
        if lookup and answer == "no":
            # "GPU with no fan" qualifies a subject. "Thanks, but not now"
            # has no subject and still ends the search. Don't turn the first
            # two words of a longer title into a positive answer.
            # The recognizer can also end this segment right after "instead of".
            lead, *qualifier = re.split(r"(?i)\s+(?:instead\s+of(?:\s+|[.?!,…]*$)|(?:rather\s+than|that(?:['’]s)?|which|with|but\s+not)\s+)",
                                        rest.strip(), maxsplit=1)
            # A title like "All Right Now" can consist entirely of words
            # common in replies. Only a conversational lead lacks a subject.
            if qualifier and set(words(lead)) - FILLER - {"ok", "okay", "alright", "sure", "fine"}:
                reply = verdict(lead)
                if not reply or (reply == "yes" and not re.search(r"\bbut not\b", after)):
                    answer = None
        if answer or _RESTART.match(after):
            return rest
        if lookup and (_SEARCH_TERM.match(after) or re.match(r"(?i)^open[-‑]source\b", rest.lstrip())):
            return first + " " + rest.strip()
        qualifier = _unhummed(before) if lookup else ""
        modifier = _NEEDS_NOUN.search(qualifier)
        # "Doing a basic search on ..." uses search as a noun. An explicit
        # new instruction such as "Actually, search for ..." already won above.
        if modifier and (after == "search" or re.search(r"\bdoing (?:just )?(?:a|the) \w+$", qualifier) and after.startswith("search ")):
            return first + " " + rest.strip()
        if (missing or reminder or lookup) and (_ANEW.match(after) or _OTHER_ORDER.match(after)):
            return first + link + rest.strip() if reminder else rest
        if _HUMS.fullmatch(after):
            return begun
        if reminder:
            # A mode can be the subject of a reminder. For other unfamiliar
            # verbs, only supply "to" if that makes a local reminder parse.
            from . import when
            # Only the join needs a daytime reading of "tomorrow". Keep the
            # real time for "today", or a future morning can look overdue.
            probe = dt.datetime.now()
            if probe.hour < 4 and "tomorrow" in before.split():
                probe = probe.replace(hour=4)
            if mode(rest) or (not before.endswith(" to") and not when.asked(before + " " + after, probe)
                              and (when.asked(before + " to " + after, probe) or when.clock(before + " to " + after))):
                return first + link + rest.strip()
        # Supply a missing "to" only before an action, never before a literal or an answer.
        bare = re.fullmatch(r"i(?: (?:want|need|would like)|['’]d like)", before)
        wish = re.search(r"\bi (?:want|need) you$", before) or (bare and not re.match(r"open source\b", after))
        link = " to " if wish and _ANEW.match(after) else " "
        return first + link + rest.strip()
    if typing_start(begun):
        # "Type" ... "Close the window" is text, even during a preview.
        return rest if is_stop(rest) or is_goodbye(rest) else first + " " + rest.strip()
    if _RESTART.match(after):
        return rest
    rest = " ".join(rest.split())
    if not _BEGUN.fullmatch(before) or _ANEW.match(after) or stump(rest):
        return rest
    return first + " " + rest


# ---- does it ask for an answer, is there more to do ----

_POLITE = re.compile(r"(?i)^\W*(?:(?:hey|terp|ok|okay|and|so)\W+)*(?:can|could|would|will) you\b")
_FOREIGN_POLITE = re.compile(r"(?i)\W*(?:kannst|könntest|puedes|podrías|peux|pourrais|você pode|pode|podes|puoi|potresti)\b")
_ASKS = re.compile(r"(?i)\b(?:tell (?:me|us)|what|what['’]s|which|who|who['’]s|when|where|why|how|read|explain|summari[sz]e|sum up|short version|tldr|describe|check|is there|are there|do i|did|let me know|find out|look up|count)\b")


def bare_question(text: str) -> bool:
    return bool(_QUESTION_MARK.search(text) and not _POLITE.search(text) and not _FOREIGN_POLITE.match(text))


def mentioned(text: str) -> str:
    """The words inside a whole quote, bare question or trailing hesitation, before shortcut matching loses the marks."""
    phrase = unicodedata.normalize("NFKC", _QUESTION_MARK.sub(" ", text)).strip()
    # Politeness around a mention is not an order. Leave verbs outside
    # the quotes intact: Type "Continue?" still contains literal data.
    phrase = re.sub(r"(?i)(?:,?\s+)(?:please|thanks|thank you)[.!]*$", "", phrase)
    if quoted := re.fullmatch(r"""(?is)(?:(?:ok|okay|please|hey|terp),?\s+)*["'“‘«‹「『](.+)["'”’»›」』][.!]*""", phrase):
        phrase = quoted[1].strip()
    if phrase.rstrip("!").endswith(".."):
        return phrase.rstrip(".!").rstrip()
    return phrase if quoted or bare_question(text) else ""


def wants_words(text: str) -> bool:
    """Is part of the request something to be told, or only something to be done?"""
    return bare_question(text) or bool(_ASKS.search(text))


_MORE = re.compile(r"(?i)(?:\b(?:and|then)\b|,)(?: (?:and|then|also|please|just|there|in it|can you|could you))* (?:draw|sketch|paint|write|type|jot|put|add|make|create|set|start|play|pause|search|find|look|go|open|close|click|press|scroll|read|tell|show|"
                   r"send|post|save|copy|paste|fill|turn|move|change|rename|delete|remove|pick|select|calculate|check|give|summarize|explain)\b")
_HELLO = re.compile(r"(?i)^\W*(?:(?:no|nah|nope|okay|ok|yes|yeah|wait|actually|hey|alright|cool|so|and|then|just|please|instead)\b\W*)+")


def goes_on(text: str) -> bool:
    """"Open Notes and write hello in it": there is more to do once the window is up. "No, just open the folder" is one thing."""
    t = _HELLO.sub("", text)
    m = _MORE.search(t)
    return bool(m) and len(words(t[:m.start()])) > 1


# "Back up my files" goes nowhere, and what follows the place is what they want from it: "to get his number", "from the invoice", "the total on it", "Sam's number in Contacts".
_THERE = re.compile(r"(?i)(?:\W*(?:can you|could you|would you|will you|i want to|i'd like to|i wanna|let's|let me)\b)?\W*(?:(open|show|switch|bring|pull up|focus)\b|get\b(?=.+\bup\W*$)|(?:go|get|take|jump|return|back)\b(?=(?:\W+(?:me|back|over))*\W+to\b))"
                    r"(?:\W+(?:me|back|over))*(?:\W+to\b)?(?!.*(?:\b(?:and|then|from|in|to|on|at|by|of|for|with|about|into)\b|['’]s\b))")


def only_goes(text: str, *places: str) -> bool:
    """"Switch to my contacts": being there is all of it. For "take his number from the contacts" it is only the way. In doubt no: that costs one more look, and a yes ends the job."""
    goal = re.sub(r"(?i)\s+for me[.!?]*$", "", _HELLO.sub("", text))
    m = _THERE.match(goal)
    if not m or goes_on(text) or wants_words(text):
        return False
    if (m[1] or "").lower() == "show":
        # A request for information can start with "show me" too.
        name = re.sub(r"^(?:my|the) ", "", clean(goal[m.end():]))
        return bool(name and (name in ("window", "other window") or any(name == clean(p) for p in places if p)))
    return True


def wants_front(text: str, *places: str) -> bool:
    m = re.fullmatch(r"i (?:need|want) (?:my |the )?(.+) in front", clean(_HELLO.sub("", text)))
    return bool(m and any(m[1] == clean(p) for p in places if p))


def wants_edit(text: str) -> bool:
    return bool(re.search(r"(?i)\b(?:fill|write|put|type|paste|enter|insert|add|append|replace|set|update|copy)\b", text))


def edits_here(text: str) -> bool:
    return wants_edit(text) and bool(re.search(
        r"(?i)\b(?:here|this (?:form|record|field|box|window|document|note)|(?:the|my) (?:open|current) form)\b", text))


# ---- the control of that name ----

_SAME = [frozenset(x.split("|")) for x in ("home|homepage|home page", "messages|dms|direct messages|my dms|chat|inbox", "notifications|notifs|alerts", "settings|preferences", "profile|account|my profile", "explore|search and explore", "subs|subscriptions", "trash|bin|rubbish bin",
                                           "ok|okay")]
LOCAL = frozenset(x for g in _SAME for x in g)          # names that most likely are a place in this window, and no app
_ANY = frozenset(KINDS) - {"other"}
NOISE = frozenset("unread new items item".split())
_COUNT = re.compile(r"\d+[kmb]?")
_UNREAD = re.compile(r"(?i)\(\s*\d[\d,.]*[kmb+]*(?:\s+(?:unread|new|notifications?|messages?|items?|mentions?|updates?|requests?|alerts?))*\s*\)")


@functools.lru_cache(4096)
def bare_label(label: str) -> str:
    """"Notifications (3 unread)" is the Notifications button. "new" on its own is a name, and so is "7"."""
    said = words(_UNREAD.sub(" ", label))
    left = [w for w in said if not _COUNT.fullmatch(w)]
    if not left:
        return " ".join(said)
    named = [w for w in left if w not in NOISE]
    return " ".join(named if len(left) < len(said) and named else left)


@functools.lru_cache(4096)
def lead(label: str) -> str:
    """The name itself, where a control says more than that: "Robin (direct message), Offline"."""
    for p in re.split(r"\s*[(,]\s*", label):
        w = words(p)
        if set(w) - NOISE and not _COUNT.fullmatch(" ".join(w)):
            return " ".join(w)
    return ""


def nearly(want: str, name: str) -> bool:
    """The same name in another spelling. Not "follow" and "unfollow", "subscribe" and "subscribed", "on" and "off"."""
    if not want or not name or want[0] != name[0] or abs(len(want) - len(name)) > 12:
        return False
    a, b = want.split(), name.split()
    return len(a) == len(b) and all(x == y or min(len(x), len(y)) > 4 and x[0] == y[0] and not x.startswith(y) and not y.startswith(x) and alike(x, y) >= .84 for x, y in zip(a, b))


@functools.lru_cache(8192)
def _names(label: str) -> tuple[str, str, str]:
    return clean(label), bare_label(label), lead(label)


def rows_named(name: str, rows: list[Row], going: bool = False, any: bool = False) -> list[Row]:
    """Everything with that name, each place once. going: links go before buttons. any: also what cannot be pressed."""
    want = clean(name)
    if not want:
        return []
    wanted = {want, want.replace(" ", "")}
    for group in _SAME:
        if want in group:
            wanted |= group
    kinds = _ANY if any else PRESSABLE
    able = [(r, _names(r.label)) for r in rows if r.label and r.kind in kinds and (r.enabled or any)]
    hits = [x for x in able if x[1][1] in wanted or x[1][0] == want] or [x for x in able if x[1][2] == want]
    if not hits and len(want) > 4:
        hits = [x for x in able if want[0] == x[1][1][:1] and nearly(want, x[1][1]) or want[0] == x[1][2][:1] and nearly(want, x[1][2])]
    hits = [r for r, n in hits if n[0] == want] or [r for r, _ in hits]
    if going:
        hits = [r for r in hits if r.kind == "link"] or hits
    if any:
        hits = [r for r in hits if r.pressable or r.holds_text] or hits
    places: dict = {}
    for r in hits:
        places.setdefault(r.url if r.kind == "link" and r.url else r.id, r)
    return list(places.values())


def best_row(name: str, rows: list[Row], going: bool = False, any: bool = False) -> Row | None:
    """The one control with that name. Two different ones are not for a guess."""
    hits = rows_named(name, rows, going, any)
    return hits[0] if len(hits) == 1 else None


# ---- other languages ----
# A short command becomes the English one: "abre YouTube" is "open YouTube". What tongues.py does not have stays as it was said.

def _fold(word: str) -> str:
    """Without capitals and accents. Short words keep their accents: "sí" is a yes, "si" is an if."""
    word = word.casefold().replace("ß", "ss")
    return word if len(word) < 4 else "".join(c for c in unicodedata.normalize("NFD", word) if not unicodedata.combining(c))


def _plain(text: str) -> str:
    return " ".join(_fold(w) for w in re.findall(r"[^\W_]+(?:'[^\W_]*)*", unicodedata.normalize("NFC", text).replace("\u2019", "'")))


def _spread(pattern: str) -> list[str]:
    """All the sentences a pattern stands for."""
    m = re.search(r"\[([^][()]*)\]|\(([^][()]*)\)", pattern)
    if not m:
        return [pattern]
    return [p for x in (m[1] if m[1] is not None else m[2]).split("|") + [""] * (m[1] is not None) for p in _spread(pattern[:m.start()] + x + pattern[m.end():])]


def _either(phrases) -> str:
    return "|".join(re.escape(p) for p in sorted({_plain(x) for x in phrases} - {""}, key=len, reverse=True)) or "(?!)"


class _Tongue:
    """One language, made ready for comparing."""

    def __init__(self, code: str):
        d = tongues.ALL[code]
        polite = _either(p for p in d["please"] if len(p.split()) == 1 or not set(p.split()) <= set(d["please"]))
        self.front, self.back = re.compile(rf"(?:(?:{polite}|terp ?pilot) )+(?=\S)"), re.compile(rf"(?: (?:{polite}|terp ?pilot))+$")
        self.numbers = {_plain(w): n for n, w in enumerate(d["count"])} | {_plain(w): n for w, n in d["numbers"].items()}
        self.yes, self.no, self.stop = {_plain(x) for x in d["yes"]}, {_plain(x) for x in d["no"]}, {_plain(x) for x in d["stop"]}
        self.sounds = re.compile(rf"(?:(?:{_either(d['sounds'])}) )+(?=\S)")
        self.the = re.compile("(?:" + "|".join(re.escape(_plain(x)) + ("" if x.endswith("'") else " ") for x in d["articles"]) + ")+")
        self.more, self.points = re.compile(rf"(?:^| )(?:{_either(d['more'])})$"), re.compile(rf"(?:^| )(?:{_either(d['points'])})(?: |$)")
        self.no_word, self.asking = re.compile(rf"(?:^| )(?:{_either(d['no'])})(?: |$)"), re.compile(rf"(?:{_either(d['asks'])})(?: |$)")
        self.join = re.compile(rf" (?:{_either(d['joins'])}) ")
        slots = dict(n=rf"(?P<n>\d+|{_either(self.numbers)})", x=r"(?P<x>\S+(?: \S+){0,3})", words=r"(?P<words>\S.*)", site="(?P<site>youtube|twitter|google|reddit|github|twitch|amazon|wikipedia|x)")
        self.fixed: dict[str, str] = {}
        self.open: list = []
        for english_, patterns in d["do"].items():
            for p in sorted({p for pattern in patterns for p in _spread(pattern)}, key=lambda p: (-len(p), p)):       # "press the button {x}" before "press {x}"
                if "{" not in p:
                    self.fixed.setdefault(_plain(p), english_)
                    continue
                bits = [slots[b[1:-1]] if b[:1] == "{" else re.sub(r"[^\s ]+", lambda m: re.escape(_plain(m[0])), b.replace("-", " ")) for b in re.split(r"(\{\w+\})", " ".join(p.split()))]
                self.open.append((next((b for b in re.split(r"\{\w+\}", _plain_keep(p)) if b.strip()), "").strip(), "".join(bits), english_))

    def peel(self, said: str) -> str:
        m = self.front.match(said)
        said = said[m.end():] if m else said
        m = self.back.search(said)
        return said[:m.start()] if m and m.start() else said

    def english(self, text: str) -> str | None:
        """The command, None if it is none, and "" for one that is not over or not clear."""
        whole_ = _plain(text)
        for said in dict.fromkeys((whole_, self.peel(whole_), self.peel(self.sounds.sub("", whole_, count=1)))):
            if said in self.fixed:
                return self.fixed[said]
        said = self.peel(whole_)
        for key, rule, english_ in self.open:
            if key not in said or not (m := re.compile(rule).fullmatch(said)):
                continue
            fill = {}
            for slot, got in m.groupdict().items():
                if slot in ("n", "site"):
                    fill[slot] = str(self.numbers.get(got, got))
                    continue
                if slot == "x":
                    got = self.the.sub("", self.front.sub("", got, count=1), count=1)       # "öffne bitte den Browser"
                    if self.no_word.search(got) or self.join.search(f" {got} ") or self.points.search(got):
                        return ""                   # more than a name, or a name that is none
                elif self.asking.match(got) or english_ == "search for {words}" and self.the.match(got):
                    return ""                       # an answer is wanted, or a thing of theirs, and not a page of results
                if not got or self.more.search(got):
                    return ""
                if slot == "words" and english_.startswith("set a timer"):
                    got = self.the.sub("", got, count=1)
                fill[slot] = _spelled(got, text)
            if "x" in fill and english_.startswith(("open", "close", "go to")):
                fill["x"] = tongues.THINGS.get(clean(fill["x"]), fill["x"])
            return english_.format(**fill)
        return None


def _plain_keep(p: str) -> str:
    return "".join(b if b[:1] == "{" else " " + _plain(b) + " " for b in re.split(r"(\{\w+\})", p))


def _spelled(got: str, text: str) -> str:
    """As it was written: "C++" stays that."""
    all_, n = text.split(), len(got.split())
    for i in range(len(all_)):
        for k in range(min(n, len(all_) - i), 0, -1):
            part = " ".join(all_[i:i + k])
            if _plain(part) == got:
                return part.strip(" .,!?;:…\"“”«»")
            if _plain(part).endswith("'" + got) or _plain(part).endswith("-" + got):
                return part.split("'")[-1].strip(" .,!?;:…\"")
    return got


@functools.lru_cache(None)
def _tongue(code: str) -> _Tongue:
    return _Tongue(code)


@functools.lru_cache(256)
def english(text: str, lang: str = "any") -> str | None:
    """The English command for a short one in another language, or None. "any": it has to mean the same in every language that knows it."""
    if lang == "en" or not text or len(text) > 160 or _QUESTION_MARK.search(text) and not _FOREIGN_POLITE.match(text):
        return None
    if lang in tongues.ALL:
        return _tongue(lang).english(text) or None
    found = sorted({e for c in tongues.ALL if (e := _tongue(c).english(text)) is not None}, key=len)
    if not found or not found[0] or found[0].split()[0] != found[-1].split()[0]:
        return None
    return found[0] if all(e.endswith(found[0].split(" ", 1)[-1]) for e in found) else None         # "abra o Firefox": Portuguese knows that "o" is no part of the name, Spanish does not


def warm() -> None:
    """Makes the other languages ready, about a fifth of a second. Without this the first command does it."""
    for c in tongues.ALL:
        _tongue(c)


def _foreign_stop(text: str) -> bool:
    said = _plain(re.sub(r"(?i)\bterp ?pilot\b|\bterp\b", " ", text))
    if not said or len(said.split()) > 6:
        return False
    for c in tongues.ALL:
        t = _tongue(c)
        for x in (said, t.peel(said), t.sounds.sub("", said, count=1)):
            if x in t.stop or re.sub(r"^(\S.*?)(?: \1)+$", r"\1", x) in t.stop:         # "para para para"
                return True
        front, _, last = said.partition(" ")
        if front in ("nein", "nee", "no", "non", "nao", "não") and re.search(r"^\W*\w+\s*[,.!;]", text) and last in t.stop:       # without a mark "não para" is "don't stop"
            return True
    return False


_FOREIGN_DEEDS = re.compile(r"\b(?:schick|sende|losch|envia|envoie|manda|mandalo|invia|borra|elimin|supprim|cancella|apagar|excluir|enviar|mandar)")


def _foreign_verdict(text: str, question: str) -> str | None:
    said = _plain(text)
    if not said or len(said.split()) > 6:
        return None
    for c in tongues.ALL:
        t = _tongue(c)
        bare = t.peel(said)
        if bare in t.yes:
            return None if question and _FOREIGN_DEEDS.search(bare) else "yes"
    for c in tongues.ALL:
        first = _tongue(c).peel(said).split()[0]
        if first in ("nein", "nee", "nö", "non", "nao", "não") or said in ("nicht", "lieber nicht", "besser nicht", "mejor no", "pas maintenant", "meglio di no", "melhor não", "noch nicht", "todavía no", "todavia no", "ainda não", "non ancora"):
            return "no"
    return None

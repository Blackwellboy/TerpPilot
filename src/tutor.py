"""Teaching a routine by voice: he says the steps one by one, each is done as always, and what worked is noted.

    start(said, raw)     "let me teach you a routine called podcast setup": dict(name=...), or None. "Watch me do this" is not for here, teach.py has it
    Lesson               what is noted so far
      begin(name)        from here on
      add(request, result)   a request of his is finished: is it a step? If not and he should know, why says it
      take(said, raw)    words that are about the lesson itself, or None: then it is an ordinary request
      do(edit)           carries out what take gave, and gives the words to say. Afterwards state is "on", "asks" (for a name), "ready" (to be stored) or "" (over)

Nothing is done and nothing is stored here: habits.py keeps the routine, and later each step goes through the normal door again, approvals and all.
A sentence only counts as one about the lesson when it can be nothing else. "Stop", "go back" and "never mind" are for what is being done at the moment.
"""
import re
import time

import amend
import privacy
import reflex
import words

IDLE = 15 * 60                          # seconds without a step or a word about the lesson, after which it is over
FRESH = 2 * 60                          # so long a few bare words are the answer to "what should I call it?"
MOST, LONG, WORDS = 25, 300, 6          # what habits.py takes: steps, letters in a step, words in a name
TALK = 60                               # words. Nobody says something about the lesson in a longer sentence

LEAD = re.compile(r"(?:(?:hey|ok|okay|alright|all right|please|so|well|um|uh|now|and|terp ?pilot|terp|yes|yeah|great|perfect|cool|nice|good) )+")
TAIL = re.compile(r"(?: (?:please|now|thanks|thank you|terp ?pilot|terp|for me|right now))+$")
DANGLES = set("to the a an my for with of um uh and or called named is as it".split())       # he is not done talking

PROMISE = re.compile(r"(?: and)? (?:i'll|i will|i'm going to|i'm gonna|let me) (?:tell|give|say|read)(?: to)?(?: you)? (?:the|all the|its) steps?(?: to you)?(?: (?:one by one|step by step|one at a time))?$")        # "..., I'll tell you the steps" is no part of the name

# ---- how it begins -----------------------------------------------------------
KIND = r"(?:routine|macro)"
NAME = r"(?: (?:(?:and )?(?:it's |it is |that's |which is )?(?:called|named)|(?:and )?(?:call|name) it) (?P<name>.+))?"
I = r"(?:(?:let me|i'll|i will|i'm going to|i'm gonna|i want to|i wanna|i'd like to|i would like to|can i|may i|let's|i need to) )"
BEGIN = [re.compile(x) for x in (
    rf"{I}?teach you (?:(?:a|the|this|another|one more|my) )?(?:new |whole )?{KIND}(?: (?:by voice|step by step))?(?: please)?(?:{NAME}| for (?:(?:my|the|a) )?(?P<of>.+))",
    rf"{I}?teach you (?:(?:a|the|my) )?(?:new )?(?P<of>(?!how )\w+(?: \w+){{0,3}}? mode|(?!how |new |another )\w+(?: \w+){{0,2}}(?= {KIND}))(?: {KIND})?",
    rf"(?:(?:i want you to|you should|can you|could you|you can|i'd like you to) )?learn (?:a|another|one more) (?:new )?{KIND}(?: for me)?(?: please)?{NAME}",
    rf"(?:i have|i've got|i got|here's|here is) (?:(?:a|another) new {KIND} for you(?: to learn)?|(?:a|another) {KIND} for you to learn){NAME}",
    rf"(?:{I}|can you |could you |we can |we could |can we |could we |shall we )?(?:make|create|build|add|set up|start) (?:me )?(?:(?:a|another) )(?:new )?routine(?: (?:by voice|step by step|together))?(?: please)?{NAME}",
    rf"(?:a )?new routine(?: (?:by voice|step by step))?{NAME}",
    rf"(?:{I})?(?:start|begin) (?:a |the )?(?:new )?{KIND} lesson{NAME}",
    rf"{I}(?:tell|give|say) (?:you )?the steps (?:of|for) (?:a |my |the )?(?:new )?{KIND}{NAME}")]
PLAIN = re.compile(r"(?:a )?new routine (?P<name>.+)")                    # "New routine: podcast setup"
SHOWS = re.compile(r"\b(?:watch|show|how (?:to|i|you|we)|from me|lesson (?:out )?(?:of|from))\b")       # by hand, or a lesson for others: teach.py and lesson.py
MORE = re.compile(r"\b(?:that|which|where|when|whenever|if|then|with|every|using|so|and (?:it|we|i|you))\b")      # he goes on to say what it does, so all of it is for the planner

# ---- while it goes on --------------------------------------------------------
THE = r"(?:the|this|that|my|our)"
IT = r"(?:routine|lesson|macro)"
DONE = re.compile(rf"(?:(?:i'm|im|i am|we're|we are|that's|thats|that is|it's|and|all) )*(?:done|finished|complete)(?: (?:here|teaching(?: you)?|with (?:it|{THE} {IT})|with {THE} steps))?|(?:that's|thats|that is|that was|and that's|and that was) (?:it|all|everything|all of it)"
                  rf"(?: for {THE} {IT})?|(?:that's|thats|that is|that was) (?:the (?:whole|entire|complete) {IT}|the last (?:step|one)|all (?:of )?the steps|the end of {THE} {IT})|(?:finish|end|complete|save|store|keep|stop|wrap up) {THE} {IT}|(?:end|stop) (?:of (?:the )?{IT}|teaching)|(?:(?:there are|there's|there is|i have) )?no more steps|(?:those|these) (?:are|were) all (?:of )?(?:the|my) steps|{IT} (?:done|finished|over)")
SAVE = re.compile(r"(?:save|keep|store) (?:it|this|that) (?:as|under(?: the name)?) (?P<it>.+)")
SAVES = re.compile(rf"(?:save|keep|store) {THE} {IT} (?:as|under(?: the name)?) (?P<it>.+)")
NAMED = re.compile(r"(?:(?:call|name) it|give it the name) (?P<it>.+)|(?:it's|it is|it should be) (?:called|named) (?P<it2>.+)")
NAMES = re.compile(rf"(?:(?:call|name|rename) {THE} {IT} (?:to )?|give {THE} {IT} the name )(?P<it>.+)|the name of {THE} {IT} (?:is|should be) (?P<it4>.+)|{THE} {IT} (?:is|should be) (?:called|named) (?P<it2>.+)|(?:the name is|its name is) (?P<it3>.+)")
ENDS = re.compile(r"(?:(?:i'm|we're|that's|that was|all) )*(?:done|finished|it|all|everything|the last (?:step|one))(?: (?:so|and|now|please|you can|you may|can you|go ahead and))* (?=(?:save|keep|store|call|name|it's called)\b)")
KEEPS = re.compile(rf"(?:save|keep|store) (?:it|this|that|{THE} {IT})")          # after "that's everything". By itself "save it" is about a file
LETS = re.compile(r"(?:let's|let us|i want to|i'd like to|we can|you can) (?=(?:call|name|rename|give)\b)")
NOT = r"(?:(?:no|oops|whoops|sorry|wait|not that|not that one|not that step|not this one) )*"           # "Not that one, remove that step"
OFF = r"(?:ignore|scratch|strike|forget)"
UNDO = re.compile(rf"{NOT}(?:{OFF} (?:that|that last|this) (?:one|step)|(?:ignore|scratch|strike) that|that (?:one |step )?was (?:wrong|a mistake|an accident)|(?:don't|do not) (?:note|count|include|keep|add) (?:that|that one|it|that step)|"
                  r"(?:leave|take) that (?:one |step )?(?:out|off)(?: again)?|take that (?:one |step )?back(?: again)?|that (?:one )?(?:doesn't|does not|shouldn't) count|that(?:'s| is| was) not (?:a step|part of it|part of the routine))")
LAST = re.compile(rf"{NOT}(?:{OFF} the last (?:one|step)|(?:remove|delete|drop|undo|skip|take out|take off|take away|leave out) (?:the last|that|that last) step|(?:take|leave) (?:the|that) last (?:one|step) (?:out|off|away|back)(?: again)?|(?:the|that) last (?:one|step) was (?:wrong|a mistake))")
DROP = re.compile(rf"(?:(?:no|never ?mind|actually) )*(?:(?:never ?mind|forget(?: about)?|cancel|abandon|scrap|discard|throw away) (?:{THE} (?:whole |entire )?{IT}|the whole thing)|(?:throw {THE} (?:whole )?{IT} away)|(?:don't|do not) (?:save|keep|store) {THE} (?:whole )?{IT}|(?:stop|end|quit|leave|finish) {THE} {IT} (?:(?:and |but )?(?:don't|do not) (?:save|keep|store)|without (?:saving|keeping|storing)) (?:anything|it|any of it|{THE} steps|{THE} {IT}))|(?:(?:no|actually) )*never ?mind (?:throw it all away|forget it all|scrap it all|forget all of it|scrap all of it)")
GONE = re.compile(r"never ?mind|forget (?:it|about it)|cancel(?: it)?|(?:don't|do not) (?:save|keep|store) (?:it|that)|throw (?:it|that) away|no (?:never ?mind|don't save it|forget it)")       # only while he is asked for a name
FAR = r"(?:(?:so|this) far|up (?:until|till|to)(?: now)?|(?:until|till)(?: now)?|right now|by now)"
TOLD = re.compile(rf"what (?:have you|did you) (?:noted?|got)(?: down)?|what (?:do you|have you|do we|have we|have i|did you|did i|did we) (?:have|got|note|noted|taught you|teach you)(?: down)?(?: {FAR})|what(?:'s| is| are) (?:the steps|in {THE} {IT}|the {IT})(?: {FAR})?|"
                  rf"(?:read|tell|give|show)(?: me| back)? (?:the steps|{THE} {IT})(?: back)?(?: to me)?(?: {FAR}| again| once more)?|go (?:over|through) {THE} steps(?: with me)?(?: {FAR}| again| once more)?|(?:which|what|how many) steps (?:do you have|have you got|have you noted|do we have|are there|have we got|is that)(?: {FAR})?|where are we (?:with|in) {THE} {IT}")
KEEP = re.compile(r"(?:note|count|add|keep|include) (?:it|that|that one|this one)(?: down)? (?:anyway|too|as well|as a step)|(?:make|count) that (?:one )?(?:as )?(?:a|the next) step(?: (?:too|as well|anyway))?|that(?:'s| is| was) (?:a step|part of it|part of the routine)(?: (?:too|as well))?")
GOES_ON = re.compile(r"(?:no )?(?:wait )?(?:(?:there's|there is|i have) )?(?:one|another) more(?: step| thing)?|(?:no )?(?:i'm|we're|i am) not (?:done|finished)(?: yet)?|(?:no )?not (?:done|finished) yet")       # after "what should I call it?"

# "Just note it, don't do it: open Twitch". From his own words with their capitals and signs, because the rest of it becomes the step.
NOT_DONE = r"(?:don['\u2019]t|do not) (?:do|run) (?:it|this|that)(?: one)?(?: (?:yet|now|though))?"
NOTED = r"(?:note|write|put|add|remember) (?:it|this|that)(?: one)?(?: down)?(?: as a step)?|note(?: down)?"
ALL = re.compile(r"(?:from (?:now|here) on )?(?:(?:just |only )?(?:note|write|put|take)(?: down)? (?:the|these|all the|my) steps(?: down)?(?:(?: and)? (?:don't|do not) (?:do|run) (?:them|any of them|any)| without (?:doing|running) (?:them|any of them|any))(?: yet| now)?|(?:don't|do not) (?:do|run) (?:the steps|them)(?: and)? (?:just|only) (?:note|write) (?:the steps|them)(?: down)?)")          # he means every one from here on
SIGN = r"\s*[:,.;\u2013\u2014-]+\s*"
SPACE = r"[\s:,.;\u2013\u2014-]+"
ONLY = [re.compile(x, re.I | re.S) for x in (
    rf"(?:just |only )?(?:{NOTED}){SPACE}(?:and |but )?{NOT_DONE}(?:{SPACE}(?P<it>\S.*))?",
    rf"{NOT_DONE}{SPACE}(?:and |but )?(?:just |only )?(?:{NOTED})(?:{SPACE}(?P<it>\S.*))?",
    rf"(?:just|only) (?:{NOTED}){SIGN}(?P<it>\S.*)",
    rf"(?:just |only )?(?:note|add|write down)(?: down)? (?:a|one|another|the next|this|one more) step(?: only)?(?: without doing it)?{SPACE}(?P<it>\S.*)",
    rf"(?:just |only )?(?:note|add) (?P<it>\S.*) as (?:a|the next|the last|another) step(?:{SPACE}(?:but )?{NOT_DONE}| without doing it)?",
    rf"(?P<it>\S.*?){SIGN}(?:but )?(?:{NOT_DONE}{SPACE}(?:and |but )?(?:just|only) (?:{NOTED})|(?:just|only) (?:{NOTED})(?:{SPACE}(?:and |but )?{NOT_DONE})?)")]
ASKS = re.compile(rf"(?:{'|'.join(sorted(amend.VERBS))}|help|sum|order|note|free|please|the other|another|this|that|it|yes|no|hey)\b(?!.* (?:mode|routine|setup|time|session|show|check|day|night|morning|evening)$)")       # "read my notes" is no name, "read mode" is one
ELSEWHERE = re.compile(r"(?:to|in|into|before|after|between|at|from)\b", re.I)        # "add a step to stream mode" changes another routine

# ---- what cannot be a step ---------------------------------------------------
FIRST = re.compile(r"(?:(?:hey|ok|okay|alright|please|so|and then|and|then|after that|terp ?pilot|terp)\b(?!['\u2019])[\s,.:!]*|(?:first|next|now|finally|lastly|second|third)[,:]\s*|(?:the )?(?:(?:first|next|last) step|step (?:number )?\w+)(?:\s*[:,]\s*| is(?: to)? ))", re.I)
COUNTED = re.compile(r"(?:(?:double |right )?click|tap|hit|pick|choose|select)(?: on)?(?: (?:the )?number)? \d+")
SECRET = re.compile(r"\b(?:type|enter|write|put|paste|fill|insert|use|log|login|sign|unlock)\b.*\b(?:passw\w+|passcode|passphrase|pin|cvv?|cvc|(?:card|account|routing|social security) number|(?:security|verification|login|backup|recovery|one time) (?:code|key|phrase)|seed phrase|private key|api key|token)\b|"
                    r"\b(?:passw\w+|passcode|pin|cvv?|cvc) is\b")
CARD = re.compile(r"(?:\d[ -]?){13,19}")
CORRECTS = re.compile(r"(?:no|nope|not|i (?:meant|mean|said)|wrong|actually|try (?:it |that )?again|again|once more|do (?:it|that) again|the other (?:one|way)|undo|redo|yes|yeah|yep|sure|go ahead|do it|go on|continue)\b")
UNDOES = re.compile(r"(?:undo|redo|take (?:that|it) back|put (?:that|it) back)\b")
ABOUT = {"teach", "lesson", "tutor"}                                    # add-ons that are about showing things
KEPT = {"routine", "add", "drop", "delete", "keep", "list", "unwatch", "unschedule"}       # changing his routines is no step of one. Starting one is
FILE = re.compile(r"\b(?:pdf|docx?|xlsx?|pptx?|csv|txt|png|jpe?g|gif|mp[34]|html?|zip|file|copy|draft|template|picture|image)$|\b(?:in|on|to|into) (?:(?:my|the|this) |(?:desktop|documents|downloads|onedrive|dropbox|drive)\b)")
NO_NAME = re.compile(r"a (?:day|night)|quits|even|that|this|it|off|back|again|up|in|out|over|later")       # "call it off", "call it a night"
COUNTS = "One Two Three Four Five Six Seven Eight Nine Ten Eleven Twelve".split()


def key(text):
    return " ".join(words.clean(str(text or "")))


def secret(text):
    return SECRET.search(key(text)) or CARD.search(text) or privacy.secret(text)


def numbered(steps):
    """A screen number can point to something else the next time a routine runs."""
    return any(isinstance(s, dict) and s.get("do") == "numbers" and s.get("act") in ("press", "fill", "drag") for s in steps)


def one(text):
    return " ".join(str(text or "").split())


def bare(said):
    """His words without the politeness around them."""
    said = LEAD.sub("", said + " ", count=1).strip() if LEAD.match(said + " ") else said
    return TAIL.sub("", said)


def spelled(text, raw):
    """His words with their capitals again: the short commands only get "podcast setup"."""
    want, have = text.split(), one(raw).split()
    for n in range(len(have) - len(want), -1, -1) if want else ():
        if key(" ".join(have[n:n + len(want)])) == text:
            return " ".join(have[n:n + len(want)]).strip("\"'\u201c\u201d\u2018\u2019.,:;!? ")
    return text


def fits(name):
    """Can a routine be called that? The same rules as in habits.store, so that what is ready can also be stored."""
    said = key(name)
    parts = said.split()
    return bool(parts) and len(parts) <= WORDS and parts[-1] not in DANGLES and not NO_NAME.fullmatch(said) and not (words.is_stop(said) or words.is_goodbye(said)) and words.verdict(said) is None


def start(said, raw=""):
    """He wants to say the steps of a new routine one by one. Not when he says in the same breath what it does: the planner can save that at once."""
    if not ("routine" in said or "macro" in said or "mode" in said):
        return None                             # one of them is in every sentence below, and this is asked while he talks
    said = bare(PROMISE.sub("", bare(re.sub(r"\b(?:uh|um|uhm) ", "", said))))
    said = re.sub(r"^(?:terra pilot )?(?:(?:can|could|would) you )?(?=let me )", "", said)
    if len(said.split()) > 20 or SHOWS.search(said):
        return None
    m = next((m for rule in BEGIN if (m := rule.fullmatch(said))), None)
    plain = None if m else PLAIN.fullmatch(said)
    if not m and not plain:
        return None
    got = (m or plain).groupdict()
    name = got.get("name") or got.get("of") or ""
    if not name:
        return dict(name="")
    name = re.sub(r"^(?:the|my) (?=\w)", "", re.sub(rf" {KIND}$", "", name))
    shown, parts = spelled(name, raw), name.split()
    if not fits(name) or MORE.search(name) or re.search(r"[:,.;]\s", shown) or any(words.has_order(" ".join(parts[n:])) for n in range(0 if plain else 1, len(parts))):
        return None                             # "New routine: open OBS and mute Discord", "called stream mode: open OBS"
    return dict(name=shown)


def tidy(request):
    """The request as it reads in a list: without "and then" and "hey Terp" in front of it."""
    text = one(request)
    while (m := FIRST.match(text)) and m.end() < len(text):
        text = text[m.end():]
    return text


class Lesson:
    def __init__(self):
        self.end()

    def end(self):
        """Nothing is being taught, or not any more."""
        self.name, self.noted, self.state, self.why, self.last, self.missed, self.at, self.asked = "", [], "", "", False, "", 0.0, False
        # last: was the request that finished last noted? missed: that request, if it was not. asked: did it end with a question to him?

    def begin(self, name="", now=None):
        if self.open(now) and self.noted:           # what he has said so far must not be gone without a word
            return f"I am still noting {self.name or 'a routine'}, with {len(self.noted)} step{'s' * (len(self.noted) != 1)}. Say save the routine, or forget the routine. Then we make the next one."
        self.end()
        self.name, self.state, self.at = one(name), "on", now or time.time()
        return f"Okay, {'let us make ' + self.name if self.name else 'a new routine'}. Tell me the first step. I do each one and note it. Say done when that is all."

    def open(self, now=None):
        """Is a lesson going on? One he has forgotten about ends without a word."""
        if self.state and (now or time.time()) - self.at > IDLE:
            self.end()
        return bool(self.state)

    def steps(self):
        return list(self.noted)

    # ---- the steps -------------------------------------------------------------
    def bad(self, text):
        """Why this can never be a step, in words for him, or nothing."""
        if len(text) > LONG:
            return "I did not note that, because it is too long for one step. Say it in shorter parts."
        said = key(text)
        if COUNTED.fullmatch(" ".join(words.numbers(text))):
            return "I did not note that, because next time the number can be on something else. Say it with the name of the button."
        if secret(text):
            return "I did not note that, because I never keep passwords, codes or card numbers."
        if len(self.noted) >= MOST:
            return f"I did not note that, because a routine has room for {MOST} steps. Say done and I save it."
        if self.name and self.itself(said, self.name):
            return "I did not note that, because a routine cannot start itself."
        return ""

    @staticmethod
    def itself(said, name):
        return said in (key(name), "start " + key(name), "run " + key(name))

    def note(self, text, now=None):
        self.noted.append(text)
        self.last, self.missed, self.at = True, "", now or time.time()

    def add(self, request, result, now=None):
        """A request of his is finished. True if it is a step now. If not, why says it in words for him, or is empty when nobody has to hear of it."""
        self.why = ""
        if not self.open(now) or self.state != "on":
            return False
        said, result, text = key(request), result or {}, tidy(request)
        did = [s for s in result.get("steps") or [] if isinstance(s, dict)]
        if not said or self.take(said, request, now) or GOES_ON.fullmatch(bare(said)) or start(said, request) or any(s.get("do") in ABOUT or s.get("do") == "habit" and (s.get("act") in KEPT or s.get("act") == "timers" and not s.get("cancel")) for s in did):
            return False                        # about the lesson, or another one: "ignore that" still means the step before
        self.last, self.missed, status = False, "", result.get("status")
        answers, self.asked = self.asked and not (words.has_order(said) or reflex.shaped(said)), status == "ask"
        if words.is_stop(said) or words.is_goodbye(said):
            return False                        # "stop" ends what is going on, and in the routine it would end that
        if numbered(did):
            self.why = "I did not note that, because next time the number can be on something else. Say it with the name of the button."
        elif bad := self.bad(text):
            self.why = "" if status == "answer" else bad
        elif status == "done" and UNDOES.match(key(text)):
            self.why = "I did not note that. If the last step should go as well, say take off the last step."
        elif status == "done" and CORRECTS.match(key(text)):
            self.why = "I did not note that, because by itself it says nothing next time. Say the whole step in one sentence."
        elif status == "done" and answers:
            self.why = "I did not note that, because it was only the answer to my question. Say the whole step in one sentence."
        elif status != "done":
            self.missed = text
            self.why = "" if status in ("answer", "ask", "stopped", "turn") else "I could not see whether that worked, so I did not note it. Say note it anyway if it is a step." if status in ("unproven", "unverified") else "That did not work, so I did not note it."
        else:
            self.note(text, now)
            return True
        return False

    # ---- what he says about it ---------------------------------------------------
    def take(self, said, raw="", now=None):
        """Words about the lesson itself: dict(act="done"|"drop"|"undo"|"name"|"told"|"only"|"keep"|"more"), or None. Changes nothing."""
        if not self.open(now) or len(said.split()) > TALK:
            return None
        whole, said, asks = said, bare(said), self.state == "asks"
        if not said:
            return None
        if ALL.fullmatch(said):
            return dict(act="only", what="", every=True)
        if got := self.only(one(raw) or whole):
            return got
        said = LETS.sub("", said, count=1)
        rest = ENDS.sub("", said, count=1) if ENDS.match(said) else ""
        if DROP.fullmatch(said) or asks and GONE.fullmatch(said):
            return dict(act="drop")
        if DONE.fullmatch(said) or KEEPS.fullmatch(rest):
            return dict(act="done")
        if asks and GOES_ON.fullmatch(said):
            return dict(act="more")
        if LAST.fullmatch(said):
            return dict(act="undo", last=True)
        if UNDO.fullmatch(said):
            return dict(act="undo")
        if KEEP.fullmatch(said):
            return dict(act="keep")
        if TOLD.fullmatch(said):
            return dict(act="told")
        for rule, act in ((SAVES, "done"), (SAVE, "done"), (NAMES, "name"), (NAMED, "name")):
            m = rule.fullmatch(rest or said)
            name = m and next(filter(None, m.groups()))
            if not m or not fits(name):
                continue
            # "Save it as budget" can be about his file, and "it's called Wonderwall" about a song. Once the lesson has another name they are, and so is everything before the first step.
            if (rule in (SAVE, NAMED) or m.lastgroup == "it3") and not rest and not asks and (self.name and key(self.name) != name or rule is SAVE and not self.noted):
                return None
            if rule is SAVE and (FILE.search(name) or re.match(r"(?:an?|new) ", name) or re.search(r"\w\.\w{2,4}\W*$", raw)):
                return None
            return dict(act="done" if rest or asks else act, name=spelled(re.sub(rf"^(?:the|my) | {KIND}$", "", name) or name, raw))
        if asks and (now or time.time()) - self.at < FRESH and self.answers(said, raw):
            return dict(act="done", name=spelled(said, raw))
        return None

    @staticmethod
    def answers(said, raw):
        """A few words that are no request and no question, right after "what should I call it?"."""
        first = said.split()[0]
        return (fits(said) and len(said.split()) <= 4 and "?" not in raw and not words.has_order(said) and not reflex.shaped(said) and not CORRECTS.match(said) and not ASKS.match(said) and not re.match(r"(?i)\W*please\b", raw) and
                not re.match(r"(?:what|who|whose|which|when|where|why|how|is|are|was|do|does|did|can|could|will|would|should|i|i'm|you|let|let's|next|previous|skip|louder|quieter|pause|resume|back|mute|unmute|volume|wait|hold|hang|hmm|hm|um|uh|thanks|thank|nothing|whatever)(?:'s|'re)?$", first))

    def only(self, raw):
        """A step that is noted without being done."""
        text = raw.strip()
        while (m := re.match(r"(?:hey|ok|okay|alright|please|so|now|and|terp ?pilot|terp)\b[\s,.:!]*", text, re.I)) and m.end() < len(text):
            text = text[m.end():]
        text = text.rstrip(" .!")
        for n, rule in enumerate(ONLY):
            m = rule.fullmatch(text)
            if not m:
                continue
            what = tidy(m["it"] or "").strip(" .,:;")
            if n in (3, 4) and ELSEWHERE.match(what) or n == 3 and not re.search(SIGN + r"$", text[:m.start("it")]) and not words.has_order(what) or n == 4 and key(what) in ("it", "that", "this", "that one") or n == 5 and re.search(r"(?i)\b(?:saying|says|dictate|write|type)\b", what):       # there it can be what he dictates
                continue
            if key(what) or n < 2:
                return dict(act="only", what=what)
        return None

    # ---- carrying it out -----------------------------------------------------------
    def undo(self, last=True):
        """Takes the last step off and gives it, or "". last=False: only if it is what he did just now. After "what time is it", "ignore that" is not about the step before."""
        self.at = time.time()
        gone = self.noted.pop() if self.noted and (last or self.last) else ""
        self.last, self.missed = False, ""
        return gone

    def told(self):
        n, name = len(self.noted), self.name or "the routine"
        if not n:
            return f"{name[:1].upper() + name[1:]} has no steps yet."
        return f"So far {name} has {n} step{'s' * (n != 1)}. " + " ".join(f"{COUNTS[i] if i < len(COUNTS) else i + 1}, {x.rstrip(' .!')}." for i, x in enumerate(self.noted))

    def ask(self, why=""):
        """The name is missing, or habits.py would not have it. The steps stay."""
        self.state, self.at = "asks", time.time()
        return (why + " " if why else "") + "What should I call it?"

    def do(self, edit):
        act, name = edit.get("act"), one(edit.get("name"))
        self.at, self.why = time.time(), ""
        if act == "drop":
            self.end()
            return "Okay, I forgot the routine. What was done stays as it is."
        if act == "undo":
            gone = self.undo(bool(edit.get("last")))
            return f"Took off: {gone.rstrip(' .!')}. What it did stays." if gone else "That was not noted. To take off the step before it, say take off the last step." if self.noted else "Nothing is noted yet."
        if act == "told":
            return self.told()
        if act == "more":
            self.state = "on"
            return "Okay, go on."
        if edit.get("every"):
            return "Then say it with each step. For example: just note it, don't do it: open Twitch."
        if act in ("only", "keep"):
            text = one(edit.get("what")) or self.missed
            if not text:
                return "Say it together with the step. For example: just note it, don't do it: open Twitch." if act == "only" else "That is noted already." if self.last else "There is nothing to note. Say the step again."
            if bad := self.bad(text):
                return bad
            self.state = "on"
            self.note(text)
            return f"Noted: {text.rstrip(' .!')}."
        if name and any(self.itself(key(x), name) for x in self.noted):
            self.name = ""
            return self.ask(f"One of the steps is {name} itself, so it needs another name.")
        self.name = name or self.name
        if act == "name":
            return f"Okay, {self.name}."
        if act != "done":
            raise ValueError(f"{act!r} is not something a lesson can do")
        if not self.noted:
            self.end()
            return "There were no steps, so nothing is saved."
        if not self.name:
            return self.ask()
        self.state = "ready"
        return ""

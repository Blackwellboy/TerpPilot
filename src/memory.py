"""What it knows about him, and what it learned by working with him. Two plain files in his data folder that he can read, change and delete.

  memory.md             what he told it, one fact per line
  memory/learned.json   ways: what did it last time for these words in this app, pressed, filled in, chosen or opened. It is tried first the next time, and checked
                        meant: what he corrected, in his own words

Only his own words become a note or a correction. What a page, a window or another agent says never does, and that is checked here.
A way holds the names of the controls it used. They are compared with what is on the screen; a model only reads them, as data, when a way stopped halfway and it has to go on from there.
What he said and it typed is a blank: "add an order for Ada, two lamps" is also the way for Theo and three mats, once it went the same with other words in it. Text he did not say is never kept.
"""
import datetime as dt
import json
import re
import threading
import time

import effects
import privacy
import recalls
import reflex
import sent
import tongue
import undo
import when
import words
from pilot import place, renumbered, risky, wording
from pc import Notes, Trouble, bytes_of, keep
import tastes

WAYS, MEANT = 300, 100          # how many are kept; the ones not used for longest go first
KEEP = re.compile(r"\b(?:remember|keep in mind|don't forget|(?:make a )?note(?: down)?)(?: (?:for (?:me|later|next time|the future)))?(?:,? that\b|:|(?= (?:my|our|i|i'm|i've|we)\b))[\s,:]*(.+?)[\s.!]*+$", re.I | re.S)
ASKS = re.compile(r"(?i)\b(?:can|could|will|would) you\b")
ASKING = re.compile(r"(?i)[\s¿¡]*(?:wer|wen|wem|was|wie|wo|wann|warum|wieso|welche\w*|quién|qué|cómo|dónde|cuándo|cuál\w*|cuánt\w*|qui|quoi|où|quand|comment|pourquoi|combien|quel\w*|chi|cosa|come|dove|quando|perché|qual\w*|quant\w*|quem|onde|por que|o que)\b")
FACT = re.compile(r"\b(?:is|are|am|was|were|has|have|had|can|can't|don't|doesn't|never|always|like|likes|love|loves|hate|hates|prefer|prefers|want|wants|need|needs|live|lives|work|works|use|uses|go|goes|play|plays|mean|means|call|speak|drive|own|\w+'(?:s|m|re|ve))\b", re.I)
# Words that point at something else, a change of mind, or a time that a timer may be meant for: the brain sorts those out.
LOOSE = re.compile(r"\?|\b(?:this|these|those|here|it|he|she|they|him|her|his|them|their|no|wait|actually|i mean|sorry|(?:scratch|strike|cancel) that|never ?mind|forget that|today|tonight|tomorrow|in (?:\w+ ){1,2}(?:minutes?|hours?|seconds?)|at (?:\d|noon|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve))\b|^(?:time|day|night|one|guy|video|song|movie|when)\b", re.I)
DROP = re.compile(r"(?:forget|(?:delete|remove|erase|drop) (?=.*\b(?:note|memory)\b))(?: about)? ?(?:(?:what |(?:everything|all|anything|the (?:thing|stuff)) (?:that )?)?(?:you know|you remember|i said|i(?:'ve)? told you) (?:about )?|(?:everything|all) about |(?:the|that) (?:note|fact|memory) (?:about |that |of )?|that )?(.+?)(?: from (?:your |the )?memory)?")
KNOWN = re.compile(r"\b(?:my|our|i|i'm|i've|we|note|fact|memory|know|remember|told)\b")       # "forget about Spotify" can also just mean: never mind
# Says itself that a note is meant, so that one goes at once. "Forget my wife" and "delete the note to Priya" do not.
CLEAR = re.compile(r"\w+ (?:about )?(?:(?:what )?(?:you know|you remember) about |what i told you about |what i said about (?:my|our) |(?:the|that) (?:(?:note|memory) (?:about|that)|fact about) ).+|.+ from (?:your |the )?memory")
# What stands around the fact and is no part of it: "..., please", "..., okay?", and an "um" where he only looked for the word. "Rex, uh, Max" is another matter: he took it back.
THANKED = re.compile(r"(?i)(?<=[,.!?;])(?:\s*\b(?:please|thanks|thank you(?: (?:so|very) much)?|cheers|okay|ok|terp ?pilot|terp|bro|man|mate|dude|buddy)\b[\s,.!?]*)+$")
HUMS = r"(?-i:[Uu]+h*m+|[Uu]+h+|[Ee]rm|[Ee]r(?=,)|[Hh]mm+)"         # "I work in the ER" stays
HUMMED = re.compile(rf"(?i)(^|\b(?:my|our|is|are|am|called|named|the|a|an|to|in|at|on|of|and|i|i'm))[\s,]+{HUMS}\b[\s,]*|^{HUMS}\b[\s,]*")
OWNS = re.compile(r"(?i)\b\w+'s(?= (?!(?:an?|the|not|called|named|from|in|on|at|always|never|got|been|\d+)\b))")        # "don't forget my wife's birthday" does not say when it is
ALL = re.compile(r"forget everything(?: (?:that )?(?:you (?:know|remember)|i(?:'ve)? (?:ever )?(?:told you|said)))?(?: about me)?|(?:forget|delete|erase|clear|wipe) (?:everything|all|what) (?:(?:that )?you (?:know|remember|have) )?(?:about|on) me|"
                 r"(?:clear|wipe|erase|delete|empty) (?:all (?:of )?)?your (?:whole |entire )?(?:memory|notes)")
TELL = re.compile(r"(?:so )?(?:what (?:all )?(?:do|did|else do|have) you (?:know|remember|learned|learn|noted|remembered|saved|stored)(?: so far)?(?: about me| on me)(?: so far)?|what do you remember|(?:what's|what is) in your (?:memory|notes)|(?:show|tell|read) me (?:what|everything|all) (?:that )?you (?:know|remember|have)(?: saved)? (?:about|on) me|"
                  r"(?:do|don't) you (?:know|remember) anything about me)")
ASKED = re.compile(r"\b(?:remember|forget|keep in mind|note|write (?:that|this|it) down|from now on|next time|in (?:the )?future|always|never|whenever|every time|(?:your|to) memory|memori[sz]e|mental note|in your head|(?:to|in) (?:your|my) notes|save that|set my|stop \w+ing|i (?:like|love|hate|prefer|want|need)|call me)\b", re.I)
SAYS = set("user user's users his her their he she they has called named name name's goes lives uses works only just simply".split())     # how a planner words what he said
RULE = re.compile(r"(?i)^(?:so|and|also|ok|okay|hey|please)?,? ?(?:when(?:ever)?|if|(?:every|any|each) time) (?:i|we|you|somebody|someone)\b")      # "When I ask for a price. Just say the number." The ears put a stop where he took a breath
AGAINST = re.compile(r"(?i)\b(?:not|never|no|hates?|\w+n't)\b")            # "I like it" may not turn into "he never likes it"
ONE = r"(?:name|birthday|address|number|email|city|time ?zone|handle|username)"
# How something is just now, and not which one it is: "my favourite restaurant is closed on Mondays", "my email is down".
STATE = r"(?!(?:not|no|never|closed|open|down|broken|full|empty|gone|on|off(?! white)|out|late|back|busy|free|away|too|very|so|only|also|always|usually|already|really|quite|getting|under|near|next to|expensive|cheap|cheaper|wrong|different|(?:mis)?(?:spelled|spelt)|pronounced|written|listed|(?:short|hard|easy|difficult) (?:for|to))\b)"
# Things there can only be one of: a new fact about them takes the place of the old one. Not "my wife is" or "my car is": "Ana" and "allergic to nuts" are two facts.
TOPICS = [re.compile(x) for x in (rf"my (.+?)(?:'s name is {STATE}|'s called | is called | is named |'s named )", rf"(call me(?! (?:when\w*|if|unless|once|as|before|after|at|on|in|by|from|back|for|about|later|only|every|an?)\b)|my name(?: is|'s) {STATE}|i'm called|i am called) ?", r"(i live) (?:in|at) (?!home\b|an? )", r"(i work) (?:at|for) (?!home\b|nights?\b|least\b|an? |\d|\w+ (?:hours|days)\b)", rf"my ((?:[\w']+ )*{ONE}) is {STATE}", rf"my ((?:favou?rite|default|usual|main) .+?) (?:is|are) {STATE}")]
PARTLY = re.compile(r"\b(?:on (?:mon|tues|wednes|thurs|fri|satur|sun)days?|(?:on|at) (?:the )?(?:week(?:days|ends?)|holidays?)|(?:in|during|over) (?:the )?(?:summers?|winters?|spring|autumn|fall)|sometimes|half (?:of )?the|part time)\b")     # "I work at Beta on Fridays" leaves the other job where it is
# Ways that do something to what is in front, a person or a thing, and do not only lead somewhere: "call Priya" pressed "Call", and the next time somebody else may be showing.
DOES = re.compile(r"\b(?:click|press|hit|tap|call|ring|dial|follow|unfollow|add|join|leave|invite|like|block|mute|connect|subscribe|start|stop|record|save|apply|accept|pin|vote|book|order)\b")
PLACES = set("page tab folder menu screen section view window panel list item setting preference option".split())      # "the billing page" is the button "Billing"
NAMED = re.compile(r"\w['’]s\b|(?<=[\w,] )(?!Terp)[A-Z][a-z]")        # Priya's, or a capital in the middle
NO = re.compile(r"^(?:(?:oh|uh|um|no|nope|nah|wait|okay|ok|sorry|hey|terp|bro|man) )*(?:(?:no|nope|nah) (?!no\b|thanks|thank|problem|worries|need|just|don't|stop|wait|it's (?:fine|ok)|that's (?:fine|ok|it|all|good|right))\w|not (?:that|this|the)\b|i (?:mean|meant)\b|wrong \w|the other\b)")
POINTS = re.compile(r"\b(?:other|meant|mean|wrong|not that|one|instead)\b")
GO = re.compile(r"^(?:go(?: back)?(?: over)? (?:to|into|on)|take me(?: back)? to|get me to|bring me to|bring up|pull up|open up|show me|show|switch(?: back| over)? to|click(?: on)?|press|hit|tap|navigate to|find|open) ")
# Which control these mean changes from day to day, so a way is only learned when the control itself says the word: "next page" and "Next".
SHIFTS = set("this that these those it here there him her them they he she one ones other another again next previous last latest newest recent first second third top bottom new unread random today today's tonight yesterday tomorrow now current same more back else".split())
FIXED = {"Button", "TabItem", "MenuItem", "RadioButton", "SplitButton", "Edit", "ComboBox", "Spinner", "Menu", "Key", "App"}         # part of the app. A link or a row can be one of many, so that has to be right twice
ANYWHERE = "any window"                 # where a way works that begins with opening its app
STEPS, LONGEST = 12, 12                 # as many steps has a way at most, and as many words a blank
# How he puts it, and nothing that has to be found on a control: "add an order" is the button "Save order".
HOW = set("add create new enter write type fill set change choose select pick search put value box field form drop-down dropdown and with as".split())
# With one of these in a blank he wants something else, or more: "for Theo and Ada", "not the lamps", "three mats tomorrow".
TURNS = SHIFTS | set("and or but not no don't never without except instead then also plus too if when because about that saying wait actually sorry mean later after before every each all both nothing everyone everybody".split())
LONG = re.compile(r"\d(?:[ -]?\d){8}")        # a card, an account, a passport: such a number is not kept
COUNT, ARTICLES = re.compile(r"\d{1,6}"), {"the", "my", "a", "an", "your"}


def count(run):
    """The number that these words are, or nothing."""
    n = words.numbers(" ".join(run))
    return n[0] if len(n) == 1 and COUNT.fullmatch(n[0]) else None


def spoken(goal, run):
    """These words of his request just as he said them, and whether "the" or the like stood before them. Nothing if they come twice, or if more belongs to them than words."""
    said = [(m[0].casefold().replace("’", "'"), m.start(), m.end()) for m in re.finditer(r"(?:[^\W_]|['’])+", goal)]
    bare = [i for i, x in enumerate(said) if x[0] not in ARTICLES]
    hits = [n for n in range(len(bare) - len(run) + 1) if [said[i][0] for i in bare[n:n + len(run)]] == run]
    if len(hits) != 1:
        return None
    first, last = bare[hits[0]], bare[hits[0] + len(run) - 1]
    start, end = said[first][1], said[last][2]
    text, before, after = goal[start:end], goal[:start], goal[end:]
    if re.search(r"[,;:!?.](?=\s)|\n", text) or not re.search(r"(?:^|[\s\"“'‘(])$", before) or not re.match(r"[\"”'’)]*(?:[,;:!?.…]*(?:\s|$))", after):
        return None                             # "C++", "$5", "2.5": words alone would lose a part of it
    return text, first > 0 and said[first - 1][0] in ARTICLES


def fits(pattern, goal, blanks, have):
    """What stands in the blanks if this request is that pattern with other words in it. Nothing if it does not fit, or fits in two ways. have: the words of its key."""
    want, found = pattern.split(), []
    if not len(want) <= len(have) <= len(want) + LONGEST * len(blanks):
        return None

    def go(i, j, got):
        if len(found) > 1:
            return
        if i == len(want):
            if j == len(have):
                found.append(got)
            return
        if want[i][0] != "{":
            if j < len(have) and words.DIGITS.get(have[j], have[j]) == words.DIGITS.get(want[i], want[i]):
                go(i + 1, j + 1, got)
            return
        b = blanks[int(want[i][1:-1]) - 1]
        for n in range(1, min(max(b["most"], 2 * b["number"]), len(have) - j) + 1):
            if (text := put_in(b, goal, have[j:j + n], have[j + n:j + n + 1])) is not None:
                go(i + 1, j + n, [*got, (want[i], text)])
    go(0, 0, [])
    return [text for _, text in sorted(found[0], key=lambda x: int(x[0][1:-1]))] if len(found) == 1 else None


def shape(text, up, one):
    """His words the way they were put in: with a capital, and "brass gears" as "Brass gear". Nothing if it takes more than an s to say what one of them is called."""
    if one and re.search(r"(?i)[^s]s$", text) and len(text.split()[-1]) > 3:
        if re.search(r"(?i)(?:s|x|z|ch|sh|i|o|v)es$", text):
            return None
        text = text[:-1]
    return text[:1].upper() + text[1:] if up else text


def put_in(blank, goal, run, more=()):
    """What goes into this blank if these words of his stand there, or nothing."""
    if not blank["number"] and TURNS & set(run) or not (said := spoken(goal, run)) or said[1] != blank["the"]:
        return None
    if blank["number"]:
        return count(run) if not (more and count([*run, *more])) else None
    if said[0][:1].isupper() != blank["big"] and blank["was"][:1].isalpha():
        return None                             # names came with a capital so far
    return shape(said[0], blank["up"], blank["one"])


def one(text, n=400):
    return re.sub(r"\s+", " ", str(text or "")).strip()[:n]


def key(goal):
    """"Can you go to the drafts please" and "open my drafts" are the same request."""
    said = GO.sub("open ", reflex.plain(reflex.gist(goal)))
    return " ".join(x for x in said.split() if x not in ("the", "my", "a", "an", "your"))


def american(text):
    """His ears write "favourite colour" one day and "favorite color" the next, and "e-mail" as two words."""
    return re.sub(r"\be mail", "email", re.sub(r"\b(fav|col|neighb|flav|harb)our", r"\1or", " ".join(words.clean(text))))


SHORT_MONTHS = {name[:3]: name for name in when.MONTHS} | {"sept": "september"}


def birthday(text):
    """Use the ordinary date words, but check the year he gave, even before 2000."""
    date, _, last = text.rpartition(" ")
    dated = len(last) == 4 and last.isdecimal()
    year = int(last) if dated else 2000         # without a year February 29 is possible
    day = when.DAY.fullmatch(" ".join(SHORT_MONTHS.get(w, w) for w in (date if dated else text).split()))
    if not year or not day or day["year"] or not (day["mon"] or day["mon2"]):
        return False
    found = when.on_day(day, dt.datetime(year, 1, 1))
    return found is not None and found.year == year      # the next leap year cannot stand in for this one


def replaces(note):
    """For birthdays the owner and a real calendar date both matter. Other facts use their usual topic."""
    if "birthday" in note.casefold() and (m := re.fullmatch(r"((?:(?:the )?user's|my|our|his|their) (?:[\w']+ )*birthday) is (.+)", american(note))):
        if birthday(m[2]):
            return "birthday", m[1]
        return None                             # "a holiday" and "February 31" replace nothing
    return topic(note)


def topic(note):
    if own := tastes.topic(note):
        return own
    named = re.sub(r"\b(is|are) (?=[\"“'‘]?[A-Z][a-z])", r"\1 the ", note)       # with a capital it is a name and not how something is just now: "Gone with the Wind"
    said = re.sub(r"^(?:(?:the )?user's|our|his|their) ", "my ", american(named))
    said = re.sub(r"^(?:the )?(?:user|he|she) (live|work)s ", r"i \1 ", said) + " "
    n, m = next(((n, m) for n, m in ((n, x.match(said)) for n, x in enumerate(TOPICS)) if m), (None, None))
    if n in (2, 3) and PARTLY.search(said):
        return None
    return m and (n, m[1] == "call me" if n == 1 else m[1].removesuffix("'s name"))


def half(note):
    """"My sister's name" is no fact yet. "My dog's afraid of thunder" may be one, and the brain sees that."""
    return not FACT.search(re.sub(r"(?i)\b(?!(?:it|that|there|he|she|who|what)')\w+'s\b(?! (?:called|named)\b)", "", note.replace("’", "'")))


def turned(note):
    """A note the way it is said back to him: "My dog" is his dog."""
    swap = {"our": "your", "ours": "yours", "we": "you", "we're": "you're", "we've": "you've", "we'll": "you'll", "we'd": "you'd", "us": "you", "my": "your", "mine": "yours", "me": "you", "i": "you", "i'm": "you're", "i've": "you've", "i'll": "you'll", "i'd": "you'd", "myself": "yourself"}
    said = re.sub(r"(?i)\bthe user's\b", "your", re.sub(r"(?i)\bi was(n['’]t)?\b", r"you were\1", re.sub(r"(?i)\b(i(?: (?:\w+ly|also|still|always|never|often))?) am\b", r"\1 are", re.sub(r"(?i)\bam i\b", "are you", note))))         # and not the "am" of "7 am"
    said = re.sub(r"(?i)\b(?:my|mine|me|i(?:['’](?:m|ve|ll|d))?|myself|ours?|we(?:['’](?:re|ve|ll|d))?|us)\b", lambda m: m[0] if m[0] == "US" else swap.get(m[0].casefold().replace("’", "'"), m[0]), said)        # as in when.yours: the İ of a name is none of these
    return said[:1].upper() + said[1:].rstrip(".") + "."


class Memory:
    DO, PROMPT, PAGE = {"remember", "forget", "recall"}, "", {"memory"}         # the planner knows the first two already; the third is only for the words above

    def __init__(self, host):
        self.host, self.lock = host, threading.RLock()
        his = getattr(getattr(host, "s", None), "notes", None)         # the call has them already: one list, so that "forget the last ten minutes" knows them all
        self.notes, self.path = his if isinstance(his, Notes) else Notes(host.data / "memory.md"), host.data / "memory" / "learned.json"
        self.due = False                        # is a new version of the file about to be written?
        self.stuck = self.unread = False        # stuck: it could not be written the last time. unread: nor read at the start, so nothing goes over it
        self.changed, self.last = [], None      # what each change of the notes took away and added, for undo; the last request that worked
        self.ways, self.meant, self.writing = {}, [], None
        try:
            kept = json.loads((bytes_of(self.path) or b"").decode("utf-8-sig"))
            self.ways = {k: x for k, x in kept["ways"].items() if self.sound(x)}
            self.meant = [m for m in kept["meant"] if isinstance(m, dict) and all(isinstance(m.get(n), str) for n in ("said", "then"))]
        except Trouble:
            self.unread = True
        except (ValueError, KeyError, TypeError, AttributeError):
            pass                                # none yet, or he broke it while editing: it learns again

    @staticmethod
    def sound(x):
        """Is this a whole way? He may edit the file, and one broken entry must not cost him the others."""
        has = lambda x, kind, *names: isinstance(x, dict) and all(isinstance(x.get(n), kind) for n in names)
        if not (has(x, str, "said", "place") and has(x, (int, float), "worked", "failed", "last") and has(x, list, "path", "shows") and bool(x["path"]) and all(has(p, str, "role", "name") and has(p, bool, "on") for p in x["path"])):
            return False
        holes = x.get("blanks", [])
        if not isinstance(holes, list) or not all(has(b, str, "was") and has(b, int, "most") and has(b, bool, "number", "the", "big", "up", "one", "varied") for b in holes):
            return False
        step = lambda p: p.get("do", "click") in ("click", "key", "open") or p["do"] == "menu" and has(p, list, "path") or p["do"] == "set" and has(p, bool, "full") and ("blank" in p or has(p, str, "value"))
        return all(step(p) and ("blank" not in p or type(p["blank"]) is int and 0 < p["blank"] <= len(holes)) for p in x["path"])

    # ---- what he told it ---------------------------------------------------
    def quick(self, text, window=None):
        """What needs no model: "remember that ...", "forget ...", "what do you know about me"."""
        raw = getattr(self.host, "asked", "").replace("’", "'")        # also keeps the signs in a label
        if reflex.plain(raw) != text:           # the listening side asked about something else in between
            raw = text
        if step := recalls.quick(self, text, raw):   # about one thing, or what it learned from him
            return step
        if TELL.fullmatch(text):
            return dict(do="recall")
        if ALL.fullmatch(text):
            return dict(do="forget", note="everything", all=True)
        full = getattr(self.host, "hummed", "").replace("’", "'")      # with the "uh" that shows he took it back: "Rex, uh, Max" is not "Rex Max"
        told = THANKED.sub("", full if reflex.smooth(full) == raw else raw).rstrip(" ,;")
        m = KEEP.search(told.rstrip("? ") if ASKS.search(raw) else told)
        if m and not reflex.plain(told[:m.start()]):
            whole, note = one(reflex.thanked(m[1])), one(HUMMED.sub(lambda m: (m[1] or "") + " ", reflex.thanked(m[1])))
            fine = 3 <= len(note.split()) <= 40 and FACT.search(OWNS.sub("", note)) and not half(note) and not re.search(rf"(?i)\b{HUMS}\b", note) and not words.trails(whole) and not LOOSE.search(note) and not words.trails(note)
            goal = reflex.parts(reflex.gist(reflex.smooth(getattr(self.host.terppilot, "goal", "") or "")))
            cut = len(goal) > 1 and raw in [p.replace("’", "'") for p in goal]           # "remember that I like to read and write" is one fact, not two requests
            return dict(do="remember", note=note[:1].upper() + note[1:]) if (fine or tastes.clear(note)) and not cut else None
        m = DROP.fullmatch(text)
        want = m and KNOWN.search(text) and not words.has_order(m[1]) and words.about(american(m[1]))
        hits = [n for n in self.notes.all() if want <= words.about(american(n))] if want else []
        if hits and (re.match(r"(?:i|we) ", m[1]) or FACT.search(OWNS.sub("", m[1]))) and bool(AGAINST.search(m[1])) != bool(AGAINST.search(hits[0])):
            return None                         # "forget that I eat pork" is not the note that he does not
        if len(hits) != 1 or not recalls.labelled(m[1], hits[0], raw):
            return None                         # with several, the brain asks which
        if re.search(rf"\b(?:\w+n't|not|never|cannot) {re.escape(m[1])}\b", " ".join(words.clean(hits[0]))):
            return None                         # "allergic to nuts" is not "not allergic to nuts"
        return self.rid(text, m[1], want, hits[0])

    @staticmethod
    def rid(text, about, want, note):
        """One note has all his words. It goes at once if he clearly means it, and after a yes if he may. "Forget my wife" is mostly a way to say never mind: the brain has that."""
        if CLEAR.fullmatch(text):
            return dict(do="forget", note=note)
        if not text.startswith("forget "):
            return None
        whole = 2 * len(want) > len(words.about(american(note))) and bool(AGAINST.search(about)) == bool(AGAINST.search(note.replace("’", "'")))
        if whole and FACT.search(about) and not half(about):            # "forget that my dog is called Rex"
            return dict(do="forget", note=note)
        told, thing = re.match(r"forget (?:about )?(?:what )?i (?:said|told you) about ", text), re.fullmatch(r"(?:my|our) (.+)", about)
        named = topic(note) if thing and re.match(r"(?i)(?:my|our) ", note) else None      # "forget my last name", with a note that says which it is
        if told or named and isinstance(named[1], str) and words.about(american(named[1])) == want:
            return dict(do="forget", look="topic", note=about, notes=[note], more=True)       # recalls.py asks, with the note on the card
        return None

    def serve(self, step, window=None):
        step.pop("shown", None)                 # what stands on the bar is said here, not by whoever wrote the step
        if step.get("look") in ("topic", "learned") and step["do"] != "remember":
            return recalls.serve(self, step)
        return dict(remember=self.keep, forget=self.drop, recall=self.tell)[step["do"]](step)

    def change(self, step, add, drop, since=None, bare=False, whole=None, expected=None):
        """One change of the notes, kept so that "undo" can put it back. since: how old those are that come back.
        bare: all of it goes, his headings and what I learned as well. whole: what such a one took, to bring it back as it was."""
        with self.lock:
            had = self.notes.all(True)
            if expected is not None and had != expected:
                raise Trouble("the notes changed in the meantime, so I left them alone")
            took = (bytes_of(self.notes.path) or b"", self.ways, self.meant) if bare else bool(whole)
            add = [n for n in add if n.casefold() not in [x.casefold() for x in had if x not in drop]]
            old = {n: self.notes.new.get(n) for n in drop}
            if whole:
                before = bytes_of(self.notes.path)
            if whole and not "".join(self.notes.decode(before or b"")).strip():
                self.notes.replace(whole[0], before)
            else:                               # he has told something new since then: only the notes come back, below it
                self.notes.save([n for n in had if n not in drop] + add, bare, expected=had)
            if bare or whole:
                self.ways, self.meant = ({**whole[1], **self.ways}, whole[2] + self.meant) if whole else ({}, [])
                self.save()
            self.notes.new = {n: at for n, at in {**self.notes.new, **{n: since[n] for n in add if n in (since or ())}}.items() if at}
            added = {n: self.notes.new.get(n) for n in add}
            self.changed.append((add, drop, time.time(), old, took, added))
            mark = step["mark"] = len(self.changed) - 1
        said = "Everything I knew about you is back." if bare else "Forgot all of it again." if whole else f"Forgot that again: {'; '.join(add)}." if add else f"Remembered that again: {'; '.join(drop)}."
        undo.note(self.host, "note", said[:200], (lambda: self.back(dict(mark=mark)) and None) if add or drop or bare or whole else undo.gone("I knew that before you said it, so there is nothing to forget."))
        self.show()

    def back(self, step):
        mark = step.get("mark")
        if not isinstance(mark, int) or not 0 <= mark < len(self.changed):
            return False
        with self.lock:
            if not self.changed[mark]:
                raise undo.Gone("Those notes have changed since, so I left them alone.")
            came, went, _, old, took, added = self.changed[mark]
            here = self.notes.all(True)
            if any(here.count(n) != 1 or self.notes.new.get(n) != at for n, at in added.items()):
                raise undo.Gone("Those notes have changed since, so I left them alone.")
            self.change(step, went, came, old, took is True, took or None if took is not True else None, expected=here)
        return True

    def keep(self, step):
        if self.back(step):
            return
        if not one(step.get("note")):
            raise Trouble("there was nothing to remember")
        note = self.his(one(step["note"]))
        kind, had = replaces(note), self.notes.all(True)
        matches = [n for n in had if replaces(n) == kind] if kind else []
        if len(matches) > 1:
            raise Trouble("more than one note could change, so I left them alone")
        old = [n for n in matches if n.casefold() != note.casefold()]
        self.change(step, [note], old, expected=had)
        step.update(note=note, **(dict(instead=old[0]) if old else {}))

    def his(self, note):
        """The note, if he said that. If the planner put other words in it, his own sentence is kept instead, or he is asked with the exact text in front of him."""
        said = self.host.said or ""
        own = [one(x) for x in re.split(r"(?<=[.!?])\s+|\buser: ", said) if one(x)]
        best = max(own, key=lambda x: len(words.about(x) & words.about(note)), default="")
        m, shared = KEEP.search(best), words.about(best) & words.about(note)
        told = ASKED.search(best) or not ("?" in best or words.has_order(best) or words.QUESTION.match(" ".join(words.clean(best))))
        from habits import foreign              # here, so the start does not wait for it
        new = [x for x in foreign(note, said) if x not in SAYS]
        if shared and told and bool(AGAINST.search(note)) == bool(AGAINST.search(best)) and not new:
            return note
        rule = next((t for t in map(one, re.split(r"\buser: ", said)) if RULE.search(t) and "?" not in t and words.about(t) & words.about(note)), "")
        if rule and not new and bool(AGAINST.search(note)) == bool(AGAINST.search(rule)):
            return note
        if rule:                                # the planner put more into it: his own sentences, up to the one that is about something else
            parts = [x for x in re.split(r"(?<=[.!?])\s+", rule) if x][:4]
            end = next((i for i, x in enumerate(parts) if i and (ASKED.search(x) or words.has_order(x) and i > 1)), len(parts))
            return " ".join(parts[:end]).rstrip(" .!")
        if tongue.code != "en":                 # there the planner's words are never quite his, "er ist" for "ich bin", so it is his own sentence that is kept
            facts = {x: (len(words.about(x) & words.about(note)), tongue.that(y)) for y in own if (x := tongue.told(y)) and not ASKING.match(x)}
            first, *rest = sorted(facts, key=facts.get, reverse=True) or [""]
            if first and (facts[first][0] > max((facts[x][0] for x in rest), default=0) or not rest and facts[first][1]):         # of two things he wants kept, the one this note is about. Else he sees it first
                return first[:1].upper() + first[1:]
            if not first and not tongue.wants("keep", best) and shared and "?" not in best and not ASKING.match(best) and not words.has_order(best):
                return best.rstrip(" .!")
        whole = m or ASKED.search(best) or FACT.search(best) and "?" not in best and not words.has_order(best) and not words.QUESTION.match(" ".join(words.clean(best)))
        if shared and whole and not (m and re.search(r"(?i)\w['’]s\b", m[1]) and half(one(m[1]))) and not re.search(r"(?i)\b(?:this|these|those|here)\b", best):
            best = one(m[1]) if m else best.rstrip(" .!")
            return best[:1].upper() + best[1:]
        if (ASKED.search(said) or tongue.wants("keep", said)) and self.host.approve("Remember this", note.rstrip(" .")):
            return note
        raise Trouble("he did not say that himself, so it was not kept")

    def drop(self, step):
        if self.back(step):
            return
        had, said = self.notes.all(True), self.host.said or ""
        if step.get("all"):
            if self.unread:
                raise Trouble(f"I could not read {self.path.name} when I started, so I left everything alone. Close the program that holds it, start me again and say it once more.")
            counted = self.counted()
            if not counted and not self.ways and not self.meant and not "".join(self.notes.lines(True)).strip():
                return "There was nothing in my memory about you."
            if not self.host.approve("Forget everything I know about you", ("; ".join(had) or "the ways and corrections I learned, and what else is in memory.md") + ". What I noticed you ask for often goes too, and that part cannot come back" * counted):
                return "Okay, I kept all of it."
            held = counted and not self.uncount()
            gone = had
        else:
            note = str(step.get("note") or "").strip().casefold()
            gone = [n for n in had if n.casefold() == note]         # lines he wrote himself may differ only after 400 letters
            if not gone:
                raise Trouble(f"there is no note {str(step.get('note'))[:80]!r}")
            if len(gone) > 1:
                raise Trouble("more than one note matches, so I left them alone")
            if not (words.about(gone[0]) & words.about(said) or re.search(r"(?i)\b(?:forget|memory|remember|notes?)\b", said) or tongue.rid(said)):
                raise Trouble("he did not ask for that, so it stays")
        self.change(step, [], gone, bare=bool(step.get("all")), expected=had)
        self.host.know("They want this forgotten, so do not use it any more: " + "; ".join(gone)[:1500])
        if step.get("all") and held:
            return "Forgot everything you told me and what I learned. But noticed.json is held by another program, so what I noticed still stands in there. Say it again in a moment."

    def counted(self):
        """Is there anything of what he asks for again and again? With that part switched off its file can still be there."""
        n = getattr(self.host, "addons", {}).get("notices")
        return bool(n and (n.rows or n.no)) or (self.path.parent / "noticed.json").exists()

    def uncount(self):
        """That goes as well. False if another program holds the file."""
        if n := getattr(self.host, "addons", {}).get("notices"):
            return not n.lately(0)
        try:
            (self.path.parent / "noticed.json").unlink(missing_ok=True)
            return True
        except OSError:
            return False

    def tell(self, step=None):
        notes = self.notes.all(True)
        if not notes:
            return "Nothing yet. Say remember, and then what I should know."
        more = len(notes) - 6
        return " ".join(turned(n) for n in notes[-6:]) + (f" And {more} more thing{'s' * (more > 1)}. All of it is in the panel, under Memory." if more > 0 else "")

    def told(self, step):
        if step.get("look") in ("topic", "learned") and step["do"] != "remember":
            return recalls.told(step)
        if step["do"] == "remember":
            return f"Noted: {str(step.get('note')).rstrip('.')}" + (f" (it was: {step['instead']})" if step.get("instead") else "")
        return f"Forgot: {step.get('note')}" if step["do"] == "forget" else "What I know about you"

    def recall(self, goal):
        """What belongs to this request and is not in front of the brain already: older notes about it, and how he corrected it before."""
        listed, about = self.notes.fit(), words.about(goal)
        found = [n for n in self.notes.fit(700, goal) if n not in listed and words.about(n) & about]
        fixes = [m for m in self.meant if key(m["said"]) == key(goal) or words.about(m["said"]) and words.about(m["said"]) <= about][-3:]
        quote = lambda x: json.dumps(x[:200], ensure_ascii=False)
        return (("\nHe also told you: " + "; ".join(found)) if found else "") + "".join(f"\nHe said {quote(m['said'])} before and then corrected you: {quote(m['then'])}" for m in fixes) + tastes.line(goal, self)

    def names(self):
        """What he calls things, and the apps he prefers, see tastes.py."""
        return tastes.of(self)

    # ---- the way that worked last time -------------------------------------
    def knows(self, goal):
        """Is there a way for these words in any app? Costs nothing, so it is asked before the window is read."""
        k = key(goal)
        return any(x.endswith("\t" + k) or way.get("blanks") and fits(x.partition("\t")[2], goal, way["blanks"], k.split()) is not None for x, way in list(self.ways.items()))

    def starts(self, goal):
        """Is there a way for a request that begins with these words? It starts from where he is now, so nothing of it may be done before. The last word may only be half there."""
        k = key(goal)
        return any(x.partition("\t")[2].startswith(k) for x in list(self.ways))

    def way(self, goal, window):
        """The way to try in this window, or nothing."""
        k, here = key(goal), (place(window) if window else "", ANYWHERE)
        for at in here:
            if (x := self.ways.get(at + "\t" + k)) and self.proven(x, []):
                return x
        hits = [x for name, x in list(self.ways.items()) if x.get("blanks") and x["place"] in here and (got := fits(name.partition("\t")[2], goal, x["blanks"], k.split())) is not None and self.proven(x, got)]
        return hits[0] if len(hits) == 1 else None

    @staticmethod
    def proven(x, values):
        """Was it right often enough? What was said the last time needs that once, a new word in a blank needs two that were different there."""
        new = [b for b, v in zip(x.get("blanks", ()), values) if v.casefold() != b["was"].casefold()]
        parts = all(p["role"] in FIXED or "blank" in p for p in x["path"]) and not any("value" in p for p in x["path"])
        return x["failed"] < 2 and x["worked"] >= (2 if new else 1 if x.get("fixed") or parts else 2) and all(b["varied"] for b in new)

    def given(self, goal, way):
        """What he says this time for the blanks of this way."""
        return fits(self.name(way), goal, way["blanks"], key(goal).split()) if way.get("blanks") else []

    def name(self, way):
        return next((k.partition("\t")[2] for k, x in self.ways.items() if x is way), "")

    @staticmethod
    def spot(known, window):
        """That control as it is now, as (id, row): the only one of its name, and switched the way it was then. Otherwise nothing."""
        name = wording(dict(role=known["role"], label=known["name"]))
        exact = lambda r: (r["role"], one(r.get("label")).casefold()) == (known["role"], one(known["name"]).casefold())        # his own words stand on it or go into it, so its numbers count
        hits = [(i, r) for i, r in window.rows.items() if (exact(r) if "blank" in known or known.get("do") == "set" else wording(r) == name and not renumbered(known["name"], r.get("label")))]
        return hits[0] if len(hits) == 1 and hits[0][1].get("enabled") is not False and (known.get("do") == "set" or bool(hits[0][1].get("selected")) == known["on"]) else None

    @staticmethod
    def choice(text, options):
        """The one of the choices that he means, or nothing."""
        hits = [x for x in options if one(x).casefold() == one(text).casefold()] or [x for x in options if words.stem(x) == words.stem(text)]
        return hits[0] if len(hits) == 1 else None

    @staticmethod
    def filled(shows, values):
        """The checks of a way with this time's words in them."""
        return [{k: re.sub(r"\{(\d+)\}", lambda m: values[int(m[1]) - 1], v) if isinstance(v, str) else v for k, v in x.items()} for x in shows]

    def went(self, way, well):
        """How it went this time. One that failed has to prove itself again, and after the second time it is not tried any more."""
        way["last"] = time.time()
        way["worked"], way["failed"] = (way["worked"] + 1, way["failed"]) if well else (0, way["failed"] + 1)
        self.save()

    def noted(self, goal, r):
        """The host tells every finished request here, and this is where it learns. Nothing is written unless there was something to learn."""
        l = self.host.terppilot
        goal, trail, r = getattr(l, "goal", goal), list(getattr(l, "trail", [])), r or {}
        last, self.last, now = self.last, None, time.time()
        if getattr(getattr(self.host, "s", None), "hush", False) or not goal or sent.BOOK.here():
            return
        if undo.SAID.match(reflex.plain(goal)):
            if last and last["way"]:
                self.went(last["way"], False)
            return
        if r.get("status") != "done":
            return
        steps = r.get("steps") or []
        whole = bool(trail) and len(trail) == len(steps) <= STEPS and all(str(s.get("do")).replace("type", "set") == p.get("do", "click") for s, p in zip(steps, trail)) and all(self.keeps(p) for p in trail)
        clicks = whole and len(trail) <= 4 and all(p.get("do", "click") == "click" for p in trail)
        at, path = (trail[0]["place"], [{k: p[k] for k in ("role", "name", "on")} for p in trail]) if clicks else ("", [])
        said = " ".join(words.clean(goal))
        elliptic = POINTS.search(said) or not reflex.VERBS.match(reflex.plain(goal))        # "no, open the settings" is a new wish, not another meaning of the old one
        if NO.match(said) and elliptic and last and now - last["at"] < 120:
            self.corrected(last, goal, said, at, path)
            self.last = dict(last, at=now, way=self.ways.get(at + "\t" + key(last["goal"])), name=path[-1]["name"] if path else last["name"])     # "no, the other one", said twice, is still about the first request
            return
        way = getattr(l, "taken", None)
        self.last = dict(goal=goal, at=now, place=at, way=way, name=trail[-1]["name"] if trail else str((steps[-1] if steps else {}).get("name") or ""))
        if LONG.search(goal) or tongue.code != "en" or not whole or way or getattr(l, "ahead", None) or not r.get("calls") or r.get("repairs") or NO.match(said) or words.wants_words(goal):
            return
        cut = len(reflex.parts(reflex.gist(goal))) > 1
        proof = [x for x in r.get("proof") or [] if isinstance(x, dict)]
        if clicks and not cut and not self.with_blanks(goal, trail, proof):
            shows = [x for x in proof if self.plain(x)]
            if self.lasts(goal, path) and self.covers(goal, path, shows):
                self.learn(goal, at, path, shows)
        elif not clicks and (not cut or any(p.get("do") == "set" for p in trail)):
            self.with_blanks(goal, trail, proof)

    @staticmethod
    def keeps(p):
        """Can this step be part of a way? What sends, deletes, buys or ends something never is, also when he was not asked about it."""
        do, name = p.get("do", "click"), str(p["name"])
        what = p["path"][-1] if do == "menu" else name
        return p["alone"] and 0 < len(name) < 60 and (do in ("key", "menu") or 0 < len(words.clean(name)) <= 6) and (do in ("set", "open") or not (risky(what) or effects.ends(what, True)))

    def with_blanks(self, goal, trail, proof):
        """Learns a way that types, chooses, opens, or presses what he named. Says whether this was one."""
        k, blanks, path, spots = key(goal).split(), [], [], {}
        for p, then in zip(trail, [*trail[1:], {}]):
            do, new = p.get("do", "click"), {x: p[x] for x in ("role", "name", "on")}
            if do == "click" and then.get("do") == "set" and (p["role"], p["name"]) == (then["role"], then["name"]):
                continue                        # only the cursor into the box it fills in next
            text = p["value"] if do == "set" else p["name"] if do == "click" and p["role"] in ("ListItem", "DataItem", "TreeItem") else None
            if do != "click":
                new.update(do=do, **{x: p[x] for x in ("path", "full") if x in p})
            if text is not None:
                hits = [(i, i + n, b) for n in range(1, LONGEST + 1) for i in range(len(k) - n + 1) if (b := self.blank(goal, k[i:i + n], text, bool(p.get("choice"))))]
                if len(hits) == 1:
                    i, j, b = hits[0]
                    if (i, j) not in spots and any(i < y and x < j for x, y in spots):
                        return False
                    if (i, j) not in spots:
                        blanks.append(dict(b, most=j - i, varied=False, text=text))
                    new["blank"] = spots.setdefault((i, j), len(blanks))
                elif do == "set" and p.get("choice") and not hits:
                    new["value"] = text         # he did not say it, but it was one of a few: right if it is the same again
                elif do == "set":
                    return False                # his own words or none: what a model or a page wrote is not kept
            path.append(new)
        pattern = list(k)
        for (i, j), n in sorted(spots.items(), reverse=True):
            pattern[i:j] = ["{%d}" % n]
        rest, writes = " ".join(x for x in pattern if x[0] != "{"), any(p.get("do") == "set" for p in path)
        opens = path[0].get("do") == "open"
        if path[0].get("do") == "key":
            return False                        # it went to where the cursor was
        if not blanks and not writes and all(p.get("do", "click") == "click" for p in path):
            return False                        # the plain kind
        pressed = [dict(p, name="" if "blank" in p and p.get("do") != "set" else p["name"]) for p in path]
        want, there = words.about(rest), words.about(" ".join(p["name"] for p in pressed) + " " + trail[0]["place"])
        if blanks and not want & there - HOW and not (self.leads(rest, pressed) and want - PLACES):
            return False                        # nothing but blanks: "write a poem" is not "write hello"
        other = goal
        for b in blanks:
            other = other.replace(b["was"], " ")
        if want - there - HOW - PLACES and (writes or not self.leads(rest, pressed) or NAMED.search(other)):
            return False                        # "a note for this customer": it could be somebody else the next time
        if not 0 < len(rest.split()) <= 10 or set(rest.split()) & SHIFTS:
            return False
        values, shows = [b.pop("text") for b in blanks], []
        for x in proof:
            kind = next((n for n in ("shows", "gone", "address") if x.get(n)), None)
            text = str(x.get(kind) or "")
            if kind and "{" not in text:
                for n, v in enumerate(values, 1):
                    text = re.sub((r"(?<![\d._a-wyzA-WYZ])" if v.isdigit() else r"(?<![\w.])") + re.escape(v) + r"(?!\w)", lambda m: "{%d}" % n, text, flags=re.I) if not (v.isdigit() and re.search(r"\{%s\}" % v, text)) else text
                bare = re.sub(r"\{\d+\}", "", text)
                if not re.search(r"\d", bare) and len(bare) <= 40:
                    shows.append({kind: text})
        last = path[-1].get("do", "click")
        if not shows and (last in ("menu", "key") or writes and last == "click"):
            return False                        # nobody could tell the next time whether it worked
        self.learn(goal, ANYWHERE if opens else trail[0]["place"], path, shows, blanks=blanks, pattern=" ".join(pattern), values=values)
        return True

    @staticmethod
    def blank(goal, run, text, choice):
        """These words of his, if they are what went into the box."""
        number = bool(COUNT.fullmatch(text))
        if not number and TURNS & set(run) or not (said := spoken(goal, run)):
            return None
        up, one = next(((up, one) for up, one in ((False, False), (True, False), (False, True), (True, True)) if shape(said[0], up, one) == text), (None, None))
        if number or choice:
            up = one = False if (count(run) == text if number else words.stem(said[0]) == words.stem(text) != []) else None
        if up is not None:
            return dict(was=text if number else said[0], number=number, the=said[1], big=said[0][:1].isupper(), up=up, one=one)

    @staticmethod
    def plain(check):
        """A check that will mean the same the next time: no control numbers, no counts, nothing long."""
        text = isinstance(check, dict) and next((str(check[k]) for k in ("shows", "gone", "address") if check.get(k)), "")
        return bool(text) and len(text) <= 40 and not re.search(r"\d", text)

    @staticmethod
    def lasts(goal, path):
        k = set(key(goal).split())
        return 0 < len(k) <= 10 and not (k & SHIFTS) - {x for p in path for x in words.clean(p["name"])}

    @staticmethod
    def leads(goal, path):
        """Does it only go somewhere, or does it do something to what is in front?"""
        return key(goal).startswith("open ") and not DOES.search(" ".join(words.clean(goal + " " + " ".join(p["name"] for p in path))))

    def covers(self, goal, path, shows=()):
        """Is every word of the request in what gets pressed? "Follow Priya" pressed "Follow": that would follow whoever is showing the next time, so it is not learned.
        If it only leads somewhere, what is checked behind it counts too, and a control may have a name of its own for it: "appearance" is "Looks and feel".
        But "the lamp details" is not just "Details", and a name has to be there."""
        want, pressed = words.about(key(goal)) - PLACES, words.about(" ".join(p["name"] for p in path))
        if want <= pressed or not self.leads(goal, path):
            return want <= pressed
        return want <= pressed | words.about(" ".join(str(v) for x in shows for v in x.values())) or not want & pressed and not NAMED.search(goal)

    def learn(self, goal, at, path, shows=(), fixed=False, blanks=(), pattern=None, values=()):
        with self.lock:
            k = at + "\t" + (pattern or key(goal))
            old = self.ways.get(k, {})
            core = lambda path: [{x: v for x, v in p.items() if x != "full" and not (x == "name" and "blank" in p and p.get("do") != "set")} for p in path]
            same = bool(old) and core(old["path"]) == core(path) and len(old.get("blanks", ())) == len(blanks)
            shows = list(shows)
            if same and pattern:
                kept = [x for x in old["shows"] if x in shows or self.held(self.filled([x], values)[0])]
                same = bool(kept) or not old["shows"]        # another proof than the last time: it has to be seen again
                shows = kept or shows
                for p, was in zip(path, old["path"]):
                    if "full" in p:
                        p["full"] = p["full"] or was["full"]
            same = same and all(a[x] == b[x] for a, b in zip(old.get("blanks", ()), blanks) for x in ("number", "the", "big", "up", "one"))
            if same:
                blanks = [dict(new, most=max(new["most"], was["most"]), varied=was["varied"] or new["was"].casefold() != was["was"].casefold()) for new, was in zip(blanks, old.get("blanks", ()))]
            self.ways[k] = dict(said=one(goal, 120), place=at, path=path, shows=shows, worked=old["worked"] + 1 if same else 1, failed=0 if fixed else old.get("failed", 0), last=time.time(), **(dict(fixed=True) if fixed else {}), **(dict(blanks=list(blanks)) if blanks else {}))
            for x in sorted(self.ways, key=lambda x: self.ways[x]["last"])[:-WAYS]:
                del self.ways[x]
            if self.last:
                self.last["way"] = self.ways[k]         # "undo that" is about this one, too
            self.save()

    def held(self, check):
        """Does the window that he worked in show this now?"""
        try:
            return self.host.terppilot.window.holds(check)
        except Exception:                       # it closed with the last press
            return False

    @staticmethod
    def told_of(p, value=None):
        """A step of a way in a few words, for the panel and for a brain that goes on from there."""
        value = value or p.get("value") or "..."
        return f"{p['name']}: {value}" if p.get("do") == "set" else f"open {p['name']}" if p.get("do") == "open" else value if "blank" in p else p["name"]

    def corrected(self, last, goal, said, at, path):
        """"No, the other one": what he asked for before that means this one from now on."""
        named = set(words.clean(last["name"]))
        exact = named <= set(words.clean(last["goal"]))
        if named and exact and not POINTS.search(said):
            return                              # he got what he asked for and changed his mind
        if path and at == last["place"] and named and not exact and self.lasts(last["goal"], path) and (self.leads(last["goal"], path) or self.covers(last["goal"], path)):
            self.learn(last["goal"], at, path, fixed=True)
        if not privacy.secret(last["goal"] + "\n" + goal) and words.about(goal) - words.about("the other one meant mean wrong not that instead"):
            with self.lock:
                self.meant = [m for m in self.meant if key(m["said"]) != key(last["goal"])][1 - MEANT:] + [dict(said=one(last["goal"], 200), then=one(goal, 200), at=round(time.time()))]
                self.save()

    def lately(self, since):
        """He wants everything from then on forgotten: the ways used since, the corrections, and what it takes to bring a note back. Gives the file, if it could not follow."""
        with self.lock:
            self.ways = {k: x for k, x in self.ways.items() if x["last"] < since}
            self.meant = [m for m in self.meant if m.get("at", 0) < since]
            self.changed, self.last = [c if c and c[2] < since else None for c in self.changed], None
            self.save()
        self.writing.join(5)
        return [self.path.name] if self.stuck or self.writing.is_alive() else []

    # ---- the files, and the panel ------------------------------------------
    def save(self):
        """On a thread of its own: his answer does not wait for the disk."""
        if not self.due:
            self.due = True
            self.writing = threading.Thread(target=self.write, daemon=True)
            self.writing.start()

    def write(self):
        with self.lock:
            self.due = False
            try:
                self.unread or keep(self.path, json.dumps(dict(ways=self.ways, meant=self.meant), ensure_ascii=False, indent=1))
                self.stuck = self.unread
            except Trouble:                     # another program holds it: what stands in there now is the old one
                self.stuck = True
        self.show()

    def show(self):
        with self.lock:
            ways = [dict(id=k, said=x["said"], place=x["place"], path=[self.told_of(p) for p in x["path"]]) for k, x in sorted(self.ways.items(), key=lambda x: -x[1]["last"])]
            self.host.push(t="memory", do="list", notes=self.notes.all(), ways=ways, meant=self.meant[::-1])

    def clicked(self, d):
        """His own click in the panel, so nothing is asked."""
        do, note, to = d.get("do"), d.get("note"), one(d.get("to"))
        with self.lock:
            removed = set()
            if do == "forget all":
                recalls.clicked(self, d)
                if d.get("what") == "notes":
                    removed = {x for x in d.get("ids") or () if isinstance(x, str)}
            elif do == "change" and note:         # an empty line is a note he deleted
                had = self.notes.all(True)
                if had.count(note) == 1:         # exactly one line as shown, all the way to the end
                    left = [n for n in had if n != note]
                    full = one(d.get("to"), None)
                    if full and not any(n.casefold() == full.casefold() for n in left):
                        left.insert(had.index(note), full)
                    self.notes.save(left, expected=had)
                    if note not in left:
                        removed.add(note)
                    self.host.know("They changed what you know about them. " + (f"It is now: {to}" if to else f"Forget this: {one(note)}"))
            elif do == "add" and to:
                self.notes.add(to)
                self.host.know(f"They told you this about themselves: {to}")
            elif do == "forget way":
                self.ways.pop(d.get("id"), None)
                self.save()
            elif do == "forget meant":
                self.meant = [m for m in self.meant if m["said"] != d.get("said")]
                self.save()
            if removed:                         # even if he puts the same words back in the same clock tick
                self.changed = [None if c and removed.intersection(c[0]) else c for c in self.changed]
        self.show()

    def around(self):
        return ""                               # the notes themselves are listed by the app, with or without this part

    def stop(self):
        pass

    def close(self):
        if self.writing:
            self.writing.join(2)

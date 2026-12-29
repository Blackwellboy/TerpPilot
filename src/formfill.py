"""A form, field by field, for whoever cannot see it well or cannot use a mouse: "next field", "what's in this field", "clear this field", "tick it",
"what are the choices", "choose the third one", "what is still empty", "what's wrong with the form", "go to the phone number field". And "go through this form with me":
it says one field after the other, and what he says is the answer.

    Form      the fields of a window in the order they are read, also those further down the page, and what the page says is wrong with them
    Fields    the single requests
    Walk      the way through the whole form. It takes over his words the way count.py does, until the last field, "done" or "stop"

Whatever fills in or ticks goes through TerpPilot.act, which asks him about the same things as ever, and is read back. No model is asked.
A form is never sent from here: that stays a request of its own, with its question. Boxes for passwords, cards and codes are his: they are named, and nothing in them is read, said or filled in.
"""
import queue
import re
import threading
import time
from types import SimpleNamespace as Bag

import access
import count
import gaming
import handover
import horizon
import page
import plain
import privacy
import reflex
import small
import speech
import tongue
import undo
import words
from pc import Trouble
from pilot import Halt, His, No, Private, Stop, Unheard, Unsure, called, secret

TEXTS = {"Edit", "Spinner", "Slider"}
FILLED = TEXTS | {"ComboBox", "CheckBox", "RadioButton"}          # what a form is made of
FRESH = 90                      # seconds in which "the third one" means the choices he was just told
MOST = 12                       # so many choices or fields are said, the rest is only counted
REQUIRED, ERRORS, POSITION, HELP = 30025, page.ABOUT, 30152, 30013     # what Windows calls: has to be filled in; what the page says about it; which one of its group; the hint
MARK = re.compile(r"(?i)[\s:]*(?:\*+|\((?:required|mandatory)\)|(?<=\w )required)[\s:]*$")
MAYBE = re.compile(r"(?i)[\s:,-]*\(?optional\)?[\s:]*$")
SEARCH = re.compile(r"(?i)\W*(?:search|suche|buscar|rechercher|cerca|pesquisar)\b")
CARD = re.compile(r"(?i)\bcc-?(?:num|csc|exp|cvc|cvv)|card-?num")           # what the page's own code calls the boxes for a card
ALONE = re.compile(r"(?i)passwor[dt]|kennwort|mot de passe|contrase\u00f1a|\bsenha\b|kartennummer|num[e\u00e9]ro de (?:la )?(?:carte|tarjeta)|n\u00famero de (?:la )?tarjeta|cryptogram|pr\u00fcf(?:nummer|ziffer)|"
                  r"\bsecret answer|\bsecurity (?:answer|question)|mother'?s maiden|\bmemorable (?:word|information)|\bcode (?:that )?(?:we|you (?:got|received)|sent|from your)\b|\bthe code\b")          # more names of boxes that are his alone
NONE_YET = re.compile(r"(?i)\W*(?:(?:please )?(?:select|choose|pick)\b.*|(?:bitte )?(?:w\u00e4hlen|ausw\u00e4hlen)\b.*|choisi\w*\b.*|seleccion\w*\b.*|selezion\w*\b.*|selecion\w*\b.*|none selected|not selected|)\W*")          # a drop-down that says so has nothing chosen in it
# What a page writes under a field that it does not like. "Required" alone, or "at least 8 characters", stands there from the beginning
WRONG = re.compile(r"(?i)\bplease (?:enter|fill|select|choose|check|provide|correct|tick|specify|use)\b|\b(?:is|are) (?:a )?(?:required|missing|invalid|incorrect|not valid|too (?:short|long))\b|\bthis field is required\b|\b(?:in|not a )valid\b|"
                   r"\bcan(?:no|')?t be (?:blank|empty)\b|\bcannot be (?:blank|empty)\b|\bmust not be (?:blank|empty)\b|\balready (?:taken|in use|exists|registered)\b|\b(?:do not|don't|does not|doesn't) match\b|\benter a valid\b|"
                   r"pflichtfeld|ung\u00fcltig|bitte (?:geben|w\u00e4hlen|f\u00fcllen)|obligatoire\b|invalide\b|obligatorio\b|no es v\u00e1lid|obrigat\u00f3rio|obbligatorio|non valid")
OVERALL = re.compile(r"(?i)\b(?:there (?:was|were|is|are) (?:a |an |some |\d+ )?(?:problems?|errors?)|(?:fix|correct) (?:the|these|this|all|\d+)|\d+ errors?|(?:could|can)(?:n't| ?not) (?:be )?(?:submit|sen[dt]|save)\w*)")
KIND = dict(Edit="text box", ComboBox="drop-down", CheckBox="tick box", Slider="slider", Spinner="number box")
SAME = [(re.compile(p), to) for p, to in ((r"\be mail\b", "email"), (r"\bemail(?: address)?\b", "email"), (r"\b(?:tele ?phone|mobile|cell|cellphone|handy|tel|phone)(?: (?:phone|number|no))*\b", "phone"),
        (r"\b(?:post ?code|zip(?: ?code)?|postal code)\b", "zip"), (r"\b(?:sur ?name|family name)\b", "last name"), (r"\b(?:given|fore) ?name\b", "first name"), (r"\b(?:birthday|birth date|date of birth|dob)\b", "birthday"))]

NTH = {w: n for n, w in enumerate("first second third fourth fifth sixth seventh eighth ninth tenth".split())} | {"1st": 0, "2nd": 1, "3rd": 2, "4th": 3, "5th": 4, "6th": 5, "last": -1}
WHICH = r"(?:the )?(?P<nth>" + "|".join(NTH) + r")(?: (?:one|option|choice|entry))?|(?:the )?(?:option|choice)(?: number)? (?P<n>\w+)"
FIELD, THIS = r"(?:field|box|text box)", r"(?:the|this|that|my)"
NEXT = re.compile(rf"(?:the )?next field|(?:go|jump|move) to the next {FIELD}|skip this {FIELD}")
PREVIOUS = re.compile(rf"(?:the )?(?:previous field|field before(?: (?:that|this)(?: one)?)?)|(?:go (?:back )?|back |jump |move )to the (?:previous {FIELD}|{FIELD} before(?: (?:that|this)(?: one)?)?)|(?:go )?back (?:a|one) {FIELD}")
ENDS = re.compile(rf"(?:(?:go|jump) to )?(?:the )?(?P<which>first|last) field(?: (?:in|of|on) (?:the|this) (?:form|page))?|(?:go|jump) to the (?P<box>first|last) {FIELD}(?: (?:in|of|on) (?:the|this) (?:form|page))?")
WHATS = re.compile(rf"(?:what(?:'s| is| does it say)|read(?: me)?(?: what(?:'s| is))?)(?: written)? in (?:(?:this|that) {FIELD}|the field)|what does (?:(?:this|that) {FIELD}|the field) say|read (?:me )?(?:this|that) {FIELD}|(?:what|which) {FIELD} is (?:this|that|it)")
CLEAR = re.compile(rf"(?:clear|empty) (?:out )?{THIS} (?:(?P<name>.+?) )?(?:field|text box)|(?:delete|erase|remove) (?:everything|what(?:'s| is)|all the text|the text) in (?:this|the|that) {FIELD}")
TICK = re.compile(r"(?P<how>tick|untick|uncheck) (?:it|this|that)(?: (?:one|box|check ?box|tick ?box))?|(?P<how2>tick|check|untick|uncheck) (?:(?:this|that|the) (?:box|check ?box|tick ?box)|(?:the |my )?(?P<name>(?!(?:the|my) (?:check |tick )?box$).+?) (?:box|check ?box|tick ?box))")
CHOICES = re.compile(r"(?:what|which) (?:are|were) (?:the|my) (?:choices|options)(?: here| there| in (?:this|the) (?:field|box|list))?|(?:read|tell|give) (?:me )?(?:the|my) (?:choices|options)|(?:what|which one) can i (?:choose|pick|select)(?: (?:here|from))?|what is there to choose(?: from)?")
CHOOSE = re.compile(rf"(?:(?:choose|pick|take|select|go for|i(?:'ll| will) take) )?(?:{WHICH})")
BY_NAME = re.compile(r"(?:choose|pick|take|select|go for|i(?:'ll| will) take) (?:the )?(.+)")
NO_WAY = re.compile(r"(?i)\b(?:not|never|neither|nor|except|avoid(?:ing)?|skip|exclud(?:e|ing)|(?:anything|all) but|(?:other|rather) than|instead of|(?:apart|aside) from|cannot|(?:ca|wo|do|is|are|was|did|does|would|could|should)n['\u2019]?t)\b")
EMPTY = re.compile(r"(?:what|which)(?:'s| is| are)? (?:still |left )?(?:empty|not filled in|left to fill in)(?: (?:in|on) (?:the|this) (?:form|page))?|(?:what|which) (?:fields|boxes) (?:are |did i leave )(?:still )?(?:empty|missing|not filled in|left)(?: (?:in|on) (?:the|this) (?:form|page))?|"
                   r"what (?:do|must) i (?:still )?(?:have to |need to )?fill in(?: still)?|what have(?:n't i| i not) filled in(?: yet)?")
FORMS = r"(?:the|this|that|my) (?:form|sign ?up|registration|application)"
FAULTS = re.compile(rf"what(?:'s| is) (?:wrong|the (?:problem|matter|error)) with {FORMS}|what(?:'s| is) {FORMS} complaining about|why (?:won't|doesn't|can't|didn't|isn't|does|did)(?: i)? {FORMS} (?:go through|send|submit|not go through|work|accept it|take it)|"
                    rf"(?:what|which) (?:are the errors|errors are there)(?: (?:in|on|with) {FORMS})?|read (?:me )?the errors(?: (?:in|on) {FORMS})?|which (?:fields|boxes) are wrong(?: (?:in|on) {FORMS})?")
GO = re.compile(r"(?:go(?: back)?|jump|move|take me|get me|bring me) to (?:the |my )?(.+?) (?:field|text box|box)(?: (?:in|on|of) (?:the|this) (?:form|page))?|put (?:the|my) cursor (?:in|into|on) (?:the |my )?(.+?) (?:field|text box|box)")
THROUGH = re.compile(r"(?:go|walk|run|step) through (?:this|the|that|my) form (?:with me|together|field by field|one (?:field|by one|at a time)(?: at a time)?)|(?:walk|take|guide|lead|talk) me through (?:this|the|that|my) form|"
                     r"(?:let's|let us) (?:go through|do|fill in|fill out|fill) (?:this|the|that|my) form(?: in| out)?(?: together| field by field)?|(?:help|assist) me (?:to )?(?:fill|filling|with filling|do) (?:in |out )?(?:this|the|that|my) form(?: in| out)?|"
                     r"fill (?:in |out )?(?:this|the|that|my) form (?:in |out )?(?:with me|together|field by field|one field at a time)")
LETS = re.compile(r"(?i)\blet(?:'|\u2019)?s\b|\blet us\b")           # these words are gone by the time the rest is looked at
BARE = re.compile(r"(?:do|go through|fill|fill in|fill out) (?:this|the|that|my) form(?: in| out)?")
LOOSE = re.compile(r"(?i)\bforms?\b.*\b(?:with me|together|field by field|one by one|step by step)\b|\b(?:walk|take|talk) me through\b.*\bform\b")

# On the way through the form
SKIP = re.compile(r"(?:(?:okay|ok|no|just|please) )*(?:skip|next|leave|keep|go on|move on)(?: (?:it|that|this|(?:this|that|the next)? ?(?:one|field|box)))?(?: (?:empty|out|alone|as it is|like that|the way it is|blank))?")
BACK = re.compile(r"(?:(?:okay|ok|no|wait|please|sorry) )*(?:go )?back(?: (?:one|a field|one field|again))?|(?:go to )?(?:the )?(?:previous|last)(?: (?:one|field|box))|the (?:one|field) before")
AGAIN = re.compile(r"(?:can you )?(?:say|read|repeat) (?:that|it)(?: again| to me)?|repeat|again|pardon|come again|what was that|what(?:'s| is) (?:this|the) (?:field|question)|(?:what|which) (?:field|box) (?:is (?:this|it|that)|am i in)|what(?:'s| is) (?:in it|in there)")
AMISS = re.compile(r"(?:(?:no|nope|wait|oh|sorry) )*(?:(?:(?:that|this|it)(?:'s| is| was) not|(?:that|this|it) (?:isn't|wasn't)) (?:right|correct|it|what i (?:said|meant|wanted))|(?:(?:that|this|it)(?:'s| is| was) )?(?:wrong|incorrect)|not that(?: one)?|(?:you|it) (?:got|heard|understood) (?:it|that|me) wrong)")
RUB = re.compile(r"(?:clear|empty|erase) (?:it|this|that)(?: (?:field|one|box))?|(?:delete|remove) what(?:'s| is) in it")
OVER = re.compile(r"(?:(?:okay|ok|and|now|no|please) )*(?:finished|i'm finished|that's everything|that was (?:it|all|everything)|(?:end|leave|stop|quit|exit|cancel|close|forget|abandon) (?:with )?(?:the|this) form|"
                  r"(?:stop|quit) (?:filling(?: in| out)?|doing|going through) (?:the|this) form(?: in| out)?|quit|exit|(?:that's )?enough|stop this|let's stop(?: here| this)?|i (?:want|would like) to stop|(?:let|get) me out(?: of (?:here|this(?: form)?|the form))?)(?: please)?")
YES = re.compile(r"(?:(?:yes|please|ok|okay) )*(?:tick|check|on|i do|i agree|agreed|tick it|check it|turn it on|switch it on)(?: please)?")
NOT = re.compile(r"(?:(?:no|please) )*(?:untick|uncheck|off|don't(?: tick it)?|do not|i don't|untick it|uncheck it|not)(?: please)?")
WORDED = re.compile(r"(?i)\W*(?:type|the answer is)[\s:,]+(.+)", re.S)          # "type skip": the word itself
HINT = 'Say the answer, "skip", "back" or "stop"'
YOURS = "That one is yours to fill in, and I do not listen to what goes in there. Say next when it is done, or skip"


def flat(text):
    return " ".join(re.sub(r"[^\w+#&]+", " ", str(text or "").casefold().replace("\u2019", "'").replace("'", "")).split())


def like(text):
    """A field's name without what people say in many ways."""
    text = flat(text)
    for rule, to in SAME:
        text = rule.sub(to, text)
    return text


def fits(want, names):
    """Which of these names he can mean, the best ones only: exactly that one, or those with all of his words in them and the fewest others."""
    want, names = like(want), [like(x) for x in names]
    if hits := [i for i, x in enumerate(names) if x and x == want]:
        return hits
    said = set(want.split()) - {"the", "my", "your"}
    more = {i: len(set(x.split()) - said) for i, x in enumerate(names) if said and said <= set(x.split())}
    return [i for i, n in more.items() if n == min(more.values())]


def short(text, most=200):
    text = words.shown(text)
    return text if len(text) <= most else text[:most].rsplit(" ", 1)[0].rstrip(".,;: ") + " and so on"


def stop(text):
    return text if text[-1:] in tuple(".!?\u2026") else text + "."


def upper(text):
    return text[:1].upper() + text[1:]


def many(some, last="and"):
    return count.listed(list(some[:MOST]) + ([f"{len(some) - MOST} more"] if len(some) > MOST else []), last) if some else ""


def place(r):
    """Where a control is, in a page or a classic window."""
    f = r.get("frame")
    return tuple(r["at"]) if r.get("at") else (f["x"], f["y"], f["x"] + f["w"], f["y"] + f["h"]) if f else None


def asked(r, what):
    """One thing Windows knows about a control of a page."""
    try:
        return r["el"].GetCurrentPropertyValue(what) if r.get("el") is not None else None
    except (page.comtypes.COMError, AttributeError, ValueError):
        return None


# ---- what is in the window ------------------------------------------------------
class Form:
    """The fields of one window, as they are now."""

    def __init__(self, window):
        self.window, self.page = window, hasattr(window, "tap")
        if handover.above(window.at.get("pid")):
            raise His("admin")
        self.read()

    def read(self):
        if shut := gaming.closed(self.window.at["window_id"]):                 # private, or a game. It can become that on the way through
            raise Trouble(shut)
        try:
            self.window.read()
        except Private:
            raise
        except Stop as e:
            raise Trouble(str(e))
        rows = self.whole()
        self.texts = [r for r in (self.window.body if self.page else rows) if r["role"] == "Text" and r.get("label") and place(r)]
        self.all = self.fields(rows)
        # A replacement list can reuse every id, even that of its first tick box.
        # Snapshot names rather than rows: the page can update them in place.
        if any(f.kind == "tick" for f in self.all):
            layout = tuple((f.kind, f.name) for f in self.all)
            target = horizon.target(self.window)
            for n, f in enumerate(self.all):
                if f.kind == "tick":
                    f.context = target, layout, n, f.row.get("label"), f.row.get("hint"), f.row.get("automation_id")
        return self

    def whole(self):
        """The controls in the order they are read. Of a page also those that are scrolled out: window.read() has only what is visible."""
        window = self.window
        if not self.page:
            return [dict(r, id=i) for i, r in window.rows.items()]
        if getattr(window, "doc", None):
            a = page.client()
            try:
                kinds = a.CreateAndCondition(a.CreatePropertyCondition(page.CANTYPE, True), a.CreatePropertyCondition(page.CANFOCUS, True))          # editors that do not say they are one
                for k, role in page.ROLES.items():
                    if role in FILLED:
                        kinds = a.CreateOrCondition(kinds, a.CreatePropertyCondition(page.KIND, k))
                found = window.doc.FindAllBuildCache(4, kinds, a.wanted)
                left = page.box_of(window.doc)[0]
                if rows := [r for r in page.tidy(page.rows_of(found, window.known_page, True)) if r["at"][2] > left]:         # what lies left of the page is there to catch robots
                    return rows
            except (page.comtypes.COMError, ValueError, AttributeError):
                pass
        return [r for r in window.body if not r.get("win") and (r.get("web") or not getattr(window, "doc", None))]

    def fields(self, rows):
        kept, by = [], {r["id"]: r for r in rows}
        for r in rows:
            if r["role"] not in FILLED or r.get("enabled") is False or r["role"] == "Edit" and self.shut(r):
                continue
            at, parent = place(r), by.get(r.get("parent_index"))
            if r["role"] in ("Edit", "Spinner") and (parent and parent["role"] in ("ComboBox", "Spinner") or at and any(k["role"] in ("Edit", "ComboBox", "Spinner") and k["role"] != r["role"] and place(k) and page.inside(at, place(k)) for k in kept)):
                continue                                    # the parts of a drop-down or of a box for a date
            kept.append(r)
        if len(kept) > 1:
            kept = [r for r in kept if not (r["role"] in ("Edit", "ComboBox") and SEARCH.match(r.get("label") or r.get("hint") or ""))] or kept         # the page's own search is no part of a form
        self.paying = any(privacy.BOX.search(r.get("label") or "") or CARD.search(r.get("hint") or "") for r in kept)         # then "expiry date" is the card's, and not that of a passport
        out, group, last = [], None, None
        for r in kept:
            if r["role"] == "RadioButton":
                at = asked(r, POSITION) or 0
                if group and last and last["role"] == "RadioButton" and at != 1 and r.get("parent_index") == last.get("parent_index") and not (r.get("selected") and any(x.get("selected") for x in group.rows)):
                    group.rows.append(r)
                    last = r
                    continue
                group = self.field(r, "choice", by)
                out.append(group)
            else:
                out.append(self.field(r, dict(ComboBox="list", CheckBox="tick").get(r["role"], "text"), by))
            last = r
        had = {}
        for f in out:                                       # a classic window gives its controls new numbers with every look
            f.key = f.row["id"] if self.page else (f.row["role"], f.name, had.setdefault((f.row["role"], f.name), []).append(1) or len(had[f.row["role"], f.name]))
        return out

    def field(self, r, kind, by):
        name = self.group(r, by) if kind == "choice" else words.shown(r.get("label")) or self.beside(r) or words.shown(called(r) if re.search(r"[A-Za-z]{3}", r.get("hint") or "") else "")
        must = bool(MARK.search(name))
        name = MAYBE.sub("", MARK.sub("", name)).strip(" :*") or name
        return Bag(kind=kind, row=r, rows=[r], name=short(name, 80), must=must, his=self.mine(r, name))

    def mine(self, r, name):
        """Is this one for him alone: a password, a code, the number of a card, or the proof that he is human?"""
        return r["role"] in ("Edit", "Spinner", "ComboBox") and (bool(r.get("is_password")) or secret(dict(r, label=name, role="Edit"), self.window) or bool(privacy.BOX.search(f"{name} {r.get('hint') or ''}")) or bool(ALONE.search(name)) or bool(CARD.search(r.get("hint") or "")) or bool(handover.CARD.search(name)) and self.paying) or \
            bool(hasattr(self.window, "his") and self.window.his(dict(r, label=r.get("label") or "")))

    @staticmethod
    def shut(r):
        """A box that only shows something."""
        try:
            return r.get("el") is not None and r["el"].GetCachedPropertyValue(page.READONLY) is True and not r.get("plain") and not r.get("is_password")
        except (page.comtypes.COMError, AttributeError, ValueError):
            return False

    def group(self, r, by):
        """What a group of choices is called: by the frame around it, else by the words in front of it."""
        parent = by.get(r.get("parent_index"))
        if parent and parent["role"] == "Group" and parent.get("label"):
            return words.shown(parent["label"])
        if self.page and r.get("el") is not None:
            try:
                walk, el = page.client().ControlViewWalker, r["el"]
                for _ in range(4):
                    el = walk.GetParentElement(el)
                    if not el or el.CurrentControlType == 50030:
                        break
                    if (name := words.shown(el.CurrentName)) and name != words.shown(r["label"]) and len(name) < 200:
                        return name
            except (page.comtypes.COMError, AttributeError, ValueError):
                pass
        return self.beside(r, above=True)

    def beside(self, r, above=False):
        """The words that stand in front of a field or right above it, for one that does not say its own name."""
        at, best = place(r), None
        for t in self.texts if at else ():
            b = place(t)
            if not above and min(at[3], b[3]) - max(at[1], b[1]) > .5 * (b[3] - b[1]) and -4 <= at[0] - b[2] < 260:
                far = at[0] - b[2]
            elif -4 <= at[1] - b[3] < 48 and abs(at[0] - b[0]) < 60:
                far = 20 + at[1] - b[3]
            else:
                continue
            if best is None or far < best[0]:
                best = far, t["label"]
        return words.shown(best[1]) if best else ""

    # ---- one of them ------------------------------------------------------------
    def find(self, key):
        return next((f for f in self.all if f.key == key), None)

    def at(self):
        """The field that has the keyboard, if one does."""
        spot = next((r for r in (self.window.body if self.page else self.window.rows.values()) if r.get("focused")), None)
        inner = lambda f: spot and place(spot) and place(f.row) and page.inside(place(spot), place(f.row))
        return next((f for f in self.all if any(r.get("focused") for r in f.rows)), None) or next((f for f in self.all if f.kind != "choice" and inner(f)), None)

    def required(self, f):
        return f.must or any(asked(r, REQUIRED) is True for r in f.rows[:1])

    def ticked(self, f):
        """None means partly ticked. A missing reading is no evidence either way."""
        if "selected" not in f.row or f.row.get("seen") and f.row["selected"] is None:
            return "unknown"
        return small.lit(f.row)

    def value(self, f):
        """What stands in it, for him to hear. Never of a box that is his."""
        if f.his:
            return ""
        if f.kind == "tick":
            return {True: "ticked", False: "not ticked", None: "partly ticked", "unknown": "state unknown"}[self.ticked(f)]
        if f.kind == "choice":
            return next((words.shown(r.get("label")) for r in f.rows if r.get("selected")), "")
        now = self.window.value_of(f.row) if self.page and f.row.get("el") is not None else f.row.get("value")
        now = words.shown(now)
        return "" if f.kind == "list" and NONE_YET.fullmatch(now) else now

    def empty(self, f):
        """Has nobody filled it in yet? A tick box without a tick is only that if it has to have one."""
        if f.his:
            return not (f.row.get("filled") or str(f.row.get("value") or "").strip())
        return self.required(f) and not f.row.get("selected") if f.kind == "tick" else not self.value(f)

    def choices(self, f):
        """What can be chosen in it, as far as it says so without being opened."""
        if f.kind == "choice":
            return [words.shown(r.get("label")) for r in f.rows]
        names = (getattr(self.window, "options", None) or {}).get(f.row["id"]) or []
        if not names and self.page and f.row.get("el") is not None:
            try:
                a = page.client()
                kids = f.row["el"].FindAllBuildCache(4, a.option, a.wanted)
                names = [kids.GetElement(i).CachedName for i in range(min(kids.Length, 300))]
            except (page.comtypes.COMError, AttributeError, ValueError):
                pass
        return [n for n in names if n and not NONE_YET.fullmatch(n)]

    def tell(self, f, choices=False, some=None):
        """One field in a sentence or two: name, kind, whether it has to be filled in, and what stands in it."""
        if some is None:
            some = self.choices(f) if f.kind in ("choice", "list") and not f.his else []
        what = f"{len(some)} choices" if f.kind == "choice" else "box for you alone" if f.his else KIND[f.row["role"]]
        head = f"{f.name or 'A field without a name'}, {what}{', required' if self.required(f) else ''}"
        if f.his:
            return f"{head}. {'It is empty' if self.empty(f) else 'Something is in it'}."
        now = self.value(f)
        if f.kind == "tick":
            return f"{head}, {now}."
        if f.kind != "text":
            line = f"{head}, {f'now {short(now)}' if now else 'nothing chosen'}."
            return f"{line} {self.offer(some)}" if some and (choices or f.kind == "choice" and len(some) < 6) else line
        return f"{head}. It says: {stop(short(now))}" if now else f"{head}, empty."

    @staticmethod
    def offer(names):
        return f"The choices are: {stop(many([short(n, 60) for n in names]))}"

    def missing(self):
        """What is still empty, what has to be filled in first."""
        some = [f for f in self.all if self.empty(f)]
        must, rest = [f.name or "one without a name" for f in some if self.required(f)], [f.name or "one without a name" for f in some if not self.required(f)]
        if not some:
            return "Nothing is empty."
        return f"Still empty: {many(must)}, which {'is' if len(must) == 1 else 'are'} required{f', and also {many(rest)}' if rest else ''}." if must else f"Still empty: {many(rest)}. Nothing of it is marked as required."

    # ---- what the page says is wrong ----------------------------------------------
    def fault(self, f):
        """What the page says about this field, if it says that something is wrong with it."""
        said = [words.shown(asked(f.row, k)) for k in (ERRORS, HELP)] if f.row.get("wrong") else []
        at = place(f.rows[-1])
        for t in self.texts if at else ():                  # right under it, or behind it on the same line
            b = place(t)
            if WRONG.search(t["label"]) and (-6 <= b[1] - at[3] < 40 and b[0] < at[2] and b[2] > at[0] or b[0] >= at[2] - 4 and b[0] - at[2] < 320 and min(at[3], b[3]) - max(at[1], b[1]) > 4) and not self.nearer(f, t):
                said.append(words.shown(t["label"]))
        said = [x for x in said if x and flat(x) != flat(f.name)]
        said = [x for x in said if WRONG.search(x)] or said[:1]         # what describes it can be the hint and the complaint
        if f.his:
            said = [x for x in said if not re.search(r"\d{4}", x)]
        return short(said[0]) if said else "the page marks it as wrong" if f.row.get("wrong") and not self.empty(f) else ""

    def nearer(self, f, t):
        """Do these words stand closer under another field?"""
        far = lambda g: min((abs(place(t)[1] - place(r)[3]) + max(0, place(r)[0] - place(t)[2], place(t)[0] - place(r)[2]) for r in g.rows if place(r)), default=9999)
        return any(far(g) < far(f) for g in self.all if g is not f)

    def faults(self):
        bad = [(f, why) for f in self.all if (why := self.fault(f))]
        told = {flat(why) for _, why in bad}
        first = next((stop(short(t["label"])) for t in self.texts if OVERALL.search(t["label"]) and flat(t["label"]) not in told), "")
        lines = [f"{f.name or 'A field without a name'}: {stop(why)}" for f, why in bad[:MOST]] + ([f"And {len(bad) - MOST} more."] if len(bad) > MOST else [])
        return bad, " ".join([first] * bool(first) + lines)

    # ---- hands ---------------------------------------------------------------------
    def bring(self, f):
        """The same field in the visible part, where a press reaches it."""
        if not self.page or f.row["id"] in self.window.rows:
            return f
        try:
            p = f.row["el"].GetCurrentPattern(10017)
            if p:
                p.QueryInterface(page.U.IUIAutomationScrollItemPattern).ScrollIntoView()
        except (page.comtypes.COMError, AttributeError, ValueError):
            pass
        end = time.perf_counter() + 1
        while True:
            time.sleep(.1)
            self.window.stir()
            there = self.read().find(f.key)
            if there and there.row["id"] in self.window.rows:
                return there
            if time.perf_counter() > end:
                raise Trouble(f"I cannot get to {f.name or 'that field'} on this page")

    def focus(self, f):
        """Puts the keyboard in it. Nothing is pressed or typed. Says whether it is there, or None where nobody can tell."""
        el = f.row.get("el")
        if not self.page or el is None:
            return None

        def there():                                        # it returns seconds after the field has the keyboard
            page.client()
            try:
                el.SetFocus()
            except page.comtypes.COMError:
                pass
        threading.Thread(target=there, daemon=True).start()
        end = time.perf_counter() + 1.5
        while time.perf_counter() < end:
            try:
                if el.CurrentHasKeyboardFocus:
                    return True
            except page.comtypes.COMError:
                return False
            time.sleep(.02)
        try:                                                # a box for a date gives it to its first part
            return bool(self.read().at() and self.at().key == f.key)
        except Trouble:
            return False

    def later(self, key, test, wait=1.2):
        """The field as it is once that is true, or after a while."""
        end = time.perf_counter() + wait
        while True:
            getattr(self.window, "stir", int)()
            f = self.read().find(key)
            if f and test(f) or time.perf_counter() > end:
                return f
            time.sleep(.05)


def nth(said, names):
    """"The third one", "option two", "the last one": which of the names, or None if it was no such words. False: there are not that many."""
    m = CHOOSE.fullmatch(said)
    if not m:
        return None
    n = NTH[m["nth"]] if m["nth"] else count.number([m["n"]], 0)
    n = n if m["nth"] else n and isinstance(n[0], int) and n[0] - 1
    if n is None or n is False:
        return None
    if m["n"] and n < 0:
        return False
    return names[n] if -len(names) <= n < len(names) and names else False


def chosen(said, names):
    """Which of the choices he means: [the names]. By its name first, because "First class" is one as well."""
    said = said.strip()
    exact = [n for n in names if flat(n) == flat(said)]
    if exact:
        return exact[:1]
    if (one := nth(said, names)) is not None:
        if one:
            return [one]
        if m := BY_NAME.fullmatch(said):
            return [n for n in names if flat(n) == flat(m[1])][:1]       # a choice can be called "Option 0" itself
        return []
    if (yes := words.verdict(said)) is not None and (hit := [n for n in names if flat(n) == ("yes" if yes else "no")]):
        return hit
    m = BY_NAME.fullmatch(said)
    want = m[1] if m else said
    if hit := [names[i] for i in fits(want, names)]:
        return hit
    if NO_WAY.search(want):         # "Not applicable please" is that choice, "not the blue one" is none
        rest = like(want).split()
        own = [n for n in names if NO_WAY.search(like(n)) and set(like(n).split()) <= set(rest)]
        for w in {w for n in own for w in like(n).split()}:
            rest.remove(w)
        others = {w for n in names if n not in own for w in like(n).split()}
        return [] if NO_WAY.search(" ".join(rest)) or others & set(rest) else own
    have = set(like(want).split())
    return [n for n in names if set(like(n).split()) and set(like(n).split()) <= have]       # "the blue one please"


def shape(text, f):
    """What he said as it is written in such a field: an address without its spaces, a phone number in digits."""
    name, text = flat(f.name + " " + (f.row.get("hint") or "")), " ".join(text.split())
    if f.row["role"] in ("Spinner", "Slider"):
        t = count.tokens(text)
        got = next((g for i in range(len(t)) if (g := count.number(t, i))), None)
        return count.written(got[0]) if got else text.rstrip(".")
    if re.search(r"\be ?mail\b", name) or re.search(r"\b(?:web ?site|url|homepage|link)\b", name):
        x = re.sub(r"\s+(?:dot|period|point)\s+", ".", re.sub(r"\s+at\s+|\s*@\s*", "@", text.rstrip(" .,").casefold()))
        x = re.sub(r"\s", "", re.sub(r"\s*\b(underscore|dash|hyphen|minus|plus)\b\s*", lambda m: dict(underscore="_", plus="+").get(m[1], "-"), x))
        if re.fullmatch(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", x) or "mail" not in name and re.fullmatch(r"(?:https?://)?[\w-]+(?:\.[\w-]+)+(?:/\S*)?", x):
            return x
    if re.search(r"\b(?:phone|mobile|tel|telephone|fax|zip|post ?code|postal|number|no)\b", name):
        t = [dict(plus="+", oh="0", o="0").get(x, x) for x in words.numbers(re.sub(r"(?<=\d)[-./](?=\d)|\+", lambda m: " plus " if m[0] == "+" else " ", text))]
        if t and all(re.fullmatch(r"\+|\d+", x) for x in t):
            return "".join(t)
    return text.rstrip(" .,") if len(text.split()) < 7 and not re.search(r"[.!?]", text[:-1]) and not text.endswith("...") else text       # the full stop is the listener's


def spoken(text, f):
    """As it is said back. A long number comes digit by digit, or nobody can compare it."""
    return " ".join(text) if f.kind == "text" and re.fullmatch(r"\+?\d{5,}", text) else short(text, 160)


# ---- one request at a time ----------------------------------------------------------
class Fields:
    DO, PROMPT = {"field"}, ""          # said in a few ways, and none of them needs a model. The planner is told of the way through a form in around
    outcome = ""

    def __init__(self, host):
        self.host, self.walk, self.here, self.offered, self.mine = host, Walk(host, self), None, (0.0, 0, None, []), False
        # here: the field he was brought to last, and which one had the keyboard then. offered: when and where he was told which choices, of which field

    # ---- his words ------------------------------------------------------------------
    def quick(self, text, window):
        if self.walk.on:                                    # his words go there, and what still comes this way is somebody else's
            return None
        act = lambda act, **more: dict(do="field", act=act, **{k: v for k, v in more.items() if v})
        for do, rule in (("next", NEXT), ("previous", PREVIOUS), ("what", WHATS), ("choices", CHOICES), ("empty", EMPTY), ("wrong", FAULTS), ("walk", THROUGH)):
            if rule.fullmatch(text):
                return act(do, more=do == "choices")            # "what are the options for lunch"
        if BARE.fullmatch(text) and LETS.search(getattr(self.host, "asked", "") or ""):
            return act("walk")
        if m := ENDS.fullmatch(text):
            return act(m["which"] or m["box"])
        if m := CLEAR.fullmatch(text):
            return act("clear", name=m["name"])
        if (m := TICK.fullmatch(text)) and not re.fullmatch(r"(?:next|previous|first|last|search|text|this|that)", m["name"] or ""):
            return act("tick" if (m["how"] or m["how2"]) in ("tick", "check") else "untick", name=m["name"], more=text.endswith((" the box", " the checkbox", " the check box", " the tickbox", " the tick box")))         # "about marketing" may follow
        if m := GO.fullmatch(text):
            return act("go", name=m[1] or m[2])
        when, hwnd, _, names = self.offered
        if names and time.time() - when < FRESH and window is not None and window.at["window_id"] == hwnd:
            if (one := nth(text, names)) is not None:
                if one:
                    return act("choose", name=one)
                m = BY_NAME.fullmatch(text)
                hit = next((n for n in names if flat(n) == flat(m[1] if m else text)), None)
                return act("choose", name=hit) if hit else act("choices")
            if (m := BY_NAME.fullmatch(text)) and any(flat(n) == flat(m[1]) for n in names):
                return act("choose", name=next(n for n in names if flat(n) == flat(m[1])))
        return None

    def around(self):
        return ('He may want to fill in the form in front together with you, one field after the other: {"do":"field","act":"walk"}. It says each field and takes his answers by itself, so end with done. It never sends the form.'
                if LOOSE.search(getattr(self.host, "said", "") or "") and not self.walk.on else "")

    # ---- what he asked for ------------------------------------------------------------
    def serve(self, step, window):
        self.outcome, act = "", step.get("act") or "next"
        if window is None:
            raise Trouble("no window is open in front")
        self.mine = True
        self.host.private()                     # what stands in a form is his address and his number: it is said and shown, and stays out of the logs
        try:
            form = Form(window)
            if not form.all:
                if act in ("go", "tick", "untick", "clear", "choices", "what", "empty", "wrong"):
                    raise Unsure("no form here")        # then the words were about something else
                raise Trouble("I see no form here that can be filled in")
            if act == "walk":
                return self.walk.begin(form)
            return getattr(self, "do_" + act, self.do_next)(form, step)
        except PermissionError as e:
            raise No(str(e))
        except His as e:                        # the long way tells him what to do, and waits for him
            raise Unsure(str(e))

    def told(self, step):
        return self.outcome or dict(walk=self.walk.line, clear="Emptied it", tick="Ticked it", untick="Took the tick away", choose="Chose it").get(step.get("act"), "Told you about the form")

    def current(self, form):
        """Which field he means with "this": the one he was brought to, unless the keyboard has gone to another one since."""
        spot = form.at()
        if self.here and self.here[0] == form.window.at["window_id"] and self.here[2] == (spot and spot.key) and (f := form.find(self.here[1])):
            return f
        return spot

    def this(self, form, name=None):
        if name:
            return self.named(form, name)
        f = self.current(form)
        if not f:
            raise Trouble("I do not know which field you mean. Say next field, or go to and its name")
        return f

    def named(self, form, name):
        hits = fits(name, [f.name for f in form.all]) or fits(name, [f.row.get("hint") for f in form.all])
        if not hits:
            raise Unsure(f"there is no field called {name}")            # it may be no field at all that he means
        now = self.current(form)
        at = form.all.index(now) if now else -1
        return form.all[next((i for i in hits if i > at), hits[0])]     # of several with one name the next one, so saying it again goes on

    def to(self, form, f, line=""):
        """Brings him to it and says what it is."""
        f = form.bring(f)
        there = form.focus(f)
        if not form.page and f.row["role"] == "Edit" and not f.his:     # in a classic window a click is what puts the cursor there
            self.host.terppilot.act(dict(do="click", id=f.row["id"]), form.window)
            there = None
        f = form.read().find(f.key) or f
        spot = form.at()
        self.here = form.window.at["window_id"], f.key, spot and spot.key
        self.host.terppilot.touch(f.row)
        self.offer(form, f)
        return line + form.tell(f) + (" The cursor did not go there, though." if there is False else "")

    def offer(self, form, f, said=False):
        """Remembers which choices he heard: "the third one" is about those."""
        names = form.choices(f) if f.kind == "choice" or said and f.kind == "list" else []
        self.offered = (time.time(), form.window.at["window_id"], f.key, names) if names and not f.his else (0.0, 0, None, [])

    def do_next(self, form, step, by=1):
        now = self.current(form)
        at = form.all.index(now) + by if now else 0 if by > 0 else len(form.all) - 1
        if not 0 <= at < len(form.all):
            return f"That was the {'last' if by > 0 else 'first'} field. {form.tell(now)}"
        return self.to(form, form.all[at])

    def do_previous(self, form, step):
        return self.do_next(form, step, -1)

    def do_first(self, form, step):
        return self.to(form, form.all[0])

    def do_last(self, form, step):
        return self.to(form, form.all[-1])

    def do_go(self, form, step):
        return self.to(form, self.named(form, step["name"]))

    def do_what(self, form, step):
        return form.tell(self.this(form))

    def do_empty(self, form, step):
        return form.missing()

    def do_wrong(self, form, step):
        bad, line = form.faults()
        if bad:                                 # the first one is where he goes on
            self.here = form.window.at["window_id"], bad[0][0].key, (spot := form.at()) and spot.key
        return line or f"I see no complaint on this page. {form.missing()}"

    def do_choices(self, form, step):
        f = self.current(form)
        if not f or f.kind not in ("choice", "list"):
            raise Unsure("no field with choices has the keyboard")      # he can mean something else altogether
        if f.his:
            raise Trouble("that one is yours to fill in, so I do not read it out")
        names = form.choices(f)
        self.offer(form, f, True)
        now = form.value(f)
        return f"{f.name + ': ' if f.name else ''}{form.offer(names)}{f' Now it is {stop(short(now))}' if now else ''}" if names else f"{f.name or 'That list'} does not say its choices before it is opened. Say choose and the one you want."

    def do_choose(self, form, step):
        f = form.find(self.offered[2])
        if not f:
            raise Trouble("that field is not there any more")
        f = put(self.host, form, f, step["name"])
        return f"{f.name + ': ' if f.name else ''}{stop(short(form.value(f)))}"

    def do_clear(self, form, step):
        if name := step.get("name"):            # what is in the wrong one would be gone: so not simply the next one of that name, as when he only goes there
            some, now = [form.all[i] for i in fits(name, [g.name for g in form.all]) or fits(name, [g.row.get("hint") for g in form.all])], self.current(form)
            if not some:
                raise Unsure(f"there is no field called {name}")
            if len(some) > 1 and now not in some:
                names = sorted({g.name or name for g in some})
                raise Trouble(f"there is more than one of that name: {many(names)}. Say which one" if len(names) > 1 else f"there are {len(some)} fields called {names[0]}. Go to the one you mean and say clear this field")
            f = now if now in some else some[0]
        else:
            f = self.this(form)
        if f.his:
            raise Trouble("that one is yours, so I leave it alone")
        if f.kind == "choice" or f.kind == "list":
            raise Trouble("a choice cannot be emptied. Say what are the choices, and take another one")
        if f.kind == "tick":
            return self.do_untick(form, step)
        if not form.value(f):
            return f"{f.name or 'That field'} is empty already."
        f = put(self.host, form, f, "")
        self.outcome = f"{f.name or 'That field'} is empty now."
        return self.outcome

    def do_tick(self, form, step, on=True):
        if step.get("name"):
            hits = fits(step["name"], [f.name if f.kind == "tick" else "" for f in form.all])
            if len(hits) != 1:
                raise Unsure(f"there is not one tick box called {step['name']}")
            f = form.all[hits[0]]
        else:
            f, some = self.current(form), [x for x in form.all if x.kind == "tick"]
            f = f or (some[0] if len(some) == 1 else None)
            if not f or f.kind != "tick":
                raise Unsure("no tick box has the keyboard")
        if form.ticked(f) is on:
            return f"{f.name or 'That box'} was {form.value(f)} already."
        f = put(self.host, form, f, on)
        self.outcome = f"{f.name or 'That box'} is {form.value(f)} now."
        return self.outcome

    def do_untick(self, form, step):
        return self.do_tick(form, step, False)

    def noted(self, goal, r):
        """Something else was asked in between, and "the third one" can be of that. Hearing it again is nothing else."""
        if not self.mine and not any(s.get("do") == "narrate" for s in r.get("steps") or []):
            self.offered = (0.0, 0, None, [])
        self.mine = False

    def busy(self):
        return self.walk.on

    def stop(self):
        self.walk.stop()

    def close(self):
        self.walk.close()


def step_for(form, f, value):
    """What TerpPilot is asked to do for this answer."""
    if f.kind == "tick":
        return dict(do="click", id=f.row["id"])
    if f.kind == "choice":
        those = [r["id"] for r in f.rows if words.shown(r.get("label")) == value]
        if len(those) != 1:
            raise Trouble(f"there are {len(those)} choices called {value}, so I took none" if those else f"{value} is not there any more")
        return dict(do="click", id=those[0])
    return dict(do="set", id=f.row["id"], value=value)


def put(host, form, f, value, ask=None):
    """Fills it in through TerpPilot.act, and gives the field as it reads afterwards. value: a text, the name of a choice, or for a tick box whether it is on.
    ask: called first when he is going to be asked about it."""
    if f.his:
        raise Trouble("that one is yours to fill in")
    context = getattr(f, "context", None)

    def check_box(box):
        if context is not None:
            if getattr(box, "context", None) != context or box.his:
                raise Trouble("the form changed, so look at it again")
            if form.ticked(box) == "unknown":
                raise Trouble("I cannot tell whether that box is ticked")
        return box

    f, L = form.bring(f), host.terppilot
    check_box(f)
    if f.his:                                   # it was drawn anew on the way there
        raise Trouble("that one is yours to fill in")
    before = flat(form.value(f))
    form.window.quit = lambda: L.halted
    step = step_for(form, f, value)
    if ask and (L.risk(step, form.window) or step.get("careful")):
        ask()
    partly, alike = f.kind == "tick" and form.ticked(f) is None, lambda: [g for g in form.all if g.kind == f.kind and flat(g.name) == flat(f.name)]
    alone = f.kind == "tick" and f.name and len(alike()) == 1
    rest = lambda box: [(g.kind, flat(g.name)) for g in form.all if g.key != box.key]
    others = rest(f)
    L.act(step, form.window)
    says = lambda g: flat(form.value(g))
    if f.kind == "tick":
        want = lambda g: form.ticked(check_box(g)) is value
    elif f.kind == "choice":
        want = lambda g: says(g) == flat(value)
    else:                                       # the page may write it in its own way
        want = lambda g: flat(value) in says(g) and bool(says(g)) == bool(flat(value))
    now = form.later(f.key, want, 1.2 if f.kind in ("tick", "choice") else .4)
    if now is None and alone and len(anew := alike()) == 1:         # the page drew it anew, and there is only one of that name
        now = form.later(anew[0].key, want)
    if now and (partly and form.ticked(now) is (not value) or not partly and f.kind == "tick" and form.ticked(now) is None):         # the first press went the other way or into partly ticked, so one more
        if now.key != f.key and not (others and rest(now) == others):       # a box of that name among other fields can be of the next list
            raise Trouble("the form changed when that went in, so look at it again")
        f = check_box(form.bring(now))
        if form.ticked(f) is (not value if partly else None):
            L.act(step_for(form, f, value), form.window)
        now = form.later(f.key, want, 1.2) or next((g for g in alike() if alone and len(alike()) == 1), None)
    if now is None:
        raise Trouble("the form changed when that went in, so look at it again")
    if not want(now) and (f.kind in ("tick", "choice") or not value or says(now) == before):
        raise Trouble(f"{f.name or 'that field'} did not take it" + (f", it says {short(form.value(now), 80)}" if form.value(now) else ""))
    return now


# ---- the way through the whole form -------------------------------------------------------
class Walk:
    """From "go through this form with me" until the last field. It takes his words over like Count: app.py gives them to whoever is on. Nothing in here can send the form."""
    held = True                             # what he says here is what goes into a form, so it stays out of the log

    def __init__(self, host, fields):
        self.host, self.fields, self.on, self.lock = host, fields, False, threading.RLock()
        self.own = self.ears = None         # own: the voice made here; ears: how the ears were before
        self.clear()

    def clear(self):
        self.phrases, self.form, self.now, self.line, self.back = queue.Queue(), None, None, "", ""        # now: the field he is asked about; back: what is being said
        self.loud, self.paused, self.at = 0.0, False, 0

    # ---- beginning and end ----------------------------------------------------------
    def begin(self, form):
        s = self.host.s
        if self.on:
            return None
        if s.state != "live":
            raise Trouble("press Talk first, then say it again: I have to hear your answers for that")
        if why := s.no_ears():
            raise Trouble(why)
        if s.terppilot.risk(dict(do="set", id=None, value="1"), form.window):         # where every line has to be agreed to
            raise Trouble("I do not write into this program without asking each time, so I cannot go through it with you")
        self.clear()
        self.form = form
        with self.lock:
            if not s.alone:                             # the live voice takes a second and words it its own way
                if not getattr(s, "mouth", None):
                    s.mouth = self.own = speech.LocalVoice(self.spoke, self.host.push)
                s.mouth.start(None)
            self.on = True
            self.listens(True)
            threading.Thread(target=self.work, args=(self.phrases,), daemon=True).start()
        n = len(form.all)
        self.go(form.all[0], f"{n} field{'s' * (n != 1)}. Say the answer, skip, back or stop. ")

    voice = property(lambda self: self.host.s.voice if self.host.s.alone else self.host.s.mouth)

    def spoke(self, kind, data):
        """What becomes of a line that was said here while ChatGPT's voice has the call."""
        if kind == "said" and data["final"]:
            self.host.s.stilled = time.perf_counter()
        elif kind == "note":
            self.host.log("note", text=data)
        elif kind == "served":
            self.host.s.served(*data)

    def listens(self, on, line=None):
        """Takes his words over, or gives them back."""
        s = self.host.s
        if on:
            self.ears = s.ears.whole, s.ears.longest, s.ears.apart
            s.ears.whole, s.ears.longest = True, 28 * 16000
            s.ears.apart = lambda: bool(self.voice.saying) or time.perf_counter() < s.stilled + 1
            s.set_mode("count", line or "One moment", "")
        elif self.ears:
            (s.ears.whole, s.ears.longest, s.ears.apart), self.ears = self.ears, None
            s.set_mode("", line or "")

    def stop(self):
        if self.on:
            self.hush()
        self.end("Stopped. What is filled in stays, and nothing was sent.", aloud=False)

    def close(self):
        self.stop()
        if self.own:
            self.own.close()

    def end(self, line, aloud=True):
        with self.lock:
            if not self.on:
                return
            self.on = False
            self.listens(False, line)
        if aloud and self.host.s.state == "live":
            self.say(line, True)

    def finish(self, first=""):
        try:
            left = self.form.read().missing()
        except (Trouble, Stop):
            left = ""
        self.end(f"{first}That was the form. {left} It is not sent. Say so when you want that.".replace("  ", " "))

    # ---- what he says ------------------------------------------------------------------
    def listen(self, text, began, typed=False):
        """One phrase."""
        s = self.host.s
        s.his = time.time()
        if s.pending:                                   # a question came up that nobody saw coming: it is answered the usual way
            self.listens(False, "One question first")
            if typed:                                   # a yes in writing counts no more here than anywhere: that has its own key on the card
                return threading.Thread(target=s.written, args=(text,), daemon=True).start()
            return s.settled(text, began)
        over, loud = self.back if not typed and (self.voice.saying or began < s.stilled + .3) else "", getattr(s.ears, "peak", 0)
        if over and (self.loud and loud < .3 * self.loud or (loud < .6 * self.loud or not self.loud) and not words.is_stop(text) and set(words.clean(text)) <= set(words.clean(over))):
            return self.voice.go_on()                   # its own voice, as the microphone hears it, and not he
        if not over and not typed:
            self.loud = (self.loud + loud) / 2 if self.loud else loud
        self.hush()
        if words.is_stop(text) and words.mode(text) != "hold":
            s.stop()
            return self.stop()                          # with a job on the PC as well, the first stop is about that and spares what goes on beside it
        if words.is_goodbye(text) and not self.order(text):
            return s.goodbye(text)
        self.phrases.put((text, began))

    def hush(self):
        self.voice.hush()

    def work(self, phrases):
        """One phrase after the other, away from the ears."""
        page.client()
        waiting = None
        while self.on and self.phrases is phrases:
            try:
                text, began = waiting or phrases.get(timeout=.5)
            except queue.Empty:
                s = self.host.s
                if self.on and bool(s.pending) == bool(self.ears):          # somebody else's question: it is asked and answered the usual way, and then this goes on
                    self.listens(not s.pending, "One question first" if s.pending else None)
                    if self.paused and self.on and not s.pending:
                        self.on_hold(None, "")
                    elif not s.pending:
                        self.go(self.now, "", True)
                continue
            waiting = None
            try:
                if self.now and self.now.kind == "text" and not self.now.his and not self.order(text):
                    text, waiting = self.rest(text, phrases)
                if self.on and self.phrases is phrases:
                    self.take(text, began)
            except Exception as e:                      # one answer that went wrong must not end it
                self.host.log("note", text=f"fields: {type(e).__name__}"[:300])
                self.say("That did not work. Say it again, or skip.")

    def rest(self, text, phrases, wait=.7):
        """"Ada ... Lovelace" is one answer: he only took a breath. Gives the whole of it, and an order that came behind it."""
        while True:
            end = time.perf_counter() + wait
            while phrases.empty() and (time.perf_counter() < end or getattr(self.host.s.ears, "talking", False) and time.perf_counter() < end + 20) and self.on:
                time.sleep(.02)
            if phrases.empty() or not self.on:
                return text, None
            more = phrases.get()
            if self.order(more[0]):
                return text, more
            text = f"{text.rstrip(' .,')} {more[0]}"

    def order(self, text):
        """Is this for the program, and not for the field?"""
        said = reflex.plain(tongue.en(text))
        raw = " ".join(words.clean(tongue.en(text)))
        for do, rule in (("skip", SKIP), ("back", BACK), ("again", AGAIN), ("clear", RUB), ("clear", CLEAR), ("choices", CHOICES), ("empty", EMPTY), ("wrong", FAULTS), ("skip", NEXT), ("back", PREVIOUS), ("what", WHATS), ("done", OVER), ("done", words.DONE), ("back", words.SCRATCH), ("back", undo.SAID), ("amiss", AMISS)):
            if rule.fullmatch(said) or rule.fullmatch(raw):
                return do
        if words.mode(raw) == "hold":
            return "hold"
        return "go" if GO.fullmatch(said) else None

    def take(self, text, began=0.0):
        do, raw = self.order(text), " ".join(words.clean(tongue.en(text)))
        if self.paused:
            if words.mode(raw) == "back" or do == "skip" and raw in ("go on", "continue"):
                self.paused = False
                self.go(self.now, "", stay=True)
            return
        f = self.fresh(do in ("back", "amiss"))
        if not f:
            return
        if do and f.kind in ("choice", "list") and not f.his and ((names := self.form.choices(f)) and nth(raw, names) or flat(raw) in map(flat, names)):
            do = None                                   # "the last one", or a choice that is called Done
        if do:
            return getattr(self, "on_" + do, self.on_again)(f, raw)
        if flat(f.name) != flat(self.now.name):         # the next page of the form in the same boxes: that was no answer to this one
            return self.go(f, "The form changed. ")
        if f.his:                                       # whatever that was, it is not kept and not repeated
            return self.say(YOURS + ".")
        if m := WORDED.fullmatch(text):
            if f.kind == "text":
                return self.fill(f, m[1], text)
            text, raw = m[1], " ".join(words.clean(tongue.en(m[1])))        # "the answer is no", at a tick box
        getattr(self, "answer_" + f.kind)(f, text, raw)

    def destination(self):
        """What he heard, without keeping any answers. A different page can reuse all the field ids."""
        window = self.form.window
        rows = window.body if self.form.page else window.rows.values()
        # A different account can use the same page, section and control ids.
        headings = tuple((r["role"], r["label"]) for r in rows
                         if r["role"] in ("Text", "Heading", "Group") and r.get("label") and not r.get("is_password"))
        location = horizon.target(window), getattr(window, "title", ""), headings
        return location, tuple(
            (f.key, f.kind, f.name, f.his, f.row.get("hint"), f.row.get("automation_id")) for f in self.form.all)

    def fresh(self, correcting=False):
        """The field he is asked about, as it is now. Nothing, and it is over, when the form has gone."""
        keys, url = {f.key for f in self.form.all}, str(getattr(self.form.window, "url", "") or "").split("#")[0]
        try:
            self.form.read()
        except (Trouble, Stop) as e:
            return self.end(f"I cannot read the form any more: {plain.why(e).rstrip('.')}. Nothing was sent.")
        location, fields = self.destination()
        if location != self.location or ((correcting or self.correcting) and fields != self.prompt):
            return self.end("The form changed, so I stopped. I did not send it.")
        if f := self.form.find(self.now.key):
            if self.now.kind == "tick" and getattr(f, "context", None) != self.now.context:
                return self.end("The form changed, so I stopped. I did not send it.")
            return f
        now = str(getattr(self.form.window, "url", "") or "").split("#")[0]
        if not self.form.all or now != url and not keys & {f.key for f in self.form.all}:
            return self.end("The form is not there any more, so I stop here. I did not send it.")
        self.go(self.form.all[min(self.at, len(self.form.all) - 1)], "The form changed. ")

    # ---- where in the form ----------------------------------------------------------------
    def go(self, f, first="", stay=False):
        """Asks about this field."""
        self.now, self.at = f, self.form.all.index(f) if f in self.form.all else 0
        if not stay:
            try:
                f = self.now = self.form.bring(f)
                if self.form.page:
                    self.form.focus(f)
                self.at = self.form.all.index(self.form.find(f.key) or self.form.all[0])
            except Trouble:
                pass                                    # it can be filled in all the same, or that says why not
            self.host.terppilot.touch(f.row)
            self.location, self.prompt = self.destination()
            self.correcting = False
        self.fields.here = None
        self.offered = tuple(self.form.choices(f)) if f.kind in ("choice", "list") and not f.his else ()
        line = self.form.tell(f, True, self.offered) + (f" {YOURS}." if f.his else "")
        if why := self.form.fault(f):
            line += f" The page says: {stop(why)}"
        self.show(f"{self.at + 1} of {len(self.form.all)}: {f.name or 'no name'}")
        self.say(first + line)

    def move(self, f, by, first=""):
        at = self.form.all.index(f) + by if f in self.form.all else self.at
        if at < 0:
            return self.go(f, "That is the first field. ", True)
        return self.finish(first) if at >= len(self.form.all) else self.go(self.form.all[at], first)

    def on_skip(self, f, said):
        self.move(f, 1)

    def on_back(self, f, said):
        self.move(f, -1)
        self.correcting = True

    def on_amiss(self, f, said):
        """Not what he said: that is about what he has just heard, so about what stands in this one, or if that is nothing about the answer before."""
        if f.kind == "tick" or f.his or not self.form.value(f):
            return self.on_back(f, said)
        self.correcting = True
        self.say("What should it say?") if f.kind == "text" else self.on_choices(f, said)

    def on_again(self, f, said):
        self.go(f, "", True)

    on_what = on_again

    def on_choices(self, f, said):
        names = self.form.choices(f) if f.kind in ("choice", "list") and not f.his else []
        self.offered = tuple(names)
        self.say(self.form.offer(names) if names else "It does not say its choices before it is opened. Say the one you want." if f.kind == "list" else "There is nothing to choose in this one. Say what goes in.")

    def on_empty(self, f, said):
        self.say(self.form.missing())

    def on_wrong(self, f, said):
        self.say(self.form.faults()[1] or "The page does not complain about anything I can see.")

    def on_done(self, f, said):
        self.finish()

    def on_hold(self, f, said):
        self.paused = True
        self.show("On hold", 'Say "I\'m back"')

    def on_go(self, f, said):
        m = GO.fullmatch(reflex.plain(said))
        hits, at = m and fits(m[1] or m[2], [x.name for x in self.form.all]), self.form.all.index(f)
        self.go(self.form.all[next((i for i in hits if i > at), hits[0])]) if hits else self.say("There is no field of that name. Say it again, or skip.")

    def on_clear(self, f, said):
        if (m := CLEAR.fullmatch(reflex.plain(said))) and m["name"]:            # "clear the phone field", and he is at another one
            hits = fits(m["name"], [x.name for x in self.form.all])
            if not hits or len(hits) > 1 and f not in [self.form.all[i] for i in hits]:
                return self.say(f"Which one? {stop(many([self.form.all[i].name for i in hits]))}" if hits else "There is no field of that name. Say it again, or skip.")
            if f not in [self.form.all[i] for i in hits]:
                f = self.now = self.form.all[hits[0]]
                self.at = hits[0]
                self.show(f"{self.at + 1} of {len(self.form.all)}: {f.name or 'no name'}")
        if f.his or f.kind in ("choice", "list"):
            return self.say(YOURS + "." if f.his else "A choice cannot be emptied. Say another one, or skip.")
        if f.kind == "tick":                    # a press turns it round, so one that is off is left alone
            return self.fill(f, False, said) if self.form.ticked(f) is not False else self.move(f, 1, f"{stop(upper(spoken(self.form.value(f), f)))} ")
        if self.form.value(f) and not self.do(f, "", said):
            return
        self.say("It is empty now. What should go in?")

    # ---- the answers --------------------------------------------------------------------------
    def answer_text(self, f, text, raw):
        had, yes = self.form.value(f), words.verdict(text)
        if had and yes is not None and len(words.clean(text)) < 4:
            return self.move(f, 1) if yes else self.say("What should it say?")
        if had and raw in ("that's right", "that's correct", "it's right", "correct", "that's fine", "it's fine"):
            return self.move(f, 1)
        self.fill(f, shape(text, f), text)

    def answer_tick(self, f, text, raw):
        yes = True if YES.fullmatch(raw) else False if NOT.fullmatch(raw) else words.verdict(text)
        if yes is None:
            return self.say("Yes or no?")
        self.move(f, 1, f"{upper(self.form.value(f))}. ") if self.form.ticked(f) is yes else self.fill(f, yes, text)

    def answer_choice(self, f, text, raw):
        names = self.form.choices(f)
        if tuple(names) != self.offered:
            return self.end("The choices changed, so I stopped. I did not send it.")
        had, hits = self.form.value(f), chosen(raw, names)
        if had and not hits and words.verdict(text) is True:
            return self.move(f, 1)
        if len(hits) == 1:
            return self.move(f, 1, f"{stop(hits[0])} ") if flat(had) == flat(hits[0]) else self.fill(f, hits[0], text)
        if not names:                                   # one that shows its choices only when it is open. A wrong one is refused there
            return self.fill(f, text.strip(" ."), text)
        self.say(f"{many([short(n, 60) for n in hits], 'or')}?" if hits else f"That is not one of them. {self.form.offer(names)}")

    answer_list = answer_choice

    def fill(self, f, value, text):
        now = self.do(f, value, text)
        if now:
            self.move(now, 1, f"{stop(upper(spoken(self.form.value(now) or str(value), now)))} ")

    def do(self, f, value, text):
        """Fills it in. Gives the field as it reads now, or nothing: then he was told why."""
        L = self.host.terppilot
        if self.on and L.halted:                                # a stop that was about a job as well: the hands do nothing more, so this must not go on asking
            self.stop()
        if not self.on:
            return None
        was, L.spoken = L.spoken, f"{L.spoken} {text}"          # his own words: what he names himself is not news to him later
        try:
            return put(self.host, self.form, f, value, lambda: (self.voice.hush(), self.listens(False, "One question first")))
        except His as e:
            self.say(YOURS + "." if e.kind is None else stop(upper(str(e))))
        except Unheard:
            self.say("Nobody answered, so I left that one as it was. Say it again, or skip.")
        except PermissionError:
            self.say("I left that one as it was. Say something else, or skip.")
        except (Stop, Trouble) as e:
            if self.on and not L.halted:
                self.say(f"That did not go in: {plain.why(e).rstrip('.')}. Say it again, or skip.")
        except Halt:
            pass
        finally:
            L.spoken = was
            if self.on and self.ears is None:           # the question is answered
                self.listens(True)
                self.show(f"{self.at + 1} of {len(self.form.all)}: {f.name or 'no name'}")
        return None

    # ---- the voice and the bar --------------------------------------------------------------------
    outcome = property(lambda self: self.line)

    def show(self, text, sub=HINT):
        self.line = text[:120]
        if self.on:
            self.host.push(t="mode", to="count", text=self.line, sub=sub)

    def say(self, text, last=False):
        if not (self.on or last):
            return
        self.host.s.moved = time.time()                 # something came of his words, so the call stays open
        self.back = " ".join(text.split())
        if access.reads():                              # beside a screen reader it is the reader's to say
            return self.host.push(t="saying", text=self.back)
        self.voice.say(self.back)

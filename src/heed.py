"""Is what was changed what he said? "Tom's coming on Monday now", and the model chose Friday; or it changed the number of seats, which nobody had asked for.
Both times it said "done", and the window did show what it had checked for.

So before a button that saves or sends is pressed, and before "done", what was put in is compared with his words, here and without a model. What does not fit is told to the
model once in a job, and what it does then is its own business: nothing is held up for good, he is never asked because of it, and nothing here can approve anything.

It has to be quiet when the model is right, so it only speaks when his words are plain. "The day after Tuesday", "the same as Lena", a language or a word it does not know: quiet.
"""
import re

import proof
import small
import words

ROWS = ("ListItem", "DataItem", "TreeItem")
# Ignore leading punctuation but never borrow a name from the next cell.
ROW_FIRST = re.compile(r"[^\w,;(|]*(\w+)")
KEEPS = re.compile(r"(?i)\W*(?:cancel|close|dismiss|back|abbrechen)\b")           # these save nothing
SAVES = re.compile(r"(?i)(?:(?:ctrl|strg)\+)?(?:enter|return|s)")
# One of these, and the option he names need not be the one he means: "the day after Tuesday", "Monday does not suit her", "the same as Friday".
AROUND = re.compile(r"\b(?:after|before|than|not|never|cannot|\w+n't|no|except|but|without|unless|if|other|others|another|else|same|like|as|next|previous|following|last|earlier|later|opposite|"
                    r"any|either|whichever|whatever|until|till|swap\w*|too \w+|"
                    r"nach|vor|nicht|kein\w*|außer|statt|wie|nächste\w*|después|antes|salvo|excepto|como|après|avant|pas|sauf|comme|dopo|prima|non|tranne|come|depois|não|exceto|como)\b")
DENIED = r"(?:not|instead of|rather than|no longer{})(?: (?:on|in|at|to|for|the|a|an))* "
# "Tell my sister that Tom is coming": Tom is not the row to take.
ABOUT = re.compile(r"\b(?:my|our|your|his|her|their|him|them|me|us|tell|write|message|text|ask|reply|answer|mail|email|call|remind|say|let|know|that)\b")
VAGUE = set("may march second will can on off none all any other others new old more less open default custom first last yes no today both one".split())
# Verbs and small words that say nothing about which field is meant. Any other word that nobody can account for may be about it in a way this file does not see.
EMPTY = set("come coming comes go goes going need needs want wants would get gets getting have has had having take takes taking give gives put puts set sets make makes change changes changed changing "
            "move moves switch switches update edit add adds save saves saved sign signs signed register enter fill record entry thanks thank you your just also too only and but him her hers his he she they them "
            "their so well should must let please hey terp actually again book books booked choose pick select mark".split())
# With these the number is his, but he leaves the sum to the brain.
SUMS = re.compile(r"\b(?:more|less|fewer|extra|another|additional|twice|double\w*|triple\w*|half|halve|quarter|percent|off|each|every|per|total|sum|average|both|dozen|couple|few|several|plus|minus|add|adds|times|by|"
                  r"sold|bought|used|left|rest|remaining|raise|lower|increase|reduce|cheaper|split|divided?|between|around|about|roughly|under|over|than|least|most|same|as)\b")
WHEN = re.compile(r"\b(?:(?:mon|tues|wednes|thurs|fri|satur|sun)days?|today|tonight|tomorrow|yesterday|weeks?|weekend|months?|years?|days?|hours?|minutes?|noon|midday|midnight|morning|afternoon|evening|night|am|pm|o'clock|clock|quarter|half|past|seconds?)\b")
FORM = r"(?:form|rest|page|sheet|fields?|boxes|application|order|questionnaire)"
# With these he means every field that is there, and how each is to be is for the brain to say: "fill it in for Ada".
WHOLE = re.compile(rf"\b(?:fill(?:ing|s)?|complete|finish)\b (?:(?:in|out|up) )?(?:(?:it|this|that|them|everything|all)\b(?! (?:up )?with\b)|(?:all )?(?:the|this|that|my|our)(?: \w+)? {FORM}\b|{FORM}\b)")
CLOCK = re.compile(r"[-/.:]\d+[-/.:]|\d:\d")            # dates and times: "move it to three" is 15:00, and then it ends at 16:00
GLUED = re.compile(r"(?i)\b(?:[a-z]+\d\w*|\d+[a-z])\b")       # 4K, A4 and 720p are names
ENGLISH = set("the to is for and of it with this that make set put change needs should has takes costs wants now he she his her".split()) | set(words.DIGITS)

flat = lambda text: " ".join(words.numbers(re.sub(r"['\u2019]s\b", "", str(text or ""))))
within = lambda a, b: bool(a) and f" {a} " in f" {b} "
q = lambda text: '"' + " ".join(str(text or "").split())[:60] + '"'


def numbers(text):
    """The numbers in a text, whatever way they are written: "1,340", "4.80", "nine", "9th"."""
    text = str(text or "")
    found = {float(re.sub(r"[.,](?=\d{3}(?!\d))", "", x).replace(",", ".")) for x in re.findall(r"\d+(?:[.,]\d+)?", text)}
    return found | {float(m[0]) for x in words.numbers(text) if (m := re.match(r"\d{1,15}", x))}


def groups(window):
    """The round buttons, group by group: those that stand right behind one another. If two of them are on, it is more than one group and nobody can tell which is which."""
    out, last = [], False
    for i, r in window.rows.items():
        if now := r["role"] == "RadioButton":
            out = out if last else [*out, {}]
            out[-1][i] = r
        last = now
    return [g for g in out if sum(bool(r.get("selected")) for r in g.values()) < 2]


class Field:
    """One thing that was put in: what stood there, and what stands there now."""

    def __init__(self, role, name, old, new, options=(), seen=("", 0)):
        self.role, self.name, self.old, self.new, self.options, self.seen = role, name or "", old, new, options, seen       # seen: what the window showed before, and how often the brain had been asked by then

    def same(self):
        try:
            return proof.flat(self.old) == proof.flat(self.new) or float(self.old) == float(self.new)
        except (TypeError, ValueError):
            return False

    def told(self):
        return f"{q(self.name)} was {'ticked' if self.new else 'unticked'}" if self.role == "CheckBox" else f"{q(self.new)} was chosen instead of {q(self.old)}" if self.role == "RadioButton" else f"{q(self.name)} was changed from {q(self.old)} to {q(self.new)}"


class Heed:
    def __init__(self, talk=()):
        self.talk, self.goal, self.once = " ".join(talk), None, False      # once: it has spoken
        self.at, self.put, self.next, self.was = None, {}, None, {}        # the window; what was put in since the last save; what is being put in now; how the fields were when this record came up
        self.row, self.rows, self.used, self.later = "", [], [], ""        # the row that is worked on, and all so far; every word and value that was written or pressed; what is only said at the end
        self.told = []                                                     # what the brain was asked with

    def hear(self, goal):
        if goal != self.goal:
            self.goal, self.said, self.all = goal, flat(goal), small.stems(f"{flat(goal)} {flat(self.talk)}")

    def before(self, step, window, meant, form, goal, told=""):
        """This step comes next; form (see proof.py) has looked at it already. Gives what speaks against it, or nothing."""
        self.next = None
        if self.once or getattr(window, "blind", False):
            return ""
        self.hear(goal)
        if told and (not self.told or self.told[-1] is not told):
            self.told.append(told)
        if self.at != window.at["window_id"]:
            self.at, self.put, self.was, self.row = window.at["window_id"], {}, {}, ""
        do, row = step["do"], window.rows.get(step.get("id")) or {}
        role, name = meant or (row.get("role"), row.get("label"))
        if do in ("click", "menu", "key") and (do != "click" or role in ("Button", "SplitButton")):
            if do == "click" and KEEPS.match(name or "") or do == "key" and not SAVES.fullmatch(str(step["keys"])) or do == "menu" and not small.SAVES.match(str((step.get("path") or [""])[-1])):
                return ""
            self.next = "press", None
            return self.speak(self.wrong(window, True), f"{q(name or step.get('keys') or (step.get('path') or ['The button'])[-1])} was not pressed yet: ", "Put right what he did not mean (no need to ask him about that), and then do the same again. If he does mean it, just do the same again")
        if do == "click" and role in ROWS and not hasattr(window, "tap"):
            self.next = "row", name or ""
            return ""
        if row.get("is_password"):
            return ""
        self.was = self.was or form.was
        key, value, page = (form.next or (None, 0, 0, 0))[0], step.get("value"), hasattr(window, "tap")
        if role == "RadioButton" and do == "click":
            if group := next(([r.get("label") for r in g.values()] for g in groups(window) if g.get(step["id"], {}).get("label") == name), None):
                on = [r.get("label") for r in (self.was or proof.Form.boxes(window)).values() if r["role"] == "RadioButton" and r.get("selected") and r.get("label") in group]
                self.next = ("group", *group), Field(role, name, on[0] if len(on) == 1 else None, name, group)
        elif role == "CheckBox" and do == "click":
            now = bool(row.get("selected"))
            self.next = key or step.get("id"), Field(role, name, bool(self.was[key].get("selected")) if key in self.was else now, not now)
        elif do == "set" and isinstance(value, (str, int, float)) and not step.get("add"):
            known = key in self.was or page or role == "Edit" and key is not None or not getattr(window, "old", False)       # else the row may still be told as it was before another one was chosen
            self.next = key or step.get("id"), Field(role, name, (self.was.get(key) or row).get("value") if known else None, str(value), getattr(window, "options", {}).get(step.get("id")) or (), (getattr(window, "text", "") or "", len(self.told)))
        return ""

    def after(self):
        """It was done."""
        kind, what = self.next or ("", None)
        if kind == "press":
            if not self.put:                    # "New entry": the fields are other ones now
                self.was = {}
            self.put = {}
        elif kind == "row":
            self.row, self.put, self.was = what, {}, {}
            self.rows.append(what)
        elif what:
            if had := self.put.get(kind):
                what.old, what.seen = had.old, had.seen
                if had.new in self.used and any(self.names(had, n) for n in numbers(had.new)):        # "three seats", and the 3 did not stay there
                    self.used.remove(had.new)
            self.put[kind] = what
            self.used.append(what.name if what.role in ("CheckBox", "RadioButton") else what.new)
        self.next = None

    def ending(self, window, goal):
        """The brain says that it is done."""
        if self.once or not (self.put or self.later or self.row) or not window or getattr(window, "blind", False):
            return ""
        self.hear(goal)
        late = [self.later[0]] if self.later and not any(flat(x) in self.later[1] for x in self.used) else []        # it was not chosen for another row either
        return self.speak(self.wrong(window) + late, "", "Put right what he did not mean (no need to ask him about that). If he does mean it, end the same way again")

    def speak(self, what, front, back):
        self.once = bool(what)
        return f"{front}{'; '.join(what)}. {back}" if what else ""

    # ---- what can be wrong ---------------------------------------------------
    def wrong(self, window, whole=False):
        """All of it at once, because it is said only once. whole: also what was left as it is."""
        out, odd, spoke = [], [], ""
        for f in self.put.values():
            if f.options and f.new and (o := self.other(f.new, f.options, f.old)):
                out.append(f"the goal says {o}, but {q(f.new)} is chosen" + f" in {q(f.name)}" * (f.role != "RadioButton"))
                spoke += f" {o}"
            else:
                odd.append(f)
        if whole and (left := self.untouched(window)):
            out.append(left[0])
            spoke += " " + " ".join(left[1])
        return [x for x in (*out, self.number(window), self.unasked(odd, spoke), self.wrong_row(window)) if x]

    def other(self, chosen, options, old=None):
        """The options that stand word for word in his request, if the chosen one does not."""
        there = set(self.said.split()) | set(re.findall(r"\w+", self.goal.casefold()))        # "Four Seasons" is "4 seasons" in said, and "O'Malley" one word
        hits = {t: o for o in options if o and (first := re.match(r"\W*(\w+)", o)) and first[1].casefold() in there and within(t := flat(o), self.said) and not set(t.split()) <= VAGUE | words.SMALL and len(t) > 1 and not (t.isdigit() and first[1].isalpha())}        # "Ten" can be ten o'clock
        if not hits:
            return ""
        said, mine, denied = self.said, flat(chosen), set()
        for t in hits:
            if (less := re.sub(rf"\b{DENIED.format('|from' if t == flat(old) else '')}{re.escape(t)}\b", " ", said)) != said:
                said = less
                denied.add(t)
        if mine not in denied and small.stems(mine) & self.all:
            return ""
        left = [t for t in hits if t != mine and within(t, said) and (t != flat(old) or not self.row) and not within(t, flat(self.row)) and not any(within(t, flat(x)) for x in self.used)]
        return " or ".join(q(hits[t]) for t in left[:3]) if left and not AROUND.search(said) else ""

    def untouched(self, window):
        """He names an option, and its group was left as it is: "on Monday now", and only the parking space was ticked."""
        if getattr(window, "old", False) or not any(f.role in proof.Form.CHOICES for f in self.put.values()):       # nobody knows how the rest of it is, or it is no form with choices
            return None
        mine, found = {x for f in self.put.values() for x in (f.name, f.new)}, None
        left = [(next((r.get("label") for r in g.values() if r.get("selected")), None), [r.get("label") for r in g.values()]) for g in groups(window)]
        left += [(r.get("value"), getattr(window, "options", {}).get(i) or ()) for i, r in window.rows.items() if r["role"] == "ComboBox" and r.get("label") not in mine]
        for chosen, options in left:
            if chosen and not mine & set(options) and (o := self.other(chosen, options)):
                found = f"the goal says {o}, but {q(chosen)} is still chosen", {flat(x) for x in options if q(x) in o}
                break
        if found and sum(bool(small.stems(flat(self.cell(r.get("label")))) & self.all) for r in window.rows.values() if r["role"] in ROWS) > 1:        # it may be meant for another of those rows, and that one may come next
            self.later, found = found, None
        return found

    def number(self, window):
        """He said a number that was put in nowhere, and another one was, which is neither in his words nor on the screen, and no sum of them."""
        if not ENGLISH & set(re.findall(r"[a-z]+", self.goal.casefold())):       # its number words are not known
            return ""
        said, used = numbers(GLUED.sub(" ", self.goal)), None
        for f in self.put.values():
            if not said or f.role in ("CheckBox", "RadioButton") or not re.search(r"\d", f.new) or len(f.new) > 40 or f.same():
                continue
            new = numbers(f.new) - said - numbers(f.old) - {0.0}
            digits = lambda x: re.sub(r"\D", "", x)
            if not new or digits(f.new).strip("0") in digits(self.said) and not self.short(f, said):        # "four eighty" is 4.80
                continue
            if used is None:
                used = numbers(" ".join([*self.used, *self.rows]))
                used |= {n for n in said if 1900 <= n < 2100 and n % 100 in used}        # "March 2027" is 03 and 27
            left = (said & numbers(re.sub(r"(?i)\bat \w+", " ", self.goal))) - used - {1.0}        # "at eight" is a time
            if not left or SUMS.search(self.said) or CLOCK.search(f.new) or WHEN.search(flat(f.name)) and WHEN.search(self.said):
                continue
            direct = [n for n in left if self.names(f, n)]
            if not direct:
                new -= numbers(self.screen(f))
            known = said if direct else said | numbers(f.old)       # "three friends come too" is one more than three, "three seats" is three
            if new and not any(x in {a + b, a - b, b - a, a * b} for x in new for a in said for b in known):
                return f"the goal says {' and '.join(f'{n:g}' for n in sorted(direct or left)[:3])}, but {q(f.new)} was put into {q(f.name)}"
        return ""

    def names(self, field, n):
        """"Three seats": he said this number right in front of what the field is called."""
        return n == int(n) and any(within(f"{int(n)} {w}", self.said) for w in flat(field.name).split())

    def short(self, field, said):
        """He said "thirty seats", and 3 or 300 was put into "Seats". Only as plainly as that: 2 can also be 2000 grams in kilos, 0.5 is 50 %, and a code can have a box for each digit."""
        if not re.fullmatch(r"[1-9]0*", field.new) or re.search(rf"(?<!\d){field.new[0]}(?!\d)", self.said):
            return False
        x, boxes = int(field.new), "".join(v for v in self.used if re.fullmatch(r"\d", v))
        split = any(x * n in said for n in said) or any(n > 9 and all(f"{n:.0f}".count(d) <= boxes.count(d) for d in f"{n:.0f}") for n in said)        # 30 seats in 10 rows are 3 in each
        return not split and any(n > 9 and n / x not in (1e3, 1e6) and self.names(field, n) for n in said)

    def screen(self, field):
        """All that the brain can have read this number in before it put it there, without the numbers of the controls."""
        text, asked = field.seen
        return "\n".join([text, self.talk] + [re.sub(r'(?m)"(?:id|window)": ?\d+|^\[\d+\]', "", t) for t in self.told[:asked]])

    def unasked(self, fields, more=""):
        """A field was changed that none of his words is about, while they account for all the others, and none of his words is left over that could be about it. more: words that are accounted for."""
        if WHOLE.search(self.said):
            return ""
        fields = [f for f in fields if f.role != "Edit" or re.fullmatch(r"\W*\d[\d.,]*\W*\w{0,3}", f.new)]
        fields = [f for f in fields if f.old not in (None, "") and not f.same() and str(f.new).strip("0.,")]        # sold out: none are left
        about = lambda f: small.stems(f"{flat(f.name)} {flat(f.new) if isinstance(f.new, str) else ''}")
        odd = [f for f in fields if not about(f) & self.all and not re.search(r"(?i)\b(?:agree|accept|terms|confirm|read)\b", f.name)]
        if not odd or not (more or any(about(f) & self.all for f in self.put.values())):
            return ""
        left = small.stems(self.said) - small.stems(" ".join(EMPTY)) - small.stems(flat(" ".join([more, self.row, *self.used, *(f.name for f in self.put.values())])))
        return "" if left else "nothing in the goal is about this: " + ", ".join(f.told() for f in odd[:3])

    @staticmethod
    def cell(label):
        """What a row is called: the first thing it says."""
        return re.split(r"[,;(|]", label or "", maxsplit=1)[0].strip()

    def wrong_row(self, window):
        """Another row goes by the name he said, and this one has not a word of his."""
        if not self.row or hasattr(window, "tap") or small.stems(flat(self.row)) & self.all or AROUND.search(self.said) or ABOUT.search(self.said) or small.PICKS.search(self.said):
            return ""
        gone, hits, there = {self.cell(x) for x in self.rows}, set(), set(self.said.split()) | set(re.findall(r"\w+", self.goal.casefold()))
        # Most names in a long list never occur in the request. Only split
        # and remember candidates, and still count duplicate labels once.
        for row in window.rows.values():
            if row["role"] not in ROWS:
                continue
            label = row.get("label") or ""
            if not (first := ROW_FIRST.match(label)) or first[1].casefold() not in there:
                continue
            c = self.cell(label)
            if c in gone:
                continue
            gone.add(c)
            whole = within(flat(c), self.said) and not set(flat(c).split()) <= VAGUE | words.SMALL
            if whole or re.match(r"[A-Z]\w+( [A-Z]\w+)+$", c) and re.search(rf"\b{c.split()[0]}\b", self.goal):       # "Tom" is Tom Becker
                hits.add(c)
                if len(hits) > 1:
                    return ""
        return f"the goal says {q(hits.pop())}, but the row {q(self.row)} is selected" if len(hits) == 1 else ""

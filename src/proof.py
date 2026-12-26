"""Did it work? A press can go nowhere without a word: something lies over the button, the form says no in red, a message box comes up, the page is not ready.

Here the window as it was right before a press is compared with the window after it. That is done by this program and costs no question to a
brain. What came up is passed on word for word; what it means is for the brain to say, and it can never approve anything.
"""
import re
import time
from urllib.parse import unquote, urlsplit

import effects
import knobs
import native
import words

# Words that say no, in what came up after a press. A wrong guess costs one more question, never a wrong step, so it may be generous.
WRONG = re.compile(r"\b(?:errors?|invalid|incorrect|wrong|fail(?:ed|ure|s)?|denied|expired|rejected|declined|unavailable|unable to|required|mandatory|missing|cannot|"
                   r"(?:can|could|did|does|do|is|was|were|has|have|must|may|should)(?:n[’']t| not)|not (?:yet |been )?(?:\w+ed|sent|found|possible|valid|a valid)|"
                   r"too (?:long|short|large|big|small|many|few|weak)|already (?:taken|exists?|in use|used|booked)|must (?:be|have|contain|match)|has to be|try again|(?:log|sign) in (?:again|to|first)|"
                   r"please (?:enter|select|choose|fill|check|provide|correct|add|pick|tick|specify|complete)|no longer|"
                   r"fehler\w*|ungültig\w*|erforderlich|fehlgeschlagen|bitte (?:geben|wählen|füllen)|pflichtfeld|obligatori[oa]s?|inválid[oa]s?|erreurs?|invalides?|obligatoires?|échoué\w*|"
                   r"errore|obbligatori[oa]|verplicht|ongeldig\w*|obrigatóri[oa])\b", re.I)
FINE = re.compile(r"\b(?:no|0|zero|without(?: any)?)\s+(?:\w+\s+)?(?:errors?|problems?|failures?|issues?)\b", re.I)
BUSY = re.compile(r"\W*(?:please wait|one moment|(?:loading|saving|sending|submitting|uploading|processing|working|verifying|checking|posting|updating|deleting|creating|connecting|publishing|"
                  r"signing in|placing)(?: (?!was|is|done)[\w']+){0,4})\s*(?:\.{2,3}|…)?\W*", re.I)
# Twice is not the same as once, even when the first press can be seen to have done something. Of all others that is only feared when nothing was seen.
COMMITS = re.compile(r"\b(?:save|add|create|send|submit|post|publish|book|order|pay|buy|confirm|register|sign up|upload|import|apply|insert|duplicate|delete|remove|invite|reply|share)\b", re.I)
# Pressing these a second time does no harm.
HARMLESS = re.compile(r"\b(?:more|next|previous|back|forward|open|show|view|expand|collapse|menu|refresh|reload|search|close|dismiss|cancel|play|pause|zoom)\b", re.I)
# What a button says before and after it was pressed, if that is another word altogether. "Follow" and "Following" need no list.
PAIRS = [[x.split("|") for x in p.split(" > ")] for p in (
    "play|wiedergabe|wiedergeben|abspielen|reproducir|lecture|lire|riproduci|reproduzir|afspelen > pause|pausieren|pausa|pausar|pauzeren", "show|einblenden|mostrar > hide|ausblenden|ocultar", "expand > collapse", "start > stop",
    "open > close", "more|mehr > less|weniger", "join > leave", "add > remove", "enter > exit", "send > sent", "connect > disconnect", "enable > disable")]
ACTS = {"click", "key", "set", "type", "menu", "point", "pick"}
ELSEWHERE = re.compile(r"\b(?:log|sign)[ _-]?in\b|\b(?:signin|login|captcha|40[134]|not found|error|expired)\b", re.I)       # an address or a page like that is never where he wanted to go
OPENS = ("Hyperlink", "ListItem", "TabItem", "TreeItem", "DataItem")        # these open something to read
flat = lambda t: " ".join(str(t or "").split()).casefold()
bare = lambda t: re.findall(r"[^\W\d_]+", flat(t))                    # its words, without numbers and signs
plain = lambda t: " ".join(re.findall(r"[^\W_]+", flat(t)))           # with the numbers
numbers = lambda t: [int(re.sub(r"\D", "", n)) for n in re.findall(r"\d+(?:[.,]\d{3})*", flat(t))]
within = lambda a, b: bool(plain(a)) and f" {plain(a)} " in f" {plain(b)} "        # whole words: "play" is not in "autoplay"
bad = lambda t: bool(WRONG.search(FINE.sub("", t)))


def around(text, typed):
    """What stands beside his own words there: in "Rome already exists" the no is not his."""
    for t in typed:
        text = text.replace(t, " ")
    return text


def turned_on(was, now):
    """Do these two names of one button say that it was pressed: "Play" and then "Pause"? True if it is on now, False if it is off, nothing if they say neither."""
    a, b = bare(was), bare(now)
    if len(b) > len(a) or bad(now) or ELSEWHERE.search(now) or BUSY.fullmatch(now):
        return None
    for off, on in PAIRS:
        for x, y, to in ((off, on, True), (on, off, False)):
            if (set(x) & set(a)) and (set(y) & set(b)) and set(b) - set(y) <= set(a) - set(x):
                return to
    done = lambda x, y: len(x) > 2 and (y == "un" + x or x[-1] == "y" and y == x[:-1] + "ied" or x[3:] and x[-1] == "e" and y == x + "d" or re.fullmatch(re.escape(x) + r"\w?ed", y) or y == x + "ing" and x in ("follow", "play"))
    new, gone = [x for x in b if x not in a], [x for x in a if x not in b]
    if len(new) == 1 and gone:
        return True if any(done(x, new[0]) for x in gone) else False if any(done(new[0], x) for x in gone) else None
    return None


def said(window):
    """Every label in the window, but not what stands in its boxes."""
    return [r.get("label") for r in getattr(window, "body", None) or window.rows.values() if r.get("label")] + list(getattr(window, "labels", ())) + [r["label"] for r in (getattr(window, "painted", None) or {}).values()]


def state(window):
    """What can change when something works. In a normal window, what was typed since it was read last is no change."""
    page = hasattr(window, "tap")
    return {i: (r.get("label"), r.get("selected"), r.get("enabled"), r.get("value") if page or r["role"] != "Edit" else None) for i, r in window.rows.items()}


def loud(window, text):
    """Does the page announce this text, as it does with a message that comes up?"""
    row = next((r for r in window.body if " ".join(r["label"].split()) == text), None)
    try:
        import page
        el, up = row and row["el"], page.client().ControlViewWalker
        for _ in range(3):
            if not el:
                return False
            if el.GetCurrentPropertyValue(30135) or el.GetCurrentPropertyValue(30101) in ("alert", "status", "alertdialog"):
                return True
            el = up.GetParentElement(el)
    except Exception:           # it went away meanwhile
        pass
    return False


class Form:
    """What stands in the boxes of a window while they are filled in. One choice can put others back: another course clears the day and the lunch, another country the town.
    That is noticed here before the button that saves is pressed, and not by a brain that only knows how the window was."""
    CHOICES, BOXES = {"ComboBox", "CheckBox", "RadioButton"}, {"ComboBox", "CheckBox", "RadioButton", "Edit", "Spinner", "Slider"}

    def __init__(self):
        self.at, self.stirred, self.told = None, False, set()       # which window; was something pressed since it was read
        self.clear()

    def clear(self):
        self.was, self.mine, self.chose, self.boxed, self.next, self.had = {}, {}, "", True, None, {}      # how it was, what was put in, the first choice, were it only boxes to tick, what is being put in now, what the changed fields said before

    @staticmethod
    def boxes(window):
        out, page, seen = {}, hasattr(window, "tap"), {}
        for i, r in window.rows.items():
            if r["role"] in Form.BOXES and not r.get("is_password") and not r.get("seen") and not re.search(r"\bRow \d+$", r.get("label") or ""):       # the cells of a table work things out
                name = r["role"], r.get("label")
                seen[name] = seen.get(name, -1) + 1
                out[i if page else (*name, seen[name])] = r
        return out

    def before(self, step, window, meant):
        """This step comes next. meant: role and name of its control as the brain saw it. Gives what speaks against it, or nothing."""
        do, page, self.next = step["do"], hasattr(window, "tap"), None
        if self.at != window.at["window_id"]:
            self.clear()
            self.at = window.at["window_id"]
        if getattr(window, "blind", False) or do == "scroll":
            return ""
        row = window.rows.get(step.get("id")) or {}
        role, name = meant or (row.get("role"), row.get("label"))
        fills = do == "set" and role in self.BOXES or do == "click" and role in ("CheckBox", "RadioButton")
        presses = do == "click" and role in ("Button", "SplitButton")
        if fills and not page and role == "Edit" and self.stirred and not self.chose:      # selecting a row has filled it in meanwhile. Asking this one box takes a hundredth of a whole reading
            try:
                if row.get("role") == role and not row.get("is_password") and (h := knobs.own(window, row, "edit")):
                    row["value"] = knobs.text_of(h)
            except ValueError:
                pass
        elif fills and role in self.CHOICES and (self.stirred and not self.was or role == "CheckBox" and self.chose) or presses and self.chose:
            (window.recent if page else window.read)()
            self.stirred = False
        if fills:
            now = self.boxes(window)
            hits = [k for k, r in now.items() if (r["role"], r.get("label")) == (role, name)]
            k = next((k for k in hits if now[k] is window.rows.get(step["id"])), hits[0] if len(hits) == 1 else None)
            if k is None:
                return self.clear() or ""
            row, value = now[k], step.get("value")
            self.next = k, role, name, True if role == "RadioButton" else not row.get("selected") if role == "CheckBox" else value if isinstance(value, str) and not step.get("add") else None
            if role == "Edit" and row.get("value") and flat(row["value"]) not in map(flat, self.mine.values()):
                self.had.setdefault(name, row["value"])
            if role in self.CHOICES and not self.was:
                self.was = {k: dict(r) for k, r in now.items()}
        elif presses:
            new = [x for x in self.changed(window) if x not in self.told] if self.chose and not re.match(r"\W*(?:cancel|close|dismiss|back|abbrechen)\b", name or "", re.I) else []       # those save nothing
            self.told |= set(new)
            if new:
                return (f"{(name or role)[:80]!r} was not pressed yet, because other things in the form changed by themselves after {self.chose[:80]!r} was set: {'; '.join(new[:8])}. "
                        "Put back what the goal does not ask to change, and then press it")
            self.was, self.mine, self.chose, self.boxed = {}, {}, "", True        # what it does to the form is its own business
        elif not (do == "click" and role in ("Edit", "Text")):
            self.clear()                                        # another row or tab, or something typed: nobody knows what that changes
        return ""

    def after(self, step):
        """It was done."""
        self.stirred = self.stirred or step["do"] not in ("set", "scroll")
        if self.next:
            k, role, name, value = self.next
            self.mine[k] = value
            self.chose = self.chose or (name or role if role in self.CHOICES else "")
            self.boxed = self.boxed and role not in ("ComboBox", "RadioButton")

    def changed(self, window):
        """What is not as it was, or as it was put in: in words, one line each."""
        out, on, off, now = [], [], [], self.boxes(window)
        q = lambda text: '"' + " ".join(str(text or "").split())[:80] + '"'

        def same(a, b):
            try:
                return flat(a) == flat(b) or float(a) == float(b)
            except (TypeError, ValueError):
                return False
        for k, had in self.was.items():
            r, want, name = now.get(k), self.mine.get(k), q(had.get("label"))
            if r is None or had["role"] == "Edit" and had.get("enabled") is False is r.get("enabled"):       # the second: a sum the form works out itself, nobody can put that back
                continue
            if had["role"] == "RadioButton":
                if r.get("selected") and not had.get("selected") and not want:
                    on.append(name)
                elif not r.get("selected") and (had.get("selected") or want):
                    off.append(name)
            elif had["role"] == "CheckBox":
                want = had.get("selected") if want is None else want
                if not self.boxed and None not in (want, r.get("selected")) and bool(r["selected"]) != bool(want):
                    out.append(f"{name} was {'on' if want else 'off'} and is {'off' if want else 'on'} now")           # a box that ticks others, such as "all of them", is there for that
            elif had.get("value") and k not in self.mine and not same(r.get("value"), had["value"]) or \
                    want and not same(r.get("value"), want) and (not r.get("value") or same(r["value"], had.get("value")) or same(had.get("value"), want)):
                out.append(f"{name} said {q(want or had['value'])} and says {q(r.get('value'))} now")
        if on:
            out.insert(0, f"{' and '.join(on)} is chosen now" + (f" instead of {' and '.join(off)}" if off else ""))
        return out

    def before_that(self):
        """What the fields said that were changed for this, in case the window does not take the new words: the old ones show how it wants them."""
        return "".join(f". Before, {k[:80]!r} said {v[:120]!r}" for k, v in self.had.items() if k)[:500]


def saves(step):
    """Is this the command that saves? A window can ignore its keys, and then everything looks as it should and nothing is on the disk."""
    if step["do"] == "key":
        return re.sub(r"\s", "", str(step.get("keys"))).casefold() in ("ctrl+s", "control+s")
    return step["do"] == "menu" and bool(re.match(r"(?i)\W*save\b(?! as\b)", str((step.get("path") or [""])[-1])))


class Press:
    """The last thing that was pressed, and the window right before it."""

    def __init__(self, step, name, window, steps=()):
        sets = [(s.get("id"), str(s.get("value", s.get("text")) or "")) for s in steps if s["do"] in ("set", "type")]
        page = hasattr(window, "tap")
        self.did = "chose" if step["do"] == "menu" else "pressed"
        self.step, self.name, self.typed = step, " ".join(name.split())[:60], [flat(t) for _, t in sets if len(flat(t)) > 2]
        self.window, self.was, self.words, self.place = window.at["window_id"], state(window), {flat(t) for t in said(window)}, self.spot(window)
        self.rows, self.url = window.rows if page else {i: dict(r, value=dict(sets).get(i, r.get("value"))) for i, r in window.rows.items()}, getattr(window, "url", "")
        self.body = getattr(window, "body", None)
        self.ocr, self.sure = getattr(window, "ocr", ""), False       # what its picture said; and did its picture change
        self.text = "\n".join([getattr(window, "text", "")] + [t for _, t in sets if not page])       # a normal window was not read again after it was filled in
        self.boxes, self.bad = [] if page else native.popups(self.window), {i for i, r in window.rows.items() if r.get("wrong")}
        self.ticks = {} if page or step["do"] != "menu" or step.get("id") is not None else knobs.ticks(self.window, step["path"])
        # A shortcut or a menu command often does its work without a trace, a button hardly ever.
        self.alone = step["do"] == "click" or step["do"] == "key" and bool(re.fullmatch(r"(?i)enter|return|space", step["keys"]))
        self.saves = saves(step)
        self.picks = step["do"] == "click" and window.rows[step["id"]]["role"] in OPENS
        self.known, self.right = {r["id"] for r in getattr(window, "body", ())}, False       # right: can what it did be seen, though not in the words of the check
        self.only = not any(s["do"] in ACTS for s in steps)      # is it all that was done for him so far
        self.told, self.last, self.idle, self.old, self.no, self.open, self.slow = set(), None, False, False, "", False, None      # open: nobody knows what came of it, so it is not pressed again

    def held(self, check):
        """Did this check hold before the press already?"""
        import pilot
        return not (isinstance(check, dict) and "changed" in check) and pilot.Window.holds(self, check)

    def listed(self, text):
        """Did this stand in a line of a list? That it is out of sight now does not say that it is gone."""
        def line(r):
            for _ in range(6):
                if not r or r["role"] in ("ListItem", "DataItem", "TreeItem"):
                    return bool(r)
                r = self.rows.get(r.get("parent_index"))
        return any(line(r) and flat(text) in flat(r.get("label")) + "\n" + flat(r.get("value")) for r in self.rows.values())

    def tick(self):
        """What the menu says about the command that was chosen there: has it got a tick now, and did another lose it to it, as with sizes of which one holds? Nothing if the press changed no tick."""
        now, name = self.ticks and knobs.ticks(self.window, self.step["path"]), self.ticks and knobs.flat(self.step["path"][-1])
        if not now or name not in now or now[name] == self.ticks.get(name):
            return None
        return now[name], now[name] and any(had and not now.get(x, True) for x, had in self.ticks.items())

    def turned(self, window):
        """Is the switch that was pressed the other way round now? Nothing if it cannot be seen, or is no switch."""
        had, now = self.rows.get(self.step.get("id")), self.now(self.step.get("id"), window)
        if not now or not had or had.get("seen"):
            return None
        if None not in (now.get("selected"), had.get("selected")):
            return now["selected"] != had["selected"]
        a, b = had.get("label") or "", now.get("label") or ""
        if self.picks:
            return None
        if bare(a) == bare(b) and numbers(a):       # a like can also be told by its number alone
            return numbers(a) != numbers(b)
        if HARMLESS.search(a) or COMMITS.search(a) or within("copy", a):       # "Saved" and "Copied" go back to "Save" and "Copy" by themselves, "Following" does not
            return None
        return False if flat(a) == flat(b) else True if turned_on(a, b) else None

    def now(self, id, window):
        """The control that had this number before the press, as it is now. Many sites draw a button anew once it was pressed, and in a normal window all numbers move
        when a row is added. Then it is the only one of its name, or the new one of its kind that stands in its place. Nothing if that is not certain."""
        had, row, page = self.rows.get(id), window.rows.get(id), hasattr(window, "tap")
        if not had or row and (page or (row["role"], row.get("label")) == (had["role"], had.get("label"))):
            return had and row
        name = lambda r: (r["role"], bare(r.get("label")), "" if bare(r.get("label")) else flat(r.get("label")))
        same = [r for r in window.rows.values() if name(r) == name(had)]
        if len(same) == 1 == sum(name(r) == name(had) for r in self.rows.values()):
            return same[0]
        f = lambda r: r.get("at") or (lambda f: (f["x"], f["y"], f["x"] + f["w"], f["y"] + f["h"]) if f else None)(r.get("frame"))
        box = f(had)
        there = [r for i, r in window.rows.items() if box and r["role"] == had["role"] and not (page and i in self.rows) and (name(r) == name(had) or flat(r.get("label")) not in self.words)
                 and (at := f(r)) and abs(at[0] - box[0]) < 12 and abs(at[1] + at[3] - box[1] - box[3]) < 12]
        return there[0] if len(there) == 1 else None

    def meant(self, check, window, goal=""):
        """A check that does not hold, or held already, can still be about something that did happen: it was only guessed in other words. True if what was pressed shows that itself:
        it says "Pause" now, its number went up, its link has led to its address, or it is a tab that was open already. Whatever else changed in the window proves nothing, and nothing
        stands in for a word or number he said himself: 60 is not 70 if he wanted 70."""
        if self.ticks:                      # "150%" has the tick now, and "100%" lost it
            x, tick = check if isinstance(check, str) else isinstance(check, dict) and check.get("shows"), self.tick()
            return bool(x and tick and tick[1]) and (within(x, self.step["path"][-1]) or within(self.step["path"][-1], x))
        had, now = self.rows.get(self.step.get("id")), self.now(self.step.get("id"), window)
        if self.step["do"] != "click" or not had or had.get("seen") or not isinstance(check, (str, dict)):
            return False
        check, a = dict(shows=check) if isinstance(check, str) else check, had.get("label") or ""
        b, url, title = now and now.get("label") or "", getattr(window, "url", ""), getattr(window, "title", "")
        said_so = set(plain(goal).split()) | set(words.numbers(goal))
        own = bool(now) and "selected" in check and self.now(check.get("id"), window) is now
        if self.stands(had, now, url, own and check["selected"]) and self.only and "gone" not in check and window.holds(check):
            return True                     # nothing had to change
        if (own and check["selected"] or "shows" in check and numbers(check["shows"]) and bare(check["shows"]) == bare(a)) and self.leads(had, url) and self.went(window):
            return True                     # "Inbox (3)" is open and says "Inbox (2)" by now
        if own and now.get("selected") is None:
            way = turned_on(a, b) if bare(a) != bare(b) else self.counted(a, b)
            return way is not None and way == bool(check["selected"])
        if now and "gone" in check:
            return within(check["gone"], a) and not within(check["gone"], b) and turned_on(a, b) is not None
        if "shows" in check:
            x = str(check["shows"])
            if now and within(x, b) and not within(x, a) and turned_on(a, b) is not None:
                return True
            if now and numbers(x) and bare(x) == bare(a) == bare(b):        # somebody else liked it at the same moment
                return self.counted(a, x) is not None and self.counted(a, x) == self.counted(a, b) and not {str(n) for n in numbers(x) if n not in numbers(b)} & said_so
            if self.picks and (within(x, a) or within(a, x)) and self.went(window):       # what he opened has the name it had in the list
                return within(x, title) and not within(x, self.place[1]) or any(r["role"] == "Text" and r["id"] not in self.known and within(x, r["label"]) for r in window.body)
            return len(plain(x)) > 5 and not re.search(r"\d", x) and not any(within(x, t) for t in self.words | {self.place[1], *self.typed}) and any(within(x, t) and not bad(t) for t in said(window) + [title])      # a dash or a dot is no difference
        if "address" in check and url:
            return self.led(str(check["address"]), had, url, window, said_so)
        return False

    @staticmethod
    def counted(a, b):
        """Two names that differ in one number: did it go up? Nothing if that is not all, or if the number can move without the press: a clock, a share of 100, a price."""
        x, y = numbers(a), numbers(b)
        if re.search(r"\d:\d|\d\s*(?:%|(?:s|secs?|seconds?|mins?|minutes?)\b)|[$€£¥₹]", f"{a} {b}", re.I) or COMMITS.search(a) or effects.effect(a) or within("bid", a):
            return None
        off = [n for n, m in zip(x, y) if n != m]
        return None if len(x) != len(y) or len(off) != 1 else next(m > n for n, m in zip(x, y) if n != m)

    def stands(self, had, now, url, own=False):
        """Is this the tab that is open, or the link to the page he is on? own: the check asks for just that. With a row of a list only that counts, because pressing one may have been meant to open it."""
        if had["role"] == "Hyperlink":
            return self.leads(had, url) and self.url == url and bool(set(bare(had.get("label"))) & set(bare(unquote(urlsplit(url).path))))
        return bool(had.get("selected") and now and now.get("selected")) and (had["role"] == "TabItem" or own and had["role"] in ("ListItem", "TreeItem", "RadioButton"))

    @staticmethod
    def leads(row, url):
        href = str(row.get("value") or "")
        return row["role"] == "Hyperlink" and href[-1:] != "#" and bool(href) and href.rstrip("/") == url.rstrip("/")

    def went(self, window):
        """Did the press lead to another page, and is that not one that sends him away?"""
        return bool(self.url) and window.url != self.url and not ELSEWHERE.search(unquote(window.url) + " " + window.title) and \
            not (len(window.body) < 25 and any(len(t) < 200 and (bad(t) or ELSEWHERE.search(t)) for t in self.new(window).values()))

    def led(self, want, had, url, window, said_so=()):
        """The address, when it is written another way than one would guess: "/notifications" is at "/i/notifications". The last word of the path has to be right."""
        if not self.picks or not self.went(window):
            return False
        want = urlsplit(want if "//" in want else "//" + want if re.match(r"[\w-]+(?:\.[\w-]+)+(?:/|$)", want) else want)
        got, parts = urlsplit(url), lambda *t: re.findall(r"[^\W_]+", unquote(" ".join(t)).casefold())
        path = parts(want.path, want.fragment)
        if (set(path) - set(parts(got.path, got.fragment)) - set(parts(had.get("label") or ""))) & set(said_so):       # he wanted cats, and this is dogs
            return False
        return bool(path) and (not want.netloc or ("." + got.netloc).endswith("." + want.netloc.removeprefix("www."))) and set(parts(want.query)) <= set(parts(got.query)) and \
            (path[-1] in parts(got.path, got.fragment) or self.leads(had, url) and path[-1] in parts(had.get("label") or ""))

    @staticmethod
    def spot(window):
        return getattr(window, "url", ""), getattr(window, "title", "")

    def new(self, window):
        seen = {}
        for t in said(window):
            if flat(t) not in self.words and flat(t):
                seen.setdefault(flat(t), " ".join(t.split()))
        return seen

    def busy(self, window):
        """Does it say itself that it is not done yet? After ten seconds of that nobody waits for it any more."""
        self.slow = self.slow or time.perf_counter()
        return time.perf_counter() - self.slow < 10 and any(BUSY.fullmatch(t) for t in self.new(window).values())

    def moved(self, window):
        """Is anything different since the press? A number alone counts once it stands still: a clock or a counter runs anyway."""
        if self.sure or not native.u.IsWindow(self.window):          # it closed, as many do when they are done
            return True
        now = self.spot(window), state(window), {flat(t) for t in said(window)}
        last, self.last = self.last, now
        if now == (self.place, self.was, self.words):
            return False
        plain = lambda x: re.sub(r"\d+", "", repr((x[0], sorted(x[1].items()), sorted(x[2]))))
        return now == last or plain(now) != plain((self.place, self.was, self.words))

    def complaint(self, window, how=""):
        """What came up after the press and reads like a no, word for word. Each is given once. With "few" only what is most likely an answer to the press,
        with "loud" only what the page itself reports as a message: for when no brain has a look at it before he hears it."""
        page, new, how = hasattr(window, "tap"), self.new(window), how or "loud" * self.picks
        out = [] if page else [native.message(h)[0] or "a window named " + native.title(h) for h in native.popups(self.window) if h not in self.boxes and (how != "few" or native.says(h))]
        if page and len(window.body) < 8 and any(k.endswith(" says") for k in new):
            out = [" ".join(t for t in new.values() if t not in ("OK", "Cancel") and not t.endswith(" says"))]      # a page's own message box: nothing else can be read behind it
        if not out and len(new) <= (3 if how == "few" else 14):         # a whole new page is news, not an answer to the press
            links = {flat(r.get("label")) for r in window.rows.values() if r["role"] == "Hyperlink"}        # "Why the launch failed" is something to read
            mine = lambda k: any(k in t or t in k and 2 * len(t) > len(k) and not bad(around(k, self.typed)) for t in self.typed)       # his own words, now shown as a post, can say "wrong" as well
            out = [t for k, t in new.items() if len(t) <= 240 and k not in links and bad(t) and not mine(k) and (how != "loud" or page and loud(window, t))]
            here = [r for i, r in window.rows.items() if r.get("wrong") and i not in self.bad]
            if not out and here and self.spot(window)[0] == self.place[0] and any(flat(r.get("value")) in self.typed for r in window.rows.values() if r["role"] == "Edit"):
                out = [f"{r.get('label') or 'a box'} is marked as not valid" for r in here]
        out = [t for t in out if flat(t) not in self.told][:2]
        self.told |= {flat(t) for t in out}
        self.no = " / ".join(out)[:300] or self.no
        return " / ".join(out)[:300]

    def seen(self, window):
        """The brain has read the window as it is now, so none of this is news to it."""
        self.told |= {flat(t) for t in self.new(window).values()}

    def again(self, step, row, window):
        """Is this the same press once more, before anybody knows what came of the first?"""
        if not self.open or window.at["window_id"] != self.window or any(bad(t) for t in self.new(window).values()):       # it says by now that it did not work
            return False
        if step["do"] == "key":
            at = window.cursor() if hasattr(window, "cursor") else None
            return bool(re.fullmatch(r"(?i)enter|return|space", step["keys"])) and (self.step["do"] == "key" or bool(at) and at["id"] == self.step.get("id"))
        return step["do"] == "click" == self.step["do"] and row["role"] not in ("Hyperlink", "TabItem", "ListItem", "MenuItem", "Edit", "Text", "ComboBox") and \
            " ".join((row.get("label") or "").split())[:60] == self.name and (self.idle or bool(COMMITS.search(self.name))) and not HARMLESS.search(self.name)

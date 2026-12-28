"""Steps for a control that is not on the screen yet: click "Create", set "New name" "Lisbon".

The brain knows what most dialogs say before they open. With names instead of numbers it writes the steps in one right behind the step that opens it,
and need not be asked again. When such a step is due, this looks for the control and gives the step its number. From there on it is a step like any other:
whether he has to be asked is told by what the control itself says at that moment, never by what the brain called it.

Nothing is pressed unless exactly one control has that name, and that one was not there before: the "Save" behind a dialog is not the "Save" in it.
"""
import difflib
import functools
import re
import time
import unicodedata

import effects
import knobs
import pilot
import small

OPENS = {"click", "menu", "key", "point"}            # after one of these something new can come up
FILLED = {"Edit", "ComboBox", "Spinner", "Slider", "Document"}
SILENT = {"Text", "TitleBar", "Window", "Pane", "Group", "Custom", "Image", "ScrollBar", "Thumb", "Separator", "Edit", "ComboBox", "Spinner", "Document"}      # nobody means one of these with a press by name
WAIT, CALM, WRONG = 2.0, .3, .3         # seconds: for it to come up; that a page has to stand still; after which a dialog is not the one that was expected


SIGNS = {**dict.fromkeys(map(ord, "\u2018\u2019\u201b\u02bc\u00b4`"), "'"), **dict.fromkeys(map(ord, "\u201c\u201d\u201e\u201f"), '"'), **dict.fromkeys([*range(0x2010, 0x2016), 0x2212], "-"),
         **dict.fromkeys([0xad, 0x200b, 0x200e, 0x200f, *range(0x202a, 0x202f), *range(0x2060, 0x206a), 0xfeff])}           # the last ones cannot be seen: where a word may break, which way it is read
ICON = re.compile("[\ue000-\uf8ff\U000f0000-\U0010fffd]")           # a picture out of a font, written into the name of its button
ASKED = re.compile(r"\s*[(\[](?:required|optional|pflichtfeld|erforderlich|obligatoire|requis|facultatif|optionnel|obligatorio|requerido|opcional|obrigat\u00f3rio|obbligatorio|facoltativo|verplicht|optioneel|\u5fc5\u586b|\u9009\u586b|\u5fc5\u9808|\u4efb\u610f|\ud544\uc218|\uc120\ud0dd)[)\]]$")
LETTER = re.compile(r"\s*\([^\W\d_]\)$")


def flat(name):
    """A name as it is compared. A dialog writes "File &name:" for what everybody calls File name."""
    return plain(str(name or ""))


@functools.lru_cache(20000)             # a window of 5000 controls is gone through many times while something is awaited
def plain(name):
    text = unicodedata.normalize("NFKC", name.translate(SIGNS))
    text = knobs.flat(ICON.sub(" ", text).strip() or text).replace("i\u0307", "i").rstrip(" :*")            # the small form of a Turkish capital is an i with one more dot
    return re.sub(r"^\*\s*(?=\w)", "", text)


def less(name):
    """The same name without what a program hangs on it: the shortcut, the letter to press with Alt, "(required)". Only one of two names is ever read this way, so "Plan (A)" is not "Plan (B)"."""
    return shorter(str(name or ""))


@functools.lru_cache(20000)
def shorter(name):
    one = flat(re.sub(r"\s*[(\uff08]&\w[)\uff09]", "", name))
    return {x for x in (one, knobs.bare(one).rstrip(" :*"), ASKED.sub("", one).rstrip(" :*")) if x}


def same(said, name, loose=False):
    """Do both mean one control? Loose is for when nothing has the name to the letter."""
    a, b = flat(said), flat(name)
    if a == b or not (loose and a and b):
        return a == b
    turkish = lambda x: flat(str(x).replace("I", "\u0131").replace("\u0130", "i"))
    return a in less(name) or b in less(said) or "\u0131" in a + b and turkish(said) == turkish(name)          # KAYIT is Kay\u0131t in capitals


def bare(name):
    """Does it only answer a question, without a word about what happens then? For that one the question has to be read first."""
    return any(effects.vague(x) == "no" or effects.PLAIN_YES.fullmatch(x) or effects.agrees(x) for n in {flat(name), *less(name)} for x in (n, LETTER.sub("", n)))


def dialogs(tree, whole=False):
    """The windows inside a normal window: for every control in one, which one that is, as (its title, the how many-th with that title). whole: all that it is in, from the outside in."""
    out, open_, count = {}, [], {}
    for n, line in enumerate(tree.split("\n")):
        deep = len(line) - len(line.lstrip())
        while open_ and open_[-1][0] >= deep:
            open_.pop()
        if n and (m := re.match(r'\s*- (?:\[(\d+)\] )?Window\b(?: "(.*?)"(?= \[|\s*$))?', line)):
            title = m[2] or ""
            count[title] = count.get(title, 0) + 1
            open_.append((deep, (title, count[title])))
        if open_ and (m := re.match(r"\s*- \[(\d+)\] ", line)):
            out[int(m[1])] = [x for _, x in open_] if whole else open_[-1][1]
    return out


def fresh(then, rows, window):
    """The controls of the dialogs that have come since, and which dialog each is in. What stood in one that is gone may be the same one with another title:
    "Plan.txt" turns into "Plan.txt *" with the first letter typed."""
    had, now = dialogs(then), dialogs(window.tree)
    says = lambda r: (r["role"], flat(r.get("label")))
    gone = {says(rows[i]) for i, box in had.items() if i in rows and box not in now.values()}
    return {i: box for i, box in now.items() if box not in had.values() and not (i in window.rows and says(window.rows[i]) in gone)}


def middle(row):
    a, f = row.get("at") or (), row.get("frame")
    return ((a[0] + a[2]) / 2, (a[1] + a[3]) / 2) if len(a) == 4 else (f["x"] + f["w"] / 2, f["y"] + f["h"] / 2) if f else None


class Names:
    """What the brain was told of a window, and how far it has got there since by names alone."""

    def __init__(self, window, ran):
        self.at, self.rows, self.tree, self.url = window.at["window_id"], window.rows, getattr(window, "tree", ""), getattr(window, "url", "")
        self.body = getattr(window, "body", ())
        self.ran, self.inside = ran, set()                  # how many steps had run by then; the dialogs in which something was filled in by its name

    def opened(self, steps):
        """Has anything run since then that can bring something up?"""
        return any(s["do"] in OPENS for s in steps[self.ran:])

    def mixed(self, window, meant, step):
        """Has a dialog come up that has one more control of this role and name? Then nobody knows which of them the number from before belongs to.
        One found by its name was in that dialog, and still has to be: the window can have been read again since."""
        same = lambda rows: {i for i, r in rows.items() if (r["role"], r.get("label")) == tuple(meant)}
        came = same(window.rows) & set(fresh(self.tree, self.rows, window)) if window.at["window_id"] == self.at and same(self.rows) else ()
        return bool(came) and not ("called" in step and step["id"] in came)

    def find(self, me, step, window):
        """The step with the number of the one control that has its name, and what that control is: role and name."""
        said, page, new = str(step["name"]), hasattr(window, "tap"), self.opened(me.steps)
        if window.at["window_id"] != self.at or window.blind or not flat(said) or any(s["do"] not in pilot.ACTIONS for s in me.steps[self.ran:]):         # another page, or who knows what
            raise pilot.Unseen(f"{said!r} cannot be found by its name here")
        if not (me.steps and "called" in me.steps[-1]):
            self.inside.clear()
        begun, since, last = time.perf_counter(), 0.0, None
        while True:
            me.check()
            (window.steady if page else window.read)()
            look = lambda loose: self.on_page(step, window, new, me.steps, loose) if page else self.in_window(step, window, new, loose)
            box, hits, why = look(False)
            if len(hits) > 1 and not me.steps and not why:
                # Ambiguous on the first view. A newly opened dialog still gets its usual second look.
                me.check()
                raise small.Which.control(step)
            if not hits:                        # nothing has it to the letter
                box, hits, more = look(True)
                why = why or more
            now, state = time.perf_counter(), (box, hits, getattr(window, "url", ""))
            if state != last or page and window.coming():
                last, since = state, now
            still, one = now - since, len(hits) == 1 and window.rows[hits[0]].get("enabled") is not False       # "Create" may only wake up once there is a name
            if one and (not new or box and box in self.inside or still > CALM * page):
                break
            if not new or now - begun > WAIT or still > WRONG * (1 + page) and (box or len(hits) > 1):
                if one:
                    raise pilot.Unseen(f"the page is still coming up, so {said!r} was not pressed")
                break
            time.sleep(.04)
        if len(hits) != 1:
            raise pilot.Unseen(why or (f"{len(hits)} controls are called {said!r}, so none of them was used" if hits else f"nothing called {said!r} {'came up' if new else 'was here'}{self.near(step, window, box)}"))
        if new and bare(said) and (not box or box not in self.inside):
            raise pilot.Unseen(f"{said!r} answers something that you have not read yet, so it was not pressed")
        row = window.rows[hits[0]]
        if new and step["do"] == "click" and (row["role"] == "CheckBox" or row["role"] == "Button" and row.get("selected") is not None):
            raise pilot.Unseen(f"{said!r} is a switch, and you have not seen yet whether it is on, so it was not pressed. Use set with \"on\" or \"off\"")
        (self.inside.discard if row["role"] == "Button" else self.inside.add)(box)         # after a button the next dialog can have the same title
        return dict({k: v for k, v in step.items() if k != "name"}, id=hits[0], called=said), (row["role"], row.get("label"))

    def near(self, step, window, box):
        """What comes closest, for the brain to choose from: with a dialog open, only what is in it."""
        came = fresh(self.tree, self.rows, window) if box and not hasattr(window, "tap") else window.rows
        tabs, want, names = {t["id"] for t in getattr(window, "tabs", None) or ()}, flat(step["name"]), {}
        for i in came:
            if i in window.rows and i not in tabs and self.can(step, r := window.rows[i], window.rows.get(r.get("parent_index"))) and r.get("enabled") is not False and (name := flat(r.get("label"))) and name != want:
                names.setdefault(name[:80], " ".join(str(r["label"]).split())[:60])
        whole = lambda a, b: bool(re.search(rf"(?<!\w){re.escape(a)}(?!\w)", b))
        hits = [n for n in names if len(n) < len(want) + 30 and whole(want, n) or len(n) > 1 and whole(n, want)]
        hits = list(dict.fromkeys(hits[:2] + difflib.get_close_matches(want, names, 3, .6)))[:3]
        return ", but there is " + ", ".join(repr(names[n]) for n in hits) if hits else ""

    @staticmethod
    def fits(step, row, above=None, loose=False):
        """Can this control be the one?"""
        return same(step["name"], row.get("label"), loose) and Names.can(step, row, above)

    @staticmethod
    def can(step, row, above=None):
        """Is it of a kind that this step can be for? above: what it is a part of. The cross of a title bar and the arrow of a drop-down are never meant."""
        sets = step["do"] == "set"
        return not row.get("seen") and (row["role"] in FILLED or row["role"] == "CheckBox" and str(step.get("value")).casefold() in small.ON | small.OFF if sets else row["role"] not in SILENT and (above or {}).get("role") not in ("TitleBar", "ComboBox", "Spinner"))

    def in_window(self, step, window, new, loose=False):
        """In a normal window: (the dialog it is in, the numbers of all that fit, what to say if there is none)."""
        rows = window.rows
        hits = [i for i, r in rows.items() if self.fits(step, r, rows.get(r.get("parent_index")), loose)]
        outer = {rows[i].get("parent_index") for i in hits} & set(hits)         # the box to type in is a part of its drop-down and has the same name
        hits = [i for i in hits if (rows[i].get("parent_index") not in outer if window.options.get(rows[i].get("parent_index")) else i not in outer or window.options.get(i))]
        came = fresh(self.tree, self.rows, window)
        if new and came:                        # the window behind it cannot be used until it is closed
            hits = [i for i in hits if i in came]
            return came[hits[0]] if hits else next(reversed(came.values())), hits, ""
        known = any(self.fits(step, r, None, loose) for r in self.rows.values())
        if loose and not new:                   # one that came by itself since then is not the one he saw
            had = {(r["role"], r.get("label")) for r in self.rows.values()}
            hits = [i for i in hits if (rows[i]["role"], rows[i].get("label")) in had]
        return None, hits if known != new else [], self.old(step) if known and new else ""

    def on_page(self, step, window, new, steps, loose=False):
        """The same on a page. There a number belongs to one control for good, and a dialog is only another part of the page."""
        tabs = {t["id"] for t in window.tabs}
        hits, had = ([i for i, r in rows.items() if i not in tabs and self.fits(step, r, None, loose)] for rows in (window.rows, self.rows))
        if not new:
            return None, hits if set(hits) <= set(had) else [], ""
        came = [i for i in hits if i not in self.rows]
        if len(came) != 1:
            return None, came, self.old(step) if had else ""
        text, dialog = window.around(came[0])
        near = lambda a, b: bool(a and b) and abs(a[0] - b[0]) + abs(a[1] - b[1]) < 9
        if had and not dialog:
            return None, [], self.old(step)
        if not dialog and window.url.partition("#")[0] != self.url.partition("#")[0]:
            return None, [], "that led to another page, which you have not seen yet"
        if not dialog and any(not near(middle(self.rows[i]), middle(window.rows[i])) for i in {s.get("id") for s in steps[self.ran:] if s["do"] == "click"} & set(self.rows) & set(window.rows)):
            return None, [], f"the page moved, so {str(step['name'])!r} may only have come into view"
        if any(near(middle(self.rows[i]), middle(window.rows[came[0]])) for i in had):      # the same button, drawn anew
            return None, [], self.old(step)
        return next((x for x in text.split("\n") if x.strip()), "a dialog") if dialog else None, came, ""

    @staticmethod
    def old(step):
        return f"{str(step['name'])!r} was there before and nothing new of that name came up. If that one is meant, use its number"

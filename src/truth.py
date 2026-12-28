"""Is it what he asked for: all of it, and no more?

A brain can say that it did two things when it did one, choose Friday when he said Monday, or call a text saved after a shortcut that this program does not know.
Here his words are held against the names in the window, and against what was really pressed and can be read back. That is done in code and asks nobody.

    extra()   this step changes something that he did not speak of, although what he did speak of is right beside it
    gap()     he spoke of more than was done, and what can be said about that
    shown()   the window itself shows that what he asked for is done

When something does not fit, the brain is asked once more, with that one sentence, and never he. If it says the same again, he is told what was done, not what it says.
A wrong guess costs one more question to the brain, so the rules only speak up when his words and a name in the window meet. They know English; in other languages they find nothing.
"""
from functools import lru_cache
import re

import native
import privacy
import proof
import tongue
import words

TICKS = {"CheckBox", "RadioButton"}
BOXES = TICKS | {"ComboBox", "Spinner", "Slider"}
# Words that stand in many names and in many requests, so meeting in one of them means nothing.
PLAIN = set("turn switch set put make change leave keep save show hide off out new name add enable disable use always when if not only and but all more less text item option choose select open close file every each".split()) | words.SMALL | words.FILLER
OFF = re.compile(r"(?i)\b(?:un(?:tick|check|select|mark)|de(?:select|activate)|disable|off|without|no|not|\w+n['\u2019]t|hide|stop|remove|clear|never)\b")
# With one of these in it nobody can tell from the names alone which ones he means.
MANY = re.compile(r"(?i)\b(?:(?<!after )(?<!at )all|every\w*|each|both|any\w*|rest|others?|everything|remaining|same|none|only|fewer|less than|more than|at least)\b")
AS_IS = re.compile(r"(?i)\b(?:leave|keep)\s+([^,.;]+?)\s+(on|off|ticked|unticked|checked|unchecked|alone|unchanged|untouched|as (?:it|they|he|she) (?:is|are|was|were)|as is|the way (?:it|they) (?:is|are))\b")
MOVES = r"(?i)\b(?:mov|put|bring|drag|push|plac|shift|belong)\w*\b[^,.;]*\b(?:to|at) the (?:very )?"
FIRST = re.compile(MOVES + r"(?:top|front|start|beginning)\b|\b(?:be|go|goes|come|comes|play|stand|move|put)\b[^,.;]*\bfirst\s*(?=$|[,.;!]|and\b)")
LAST = re.compile(MOVES + r"(?:bottom|end|back)\b|\b(?:be|go|goes|come|comes|play|stand|move|put)\b[^,.;]*\blast\s*(?=$|[,.;!]|and\b)")
SAVE = re.compile(r"(?i)\bsav(?:e|ed|ing)\b")
RECKONED = re.compile(r"(?i)\b(?:half|quarter|dozen|couple|double|twice|more|less|fewer|plus|minus|earlier|later|longer|shorter|another|extra|today|tomorrow|tonight|yesterday|next|week\w*|month\w*|until|till)\b")       # a number that has to be worked out
CELL = re.compile(r"\b((?:Row|Zeile|Fila|Ligne|Linha|Riga) \d+)(?:,\D*)?$")            # a table made of cells: which row he means stands in the cells beside it
SELECTS = re.compile(r"(?i)select\b")        # the box in front of a line in a list only picks it out
SWITCH = re.compile(r"(?i)\b(?:un)?(?:tick|check|mark|select|turn|switch|enable|disable|set|put)\w*\b")
NEXT = re.compile(r"(?i)[,;]?\s+(?:and|then)\s+(?:(?:then|also|please)\s+)*(?=(?:save|export|print|send|turn|switch|show|hide|close|open|add|remove|delete|move|rename|copy|pick|choose|select|(?:un)?(?:tick|check|mark)|set|make|change|put|start|stop|pin|filter|sort)\b)")
MENU = re.compile(r"(?i)\b(?:open|show|look)\b.*\bmenu\b")
# These parts of a request are only the way to the thing, and what he has open already needs no step.
WAY = re.compile(r"(?i)\W*(?:(?:please|now|just|first)\s+)*(?:go|open|find|look|scroll|see|switch to|bring up|take me)\b")
ACT = re.compile(r"(?i)\b(?:save|export|print|send|close|copy|delete|remove|rename|add|move|stop|start|pin|filter|sort)\b")
# Done twice is worse than not all of it done, so after one of these the brain is not sent back to the window.
ONCE = re.compile(r"(?i)^(?:pressed|chose) (?!.*\bsave\b).*\b(?:add|create|send|submit|post|publish|book|order|pay|buy|confirm|register|sign up|upload|import|insert|duplicate|delete|remove|invite|reply|share)\b")
# "Tick lunch. No, the parking space": nobody can tell from the names what still holds
TAKEN_BACK = re.compile(r"(?i)\bno(?:pe)?\s*,|\bno,? (?:i|not|the|that|this|it)\b|\b(?:wait|sorry|actually|i meant?)\b")
CLOCK = re.compile(r"(?i)\d\s*[ap]\.?m\b|\bo['\u2019]?clock\b")
# "without breakfast and cot" is one clause, "the bins are out and the windows aren't clean" is two
CLAUSES = re.compile(r"(?i)[,.;!?]\s+|[.!?]$|\b(?:then|but)\b|\band\b(?=[^,.;]*\b(?:(?:un)?(?:tick|check|mark)|select|turn|switch|enable|disable|show|hide|set|put|with|without|is|are|was|\w+n['\u2019]t)\b)")
quoted = lambda names: " and ".join(f'"{" ".join(str(n).split())[:60]}"' for n in names)


@lru_cache(512)
def roots(text):
    """The words of a text without their endings, so that "beeping" is "beep" and "bins" is "bin". Numbers as digits."""
    out = []
    for w in re.findall(r"\d+(?:[.,]\d+)?|[^\W\d_]+", re.sub(r"['\u2019](?:s|t|re|ll|d|m)?\b", "", str(text or "").casefold())):
        w = words.DIGITS.get(w, w)
        out.append(re.sub(r"(?<=\w\w\w)(?:ing|ed|es|e|s)$", "", w) if not w[0].isdigit() else w.replace(",", "."))
    return tuple(out)


def counted(goal):
    """The numbers he said, "twenty five" as 25. Not "one", which is mostly the word for a thing."""
    return [n.replace(",", ".") for n in re.findall(r"\d+(?:[.,]\d+)?", goal)] + [w for w in words.numbers(re.sub(r"(?i)\d+(?:[.,]\d+)?|\bone\b|-", " ", goal)) if w.isdigit()]


@lru_cache(512)
def core(text):
    return tuple(w for w in roots(text) if w not in _PLAIN)


_PLAIN = {r for w in PLAIN for r in (w, *roots(w))}


def clause(goal, name):
    """The part of his sentence that this name stands in."""
    want = set(core(name))
    return max(CLAUSES.split(goal), key=lambda part: len(want & set(roots(part))))


def spoken(goal, name, others=()):
    """Does he speak of just this one? All words of its name, or all but the first, which is often the verb: "The bins are out" and "Take out the bins". Not if that fits another one as well."""
    said, own = set(roots(goal)), core(name)
    tail = core(" ".join(str(name).split()[1:]))
    if own and set(own) <= said:
        return True
    return bool(tail) and set(tail) <= said and not any(set(tail) & set(core(o)) for o in others if o != name)


def wants(goal, name):
    """On or off? Taken from the part of his sentence that speaks of it. What the name says itself does not count: "Disable animations" is ticked to disable them."""
    return not {w.casefold() for w in OFF.findall(clause(goal, name))} - set(re.findall(r"[\w'\u2019]+", name.casefold()))


@lru_cache(64)
def spared(goal):
    """What he wants left as it is, and how it is, if he says that: "leave the grammar check on"."""
    out, rest = [], AS_IS.sub(" ", goal)
    for what, how in AS_IS.findall(goal):
        how = how.casefold()
        own = set(core(what)) - set(core(rest))
        if own:
            out.append((own, True if how in ("on", "ticked", "checked") else False if how in ("off", "unticked", "unchecked") else None))
    return out


def left_alone(goal, name, now):
    """Would pressing this change what he wants left as it is? now: is it on? None if nobody knows."""
    return any(own & set(core(name)) and (how is None or now is None or how == now) for own, how in spared(goal))


def ticks(window):
    """The boxes, choices and switches that can be read: name, kind, on."""
    return [(r.get("label"), r["role"], bool(r["selected"])) for r in window.rows.values()
            if r.get("label") and r.get("selected") is not None and r["role"] in TICKS | {"Button"} and r.get("enabled") is not False and not CELL.search(r["label"])]


def number(text):
    m = re.fullmatch(r"\s*(\d+(?:[.,]\d+)?)\s*", str(text or ""))
    return m and float(m[1].replace(",", "."))


def extra(goal, step, row, window):
    """What speaks against this step, for the brain, or nothing."""
    name, role, said = row.get("label") or "", row.get("role"), set(roots(goal))
    if step["do"] == "menu" and step["path"] and left_alone(goal, str(step["path"][-1]), None):
        return f"the user wants {quoted(step['path'][-1:])} left as it is"
    if not name or MANY.search(goal) or CELL.search(name):
        return ""
    if step["do"] == "click" and role in TICKS:
        if left_alone(goal, name, row.get("selected")):
            return f"the user wants {quoted([name])} left as it is"
        if set(core(name)) & said:
            return ""
        others = [n for n, kind, on in ticks(window) if n != name and spoken(goal, n)]
        beside = [n for n, kind, on in ticks(window) if kind == role and n in others]
        if role == "RadioButton" and beside:
            return f"the user says {quoted(beside)}, not {quoted([name])}"
        return f"the user did not speak of {quoted([name])}, only of {quoted(others)}" if others and role == "CheckBox" else ""
    value, had = step.get("value"), row.get("value")
    if step["do"] != "set" or type(value) not in (str, int, float):
        return ""
    if role == "ComboBox":
        options = [o for o in window.options.get(step.get("id"), ()) if spoken(goal, o)] if hasattr(window, "options") else []
        return f"the user says {quoted(options)}, not {quoted([value])}" if options and not set(core(value)) & said else ""
    if role in ("Edit", "Spinner") and not RECKONED.search(goal) and None not in (number(value), number(had)) and number(value) != number(had) and not set(core(name)) & said and number(value) not in [number(w) for w in (*said, *counted(goal))] \
            and any(spoken(goal, n) for n in [n for n, *_ in ticks(window)] + sum(getattr(window, "options", {}).values(), [])):
        return f"the user did not speak of {quoted([name])}, and not of {value}"
    return ""


def missing(goal, window, before, touched):
    """The boxes and choices he speaks of that were missed. before: the window at the start. touched: the names that were pressed.
    What was right at the start and is not now was put back by the program, as a form does once it is saved."""
    if TAKEN_BACK.search(goal):
        return []
    there, was = ticks(window), {(n, role): on for n, role, on in ticks(before)}
    if MANY.search(goal):        # "both" alone says little, but he may have named the two boxes exactly
        pair = re.fullmatch(r"(?:please )?(turn (?:on|off)|enable|disable|(?:un)?tick|(?:un)?check) both (.+?) and (.+)", goal.casefold().strip(" .!"))
        if not pair:
            return []
        there = [(n, role, on) for n, role, on in there if role == "CheckBox" and n.casefold() in pair.groups()[1:]]
        if len(there) != 2 or there[0][0].casefold() == there[1][0].casefold():
            return []
        want = not OFF.search(pair[1])       # "turn off both spelling and check grammar": check is part of the name
        # Both names and the requested state are explicit. A click may have turned a correct box the wrong way.
        return [(n, on) for n, _, on in there if not SELECTS.match(n) and on != want]
    names = [n for n, *_ in there]
    meant = lambda n, role: spoken(goal, n, names) if role != "Button" else len(own := set(core(n))) > 1 and own <= set(roots(goal))       # pages are full of buttons that stay down, such as "Like this video"
    chosen = any(role == "RadioButton" and n in touched and spoken(goal, n) for n, role, on in there)       # "from Monday to Friday" speaks of both
    return [(n, on) for n, role, on in there if n not in touched and not SELECTS.match(n) and was.get((n, role), on) == on != (role == "RadioButton" or wants(goal, n))
            and not (chosen and role == "RadioButton") and meant(n, role) and not left_alone(goal, n, None)]


def place(goal, window, before):
    """He wants something first or last in its list. Gives its name, where it stands now, of how many, and whether that is right. Nothing if he said no such thing, or if the list is another one by now."""
    first, last = FIRST.search(goal), LAST.search(goal)
    if bool(first) == bool(last) or not before:
        return None
    rows = [r for r in window.rows.values() if r["role"] in ("ListItem", "DataItem") and r.get("label") and not CELL.search(r["label"])]
    names = [r["label"] for r in rows]
    was = [r.get("label") for r in before.rows.values() if r["role"] in ("ListItem", "DataItem")]
    hits = [r for r in rows if spoken(goal, r["label"], names) and core(r["label"])]
    if len(hits) != 1 or sorted(names) != sorted(map(str, was)) or len({r.get("parent_index") for r in rows}) > 1:
        return None
    at = names.index(hits[0]["label"]) + 1
    return hits[0]["label"], at, len(names), at == (1 if first else len(names))


def unsaved(goal, press, window):
    """He wants it saved, and the last thing for that was a shortcut after which nothing at all is different."""
    return bool(press and SAVE.search(goal) and press.step["do"] == "key" and re.fullmatch(r"(?i)ctrl\s*\+\s*s", press.step["keys"].strip()) and press.window == window.at["window_id"] and not press.moved(window))


# ---- what was done, in words -----------------------------------------------
def done(step, row, opened=False):
    """One step for did(). Nothing for one that only selects or looks."""
    label = str((row or {}).get("label") or step.get("target") or "")
    name, do = " ".join(label.split())[:60], step["do"]
    if do == "menu":
        return ("opened " if opened else "chose ") + " > ".join(map(str, step["path"]))[:80]
    if do == "set":
        value = str(step["value"]) if type(step["value"]) in (str, int, float) else "\n"
        return f"set {name} to {value}" if name and 0 < len(value) < 31 and "\n" not in value and not (row or {}).get("is_password") and not privacy.BOX.search(label) else f"filled in {name}" if value else f"emptied {name}"
    if do == "click" and row:
        on = row.get("selected")
        return None if row["role"] in ("ListItem", "DataItem", "TreeItem", "TabItem", "Edit", "Text") else f"chose {name}" if row["role"] == "RadioButton" else f"turned {name} {'off' if on else 'on'}" if on is not None else f"pressed {name}"
    return f"pressed {step['keys']}" if do == "key" else f"pressed {name}" if do == "point" else None


def did(steps):
    """"I set Nights to 4 and pressed Save booking"."""
    steps = [s for i, s in enumerate(steps) if s and s not in steps[:i]]
    steps = steps[:3] + [f"{len(steps) - 3} more things"] if len(steps) > 4 else steps
    return "I " + (", ".join(steps[:-1]) + " and " + steps[-1] if len(steps) > 1 else steps[0]) if steps else ""


SAVE_LAST = re.compile(r"(?i)save(?: it| the changes)?[.!]?")


def last_fill(part, sets, rows):
    last = re.split(r"[,;]\s*(?=set )", part.casefold().strip(" .!"))[-1]
    if (fill := re.fullmatch(r"set (?:the )?(.+?) to (.+)", last)) and fill[2] not in ("empty", "blank", "nothing", "empty string", "an empty string") and not any(last in str(s.get("value")).casefold() for s in sets):
        return fill, [(i, r) for i, r in rows.items() if r["role"] in ("Edit", "ComboBox") and (r.get("label") or "").casefold() == fill[1]]
    return None, []


def refresh_choice(goal, steps, window, press):
    """A page can reset a choice while Save is highlighted. Read only that box, before dispatch."""
    parts = NEXT.split(goal)
    if len(parts) < 2 or not SAVE_LAST.fullmatch(parts[-1].strip()):
        return
    fill, fields = last_fill(parts[-2], steps, press.rows)
    if len(fields) != 1:
        return
    i, box = fields[0]
    row = window.rows.get(i)
    if (box["role"] == "ComboBox" and not box.get("is_password") and box.get("enabled") is not False
            and row and row.get("web") and not row.get("is_password") and row["role"] == box["role"] and row.get("label") == box.get("label")
            and any(str(o).casefold() == fill[2] for o in box.get("options") or ())):
        live = window.value_of(row)
        if live:
            box["value"] = live


def field_gap(goal, job, out, *, choice_only=False):
    """After filling in several fields, also with a tick or a choice between them, check the last one requested before suggesting Save.
    If Save was already pressed, use the snapshot from just before it. A form can clear itself on saving."""
    parts = NEXT.split(goal)
    if len(parts) < 2:
        return None
    save = SAVE_LAST.fullmatch(parts[-1].strip())
    press, roles = job.pressed, getattr(job, "deed_roles", ())
    pressed = (save and job.steps[-1]["do"] == "click" and press and press.name.casefold() == "save"
               and len(roles) == len(job.deeds) == len(job.steps) and roles[-1] in ("Button", "SplitButton", "MenuItem", "Hyperlink")
               and str(job.deeds[-1]).startswith("pressed "))
    sets = job.steps[:-1] if pressed else job.steps
    if not pressed and (choice_only or len(sets) < 2):
        return None
    # "Send a copy" can be a tick. A button can stay down too, so the words alone never suffice.
    mixed = any(s["do"] == "click" for s in sets)
    if mixed and (len(roles) != len(job.steps) or len(job.deeds) != len(job.steps) or not set(roles[:len(sets)]) <= BOXES | {"Edit"}):
        return None
    for i, step in enumerate(sets):
        if step["do"] == "set" and not SAVE.search(str(step.get("value"))):
            continue
        if step["do"] != "click" or roles[i] not in TICKS or not str(job.deeds[i]).startswith(("turned ", "chose ")):
            return None
    if out and not pressed and not (mixed and save):
        return None
    rows = press.rows if pressed else job.window.rows
    fill, fields = last_fill(parts[-2 if save else -1], sets, rows)
    if fill:
        if len(fields) == 1 and fields[0][1]["role"] == "ComboBox":
            # Only a known option of this box. A list read after Save may belong to a new form.
            i, box = fields[0]
            options = box.get("options") or (() if pressed else getattr(job.window, "options", {}).get(i, ()))
            choices = {str(o).casefold() for o in options}
            if pressed and fill[2] in choices and box.get("enabled") is not False and not box.get("is_password"):
                # A receipt can also be for the old choice. Never press Save again to correct it.
                chosen = str(box.get("value") or "").casefold()
                if chosen and chosen in choices and chosen != fill[2]:
                    return "", f"I pressed Save with a different choice for {box['label']}.", False
            if box.get("selected") or fill[2] not in choices:
                fields = []
        if choice_only or len(sets) < 2:
            return None
        # A tick or a radio choice can have the same label as the field.
        written = {s.get("id") for s in sets if s["do"] == "set"}
        if len(fields) == 1 and fields[0][0] not in written and (r := fields[0][1]).get("value") == "" and r.get("enabled") is not False and not r.get("is_password"):
            if pressed:
                return "", f"I pressed Save while {r['label']} was still empty.", False
            return "" if out else f"the user asked to set {quoted([r['label']])} too, but it is empty. If something is missing, do it now. If not, end the same way again", f"{r['label']} is still empty.", False
    if save and not pressed and any(r["role"] == "Button" and (r.get("label") or "").casefold() == "save" and r.get("enabled") is not False and r.get("selected") is None for r in rows.values()):
        return "" if out else "the user asked to save, but Save was not pressed. If it still needs saving, do that now. If not, end the same way again", "I did not press Save.", False
    return None


def gap(goal, job):
    """The brain says that it is done. What of his request has nothing to show for it? Or nothing.
    Gives the sentence for the brain ("" if it must not go on, because something went out already), the one for him if it says the same again ("" if its own words count then),
    and whether the window can still show otherwise in a moment."""
    deeds, window, press = [d for d in job.deeds if d], job.window, job.pressed
    if not deeds or not window:
        return None
    english = tongue.code == "en"
    so_far = lambda deeds: did([d for d in deeds if not d.startswith("opened ")]) + ". " if english and any(not d.startswith("opened ") for d in deeds) else ""
    if job.led and deeds[-1].startswith("opened ") and job.steps[-1]["do"] == "menu" and not MENU.search(goal):
        return ("the last menu step only opened a menu, and nothing in it was chosen yet. If the goal needs a command from it, choose that one now with its whole path",
                so_far(deeds) + tongue.say(f"I only opened {deeds[-1][7:]}, and chose nothing in it."), False)
    if unsaved(goal, press, window) and not any(s.press is press and s.state == "yes" and s.how == "the file" for s in getattr(job, "saves", {}).values()):      # it stands in the file, also when the window shows nothing of it
        return (f"nothing in the window changed after {press.name}, so nobody knows whether this program saves with that. If there is a button or a menu command that saves, use it. If not, end the same way again",
                so_far(deeds[:-1]) + tongue.say(f"I pressed {press.name}, but nothing in the window changed, so I cannot tell whether it worked."), True)
    if not english:
        return None
    before, out = job.looked.get(window.at["window_id"]), bool(job.waited) or any(map(ONCE.search, deeds))
    if before and (at := place(goal, window, before)) and not at[3]:
        return "" if out else f"{quoted(at[:1])} is number {at[1]} of {at[2]} in its list now, and the user wants it {'first' if FIRST.search(goal) else 'last'}. Go on until it is there", f"{so_far(deeds)}{at[0]} is number {at[1]} of {at[2]} now.", True
    if before and (SWITCH.search(goal) or BOXES & set(job.touched.values())) and (left := missing(goal, window, before, job.touched)):
        if any(n in job.touched for n, _ in left):
            state = " and ".join(f"{n} is {'on' if on else 'off'}" for n, on in left)
            return ("" if out else f"the user asked for both boxes to be {'off' if left[0][1] else 'on'}, but {state}. Check the boxes and correct the ones that are wrong",
                    f"{state}.", True)
        return ("" if out else f"the user speaks of {quoted(n for n, _ in left)} too, and nothing was done with that: it is {'on' if left[0][1] else 'off'}. If it should be different, change it now. If not, end the same way again",
                so_far(deeds) + "I did nothing with " + " and ".join(f"{n}, which is {'on' if on else 'off'}" for n, on in left) + ".", True)
    if not job.before and len(job.steps) > 1 and not TAKEN_BACK.search(goal) and (gap_in_fields := field_gap(goal, job, out)):
        return gap_in_fields
    chosen = [d for d in deeds if not d.startswith("opened ")]         # what cannot be taken back is not questioned: nobody wants a mail to go out twice
    if not job.before and not out and not (press and proof.COMMITS.search(press.name)) and not TAKEN_BACK.search(goal) and len(chosen) == 1 == len(job.steps) - (len(deeds) - len(chosen)) and native.u.IsWindow(press.window if press else window.at["window_id"]):
        parts, has = NEXT.split(goal), set(roots(chosen[0])) | set(roots("save") if re.search(r"(?i)ctrl\s*\+\s*s\b", chosen[0]) else ())
        open_ = [p.strip(" .!?") for i, p in enumerate(parts) if not (set(core(p)) & has if core(p) else not (verb := ACT.search(p)) or set(roots(verb[0])) & has) and not (i < len(parts) - 1 and WAY.match(p))]
        if 0 < len(open_) < len(parts):
            return (f"all that was done is this: {did(chosen)}. That says nothing about {quoted(open_)}. If something is missing, do it now. If not, end the same way again", f"{did(chosen)}. That is all I did.", False)
        used = " ".join([chosen[0], *(str(v) for s in job.steps for k, v in s.items() if k not in ("ms", "id"))])
        if not RECKONED.search(goal) and not CLOCK.search(goal) and (numbers := [n for n in dict.fromkeys(counted(goal)) if n not in {*roots(used), *counted(used)}]):        # "three of them" can also be how it was meant, so if the brain is sure, that counts
            return f"all that was done is this: {did(chosen)}. The user said {' and '.join(numbers)} too, and no step used that. If something is missing, do it now. If not, end the same way again", "", False
    return None


def agrees(goal, name, on):
    """Does he speak of this switch, and is it now as he wants it?"""
    return tongue.code == "en" and bool(core(name)) and set(core(name)) <= set(roots(goal)) and wants(goal, name) == on


def shown(goal, job):
    """The window itself says that all he asked for is so: every menu command was a switch and has the tick he wants, or the one row stands first or last."""
    parts = [part for p in NEXT.split(AS_IS.sub(" ", goal)) for part in CLAUSES.split(p) if part and core(part)]
    if turned := job.switches.turned():
        return len(turned) == len(parts) == sum(bool(d) and not d.startswith("opened ") for d in job.deeds) and all(agrees(goal, k[-1], on) for k, on in turned.items())
    before = job.looked.get(job.window.at["window_id"]) if job.window else None
    return tongue.code == "en" and len(parts) == 1 and bool(before and (at := place(goal, job.window, before)) and at[3] and (was := place(goal, before, before)) and not was[3])

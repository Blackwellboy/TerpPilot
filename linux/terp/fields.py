"""Checked progress in a fixed set of native controls in one window.

Only exact, distinct readbacks earn time. Keep digits in labels. A request to
fill text fields cannot click, and a checklist cannot submit or navigate.
"""
from __future__ import annotations

import re

from .core import Row, Screen, Unsure, flat, visible
from .when import SMALL, TENS, number

# The length limit is also the number of edits one Undo can hold.
MIN_FIELDS, MAX_FIELDS = 8, 60
UNITS = "|".join(word for word, n in SMALL.items() if 0 < n < 10)
COUNT = rf"[0-9]{{1,3}}|{'|'.join(SMALL)}|(?:{'|'.join(TENS)})(?:[ -](?:{UNITS}))?"
REQUEST = re.compile(r"(?:(?:please|can you|could you|would you)\s+)*(?:fill(?: in| out)?|(?P<update>update|set|edit)) "
                     r"(?:(?P<which>all(?: the| these)?|every|the following|these|the) )?"
                     rf"(?:(?P<count>{COUNT}) )?(?P<empty>empty |blank )?(?:text |form )?fields?\b"
                     r"(?: (?:on|in) (?:this|the) (?:window|form))?", re.I)
SOURCE = re.compile(r"(?:(?:with|using|from) (?:the )?(?:supplied|provided|given) (?:values|data|information))?[.?!]?", re.I)
LIMIT = re.compile(r"\b(?:except|only|unless|until|skip|leave|avoid|before|after|don['’]t|do not|then|submit|save|click|send|stop|wait|if|"
                   r"within|for|by|at most|up to|seconds?|secs?|minutes?|mins?|hours?|steps?|turns?|and|but|or)\b", re.I)
CHANGED = "the fields or their contents changed, so I left the rest alone"


def _request(line: str) -> re.Match | None:
    """Only a direct multi-assignment makes a general update a form goal."""
    m = REQUEST.match(line)
    return m if m and (not m["update"] or line.count("=") >= 2) else None


def explicit(goal: str, s: Screen) -> bool:
    """A large count or an assignment list must not fall back to unguarded edits."""
    m = _request(goal.strip())
    if not m:
        return False
    if m["count"] and (number(m["count"].lower().replace("-", " ")) or 0) >= MIN_FIELDS:
        return True
    if not (m["count"] or m["which"] or "=" in goal):
        return False
    return goal.count("=") >= 2 or sum(r.kind == "field" for r in getattr(s, "rows", ())) >= MIN_FIELDS


def assignments(tail: str, fields: dict[int, tuple], *, subset=False) -> dict[int, str] | None:
    """Match the whole list before the first write. Never case-fold a value."""
    prefix = re.match(r"(?:(?:with|using|from|to)\b\s*:?|:)\s*", tail, re.I)
    if not prefix:
        return None
    pairs = re.split(r"[,;]\s*|\r?\n", tail[prefix.end():])
    labels = {flat(label or hint).casefold(): key for key, (_, label, hint) in fields.items()}
    if len(labels) != len(fields) or (not subset and len(pairs) != len(fields)):
        return None
    values = {}
    for pair in pairs:
        name, _, value = pair.partition("=")
        key = labels.get(flat(name).casefold())
        value = value.strip()
        if (key is None or key in values or not value or len(value) > 512 or visible(value) != value
                or re.search(r'[=\r\n"]', value) or LIMIT.search(value)):
            return None
        values[key] = value
    return values


def target(s: Screen) -> tuple:
    return s.key, s.pid, s.bundle, s.title


def identities(s: Screen, shell) -> dict[int, tuple] | None:
    if s.partial or s.is_browser or s.url or s.dialog or not s.pid or not s.bundle:
        return None
    found = {}
    for row in s.rows:
        if row.web or row.secret or row.kind in ("tab", "area"):
            return None
        if row.kind != "field":
            continue
        if not row.enabled or not (row.label or row.hint).strip() or shell(s, row):
            return None
        ref = s.field_ref(row)
        if ref is None or row.id in found:
            return None
        found[row.id] = (ref, row.label, row.hint)
    return found


class AssignmentProof:
    """Read-only proof for a named update outside the blank-form workflow.
    This never grants additional turns or writes to a control."""
    def __init__(self, s, controls, values, shell):
        self.window, self.controls = target(s), controls
        self.values, self.shell = values, shell

    @classmethod
    def start(cls, goal, s, shell):
        line = goal.strip()
        m = _request(line)
        if not m or not m["update"] or not hasattr(s, "field_ref") or not hasattr(s, "field_text"):
            return None
        controls = identities(s, shell)
        if not controls or len(controls) > MAX_FIELDS or len({f[0] for f in controls.values()}) != len(controls):
            return None
        subset = not (m["which"] or "").lower().startswith(("all", "every"))
        values = assignments(line[m.end():].strip(), controls, subset=subset)
        if not values or (m["count"] and number(m["count"].lower().replace("-", " ")) != len(values)):
            return None
        if m["empty"] and any(r.value for r in s.rows if r.id in values):
            return None
        return cls(s, controls, values, shell)

    def check(self, s: Screen) -> None:
        if target(s) != self.window or identities(s, self.shell) != self.controls:
            raise Unsure(CHANGED)
        if any(r.value != self.values[r.id] for r in s.rows if r.id in self.values):
            raise Unsure("I couldn't verify every requested field")

    def verify(self, s: Screen, check) -> None:
        self.check(s)
        for r in s.rows:
            check()
            if r.id in self.values and s.field_text(r) != self.values[r.id]:
                raise Unsure("I couldn't verify every requested field")


class Form:
    def __init__(self, s: Screen, fields: dict[int, tuple], shell, values: dict[int, str]):
        self.window = target(s)
        self.fields, self.shell = fields, shell
        self.values = values
        self.written: dict[int, str] = {}
        self.tried: set[int] = set()

    @classmethod
    def start(cls, goal, s, shell):
        line = goal.strip()
        request = _request(line)
        if not request or not all(hasattr(s, name) for name in ("field_ref", "field_text", "set_field")):
            return None
        tail = line[request.end():].strip()
        count, which = request["count"], (request["which"] or "").lower()
        named = "=" in tail
        if not named and (not SOURCE.fullmatch(tail) or which in ("these", "the following", "the") or not (which or count)):
            return None
        fields = identities(s, shell)
        minimum = 2 if named else MIN_FIELDS
        if not fields or not minimum <= len(fields) <= MAX_FIELDS:
            return None
        if count and number(count.lower().replace("-", " ")) != len(fields):
            return None
        if len({f[0] for f in fields.values()}) != len(fields) or any(r.value for r in s.rows if r.id in fields):
            return None
        values = assignments(tail, fields) if named else {}
        return cls(s, fields, shell, values) if values is not None else None

    def check(self, s: Screen) -> None:
        if target(s) != self.window or identities(s, self.shell) != self.fields:
            raise Unsure(CHANGED)
        for r in s.rows:
            if r.id in self.fields and r.value != self.written.get(r.id, ""):
                raise Unsure(CHANGED)

    def before(self, s: Screen, row: Row, value: str) -> None:
        if row.id not in self.fields or row.id in self.tried:
            raise Unsure("I would have to write outside the remaining empty fields")
        if not value.strip() or len(value) > 512 or "\n" in value or "\r" in value:
            raise Unsure("I need a short single line for each field")
        if s.field_text(row) != "":
            raise Unsure(CHANGED)
        self.tried.add(row.id)

    def confirm(self, s: Screen, row: Row, value: str, actual: str | None) -> None:
        if actual != value or s.field_ref(row) != self.fields[row.id][0]:
            raise Unsure("the field did not show the text I wrote")
        self.written[row.id] = value

    def same_field(self, s: Screen, row: Row) -> bool:
        return (target(s) == self.window and row.kind == "field" and row.enabled and not row.secret and not row.web
                and not self.shell(s, row) and (s.field_ref(row), row.label, row.hint) == self.fields.get(row.id))

    def prompt(self) -> str:
        left = [str(i) for i in self.fields if i not in self.written]
        return ("\nUse set only for the remaining empty fields. Do not submit or leave the form. "
                + ("Remaining IDs: " + ", ".join(left) + "." if left else "Every field was read back. End with done and a check."))


# This is an instruction from the owner, never a number found on the screen.
_LIST = re.compile(r"(?:(?:please|can you|could you|would you) )*"
                   r"(?:(?:check|tick) all(?: the)?|(?P<keep>keep (?:checking|ticking) the next unchecked (?:item|box) until all)) "
                   rf"(?P<count>{COUNT}) (?:(?:items|boxes) (?:on|in) (?:this|the) checklist|"
                   r"check ?boxes(?: (?:on|in) (?:this|the) (?:checklist|window))?)"
                   r"(?(keep) are (?:checked|ticked))[.?!]?", re.I)
LIST_CHANGED = "the checklist or its selections changed, so I left the rest alone"


def checklist_count(goal: str) -> int | None:
    match = _LIST.fullmatch(flat(goal))
    if match:
        return number(match["count"].lower().replace("-", " ")) or 0
    return None


class Checklist:
    """One fixed set of native boxes. A checked box earns time only once,
    after a readback of the entire list. Existing selections cost no clicks."""
    def __init__(self, s: Screen, boxes: dict, checked: set[int]):
        self.window = target(s)
        self.boxes = boxes
        self.checked = checked
        self.initial = len(checked)

    @staticmethod
    def snapshot(s: Screen):
        if (s.partial or s.is_browser or s.url or s.dialog or not s.pid or not s.bundle
                or not callable(getattr(s, "row_identity", None))):
            return None
        boxes, checked, refs = {}, set(), set()
        for row in s.rows:
            if row.web or row.secret or row.kind in ("tab", "area"):
                return None
            if row.kind != "checkbox":
                continue
            ref = s.row_identity(row.id)
            if (ref is None or ref in refs or row.id in boxes or (not row.enabled and row.selected is not True)
                    or not (row.label or row.hint).strip() or not isinstance(row.selected, bool)):
                return None
            refs.add(ref)
            boxes[row.id] = ref, row.label, row.hint
            if row.selected:
                checked.add(row.id)
        return boxes, checked

    @classmethod
    def start(cls, s: Screen, count: int, shell):
        if 1 <= count <= MAX_FIELDS and not shell(s):
            current = cls.snapshot(s)
            if current and len(current[0]) == count:
                return cls(s, *current)
        return None

    def check(self, s: Screen, pressed: int | None = None) -> bool:
        current = self.snapshot(s)
        if target(s) != self.window or not current or current[0] != self.boxes:
            raise Unsure(LIST_CHANGED)
        now = current[1]
        if pressed is not None and now == self.checked:
            return False  # wait briefly for the check mark, never click again
        if now != (self.checked if pressed is None else self.checked | {pressed}):
            raise Unsure(LIST_CHANGED)
        self.checked = now
        return True

    def remaining(self, i: int | None) -> bool:
        return i in self.boxes and i not in self.checked

    @property
    def progress(self):
        return len(self.checked) - self.initial

    def prompt(self):
        left = [i for i in self.boxes if self.remaining(i)]
        return (f"\nChecklist: {len(self.checked)} of {len(self.boxes)} checked. "
                f"Click only unchecked boxes by id: {left}. Then look. Never toggle a checked item.")

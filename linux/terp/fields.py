"""Extra planning turns for a fixed set of empty fields in one native window.

Only exact, distinct readbacks earn time. Labels retain digits, since "Row 1"
and "Row 2" can be different people. No click, submission or navigation here.
"""
from __future__ import annotations

import re

from .core import Row, Screen, Unsure, flat, visible
from .when import SMALL, TENS, number

# The length limit is also the number of edits one Undo can hold.
MIN_FIELDS, MAX_FIELDS = 8, 60
UNITS = "|".join(word for word, n in SMALL.items() if 0 < n < 10)
COUNT = rf"[0-9]{{1,3}}|{'|'.join(SMALL)}|(?:{'|'.join(TENS)})(?:[ -](?:{UNITS}))?"
REQUEST = re.compile(r"(?:(?:please|can you|could you|would you)\s+)*fill(?: in| out)? "
                     r"(?:(?P<which>all(?: the| these)?|every|the following|these) )?"
                     rf"(?:(?P<count>{COUNT}) )?(?:empty |blank )?(?:text )?fields?\b"
                     r"(?: (?:on|in) (?:this|the) (?:window|form))?", re.I)
SOURCE = re.compile(r"(?:(?:with|using|from) (?:the )?(?:supplied|provided|given) (?:values|data|information))?[.?!]?", re.I)
LIMIT = re.compile(r"\b(?:except|only|unless|until|skip|leave|avoid|before|after|don['’]t|do not|then|submit|save|click|send|stop|wait|if|"
                   r"within|for|by|at most|up to|seconds?|secs?|minutes?|mins?|hours?|steps?|turns?|and|but|or)\b", re.I)
CHANGED = "the fields or their contents changed, so I left the rest alone"


def explicit(goal: str, s: Screen) -> bool:
    """A large count or an assignment list must not fall back to unguarded edits."""
    m = REQUEST.match(goal.strip())
    if not m:
        return False
    if m["count"] and (number(m["count"].lower().replace("-", " ")) or 0) >= MIN_FIELDS:
        return True
    if not (m["count"] or m["which"] or "=" in goal):
        return False
    return goal.count("=") >= MIN_FIELDS or sum(r.kind == "field" for r in getattr(s, "rows", ())) >= MIN_FIELDS


def assignments(tail: str, fields: dict[int, tuple]) -> dict[int, str] | None:
    """Match the whole list before the first write. Never case-fold a value."""
    prefix = re.match(r"(?:(?:with|using|from)\b\s*:?|:)\s*", tail, re.I)
    if not prefix:
        return None
    pairs = re.split(r"[,;]\s*|\r?\n", tail[prefix.end():])
    labels = {flat(label or hint).casefold(): key for key, (_, label, hint) in fields.items()}
    if len(labels) != len(fields) or len(pairs) != len(fields):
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
        request = REQUEST.match(line)
        if not request or not all(hasattr(s, name) for name in ("field_ref", "field_text", "set_field")):
            return None
        tail = line[request.end():].strip()
        count, which = request["count"], (request["which"] or "").lower()
        named = "=" in tail
        if not named and (not SOURCE.fullmatch(tail) or which in ("these", "the following") or not (which or count)):
            return None
        fields = identities(s, shell)
        if not fields or not MIN_FIELDS <= len(fields) <= MAX_FIELDS:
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

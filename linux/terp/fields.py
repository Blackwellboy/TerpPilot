"""Checked progress in a fixed set of native controls in one window.

Only exact, distinct readbacks earn time. Keep digits in labels. A request to
fill text fields cannot click, and a checklist cannot submit or navigate.
"""
from __future__ import annotations

import re
import unicodedata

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


_NUMBER_EDIT = re.compile(
    r"(?:please )?(?:set|change|adjust|update|put|make|turn) (?:the |my )?(.{1,120}?) (?:(?:to|at) )?([+-]?\d+(?:[.,]\d+)?)(?: ?%| percent)?[.!]?"
    r"(?:,? (?:but )?(?:do not|don['’]t) change (?:the )?(.{1,120}))?", re.I)


def number_field(goal: str) -> tuple[str, str, str] | None:
    """One direct numeric edit. Keep qualifiers, digits, accents and units in the name."""
    if len(goal) > 320 or "\n" in goal:
        return None
    line = flat(goal)
    # A list of assignments has its own per-field value checks. Its last
    # number is not the requested value for the entire form.
    if "=" in line and _request(line):
        return None
    if re.match(r"(?:the |my )?volume\b", line, re.I):
        line = "set " + line
    if put := re.fullmatch(r"(?:please )?put ([+-]?\d+(?:[.,]\d+)?)%? (?:in|into) (?:the )?(.{1,120}?)(?: field)?[.!]?", line, re.I):
        return put[2], "", put[1].replace(",", ".")
    match = _NUMBER_EDIT.fullmatch(line)
    # A numeric suffix can be part of text ("set title to Volume 40")
    # or of a phone number in a second clause ("the phone is +49 555").
    if match and re.search(r"\bto |[,;] [^,;]+\bis \+?\d[\d -]*$", match[1], re.I):
        return None
    return (match[1], (match[3] or "").rstrip(".!"), match[2].replace(",", ".")) if match else None


def numeric_edits(goal: str) -> list[tuple[str, str]]:
    """Keep each amount with its own field in an explicit list of edits."""
    if len(goal) > 320 or "\n" in goal or "=" in goal:
        return []
    parts = re.split(r" and (?:then )?", flat(goal), flags=re.I)
    if len(parts) < 2:
        return []
    edits = []
    for part in parts:
        if edits and not re.match(r"(?:set|change|adjust|update|make) ", part, re.I):
            part = "set " + part
        match = re.fullmatch(r"(?:please )?(?:set|change|adjust|update|make) (?:the |my )?(.+?) to ([+-]?\d+(?:[.,]\d+)?)(?: ?%| percent)?[.!]?", part, re.I)
        if not match or " to " in match[1].lower():
            return []
        edits.append((match[1], match[2].replace(",", ".")))
    return edits


def matches_edits(s: Screen, chosen: Row | None, edits: list[tuple[str, str]], value: str) -> bool:
    targets = {}
    for name, amount in edits:
        hits = _number_matches(s, (name, ""), "")
        if len(hits) != 1 or hits[0] in targets:
            return False
        targets[hits[0]] = amount
    return chosen is not None and targets.get(chosen.id) == value.strip().removesuffix("%").strip().replace(",", ".")


def matches_number(s: Screen, chosen: Row | None, request: tuple[str, str, str], reply: str, value: str) -> bool:
    """A clarification narrows the original field. Neither a value nor a row index names it."""
    return (chosen is not None and value.strip().removesuffix("%").strip().replace(",", ".") == request[2]
            and _number_matches(s, request[:2], reply) == [chosen.id])


def _number_matches(s: Screen, request: tuple[str, str], reply: str) -> list[int]:
    if s.partial:
        return []

    def words(text):
        return " " + unicodedata.normalize("NFC", flat(text).casefold()) + " "

    name, excluded = request
    wanted = words(name)
    answer = words(reply.rstrip(".!")) if reply else ""
    matches = []
    for row in s.rows:
        if row.enabled and not row.secret and (row.holds_text or row.kind == "slider"):
            label = words(row.label or row.hint)
            if wanted in label and (not answer or answer in label) and not (excluded and words(excluded) in label):
                matches.append(row.id)
    return matches


def _request(line: str) -> re.Match | None:
    """Only a direct multi-assignment makes a general update a form goal."""
    m = REQUEST.match(line)
    return m if m and (not m["update"] or line.count("=") >= 2) else None


def _shared(m: re.Match) -> str | None:
    """An explicit count with one literal, distinct from 'the supplied values'."""
    if not m["count"] or not (m["which"] or "").lower().startswith("all"):
        return None
    value = re.fullmatch(r"with ([\w-]{1,512})[.?!]?", m.string[m.end():].strip(), re.I)
    if value and not LIMIT.search(value[1]):
        return value[1]
    return None


def explicit(goal: str, s: Screen) -> bool:
    """A large count or an assignment list must not fall back to unguarded edits."""
    m = _request(goal.strip())
    if not m:
        return False
    if _shared(m) or m["count"] and (number(m["count"].lower().replace("-", " ")) or 0) >= MIN_FIELDS:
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


def identities(s: Screen, shell, *, areas=False) -> dict[int, tuple] | None:
    if s.partial or s.is_browser or s.url or s.dialog or not s.pid or not s.bundle:
        return None
    found = {}
    for row in s.rows:
        if row.web or row.secret or row.kind == "tab" or (row.kind == "area" and not areas):
            return None
        if row.kind not in ("field", "area"):
            continue
        if not row.enabled or not (row.label or row.hint).strip() or shell(s, row):
            return None
        ref = s.field_ref(row)
        if ref is None or row.id in found:
            return None
        found[row.id] = (ref, row.label, row.hint)
    return found


QUOTED = re.compile(r"""["“][^"”]*["”]|(?<!\w)['‘][^'’]*['’](?!\w)""")


def _edit_request(goal: str) -> str:
    return re.sub(r",? please$", "", flat(goal).rstrip(" .!?"), flags=re.I).rstrip()


def insert_once(goal: str) -> bool:
    """Count the instruction, never a word inside quoted content."""
    line = QUOTED.sub("text", _edit_request(goal))
    verb = re.search(r"\b(?:append|add|insert|type|write|paste)\b", line, re.I)
    # Before a destination the count must follow some text. In "append
    # once to Caption 1 twice", the first word is the value instead.
    return bool(verb and re.search(r"\bonce$|(?<=\S )once (?:to|into|in|on|at)\b", line[verb.end():], re.I))


def insertion_text(text: str, *, single: bool, typing=False, keys=False) -> str:
    """Match native dispatch without folding intentional spaces or paragraphs."""
    if single:
        text = re.sub(r"[ \t]*[\r\n]\s*", " ", text)
    if keys:
        text = text.replace("\t", " ")
    return text if typing and not keys else text.replace("\r\n", "\n").replace("\r", "\n")


class AppendCounts:
    """Bind an explicit count to its named control. A second write needs
    the first one's exact readback, including the original text."""
    def __init__(self, value, counts):
        self.value, self.left = value, counts
        self.bound = self.again = None
        self.pending = False

    @classmethod
    def start(cls, goal):
        # Keep quoted spaces, counts and conjunctions out of the grammar.
        literals = iter(QUOTED.findall(goal))
        line = _edit_request(QUOTED.sub('""', goal))
        parts = re.split(r",? and ", line, maxsplit=2, flags=re.I)
        if len(parts) > 2:
            return None
        # Only the second clause may omit the verb and literal. Each count
        # belongs to its own destination, before or after the label. "Each"
        # and other group requests keep the per-control insertion guard.
        clause = re.compile(
            r'(?:(?:please )?(?:append|add) (?P<text>[\w-]+|"") )?'
            r"(?:(?P<before>once|twice) )?(?:in)?to (?P<label>(?!(?:each|all|every)\b)[\w-]+(?: \d+)?)"
            r"(?: (?P<after>once|twice))?", re.I)
        value, counts = None, {}
        for part in parts:
            m = clause.fullmatch(part)
            if not m or bool(m["before"]) == bool(m["after"]):
                return None
            literal = next(literals, "")[1:-1] if m["text"] == '""' else m["text"] or value
            if not literal or re.search(r"[\r\n\t]", literal) or value is not None and literal != value:
                return None
            value = literal
            counts[m["label"].casefold()] = 2 if (m["before"] or m["after"]).lower() == "twice" else 1
        if len(parts) == 1 or set(counts.values()) == {1, 2}:
            return cls(value, counts)

    def reserve(self, s, row, value, shell, *, typing=False):
        controls = identities(s, shell, areas=len(self.left) == 1)
        label = flat(row.label or row.hint).casefold()
        gap = " " if row.value and not row.value.endswith((" ", "\n")) else ""
        # A direct type includes its own optional separator. Mixed requests
        # still require an explicit set(add=True) on each named row.
        if (self.pending or not controls or not self.left.get(label)
                or (value != self.value and not (typing and value == gap + self.value))
                or len({c[0] for c in controls.values()}) != len(controls)):
            raise Unsure("I couldn't confirm another requested append")
        names = [flat(name or hint).casefold() for _, name, hint in controls.values()]
        if any(names.count(name) != 1 for name in self.left):
            raise Unsure(CHANGED)
        if self.bound is None:
            self.bound = target(s), controls
        if self.bound != (target(s), controls) or row.id not in controls or s.field_text(row) != row.value:
            raise Unsure(CHANGED)
        if self.again and label == self.again[0] and row.value != self.again[1]:
            raise Unsure(CHANGED)
        expected = row.value + ("" if typing else gap) + value
        if len(expected) > 512:  # same bound on a new value as an assignment
            raise Unsure("the append would exceed the 512 characters I can verify, so I left it out")
        # A failure after dispatch must not make the allowance available again.
        self.pending = True
        return label, expected

    def confirm(self, s, row, receipt, shell):
        label, expected = receipt
        controls = identities(s, shell, areas=len(self.left) == 1)
        if self.bound != (target(s), controls) or s.field_text(row) != expected:
            raise Unsure("the field did not confirm the requested append")
        self.pending = False
        self.left[label] -= 1
        if self.left[label]:
            self.again = label, expected
        elif self.again and self.again[0] == label:
            self.again = None


class AssignmentProof:
    """Track requested replacements without bypassing normal writes or approvals.
    Each changed field can earn one planning turn after a native readback."""
    def __init__(self, s, controls, values, shell):
        self.window, self.controls = target(s), controls
        self.values, self.shell = values, shell
        self.visible = controls
        self.confirmed = set()
        self.written: set[int] = set()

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

    @staticmethod
    def original(s: Screen, row: Row) -> None:
        # Even an accessible single-line control can contain a newline. Normal
        # set (and therefore Undo) must flatten it to avoid submitting a form.
        if "\n" in row.value or "\r" in row.value:
            raise Unsure("I can't restore line breaks in a single-line field, so I left it alone")
        if s.field_text(row) != row.value:
            raise Unsure("I couldn't read the original text of a requested field")

    def before_scroll(self, s: Screen, check) -> None:
        """Only an exact native observation can survive a deliberate scroll."""
        if target(s) != self.window or identities(s, self.shell) != self.visible:
            raise Unsure(CHANGED)
        self.confirmed.difference_update(self.visible)
        for r in s.rows:
            check()
            if r.id in self.values and r.value == self.values[r.id] and s.field_text(r) == r.value:
                self.confirmed.add(r.id)

    def after_scroll(self, s: Screen) -> None:
        now = identities(s, self.shell) if target(s) == self.window else None
        if (not now or not self.values.keys() & now.keys()
                or any(self.controls.get(i) != identity for i, identity in now.items())):
            raise Unsure(CHANGED)
        self.visible = now

    def check(self, s: Screen) -> None:
        if target(s) != self.window or identities(s, self.shell) != self.visible:
            raise Unsure(CHANGED)
        if self.values.keys() - self.visible.keys() - self.confirmed:
            raise Unsure("I couldn't verify every requested field")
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
        named, shared = "=" in tail, _shared(request)
        if not (named or shared) and (not SOURCE.fullmatch(tail) or which in ("these", "the following", "the") or not (which or count)):
            return None
        fields = identities(s, shell)
        minimum = 2 if named or shared else MIN_FIELDS
        if not fields or not minimum <= len(fields) <= MAX_FIELDS:
            return None
        if count and number(count.lower().replace("-", " ")) != len(fields):
            return None
        if len({f[0] for f in fields.values()}) != len(fields) or any(r.value for r in s.rows if r.id in fields):
            return None
        if shared:
            if len({flat(label or hint).casefold() for _, label, hint in fields.values()}) != len(fields):
                return None
            return cls(s, fields, shell, dict.fromkeys(fields, shared))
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

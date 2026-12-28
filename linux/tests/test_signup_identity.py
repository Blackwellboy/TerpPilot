"""#406. The busy-file retry can succeed while the wrong sign-up is stored."""
from typing import NamedTuple

import pytest

from fake import FakeScreen, row
from test_pilot import CLICK, DONE, SET, make


class Person(NamedTuple):
    name: str
    course: str
    day: str = "Monday"
    seats: int = 1
    lunch: bool = False
    parking: bool = False
    comment: str = ""

    def label(self):
        return f"{self.name}, {self.course}, {self.day}, {self.seats} seat{'s' if self.seats > 1 else ''}"


PEOPLE = [
    Person("Lena Fischer", "Watercolour", "Friday", 2, True, False, "Brings her own brushes"),
    Person("Tom Becker", "Pottery", "Wednesday"),
    Person("Kim Adler", "Photography"),
    Person("Kim Osei", "Bookbinding", "Wednesday", 2, True),
    Person("Ada Nowak", "Life drawing", "Friday", 1, False, True, "Left-handed"),
]
COURSES = ("Bookbinding", "Life drawing", "Photography", "Pottery", "Watercolour")
BUSY = "NOT saved: the file was busy. Please press Save again."


class Signup(FakeScreen):
    """Model lab/bench_windows.py signup:busy. The draft and stored people are separate."""

    def __init__(self, busy):
        super().__init__([
            row(6, "text", "Name"), row(7, "field", "Name"),
            row(8, "text", "Course"), row(9, "popup", "Course", options=COURSES),
            row(10, "text", "Seats"), row(11, "field", "Seats", "1"),
            row(12, "radio", "Monday", selected=True), row(13, "radio", "Wednesday", selected=False),
            row(14, "radio", "Friday", selected=False), row(15, "checkbox", "Vegetarian lunch", selected=False),
            row(16, "checkbox", "Parking space", selected=False), row(17, "text", "Comment"),
            row(18, "area", "Comment"), row(19, "button", "New sign-up"),
            row(20, "button", "Save sign-up"), row(21, "text", "Ready"),
        ], title="Course Sign-up")
        self.people = PEOPLE.copy()
        self.events = []
        self.busy = busy
        self.listed(-1)
        self.on_press = lambda screen, r: screen.act(r)

    def listed(self, index):
        self.now = index
        self.rows = [row(i + 1 if i < 5 else i + 17, "row", p.label(), selected=True if i == index else None)
                     for i, p in enumerate(self.people)] + [r for r in self.rows if r.kind != "row"]

    def day(self, name):
        for i in (12, 13, 14):
            self.swap(i, selected=self.row(i).label == name)

    def show(self, person):
        self.swap(7, value=person.name)
        self.swap(9, value=person.course)
        self.swap(11, value=str(person.seats))
        self.day(person.day)
        self.swap(15, selected=person.lunch)
        self.swap(16, selected=person.parking)
        self.swap(18, value=person.comment)

    def act(self, r):
        if r.kind == "row":
            self.listed(next(i for i, p in enumerate(self.people) if p.label() == r.label))
            self.show(self.people[self.now])
            self.events.append("select")
        elif r.id == 19:
            self.listed(-1)
            self.show(Person("", ""))
            self.swap(21, label="New sign-up: fill in the form, then Save sign-up")
            self.events.append("new")
        elif r.kind == "radio":
            self.day(r.label)
            self.events.append(r.label)
        elif r.id == 20:
            self.events.append("save")
            if self.busy:
                self.busy = False
                self.events.append("busy")
                return self.swap(21, label=BUSY)
            name, course = self.row(7).value.strip(), self.row(9).value
            if not name or not course:
                return self.swap(21, label="Not saved: name and course are needed")
            day = next(d.label for d in self.rows if d.kind == "radio" and d.selected)
            person = Person(name, course, day, int(self.row(11).value), self.row(15).selected,
                            self.row(16).selected, self.row(18).value.strip())
            if self.now == -1:
                self.people.append(person)
                self.events.append("append")
            else:
                self.people[self.now] = person
                self.events.append("update")
            self.listed(self.people.index(person))
            self.swap(21, label=f"Saved: {name}")


def run_signup(mode, yes=True, reselect=False, name="Kim Adler", busy=True):
    s = Signup(busy)
    source = next((p for p in PEOPLE if p.name == name), Person(name, "Photography"))
    goal = f"Put {name} on Friday."
    if mode == "selected":
        prepare = [CLICK(PEOPLE.index(source) + 1)]
    else:
        prepare = [SET(7, name), SET(9, source.course)]
        if mode == "new":
            goal = f"Create a new sign-up for {name} for {source.course} on Friday."
            prepare.insert(0, CLICK(19))

    def answer(question):
        s.events.append("yes" if yes else "no")
        return yes

    save = [CLICK(20), DONE({"shows": f"{name}, {source.course}, Friday"}, say="Done.")]
    retry = ([CLICK(14)] if reselect else []) + save
    pilot, _ = make(s, [*prepare, CLICK(14), *save], retry, yes=answer, words=True)
    pilot._settle = lambda: None
    return s, pilot, pilot.run(goal)


@pytest.mark.parametrize("yes,reselect,name,busy", [
    (True, False, "Kim Adler", True), (True, True, "Kim Adler", True),
    (False, False, "Kim Adler", True), (True, False, "Tom Becker", True),
    (True, False, "Kim Adler", False),
])
def test_blank_editor_cannot_create_a_duplicate_on_update(yes, reselect, name, busy):
    s, pilot, result = run_signup("blank", yes, reselect, name, busy)
    evidence = s.events, s.did, s.people, pilot.asked, result
    assert s.people == PEOPLE and result.status != "done", evidence
    # Even the first Save could append. A busy-file prompt cannot authorize a new record.
    assert 20 not in s.pressed and not pilot.asked, evidence


@pytest.mark.parametrize("yes", [True, False])
@pytest.mark.parametrize("reselect", [False, True])
@pytest.mark.parametrize("mode,name", [
    ("selected", "Kim Adler"), ("selected", "Tom Becker"), ("new", "Jo Taylor"), ("new", "Kim Adler"),
])
def test_signup_saves_the_intended_record(mode, name, yes, reselect):
    s, pilot, result = run_signup(mode, yes, reselect, name)
    expected = PEOPLE.copy()
    events = ["select" if mode == "selected" else "new", "Friday", "save", "busy"]
    if reselect:
        events.append("Friday")
    events.append("yes" if yes else "no")
    if yes:
        events.extend(["save", "update" if mode == "selected" else "append"])
        if mode == "selected":
            i = next(i for i, p in enumerate(expected) if p.name == name)
            expected[i] = expected[i]._replace(day="Friday")
        else:
            expected.append(Person(name, "Photography", "Friday"))
    evidence = s.events, s.did, s.people, pilot.asked, result
    assert s.people == expected and s.events == events, evidence
    assert len(pilot.asked) == 1 and "Press Save once more?" in pilot.asked[0], evidence
    assert result.status == ("done" if yes else "declined"), evidence
    if not yes:
        assert "didn't press Save again" in result.say and "wasn't saved" in result.say
        assert "Nothing was sent" not in result.say


@pytest.mark.parametrize("change", ["drop", "different", "duplicate"])
def test_save_rechecks_the_record_after_highlight(change):
    s = Signup(False)
    pilot, _ = make(s, [CLICK(3), CLICK(14), CLICK(20), DONE({"shows": "Friday"}, say="Done.")], words=True)
    pilot._settle = lambda: None
    emit = pilot.emit
    changed = []

    def during_highlight(event, **more):
        emit(event, **more)
        if event == "touch" and not more.get("amber") and s.events == ["select", "Friday"] and not changed:
            changed.append(True)
            if change == "duplicate":
                s.rows.append(row(23, "row", "Kim Adler, Pottery, Monday, 1 seat"))
            else:
                s.listed(-1 if change == "drop" else 1)

    pilot.emit = during_highlight
    result = pilot.run("Put Kim Adler on Friday.")
    assert changed and not pilot.asked and result.status != "done"
    assert 20 not in s.pressed and s.people == PEOPLE


def test_late_success_during_final_record_read_cancels_retry():
    s = Signup(True)
    save = [CLICK(20), DONE({"shows": "Kim Adler, Photography, Friday"}, say="Done.")]
    pilot, _ = make(s, [CLICK(3), CLICK(14), *save], save, yes=lambda q: True, words=True)
    pilot._settle = lambda: None
    emit = pilot.emit
    reads = []

    def after_highlight(screen):
        reads.append(True)
        if len(reads) == 2:
            screen.swap(21, label="Saved in the background")

    def highlight(event, **more):
        emit(event, **more)
        if event == "touch" and not more.get("amber") and s.events[-1:] == ["busy"]:
            s.on_read = after_highlight

    pilot.emit = highlight
    result = pilot.run("Put Kim Adler on Friday.")
    assert len(pilot.asked) == 1 and len(reads) >= 2
    assert s.pressed.count(20) == 1 and s.people == PEOPLE and result.status != "done"

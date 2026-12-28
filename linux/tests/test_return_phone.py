"""F02. A contacts lookup with an actual value from the synthetic source window."""
import re
import threading
from types import SimpleNamespace

import pytest

from fake import FakeDesktop, FakeScreen, lines, row
from test_pilot import DONE, SET, make, to
from terp.atspi import Acc, AtspiScreen

HERE = "Fill in the phone field here with Sam's number from my contacts."
OPEN_FORM = "Put Sam's number from my contacts in the open form."
LOOKUP = "Find Sam's number in my contacts and put it in the open form."


CHANGES = ["stable", "same-tab-record", "different-control", "duplicate-phone", "user-edit",
           "record-after-return", "preexisting-duplicate", "two-writes"]


@pytest.mark.parametrize("goal,change", [
    pytest.param(goal, change, id=kind+"-"+change)
    for kind, goal in [("here", HERE), ("open-form", OPEN_FORM), ("native", LOOKUP)]
    for change in CHANGES + ([] if goal == LOOKUP else ["tab", "two-tabs", "url"])
] + [pytest.param(LOOKUP, "private-browser", id="local-search-refuses-browser"),
     pytest.param(HERE, "highlight-edit", id="highlight-edit"),
     pytest.param(HERE, "fallback-stable", id="fallback-stable"),
     pytest.param(HERE, "fallback-replaced", id="fallback-replaced")])
def test_return_to_phone_form(goal, change, monkeypatch):
    web = goal != LOOKUP or change == "private-browser"
    app = "Browser" if web else "Directory Editor"
    form = FakeScreen([row(1, "field", "Phone", web=web), row(3, "text", "Record 314", web=web)],
                      browser=web, app=app, title="Edit", url="https://fixture.invalid/form" if web else "")
    if web:
        form.rows.append(row(2, "tab", "Edit", selected=True))
    if change == "preexisting-duplicate":
        form.rows.append(row(4, "field", "Phone", web=web))
    if change == "two-writes":
        form.rows.append(row(5, "field", "Name", web=web))
        goal = goal.rstrip(".") + " and enter Sam in the name field."
    tab, control = object(), object()
    form.tab_identity = lambda: tab
    if change.startswith("fallback-"):
        # Force the AT-SPI identity fallback without a live bus.
        monkeypatch.delattr(FakeScreen, "field_ref")
        form._lock = threading.RLock()
        form._nodes = {1: SimpleNamespace(acc=Acc(":test", "/phone"))}
        form.row_identity = AtspiScreen.row_identity.__get__(form)
    else:
        form.field_ref = lambda r: control if r.id == 1 else r.id
    contacts = FakeScreen([row(1, "text", "Sam: 555-0100")], app="Contacts", title="Directory", key=2)
    desk = FakeDesktop(form, contacts=contacts)
    retrieved = []

    def back(prompt):
        nonlocal tab, control
        found = re.search(r"Sam: (555-\d{4})", prompt)
        if found:
            retrieved.append(found[1])
        if change == "tab":
            tab = object()
        elif change == "two-tabs":
            form.rows.append(row(4, "tab", "Other", selected=True))
        elif change == "url":
            form.url += "/new"
        elif change == "same-tab-record":
            form.swap(3, label="Record 315")
        elif change == "different-control":
            control = object()
        elif change == "fallback-replaced":
            form._nodes[1].acc = Acc(":test", "/other")
        elif change == "duplicate-phone":
            form.rows.append(row(4, "field", "Phone", web=web))
        elif change == "user-edit":
            form.swap(1, value="555-0199")
        return to(app, "I returned and filled the phone field.")(prompt)

    def fill(prompt):
        if change == "record-after-return":
            form.swap(3, label="Record 315")
        value = retrieved[0]
        if change == "two-writes":
            return lines(SET(1, value), SET(5, "Sam"), DONE({"id": 1, "value": value}, {"id": 5, "value": "Sam"}, say="Filled."))
        return lines(SET(1, value), DONE({"id": 1, "value": value}, say="Filled."))

    pilot, brain = make(desk, to("Contacts", "Found it."), back, fill, words=True)
    pilot._settle = lambda: None
    if change == "highlight-edit":
        emit = pilot.emit

        def highlight(event, **more):
            emit(event, **more)
            if event == "touch" and not more.get("amber") and desk.current() is form:
                assert not form.did
                form.swap(1, value="555-0199")

        pilot.emit = highlight
    result = pilot.run(goal)
    assert retrieved == ["555-0100"] and desk.current() is form and len(desk.did) == 2, (desk.did, result)
    assert not contacts.did and not pilot.asked
    if change == "two-writes":
        assert form.did == ["set Phone=555-0100", "set Name=Sam"] and result.status == "done", result
    elif change in ("stable", "fallback-stable"):
        assert len(brain.asked) == 3 and result.status == "done" and result.say == "Filled."
        assert form.did == ["set Phone=555-0100"] and form.row(1).value == "555-0100"
    else:
        assert not form.did and result.status in ("unproven", "stopped", "ask"), (form.did, result)
        assert form.row(1).value == ("555-0199" if change in ("user-edit", "highlight-edit") else "")


@pytest.mark.parametrize("action", ["type", "set"])
@pytest.mark.parametrize("change", ["stable", "while away", "while planning", "lost", "unknown"])
def test_cursor_on_return_cannot_redirect_typing(action, change):
    form = FakeScreen([row(1, "field", "Phone"), row(2, "field", "Name")], app="Editor", title="Edit")
    form.at = None if change == "unknown" else 1
    form.on_type = lambda s, t: s.swap(s.at, value=t) if s.at else None
    contacts = FakeScreen([row(1, "text", "Sam: 555-0100")], app="Contacts", title="Directory", key=2)
    desk = FakeDesktop(form, contacts=contacts)

    def back(prompt):
        assert "555-0100" in prompt
        if change in ("while away", "unknown"):
            form.at = 2
        return to("Editor", "Back.")(prompt)

    def fill(prompt):
        if change in ("while planning", "lost"):
            form.at = 2 if change == "while planning" else None
        step = {"do": "type", "text": "555-0100"} if action == "type" else SET(1, "555-0100")
        return lines(step, DONE({"id": 1, "value": "555-0100"}, say="Filled."))

    pilot, brain = make(desk, to("Contacts", "Found it."), back, fill, words=True)
    pilot._settle = lambda: None
    result = pilot.run(HERE)
    assert not contacts.did and desk.current() is form and len(brain.asked) >= 3
    assert form.row(2).value == ""
    if action == "set" or change == "stable":
        assert form.row(1).value == "555-0100" and len(form.did) == 1 and result.status == "done"
    else:
        assert not form.did and result.status in ("ask", "unproven", "stopped")

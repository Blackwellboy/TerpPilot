"""terp/atspi.py on a made-up app: no desktop and no D-Bus is needed. The real windows are in lab/atspi_live.py."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp import atspi as S                                   # noqa: E402
from terp.core import Rect, Trouble, Unsure                   # noqa: E402
from terp.fields import Checklist                             # noqa: E402

ON = S.SHOWING | S.VISIBLE | S.ENABLED | S.SENSITIVE


class Thing:
    def __init__(self, role, name="", at=(0, 0, 100, 20), kids=(), states=ON, **more):
        self.role, self.name, self.at, self.kids, self.states = role, name, at, list(kids), states
        self.text, self.about, self.rel, self.attrs, self.acts, self.url, self.num, self.key, self.locked = (more.get(k) for k in ("text", "about", "rel", "attrs", "acts", "url", "num", "key", "locked"))
        self.shown, self.chosen = more.get("shown"), more.get("chosen")
        self.up, self.pressed = None, 0


class Bus:
    """Answers like an app would."""
    def __init__(self, monkeypatch, *tops, kit="gtk", version="3.24", name="Shop"):
        self.root = Thing(75, name, kids=tops)
        self.kit, self.version, self.all, self.asked, self.dead = kit, version, {}, [], False
        self.note(self.root, S.ROOT)
        monkeypatch.setattr(S, "ask_all", self.ask)
        monkeypatch.setattr(S, "_pid", lambda bus: 0)
        monkeypatch.setattr(S, "_sly", lambda a, b: False)
        monkeypatch.setattr(S.time, "sleep", lambda s: None)

    def note(self, t, path=None):
        t.acc = S.Acc(":1.9", path or f"/org/a11y/atspi/accessible/{len(self.all) + 1}")
        self.all[t.acc] = t
        for k in t.kids:
            k.up = t
            self.note(k)

    def ask(self, asks, wait=1.0):
        return [S.No("org.freedesktop.DBus.Error.NoReply") if self.dead else self.answer(*a) for a in asks]

    def answer(self, a, iface, method, sig="", *args):
        t, no = self.all.get(a), S.No("org.freedesktop.DBus.Error.UnknownMethod")
        if t is None:
            return no
        self.asked.append((t, iface, method))
        if iface == S.PROPS and method == "Get":
            what = args[1]
            return {"Name": t.name, "Description": t.about or "", "ChildCount": len(t.kids), "ToolkitName": self.kit, "Version": self.version, "Parent": t.up.acc if t.up else no,
                    "CharacterCount": len(t.text) if t.text is not None else no, "CurrentValue": t.num if t.num is not None else no}.get(what, no)
        if method == "GetState":
            return [t.states & 0xffffffff, t.states >> 32]
        if method == "GetRole":
            return t.role
        if method == "GetExtents":
            return t.at
        if method == "GetChildren":
            return [k.acc for k in t.kids]
        if method == "GetIndexInParent":
            return t.up.kids.index(t) if t.up else -1
        if method == "GetRelationSet":
            return [(2, [t.rel.acc])] if t.rel else []
        if method == "GetAttributes":
            return t.attrs or {}
        if method == "GetText" and self.kit == "Qt" and args[1] > len(t.text or ""):
            return ""                                         # as Qt does it
        if method == "GetStringAtOffset":
            c = (t.shown if t.shown is not None else t.text or "")[args[0]:args[0] + 1]
            return c, args[0], args[0] + len(c)
        if method == "GetSelectedChild" and t.chosen:
            return t.chosen.acc
        if method == "SelectChild" and t.chosen:
            t.chosen = t.kids[0].kids[args[0]]
            for k in t.kids[0].kids:
                k.states = S.SELECTED if k is t.chosen else 0
            return True
        if method == "GetText":
            return t.text[args[0]:args[1] if args[1] >= 0 else None] if t.text is not None else no
        if method == "SetTextContents" and t.text is not None and not t.locked:
            t.text = args[0]
            return True
        if method == "GetActions":
            return [(n, "", "") for n in t.acts] if t.acts else no
        if method == "DoAction":
            t.pressed += 1
            if t.role == 7:
                t.states ^= S.CHECKED
            return True
        if method == "GetKeyBinding":
            return t.key or ""
        if method == "GetURI":
            return t.url or no
        if method == "GetAttributeValue":
            return t.url or no
        return no


def window(*kids, role=23, title="Order"):
    return Thing(role, title, (0, 0, 800, 600), kids)


def rows(s):
    s.read()
    return {r.label: r for r in s.rows}


def test_rows(monkeypatch):
    label = Thing(29, "Name")
    box = Thing(61, "", text="Ann", rel=label, states=ON | S.EDITABLE | S.FOCUSABLE)
    pw = Thing(40, "Password", text="hunter2", states=ON | S.EDITABLE)
    hidden = Thing(43, "Hidden", states=S.VISIBLE)
    grey = Thing(43, "Refund", acts=["Click"], states=S.SHOWING | S.VISIBLE)
    combo = Thing(11, "Germany", rel=Thing(29, "Country"), kids=[Thing(33, "", kids=[Thing(35, "Germany", states=S.SELECTED), Thing(35, "France", states=0)], states=0)])
    w = window(label, box, pw, hidden, grey, combo, combo.rel, Thing(43, "Pay", acts=["Click"]), Thing(7, "Gift", acts=["Click"]))
    bus = Bus(monkeypatch, w)
    s = S.AtspiScreen(w.acc)
    got = rows(s)
    assert "Hidden" not in got and not got["Refund"].enabled
    assert got["Password"].secret and "hunter2" not in repr(s.rows)
    assert not any(t is pw and i == S.TEXT for t, i, _ in bus.asked)              # not even asked for
    name = next(r for r in s.rows if r.holds_text and r.label == "Name")
    assert name.value == "Ann" and s.whole(name) == "Ann"
    popup = next(r for r in s.rows if r.kind == "popup")
    assert (popup.label, popup.value, popup.options) == ("Country", "Germany", ("Germany", "France"))
    ids = [r.id for r in s.rows]
    s.read()
    assert ids == [r.id for r in s.rows]
    s.press(got["Pay"])
    assert next(t for t in bus.all.values() if t.name == "Pay").pressed == 1
    with pytest.raises(Trouble, match="greyed"):
        s.press(got["Refund"])
    with pytest.raises(Trouble, match="password"):
        s.set(got["Password"], "x")
    assert pw.text == "hunter2"
    s.set(got["Gift"], "on")
    s.set(got["Gift"], "on")
    assert rows(s)["Gift"].selected is True


@pytest.mark.parametrize("length", [512, 513, 1510, S.AtspiScreen.MOST, S.AtspiScreen.MOST + 1])
def test_existing_field_requires_an_exact_bounded_snapshot(monkeypatch, length):
    box = Thing(61, "Name", text="x" * length, states=ON | S.EDITABLE | S.FOCUSABLE)
    board = window(box)
    Bus(monkeypatch, board)
    s = S.AtspiScreen(board.acc, hands=object(), activate=lambda: pytest.fail("unexpected activation"))
    r = rows(s)["Name"]
    assert s.field_text(r) == (box.text if length <= s.MOST else None)
    if length > 512:
        box.text = "z" * length
        assert s.field_text(r) is None
        box.text = "x" * (length + 1)
        assert s.field_text(r) is None


@pytest.mark.parametrize("length", [5, 1510])
@pytest.mark.parametrize("separator", ["\r", "\n", "\r\n", "  \t "])
def test_named_update_needs_a_lossless_single_line_undo(monkeypatch, length, separator):
    from fake import FakeBrain, FakeDesktop
    from terp.pilot import Pilot
    old = "x" * length + separator + "tail"
    state = ON | S.EDITABLE | S.FOCUSABLE
    first = Thing(61, "First", (10, 50, 120, 20), text="old", states=state | S.FOCUSED)
    last = Thing(61, "Last", (10, 90, 120, 20), text=old, states=state)
    board = window(first, last)
    bus = Bus(monkeypatch, board)
    monkeypatch.setattr(S, "_pid", lambda _: 42)
    monkeypatch.setattr(S.AtspiScreen, "_program", lambda self, name: "shop")
    s = S.AtspiScreen(board.acc)
    fields = rows(s)
    assert fields["Last"].kind == "field" and fields["Last"].value == old
    brain = FakeBrain([dict(do="set", id=fields["First"].id, value="A"),
                       dict(do="set", id=fields["Last"].id, value="B"), dict(do="done")])
    p = Pilot(FakeDesktop(s), None, lambda: brain, lambda web: brain)
    p._settle = lambda: None
    asked = []
    p.approve = lambda question: asked.append(question) or True
    out = p.run("Update the following fields: First = A, Last = B")
    if "\n" in old or "\r" in old:
        assert out.status == "unproven" and not asked and not out.undo
        assert not any(iface == S.EDIT for _, iface, _ in bus.asked)
    else:
        assert out.status == "done" and (first.text, last.text) == ("A", "B")
        assert len(asked) == (1 if length > 1500 else 0)
        assert out.undo and p.undo().status == "done"
    assert (first.text, last.text) == ("old", old)


@pytest.mark.parametrize("mode", ["newline", "tab text", "paragraph", "area", "spaces", "tab focus", "raised", "each", "each replay"])
def test_append_once_tracks_the_native_insertion_and_focus(monkeypatch, mode):
    from fake import FakeBrain, FakeDesktop
    from terp.pilot import Pilot
    state = ON | S.EDITABLE | S.FOCUSABLE
    first = Thing(61, "Summary", (10, 50, 120, 60), text="Draft", states=state | S.FOCUSED)
    if mode in ("paragraph", "area"):
        first.states |= S.MULTI_LINE
    other = Thing(61, "Summary" if mode.startswith("each") else "Notes", (10, 120, 120, 20), text="Draft", states=state)
    board = window(first, other)
    board.states |= S.ACTIVE
    Bus(monkeypatch, board)
    monkeypatch.setattr(S, "_pid", lambda _: 42)
    monkeypatch.setattr(S.AtspiScreen, "_program", lambda self, name: "shop")

    class Hands:
        focus = first
        def type(self, text):
            self.focus.text += text
        def key(self, combo):
            assert combo.lower() == "tab"
            self.focus.states &= ~S.FOCUSED
            self.focus = other if self.focus is first else first
            self.focus.states |= S.FOCUSED
            s._focus = self.focus.acc

    s = S.AtspiScreen(board.acc, hands=Hands())
    s.read()
    put = dict(do="type", text=" Ada")
    tab = dict(do="key", keys="tab")
    if mode == "area":
        first.text = "First\nDraft"
        s.read()
        goal, plan, expected = "Append Ada once to Summary", [put], "First\nDraft Ada"
    elif mode == "raised":
        # Bringing the window forward gave a different box the keyboard.
        s._front = lambda: s.hands.key("tab")
        goal, plan, expected = "Append Ada to Summary once", [put], "Draft"
    elif mode in ("tab focus", "each", "each replay"):
        goal = "Append Ada once to Summary" if mode == "tab focus" else "Append Ada to each field once"
        plan = [put, tab, put] + ([tab, put] if mode == "each replay" else [])
        expected = "Draft Ada"
    else:
        goal = "Append Ada Lovelace to Summary once"
        separator = {"newline": "\r\n", "tab text": "\t", "paragraph": "\n", "spaces": "  "}[mode]
        text = "Ada" + separator + "Lovelace"
        add = dict(do="type", text=" " + text) if mode == "tab text" else dict(do="set", id=s.rows[0].id, value=text, add=True)
        plan = [add, dict(do="type", text=" Ada Lovelace")]
        expected = "Draft " + text + " Ada Lovelace" if mode in ("paragraph", "spaces") else "Draft Ada Lovelace"
    brain = FakeBrain([*plan, dict(do="done", expect=[dict(id=s.rows[0].id, value=expected)])])
    p = Pilot(FakeDesktop(s), None, lambda: brain, lambda web: brain)
    p._settle = lambda: None
    out = p.run(goal)
    assert first.text == expected and other.text == ("Draft Ada" if mode.startswith("each") else "Draft")
    assert out.status == ("done" if mode in ("paragraph", "area", "spaces", "each") else "unproven")


@pytest.mark.parametrize("expected, replacement, changed", [("", "Ann", "Personal"), ("Ann", "", "Ann Smith")])
@pytest.mark.parametrize("when", ["during_guard", "during_read", "after_guard"])
def test_form_progress_user_edit_wins_even_when_undo_saw_our_prefix(monkeypatch, expected, replacement, changed, when):
    box = Thing(61, "Name", text=expected, states=ON | S.EDITABLE | S.FOCUSABLE)
    board = window(box)
    bus = Bus(monkeypatch, board)
    s = S.AtspiScreen(board.acc, hands=object(), activate=lambda: pytest.fail("unexpected activation"))
    r = rows(s)["Name"]
    ref = s.field_ref(r)
    answer = bus.answer
    checked = False

    def edit(a, iface, method, *args):
        if a == ref and ((when == "during_read" and method == "GetText") or
                         (when == "after_guard" and checked and method == "GetState")):
            box.text = changed
        return answer(a, iface, method, *args)

    def guard():
        nonlocal checked
        checked = True
        if when == "during_guard":
            box.text = changed

    monkeypatch.setattr(bus, "answer", edit)
    with pytest.raises(S.Unsure):
        s.set_field(r, ref, expected, replacement, guard)
    assert box.text == changed
    assert not any(method == "SetTextContents" for _, _, method in bus.asked)


@pytest.mark.parametrize("change", ["truncated", "refused", "timeout", "other text", "relabel", "unreadable"])
def test_form_progress_only_acknowledged_truncation_reports_a_prefix(monkeypatch, change):
    box = Thing(61, "Address", text="", states=ON | S.EDITABLE | S.FOCUSABLE)
    board = window(box)
    bus = Bus(monkeypatch, board)
    s = S.AtspiScreen(board.acc)
    r = rows(s)["Address"]
    answer = bus.answer

    def limited(a, iface, method, *args):
        result = answer(a, iface, method, *args)
        if method == "SetTextContents":
            box.text = "1245"
            if change == "refused":
                return False
            if change == "timeout":
                return S.No("org.freedesktop.DBus.Error.NoReply")
            if change == "other text":
                box.text = "Personal"
            if change == "relabel":
                box.name = "Other address"
            if change == "unreadable":
                box.text = None
        return result

    monkeypatch.setattr(bus, "answer", limited)
    with pytest.raises(S.Unsure) as failed:
        s.set_field(r, box.acc, "", "1245 Sunset Avenue", lambda: None)
    assert isinstance(failed.value, S.TruncatedField) == (change == "truncated")
    if change == "truncated":
        assert failed.value.applied == "1245" and "1245" not in str(failed.value)
    assert sum(method == "SetTextContents" for _, _, method in bus.asked) == 1


@pytest.mark.parametrize("old, value", [("", "Ann"), ("Ann", "")], ids=["write", "undo"])
@pytest.mark.parametrize("when", ["during_guard", "during_read"])
def test_form_progress_hidden_field_is_left_alone(monkeypatch, old, value, when):
    box = Thing(61, "Name", text=old, states=ON | S.EDITABLE | S.FOCUSABLE)
    board = window(box)
    bus = Bus(monkeypatch, board)
    s = S.AtspiScreen(board.acc)
    r = rows(s)["Name"]
    ref = s.field_ref(r)
    answer = bus.answer
    bus.asked.clear()

    def guard():
        if when == "during_guard":
            box.states &= ~S.SHOWING  # still VISIBLE, enabled and editable on the previous page

    def hide(a, iface, method, *args):
        if when == "during_read" and a == ref and method == "GetText":
            box.states &= ~S.SHOWING
        return answer(a, iface, method, *args)

    monkeypatch.setattr(bus, "answer", hide)
    with pytest.raises(S.Unsure):
        s.set_field(r, ref, old, value, guard)
    assert box.text == old and not any(m == "SetTextContents" for _, _, m in bus.asked)
    if when == "during_guard":
        assert not any(m == "GetText" for _, _, m in bus.asked)


@pytest.mark.parametrize("change", ["password", "masked", "unknown", "hint", "reused", "refreshed", "readonly", "disabled", "role", "during_read"])
def test_form_progress_refuses_a_repurposed_gtk4_field(monkeypatch, change):
    # Undo may find the exact words we wrote, but now behind a mask.
    old = "Ann" if change in ("masked", "unknown") else ""
    box = Thing(61, "Name", text=old, states=ON | S.EDITABLE | S.FOCUSABLE)
    board = window(box)
    bus = Bus(monkeypatch, board, version="4.14")
    s = S.AtspiScreen(board.acc)
    r = rows(s)["Name"]
    ref = s.field_ref(r)
    bus.asked.clear()
    answer = bus.answer

    def guard():
        if change == "password":
            box.name = "Password"
        elif change in ("masked", "unknown"):
            box.shown = "●●●"
        elif change == "hint":
            box.attrs = {"placeholder-text": "Password"}
        elif change in ("reused", "refreshed"):
            box.name = "Other name"
            if change == "refreshed":
                s.read()
                bus.asked.clear()
        elif change == "readonly":
            box.states |= S.READ_ONLY
        elif change == "disabled":
            box.states &= ~(S.ENABLED | S.SENSITIVE)
        elif change == "role":
            box.role = S.SECRET

    def reply(a, iface, method, *args):
        if change == "unknown" and a == ref and method == "GetStringAtOffset":
            return S.No("org.freedesktop.DBus.Error.NoReply")
        if change == "during_read" and a == ref and method == "GetText":
            box.role = S.SECRET
        return answer(a, iface, method, *args)

    monkeypatch.setattr(bus, "answer", reply)
    with pytest.raises(S.Unsure):
        s.set_field(r, ref, old, "" if old else "Ann", guard)
    assert box.text == old and not any(m == "SetTextContents" for _, _, m in bus.asked)
    if change != "during_read":
        assert not any(m == "GetText" for _, _, m in bus.asked)


@pytest.mark.parametrize("change", ["stop", "edited", "missing", "replaced", "locked", "ok"])
@pytest.mark.parametrize("version", ["3.24", "4.14"])
def test_form_progress_only_direct_guarded_edits(monkeypatch, change, version):
    box = Thing(61, "Name", text="", states=ON | S.EDITABLE | S.FOCUSABLE)
    board = window(box)
    bus = Bus(monkeypatch, board, version=version)
    s = S.AtspiScreen(board.acc, hands=object(), activate=lambda: pytest.fail("unexpected activation"))
    r = rows(s)["Name"]
    ref = s.field_ref(r)
    assert ref == box.acc
    if change == "locked":
        box.locked = True
    elif change == "missing":
        box.text = None
    elif change == "replaced":
        ref = S.Acc(":1.120", ref.path)
    elif change == "edited":
        box.text = "Personal"
    def guard():
        if change == "stop":
            s.stopped = lambda: True
    if change == "ok":
        s.set_field(r, ref, "", "Ann", guard)
        assert box.text == "Ann"
        box.text = "Personal"
        with pytest.raises(S.Unsure):
            s.set_field(r, ref, "Ann", "", guard)
        assert box.text == "Personal"
    else:
        with pytest.raises(S.Halt if change == "stop" else S.Unsure):
            s.set_field(r, ref, "", "Ann", guard)
        assert box.text in ("", "Personal", None)
    assert sum(method == "SetTextContents" for _, _, method in bus.asked) == int(change in ("ok", "locked"))
    assert not any(method in ("GrabFocus", "InsertText", "DoAction") for _, _, method in bus.asked)


def test_writing(monkeypatch):
    box = Thing(61, "Name", text="", states=ON | S.EDITABLE | S.FOCUSABLE)
    stuck = Thing(61, "Stuck", text="old", locked=True, states=ON | S.EDITABLE | S.FOCUSABLE)
    w = window(box, stuck)
    Bus(monkeypatch, w)
    s = S.AtspiScreen(w.acc)
    s.set(rows(s)["Name"], "Ann\nLee")
    assert box.text == "Ann Lee"                              # Return in a box of one line could send the form
    s.set(rows(s)["Name"], "Ü", add=True)
    assert box.text == "Ann Lee Ü"
    with pytest.raises(Trouble, match="no keys"):
        s.set(rows(s)["Stuck"], "new")
    with pytest.raises(Trouble):
        s.key_press("ctrl+s")


@pytest.mark.parametrize("nested", [False, True])
def test_button_description_follows_action(monkeypatch, nested):
    action = Thing(62 if nested else 43, "Details", about="Delete note A", acts=["click"])
    w = window(Thing(43, "Details", kids=[action]) if nested else action)
    Bus(monkeypatch, w, version="4.22" if nested else "3.24")
    s = S.AtspiScreen(w.acc)
    before = rows(s)["Details"]
    action.about = "Delete note B"
    after = rows(s)["Details"]
    assert before.id == after.id and before.node == after.node == action.acc
    assert (before.hint, after.hint) == ("Delete note A", "Delete note B")
    assert not before.value and not after.value and not action.pressed


@pytest.mark.parametrize("description, expected", [
    ("Delete note B", "Notes · Delete note B"), ("Notes", "Notes"), ("Details", "Notes"),
    ("PIN 1234", "Notes"), ("••••", "Notes"), ("", "Notes")])
def test_inner_button_description_retains_public_context(monkeypatch, description, expected):
    inner = Thing(62, "Details", about=description)
    w = window(Thing(43, "Details", about="Notes", kids=[inner]))
    Bus(monkeypatch, w, version="4.22")
    assert rows(S.AtspiScreen(w.acc))["Details"].hint == expected


@pytest.mark.parametrize("outer, inner", [(S.HAS_POPUP, 0), (0, S.HAS_POPUP)])
def test_gtk4_menu_button(monkeypatch, outer, inner):
    """Only the button inside says that it has a menu, since GTK 4.22. Before, the one around it did."""
    w = window(Thing(43, "Main Menu", states=ON | outer, kids=[Thing(62, "Main Menu", states=ON | inner, acts=["click"])]))
    Bus(monkeypatch, w, version="4.22")
    s = S.AtspiScreen(w.acc)
    s.read()
    assert [b.act for b in s._openers] == [w.kids[0].kids[0].acc]


def test_gtk4_hides_a_pin(monkeypatch):
    """GTK 4 gives away the text of a box that shows dots."""
    w = window(Thing(61, "PIN", text="4711", states=ON | S.EDITABLE), Thing(61, "Pinboard", text="hello", states=ON | S.EDITABLE))
    Bus(monkeypatch, w, version="4.14")
    s = S.AtspiScreen(w.acc)
    got = rows(s)
    assert got["PIN"].secret and "4711" not in repr(s.rows) and s.whole(got["PIN"]) == "" and got["Pinboard"].value == "hello"


def test_gone_and_hanging(monkeypatch):
    w = window(Thing(43, "Pay", acts=["Click"]))
    bus = Bus(monkeypatch, w)
    s = S.AtspiScreen(w.acc)
    pay = rows(s)["Pay"]
    bus.dead = True
    with pytest.raises(Trouble, match="does not answer"):
        s.read()
    assert s.rows == []
    bus.dead, w.states = False, 0
    with pytest.raises(Trouble, match="gone"):
        s.read()
    with pytest.raises(Trouble, match="gone"):
        s.press(pay)                                          # nothing old may be pressed


def test_selection_after_square_press_skips_button_but_reads_labels(monkeypatch):
    button = Thing(43, "e2", states=ON | S.FOCUSED | S.FOCUSABLE, acts=["Click"])
    status = Thing(29, "Your turn", (5, 50, 200, 24))
    w = window(button, status)
    bus = Bus(monkeypatch, w)
    s = S.AtspiScreen(w.acc)
    rows(s)
    bus.asked.clear()
    assert s.selection() == ""
    asked = [t for t, i, m in bus.asked if i == S.TEXT and m == "GetNSelections"]
    assert button not in asked and status in asked


@pytest.mark.parametrize("role", [7, 8, 130, 44, 45])
@pytest.mark.parametrize("focus_toggle", [True, False])
def test_selection_skips_toggles_but_reads_selected_text(monkeypatch, role, focus_toggle):
    toggle = Thing(role, "Option", states=ON | S.FOCUSABLE, acts=["Click"])
    field = Thing(61, "Editor", (5, 50, 200, 24), text="abcdef", states=ON | S.EDITABLE | S.FOCUSABLE)
    focused = toggle if focus_toggle else field
    focused.states |= S.FOCUSED
    w = window(toggle, field)
    bus = Bus(monkeypatch, w)
    answer = bus.answer

    def selection(a, iface, method, *args):
        result = answer(a, iface, method, *args)
        if a == field.acc and iface == S.TEXT:
            return {"GetNSelections": 1, "GetSelection": (1, 4)}.get(method, result)
        return result

    monkeypatch.setattr(bus, "answer", selection)
    s = S.AtspiScreen(w.acc)
    rows(s)
    bus.asked.clear()
    assert s.selection() == "bcd"
    assert (toggle, S.TEXT, "GetNSelections") not in bus.asked


def test_watch_never_follows_a_sibling_or_its_label(monkeypatch):
    from terp.watch import Watch
    secret = Thing(29, "Build failed")
    sibling = window(secret, title="Private", role=69)
    status = Thing(29, "Ready")
    original = window(status, Thing(61, "", text="", rel=secret, states=ON | S.EDITABLE | S.FOCUSABLE))
    bus = Bus(monkeypatch, original, sibling)
    monkeypatch.setattr(S, "_pid", lambda bus: 4242)
    monkeypatch.setattr(S.AtspiScreen, "_program", lambda self, name: "shop")
    s = S.AtspiScreen(original.acc, is_private=lambda look: look.title == "Private")
    w = Watch(s, shows="Build failed", repeat=True)
    assert not w.present
    sibling.states |= S.ACTIVE
    assert w.look()[0] == w.look()[0] == "nothing"
    status.name = "Build failed"
    assert w.look()[0] == "nothing" and w.look()[0] == "happened"
    assert not any(t in (sibling, secret) for t, _, _ in bus.asked)
    assert (bus.root, S.ACC, "GetChildren") not in bus.asked
    # A matching PID, title and window number cannot excuse a different accessible.
    w.screen.acc = sibling.acc
    bus.asked.clear()
    assert w.look()[0] == "lost" and not bus.asked
    assert "Build failed" in rows(s) and any(t is sibling for t, _, _ in bus.asked)


def test_private_watch_stops_before_reading_area_text(monkeypatch):
    from terp.watch import Watch
    log = Thing(61, "Log", text="Ready", states=ON | S.MULTI_LINE)
    original = window(log)
    bus = Bus(monkeypatch, original)
    monkeypatch.setattr(S, "_pid", lambda bus: 4242)
    monkeypatch.setattr(S.AtspiScreen, "_program", lambda self, name: "shop")
    s = S.AtspiScreen(original.acc, is_private=lambda look: look.title == "Private")
    w = Watch(s, shows="Build failed", repeat=True)
    assert any(t is log and op == "GetText" for t, _, op in bus.asked)
    original.name = "Private"
    bus.asked.clear()
    assert w.look()[0] == "lost" and not w.screen.rows
    with pytest.raises(Trouble, match="private"):
        Watch(s, shows="Build failed", repeat=True)
    assert not any(t is log for t, _, _ in bus.asked)


def test_chess_same_tab_survives_renumbering_but_not_replacement(monkeypatch):
    from terp.chess_game import Match
    welcome = Thing(37, "Welcome", (10, 0, 90, 25))
    game = Thing(37, "Game", (120, 0, 90, 25), states=ON | S.SELECTED)
    page = Thing(95, "Game", (0, 100, 800, 500), [Thing(116, "Your turn", (10, 120, 100, 20))], url="https://chess.invalid/one")
    w = window(welcome, game, page, title="Game - Firefox")
    bus = Bus(monkeypatch, w, kit="Gecko", name="Firefox")
    s = S.AtspiScreen(w.acc)
    first = rows(s)["Game"].id
    mark = Match.selected(s)
    assert mark is not None
    w.kids.remove(welcome)
    fresh = s.twin()
    fresh_id = rows(fresh)["Game"].id
    assert fresh_id != first
    assert Match.selected(fresh) == mark
    other = Thing(37, "Game", (120, 0, 90, 25), states=ON | S.SELECTED)
    bus.note(other)
    other.up = w
    w.kids[0] = other
    changed = s.twin()
    assert rows(changed)["Game"].id == fresh_id
    assert Match.selected(changed) != mark


def test_private(monkeypatch):
    page = Thing(95, "Bank", (0, 100, 800, 500), [Thing(116, "Balance 12", (10, 120, 100, 20))], url="https://www.chase.com/x")
    w = window(page, title="Bank - Firefox")
    bus = Bus(monkeypatch, w, kit="Gecko", name="Firefox")
    s = S.AtspiScreen(w.acc)
    assert "Balance 12" in rows(s) and s.is_browser and s.host == "chase.com" and s.url.endswith("/x")
    shut = S.AtspiScreen(w.acc, is_private=lambda look: look.host == "chase.com")
    bus.asked.clear()
    with pytest.raises(Trouble, match="private"):
        shut.read()
    assert not any(t.name == "Balance 12" for t, *_ in bus.asked)               # nothing below the page was looked at
    assert (shut.rows, shut.title, shut.url, shut.selection(), shut.focused()) == ([], S.PRIVATE, "", "", None)


def test_page(monkeypatch):
    text = Thing(73, "", (0, 100, 500, 20), [Thing(116, "Read the ", (0, 100, 50, 20)), Thing(88, "help", (50, 100, 50, 20), url="https://a.b/help", acts=["jump"])])
    below = Thing(73, "Far below", (0, 5000, 500, 20))
    page = Thing(95, "Page", (0, 100, 800, 500), [text, below], url="https://a.b/")
    w = window(Thing(43, "Reload", (0, 0, 20, 20), acts=["press"]), page)
    Bus(monkeypatch, w, kit="Chromium", name="Chromium")
    s = S.AtspiScreen(w.acc, frame=Rect(100, 50, 800, 600))
    got = rows(s)
    assert got["help"].web and got["help"].url == "https://a.b/help" and not got["Reload"].web and "Far below" not in got
    assert got["help"].frame == Rect(150, 150, 50, 20) and s.frame == Rect(100, 50, 800, 600)


@pytest.mark.parametrize("case", ["from Firefox", "already there", "spoof", "wrong bus", "two profiles", "twins", "private", "replaced", "rejected",
                                  "focus changed", "stop", "web only", "changed label", "no action", "no proof", "unchanged tabs"])
def test_named_chrome_tab(monkeypatch, case):
    from fake import FakeBrain, FakeDesktop, FakeScreen
    from terp import gate, reflex
    from terp.core import WindowInfo
    from terp.desktops import LinuxDesktop
    from terp.pilot import Pilot
    old = Thing(37, "First", states=ON | S.SELECTED)
    button = Thing(43, "New tab", acts=[] if case == "no action" else ["Click"])
    decoy = Thing(43, "New tab", (10, 110, 70, 30), acts=["Click"])
    page = Thing(95, "Body", (0, 100, 800, 500), [decoy], url="https://example.com/")
    w = window(old, page) if case == "web only" else window(old, button, page)
    bus = Bus(monkeypatch, w, kit="chromium", name="Google Chrome")
    monkeypatch.setattr(S, "_pid", lambda _: 4950 if case == "wrong bus" else 4949)
    monkeypatch.setattr(S.AtspiScreen, "_program", lambda self, name: "google-chrome")
    target = S.AtspiScreen(w.acc)
    info = WindowInfo(2, "Google Chrome", "Order", case in ("already there", "twins"), "google-chrome", 4949, "Chrome")
    other = FakeScreen(app="Firefox", bundle="firefox", browser=True)
    desk = FakeDesktop(target if info.current else other)
    native = object.__new__(LinuxDesktop)
    native._spi_module, native._stop = S, lambda: False
    native.stack = lambda: [info] + ([WindowInfo(3, "Chrome", "Order", pid=4949)] if case in ("two profiles", "twins") else [])
    monkeypatch.setattr(S, "windows", lambda: [(w.acc, 4949, "Chrome", "Order", False), (button.acc, 4949, "Chrome", "Order", False)])
    native._chrome = lambda pid: case != "spoof" and pid == 4949
    native.private = lambda _: case == "private"
    native.screen = lambda _: target
    def front(window):
        window.current, desk.front = True, target
    native.front = front
    desk.chrome_window = native.chrome_window
    brain = FakeBrain()
    p = Pilot(desk, None, lambda: brain, lambda web: brain, reflex=reflex, gate=gate)
    target.stopped = lambda: p.halted
    answer = bus.answer
    def change(a, iface, method, *args):
        got = answer(a, iface, method, *args)
        if method == "GetActions" and a == button.acc:
            if case == "focus changed":
                info.current, desk.front = False, other
            if case == "changed label":
                button.name = "Close tab"
            if case == "replaced":
                target.acc = S.Acc(":1.10", w.acc.path)
            if case == "stop":
                p.halt()
        if method == "DoAction":
            if case == "no proof":
                info.current, desk.front = False, other
            elif case == "unchanged tabs":
                w.name = "New Tab"
            else:
                old.states = ON
                new = Thing(37, "Untitled", states=ON | S.SELECTED)
                bus.note(new)
                w.kids.append(new)
            if case == "rejected":
                return False
        return got
    bus.answer = change
    for prefix in ("Open a new tab", "Open a new tab in Chrome"):
        assert p.run(prefix, quick=True) is None and not button.pressed
    result = p.run("Open a new Chrome tab" if info.current else "Open a new tab in Chrome.")
    success, uncertain = case in ("from Firefox", "already there"), case in ("no proof", "unchanged tabs", "rejected")
    assert result.status == ("done" if success else "unproven" if uncertain else "stopped" if case == "stop" else "fail"), result
    assert button.pressed == int(success or uncertain) and not decoy.pressed
    assert not brain.asked and not desk.did and not other.did


def test_mute_chromium_says_why(monkeypatch):
    w = window(title="Page - Chromium")
    Bus(monkeypatch, w, kit="Chromium", name="Chromium")
    s = S.AtspiScreen(w.acc)
    s.read()
    assert s.partial and "--force-renderer-accessibility" in s.hint


def test_dialog(monkeypatch):
    w = window(Thing(29, "Delete all orders?"), Thing(43, "Cancel", acts=["Click"]), role=16)
    Bus(monkeypatch, w)
    s = S.AtspiScreen(w.acc)
    s.read()
    assert s.dialog == ["Delete all orders?"]


def test_table_lines(monkeypatch):
    cells = [Thing(56, t, (x, y, 50, 20)) for y in (0, 20) for x, t in ((0, f"Item {y}"), (50, f"{y}.50"))]
    w = window(Thing(55, "", (0, 0, 100, 40), cells))
    Bus(monkeypatch, w)
    s = S.AtspiScreen(w.acc)
    assert list(rows(s)) == ["Item 0 · 0.50", "Item 20 · 20.50"] and s.rows[0].frame == Rect(0, 0, 100, 20)


def test_menu(monkeypatch):
    def item(name, key="", **more):
        return Thing(35, name, states=more.pop("states", S.ENABLED | S.SENSITIVE), acts=["Click"], key=key, **more)
    save, undo = item("Save", "s;<Alt>f:s;<Primary>s"), item("Undo", states=0)
    w = window(Thing(34, "", kids=[Thing(33, "File", kids=[save, Thing(33, "Export", kids=[item("PDF…")], states=0)]), Thing(33, "Edit", kids=[undo])]))
    Bus(monkeypatch, w)
    s = S.AtspiScreen(w.acc)
    s.read()
    assert s.menu_commands() == [["File", "Save"], ["File", "Export", "PDF…"], ["Edit", "Undo"]]
    assert s.shortcut(["File", "Save"]) == "ctrl+s" and s.command("Ctrl+S") == ["File", "Save"]
    s.menu(["file", "save"])
    assert save.pressed == 1
    for path, words in ((["Edit", "Undo"], "greyed"), (["File", "Fly"], "no menu command")):
        with pytest.raises(Trouble, match=words):
            s.menu(path)


@pytest.mark.parametrize("said, ours", [("s;<Alt>f:s;<Primary>s", "ctrl+s"), ("Ctrl+S", "ctrl+s"), ("S;;Ctrl+S", "ctrl+s"), ("E;;", ""), ("F5", "f5"), ("Alt+F", ""), ("Ctrl++", "ctrl++"), ("Shift+Ctrl+Z", "ctrl+shift+z"),
                                        ("<Primary><Shift>Page_Up", "ctrl+shift+pageup"), ("", ""), ("p", "")])
def test_shortcuts(said, ours):
    assert S._keys(said) == ours


def test_find(monkeypatch):
    a, b, c = (S.Acc(":1.1", f"/{n}") for n in "abc")
    monkeypatch.setattr(S, "windows", lambda wait=0: [(a, 5, "Editor", "one.txt - Editor", False), (b, 5, "Editor", "two.txt - Editor", True), (c, 9, "Mail", "Inbox", False)])
    monkeypatch.setattr(S, "_relatives", lambda pid: set())
    assert S.find(5, "one.txt — Editor") == a and S.find(5) == b and S.find(77, "Inbox") == c
    assert S.find(77, "Something else") is None and S.find(0, "") is None


def test_flags():
    assert S.app_flags("/usr/bin/google-chrome-stable") == ["--force-renderer-accessibility"] and S.app_flags("/usr/bin/gedit") == []


def test_gtk4_knows_dots_without_a_label(monkeypatch):
    """The letter at a place comes as a dot there, while the text itself is given away. So the text is not even asked for."""
    box = Thing(61, "", text="4711", shown="●●●●", attrs={"placeholder-text": "Door"}, states=ON | S.EDITABLE | S.FOCUSABLE)
    dot, plain = Thing(61, "List", text="● one", states=ON | S.EDITABLE), Thing(61, "Name", text="Ann", states=ON | S.EDITABLE)
    w = window(box, dot, plain)
    bus = Bus(monkeypatch, w, version="4.14")
    s = S.AtspiScreen(w.acc)
    got = rows(s)
    assert got["Door"].secret and not got["Door"].value and got["Name"].value == "Ann" and got["List"].value == "● one"
    assert not any(t is box and m == "GetText" for t, _, m in bus.asked)
    s._focus, box.states = box.acc, box.states | S.FOCUSED
    s.rows, s._ids = [], {}                                   # it was not in the rows
    assert s.focused().secret and not s.focused().value
    with pytest.raises(Trouble, match="password"):
        s._never_secret()


def test_qt_text_is_read(monkeypatch):
    """Qt gives nothing when more letters are asked for than there are."""
    w = window(Thing(61, "Notes", text="Dear all", states=ON | S.EDITABLE | S.MULTI_LINE))
    Bus(monkeypatch, w, kit="Qt", version="5.15")
    assert rows(S.AtspiScreen(w.acc))["Notes"].value == "Dear all"


def test_an_old_row_does_not_hide_a_popup(monkeypatch):
    """The row still says Germany, but by now it is set to France."""
    a, b = Thing(35, "Germany", states=S.SELECTED), Thing(35, "France", states=0)
    combo = Thing(11, "", rel=Thing(29, "Country"), kids=[Thing(33, "", kids=[a, b], states=0)], chosen=a)
    w = window(combo.rel, combo)
    Bus(monkeypatch, w)
    s = S.AtspiScreen(w.acc)
    s.read()
    row = next(r for r in s.rows if r.kind == "popup")
    assert row.value == "Germany"
    combo.chosen, a.states, b.states = b, 0, S.SELECTED
    s.set(row, "Germany")
    assert combo.chosen is a


class Keys:
    """Keys that come before the list is open are lost, as on a busy PC."""
    def __init__(self, bus, button, items, lost):
        self.bus, self.button, self.items, self.lost, self.at, self.log = bus, button, items, lost, 0, []

    def key(self, k):
        self.log.append(k)
        if self.lost and k == "down":
            self.lost -= 1
            return
        self.at = dict(home=0, down=min(self.at + 1, len(self.items) - 1)).get(k, self.at)
        for i, t in enumerate(self.items):
            t.states = ON | (S.SELECTED | S.FOCUSED if i == self.at else 0)
        if k == "enter":
            self.button.kids[0].name = self.items[self.at].name


@pytest.mark.parametrize("lost, ends", [(0, "Italy"), (2, "Italy"), (99, "Germany")])
def test_gtk4_popup_is_looked_at_before_enter(monkeypatch, lost, ends):
    items = [Thing(32, n, states=ON) for n in ("Germany", "France", "Spain", "Italy")]
    button = Thing(62, "", kids=[Thing(29, "Germany")], acts=["click"])
    combo = Thing(11, "", kids=[button, Thing(31, "", kids=items)], states=ON | S.EXPANDED)
    w = window(combo)
    w.states |= S.ACTIVE
    bus = Bus(monkeypatch, w, version="4.14")
    clock = iter(range(10 ** 6))
    monkeypatch.setattr(S.time, "monotonic", lambda: next(clock) * .01)
    keys = Keys(bus, button, items, lost)
    s = S.AtspiScreen(w.acc, hands=keys)
    s.read()
    row = next(r for r in s.rows if r.kind == "popup")
    if lost == 99:
        with pytest.raises(Trouble, match="left it"):
            s.set(row, "Italy")
        assert "enter" not in keys.log
    else:
        s.set(row, "Italy")
    assert s._shown(s._node(row)) == ends


class Line:
    made = []

    def __init__(self, at):
        self.at, self.sent = at, []
        Line.made.append(self)

    def send_message_with_reply(self, m, back, wait, require_main_loop):
        self.sent.append((m.get_member(), m.get_path()))
        return type("Late", (), {"block": lambda _: None})()

    def close(self): pass


def test_a_press_goes_on_a_line_of_its_own(monkeypatch):
    """A GTK 3 program that waits in dialog.run() takes nothing more from the line that brought the press."""
    import types
    pytest.importorskip("_dbus_bindings")
    import dbus.connection
    asked, at = [], "unix:path=/tmp/x/socket,guid=1"
    monkeypatch.setattr(S, "ask_all", lambda asks, wait=1.0: [asked.append(a[2]) or (at if a[2] == "GetApplicationBusAddress" else True) for a in asks])
    monkeypatch.setattr(dbus, "connection", types.SimpleNamespace(Connection=Line))
    Line.made.clear()
    press = (S.Acc(":1.9", "/org/a11y/atspi/accessible/7"), S.ACT, "DoAction", "i", 0)
    assert S.act_all([press], .05)[0].late and Line.made[0].sent == [("DoAction", press[0].path)] and "DoAction" not in asked
    at = "unixexec:path=/bin/true"                            # an address must not start a program
    assert S.act_all([press], .05) == [True] and len(Line.made) == 1 and asked[-1] == "DoAction"


class Info:
    def __init__(self, frame, **more):
        self.frame = frame
        vars(self).update(more)


@pytest.mark.parametrize("info, top, want", [
    (Info(Rect(30, 60, 1200, 900), scale=1.5), (0, 0, 800, 600), Rect(45, 120, 150, 30)),                                        # sway, Hyprland
    (Info(Rect(30, 6, 1200, 954), surface=Rect(30, 60, 1200, 900), scale=1.5), (0, 0, 800, 600), Rect(45, 120, 150, 30)),       # KWin draws a title bar
    (Info(Rect(30, 60, 1200, 900), scale=1.5, x11=True), (0, 0, 1200, 900), Rect(40, 100, 100, 20)),                             # an X11 program that counts pixels
    (Info(Rect(30, 60, 1600, 1200), buffer=Rect(4, 34, 1652, 1252)), (0, 0, 800, 600), Rect(50, 140, 200, 40)),                  # GNOME, twice as large
    (Info(Rect(30, 60, 1200, 900), scale=1.5), (0, 0, 852, 652), Rect(6, 81, 150, 30)),                                         # a shadow that belongs to the program
])
def test_places_on_a_scaled_screen(monkeypatch, info, top, want):
    w = window(Thing(43, "Pay", (10, 40, 100, 20), acts=["Click"]))
    w.at = top
    Bus(monkeypatch, w)
    s = S.AtspiScreen(w.acc, frame=lambda: info)
    assert rows(s)["Pay"].frame == want and s.frame == info.frame


def test_a_tab_never_leaves_the_box_that_is_written_in():
    """Typed with real keys, "\t " would go to the next button and press it."""
    from types import SimpleNamespace as N
    from unittest.mock import MagicMock
    from terp.atspi import AtspiScreen
    from terp.core import Row
    now, s = [""], MagicMock()
    s._node.return_value = N(role=61, acc=("x", "y"), web=True, above=lambda: ())
    s._role.return_value, s._state.return_value, s.whole.return_value = 61, 0, ""
    s._text.side_effect = lambda n: now[0]
    s._typed.side_effect = lambda t, lines=True: now.__setitem__(0, t)
    s._soon.side_effect = lambda f, wait: f()
    with pytest.MonkeyPatch.context() as m:
        m.setattr("terp.atspi.ask_all", lambda *a, **k: [None])
        AtspiScreen.set(s, Row(1, "area", "Text", web=True), "a\t b")
    assert s._typed.call_args[0][0] == "a     b"


def test_one_that_hangs_does_not_silence_the_others(monkeypatch):
    """On a real bus: the answer of the second was there all the time, while the first was waited for."""
    import os
    import shutil
    import signal
    import subprocess
    import time
    pytest.importorskip("dbus")
    if not shutil.which("dbus-daemon"):
        pytest.skip("no dbus-daemon")
    serve = "import sys, dbus, dbus.bus, dbus.lowlevel as L\nfrom gi.repository import GLib\nfrom dbus.mainloop.glib import DBusGMainLoop\nDBusGMainLoop(set_as_default=True)\nc = dbus.bus.BusConnection(sys.argv[1])\n" \
        "c.add_message_filter(lambda c, m: (c.send_message(L.MethodReturnMessage(m)), 0)[1] if m.get_type() == 1 else 1)\nprint(c.get_unique_name(), flush=True)\nGLib.MainLoop().run()"
    bus = subprocess.Popen(["dbus-daemon", "--session", "--nofork", "--nopidfile", "--print-address=1"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    apps = []
    try:
        at = bus.stdout.readline().strip()
        for _ in range(3):
            apps.append(subprocess.Popen([sys.executable, "-c", serve, at], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True))
        names = [p.stdout.readline().strip() for p in apps]
        monkeypatch.setattr(S, "_where", lambda: at)
        monkeypatch.setattr(S, "_lines", [])
        os.kill(apps[0].pid, signal.SIGSTOP)
        t = time.monotonic()
        got = S.ask_all([(S.Acc(n, "/x"), "a.b", "Hello", "") for n in names for _ in range(50)], .4)
        assert time.monotonic() - t < 1.2
        assert all(isinstance(v, S.No) and v.late for v in got[:50]) and not any(isinstance(v, S.No) for v in got[50:])
        for line in S._lines:
            line.close()
    finally:
        for p in [*apps, bus]:
            p.kill()
            p.wait()


def firefox(monkeypatch, *in_page, more=()):
    """Firefox gives no text at all to whoever asks for more letters than there are."""
    page = Thing(95, "Shop", (0, 40, 800, 500), in_page)
    w = window(*more, page, title="Shop — Mozilla Firefox")
    bus = Bus(monkeypatch, w, kit="Gecko", version="162.0", name="Firefox")
    usual = bus.answer

    def answer(a, iface, method, sig="", *args):
        t = bus.all.get(a)
        assert method not in ("GetActions", "GetKeyBinding")                    # Thunderbird 162 ends when it is asked this about a menu command
        if t and method == "Get" and args[1] == "NActions":
            return len(t.acts or ())
        if t and method == "GetName" and iface == S.ACT:
            return t.acts[args[0]] if t.acts else ""
        if t and method == "GetText" and t.text is not None and args[1] > len(t.text):
            return ""
        return usual(a, iface, method, sig, *args)
    bus.answer = answer
    return S.AtspiScreen(w.acc), bus


def test_firefox_page(monkeypatch):
    link = Thing(88, "second page", (0, 50, 100, 20), acts=["jump"], states=ON | S.FOCUSABLE)
    box = Thing(61, "Name", (0, 50, 100, 20), text="Ann", states=ON | S.EDITABLE | S.FOCUSABLE)
    shown = Thing(61, "Password", (0, 50, 100, 20), text="hunter2", states=ON | S.EDITABLE | S.FOCUSABLE)
    tick = Thing(7, "Gift", (0, 50, 100, 20), acts=["check"])
    popup = Thing(11, "Country", (0, 50, 100, 20), rel=Thing(29, "Country Germany"), attrs={"valuetext": "Germany"}, acts=["open"])
    day = Thing(12, "Day", (0, 50, 100, 20), text="Month/Year", states=ON | S.EDITABLE | S.MULTI_LINE, kids=[Thing(52, "Month", (0, 50, 100, 20), attrs={"valuetext": "05"}), Thing(52, "Year", (0, 50, 100, 20), attrs={"valuetext": "2031"})])
    s, bus = firefox(monkeypatch, Thing(73, "", (0, 50, 100, 20), text=f"Read the {S.HOLE} first.", kids=[link]), Thing(54, "", (0, 50, 100, 20), text="Nothing sent"), box, shown, tick, popup, popup.rel, day)
    s.read()
    said = [r.label for r in s.rows if r.kind == "text"]
    assert "Read the second page first." in said and "Nothing sent" in said
    got = {(r.label, r.kind): r for r in s.rows}
    assert got["Name", "field"].value == "Ann" and got["Country", "popup"].value == "Germany" and got["Day", "field"].value == "05/2031"
    assert got["Password", "field"].secret and "hunter2" not in repr(s.rows)
    s.press(got["second page", "link"])
    s.set(got["Gift", "checkbox"], "on")
    assert link.pressed == 1 and tick.pressed == 1


def test_firefox_menu(monkeypatch):
    new, off = Thing(35, "New Tab", acts=["click"]), Thing(35, "Share", acts=["click"], states=S.SHOWING | S.VISIBLE)
    file = Thing(33, "File", acts=["click"], kids=[new, off], states=S.VISIBLE | S.SENSITIVE)
    s, bus = firefox(monkeypatch, more=[Thing(64, "", kids=[Thing(34, "", kids=[file], states=S.VISIBLE)])])
    s.menu(["File", "New Tab"])
    assert file.pressed == 1 and new.pressed == 1
    with pytest.raises(Trouble, match="greyed"):
        s.menu(["File", "Share"])
    with pytest.raises(Trouble, match="no menu command"):
        s.menu(["File", "Nothing"])


def test_spreadsheet(monkeypatch):
    """A sheet has more than a thousand million cells. Only those in sight are asked for, and nobody looks through all of them for the cursor."""
    from types import SimpleNamespace

    cells = {(y, x): Thing(56, f"{'ABCDEF'[x]}{y + 1}", (x * 50, 100 + y * 20, 50, 20), text="") for y in range(10) for x in range(6)}
    cells[1, 2].text = "Lamp"
    table = Thing(55, "Sheet1", (0, 100, 300, 200), states=ON | S.EDITABLE | S.MANAGES)
    button = Thing(43, "Sort", states=ON | S.FOCUSABLE)
    w = window(button, table, title="Prices — LibreOffice Calc")
    bus = Bus(monkeypatch, w, name="soffice")
    for c in cells.values():
        c.up = table
        bus.note(c)
    usual = bus.answer

    def answer(a, iface, method, sig="", *args):
        if a == button.acc and method == "GrabFocus":
            return True  # acknowledgement alone doesn't say which control has focus
        if bus.all.get(a) is table:
            if method == "Get" and args[1] == "ChildCount":
                return 2 ** 31 - 1
            if method == "GetAccessibleAt":
                return cells[args].acc
            if method == "GetAccessibleAtPoint":
                return cells[min(9, (args[1] - 100) // 20), min(5, args[0] // 50)].acc
            assert method not in ("GetChildren", "GetMatches")
        return usual(a, iface, method, sig, *args)
    bus.answer = answer
    s = S.AtspiScreen(w.acc)
    s.bundle = "soffice.bin"
    s.read()
    got = {r.label: r for r in s.rows}
    assert got["C2"].kind == "field" and got["C2"].value == "Lamp" and got["A1"].value == ""
    assert "F9" not in got and len(got) < 40
    s._focus = None
    assert s._never_secret() is None and not any(m == "GetMatches" for _, _, m in bus.asked)
    with pytest.raises(Trouble, match="real keys"):
        s.set(got["A1"], "5")

    assert s._cells and not any(r.kind == "checkbox" for r in s.rows)
    sent = []
    s.hands = SimpleNamespace(type=sent.append, key=sent.append)
    monkeypatch.setattr(s, "_ahead", lambda: True)
    monkeypatch.setattr(s, "_focused", lambda: pytest.fail("ordinary cell typing searched for focus"))
    s.type("Lamp shade")
    assert sent == ["Lamp shade"]

    s.frame = None  # toolbar button without an AT-SPI action or pointer fallback
    for wrong in (None, cells[0, 0].acc):
        monkeypatch.setattr(s, "_focused", lambda: wrong)
        with pytest.raises(Unsure):
            s.press(got["Sort"])
    assert sent == ["Lamp shade"]
    button.states |= S.FOCUSED
    monkeypatch.setattr(s, "_focused", lambda: button.acc)
    s.press(got["Sort"])
    assert sent == ["Lamp shade", "space"]


def test_a_program_that_terp_started_is_not_terp_itself(monkeypatch):
    """Both run in Python then, and one is the parent of the other."""
    import os
    mine = S.Acc(":1.1", "/bar")
    monkeypatch.setattr(S, "windows", lambda wait=.6: [(mine, os.getpid(), "TerpPilot", "TerpPilot marks", False)])
    monkeypatch.setattr(S, "_relatives", lambda pid: {os.getpid()})
    assert S.find(999, "Practice paint", "Python") is None and S.find(os.getpid(), "TerpPilot marks") == mine


@pytest.mark.parametrize("change", ["mixed", "lost", "disabled", "unreadable", "changed", "hold", "type", "same", "shortcut", "field"])
def test_keys_check_the_live_checkbox_after_raising_the_window(monkeypatch, change):
    from types import SimpleNamespace

    box = Thing(7, "Notifications", states=ON | S.FOCUSED, acts=["click"])
    field = Thing(61, "Message", (0, 45, 120, 30), text="Hi", states=ON | S.EDITABLE)
    w = window(box, field)
    Bus(monkeypatch, w, version="4.10")
    sent = []
    hands = SimpleNamespace(key=sent.append, hold=lambda k, _: sent.append(k), type=sent.append)
    s = S.AtspiScreen(w.acc, hands=hands)
    s.pid = 42
    assert rows(s)["Notifications"].selected is False

    def front(*_):
        if change != "same":
            box.states = {"lost": ON, "disabled": S.FOCUSED, "unreadable": 0, "changed": ON | S.FOCUSED | S.CHECKED}.get(
                change, ON | S.FOCUSED | S.CHECKED | S.INDETERMINATE)
        if change == "field":
            field.states |= S.FOCUSED
            box.states &= ~S.FOCUSED
        return hands
    monkeypatch.setattr(s, "_front", front)
    monkeypatch.setattr(s, "_focused", lambda: field.acc if change == "field" else box.acc)
    monkeypatch.setattr(s, "_place", lambda: s.frame)
    if change in ("same", "shortcut", "field"):
        if change == "field":
            s.type("Hi there")
            assert sent == ["Hi there"]
        else:
            key = "ctrl+s" if change == "shortcut" else "space"
            s.key_press(key)
            assert sent == [key]
        return
    with pytest.raises(Unsure, match="checkbox"):
        if change == "hold":
            s.touch({"do": "hold", "keys": "Shift+SpaceBar"})
        elif change == "type":
            s.type("Hi there")
        else:
            s.key_press("SpaceBar")
    assert not sent


@pytest.mark.parametrize("moved", [False, True])
def test_press_by_key_checks_where_focus_landed(monkeypatch, moved):
    from types import SimpleNamespace

    box = Thing(7, "Notifications", states=ON | S.FOCUSED | S.INDETERMINATE)
    button = Thing(43, "Next", (0, 45, 120, 30), states=ON | S.FOCUSABLE)
    w = window(box, button)
    bus = Bus(monkeypatch, w, version="4.10")
    sent = []
    s = S.AtspiScreen(w.acc, hands=SimpleNamespace(key=sent.append))
    s.pid = 42
    target = rows(s)["Next"]
    s.frame = None  # no pointer fallback
    answer = bus.answer
    def reply(a, iface, method, *args):
        if a == button.acc and method == "GrabFocus":
            if moved:
                button.states |= S.FOCUSED
                box.states &= ~S.FOCUSED
            return True
        return answer(a, iface, method, *args)
    bus.answer = reply
    monkeypatch.setattr(s, "_ahead", lambda: True)
    monkeypatch.setattr(s, "_focused", lambda: button.acc if button.states & S.FOCUSED else box.acc)
    if moved:
        s.press(target)
        assert sent == ["space"]
    else:
        with pytest.raises(Unsure):
            s.press(target)
        assert not sent


@pytest.mark.parametrize("extra", [0, S.CHECKED, S.PRESSED])
def test_checklist_indeterminate_is_neither_on_nor_off(monkeypatch, extra):
    box = Thing(7, "Item", states=ON | S.INDETERMINATE | extra, acts=["click"])
    w = window(box)
    Bus(monkeypatch, w, version="4.10")
    s = S.AtspiScreen(w.acc)
    s.pid = 42
    row = rows(s)["Item"]
    assert row.selected is None
    assert Checklist.start(s, 1, lambda _: False) is None
    for value in ("on", "off"):
        with pytest.raises(Trouble):
            s.set(row, value)
    assert box.pressed == 0


@pytest.mark.parametrize("change", ["mixed", "disabled", "already checked", "mixed after press", "checked"])
def test_checklist_state_at_dispatch_and_readback(monkeypatch, change):
    box = Thing(7, "Item", acts=["click"])
    w = window(box)
    bus = Bus(monkeypatch, w, version="4.10")
    s = S.AtspiScreen(w.acc)
    s.pid = 42
    row = rows(s)["Item"]
    checklist = Checklist.start(s, 1, lambda _: False)
    assert checklist and checklist.remaining(row.id)
    if change in ("mixed", "disabled", "already checked"):
        # The state can change while fetching the available actions.
        answer = bus.answer
        def changed(a, iface, method, *args):
            reply = answer(a, iface, method, *args)
            if a == box.acc and method == "GetActions":
                box.states = {"mixed": ON | S.CHECKED | S.INDETERMINATE, "disabled": S.VISIBLE | S.SHOWING,
                              "already checked": ON | S.CHECKED}[change]
            return reply
        bus.answer = changed
        with pytest.raises(Trouble):
            s.press(row)
        assert not box.pressed
    else:
        s.press(row)
        assert box.pressed == 1 and box.states & S.CHECKED
        if change == "mixed after press":
            box.states |= S.INDETERMINATE
        s.read()
        if change == "checked":
            assert checklist.check(s, row.id) and checklist.progress == 1
        else:
            with pytest.raises(Unsure):
                checklist.check(s, row.id)
            assert checklist.progress == 0


def test_a_form_that_is_still_changing(monkeypatch):
    """After a press on another entry of a list the box shows the old choice for a moment. That it is the wanted one already means nothing yet."""
    w, asked = window(Thing(7, "Gift wrap", acts=["click"])), []
    Bus(monkeypatch, w)
    s = S.AtspiScreen(w.acc)
    s.read()
    row = next(r for r in s.rows if r.kind == "checkbox")
    answers = iter([S.CHECKED | ON] * 2 + [ON] * 3)
    monkeypatch.setattr(s, "_state", lambda a: next(answers, S.CHECKED | ON))
    monkeypatch.setattr(s, "press", lambda r: asked.append(r.label))
    s.set(row, "on")
    assert asked == ["Gift wrap"]


def test_one_paragraph_of_a_letter_is_not_all_of_it(monkeypatch):
    """Ctrl+A in Writer or in a mail takes the whole letter. Setting one paragraph must leave the others."""
    kids = [Thing(73, "", (0, 40 + 30 * i, 700, 20), text=t, locked=True, states=ON | S.EDITABLE | S.FOCUSABLE) for i, t in enumerate(("Dear Maya", "See you at 8"))]
    page = Thing(95, "Letter", (0, 40, 800, 500), kids, states=ON | S.EDITABLE | S.FOCUSABLE, text=S.HOLE * 2)
    s, bus = firefox(monkeypatch, more=[page])
    keys = []

    class Hands:
        def key(self, combo): keys.append(combo)
        def type(self, text): keys.append(text)
    s.hands = Hands()
    s.activate = lambda: None
    s.read()
    monkeypatch.setattr(s, "_ahead", lambda: True)
    with pytest.raises(Trouble, match="just this part"):                    # this app does not let a part be selected: then nothing is typed
        s.set(next(r for r in s.rows if r.value == "See you at 8"), "See you at 9")
    assert keys == []


def test_a_tab_is_never_a_key():
    from unittest.mock import MagicMock
    from terp.atspi import AtspiScreen
    s = MagicMock(bundle="firefox")
    s.stopped.return_value = False
    AtspiScreen._typed(s, "hello\t and\t\t more")
    assert "".join(c[0][0] for c in s.hands.type.call_args_list) == "hello  and   more" and not s.hands.key.called

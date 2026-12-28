"""Search-field origin binding against a synthetic AT-SPI tree. No D-Bus or desktop."""
import pytest

from test_atspi import Bus, ON, S, Thing, window


URL = "https://mail.google.com/mail/u/0/"



@pytest.mark.parametrize("change", ["none", "navigation", "focus", "edit", "hidden", "declined", "stop"])
def test_site_write_uses_one_verified_node_even_if_focus_changes(monkeypatch, change):
    s, row, page, panel, field, bus = fixture(monkeypatch)
    origin = s.search_origin(row)
    assert origin
    original = bus.answer
    def simulate(acc, interface, method, *args):
        if acc == field.acc and method == "GrabFocus":
            if change != "focus":
                field.states |= S.FOCUSED
            if change == "navigation":
                page.url = "https://unrelated.invalid/"
            if change == "edit":
                field.text = "user changed this"
            if change == "hidden":
                field.states &= ~S.SHOWING
            if change == "declined":
                field.locked = True
            if change == "stop":
                s.stopped = lambda: True
            return True
        return original(acc, interface, method, *args)
    bus.answer = simulate
    bus.asked.clear()
    def write():
        s.set_search(row, origin, "Amber Finch", lambda: True)
    if change == "none":
        write()
        assert field.text == "Amber Finch"
    else:
        with pytest.raises(S.Halt if change == "stop" else S.Unsure):
            write()
        assert field.text in ("", "user changed this")
    writes = [t for t, i, name in bus.asked if name == "SetTextContents"]
    assert writes == ([field] if change in ("none", "declined") else [])



@pytest.mark.parametrize("change", ["none", "focus", "url", "front", "value", "field", "stop"])
def test_end_to_end_named_search_revalidates_at_dispatch(monkeypatch, change):
    from types import SimpleNamespace
    from fake import FakeDesktop, FakeBrain
    from terp import gate, reflex
    from terp.pilot import Pilot
    s, row, page, panel, field, bus = fixture(monkeypatch)
    keys, approvals = [], []
    s.hands = SimpleNamespace(key=keys.append)
    desktop = FakeDesktop(s)
    planner = FakeBrain()
    p = Pilot(desktop, None, lambda: planner, lambda web: planner, gate=gate, reflex=reflex,
              approve=lambda prompt: approvals.append(prompt) or True)
    original = bus.answer
    def simulate(acc, interface, method, *args):
        if acc == field.acc and method == "GrabFocus":
            field.states |= S.FOCUSED
            return True
        return original(acc, interface, method, *args)
    bus.answer = simulate
    submit = s.submit_search
    def dispatch(box, origin, value, front):
        if change == "focus":
            field.states &= ~S.FOCUSED
        if change == "url":
            page.url = "https://unrelated.invalid/"
        if change == "front":
            front = lambda: False
        if change == "value":
            field.text = "Other"
        if change == "field":
            field.name = "Compose"
        if change == "stop":
            s.stopped = lambda: True
        return submit(box, origin, value, front)
    s.submit_search = dispatch
    result = p.run("Search Gmail for Amber Finch")
    assert result.status == ("done" if change == "none" else "stopped" if change == "stop" else "unproven"), (result, p.wrong)
    assert keys == (["enter"] if change == "none" else [])
    assert field.text == ("Other" if change == "value" else "Amber Finch")
    assert not (desktop.did or planner.asked) and approvals
    assert sum(m == "SetTextContents" for _, _, m in bus.asked) == 1


def fixture(monkeypatch, layout="top", kit="Gecko"):
    field = Thing(61, "Search mail", (20, 165, 340, 25), text="", states=ON | S.EDITABLE | S.FOCUSABLE)
    panel = Thing(39, "Tools", (10, 140, 450, 140), [field])
    child = Thing(S.WEB, "Frame", (0, 130, 500, 330), [panel], url="https://embedded.invalid/")
    page = Thing(S.WEB, "Inbox", (0, 100, 800, 500), [panel], url=URL)
    tops = [page]
    if layout in ("nested", "same", "empty"):
        page.kids = [child]
        if layout in ("same", "empty"):
            child.url = URL
        if layout == "empty":
            page.url = ""
    elif layout == "sibling":
        page.kids = []
        tops.append(child)
    elif layout == "toolbar":
        page.kids = []
        tops.append(panel)
    w = window(*tops)
    bus = Bus(monkeypatch, w, kit=kit, name="Firefox" if kit == "Gecko" else "Chromium")
    screen = S.AtspiScreen(w.acc)
    screen.read()
    row = next(r for r in screen.rows if r.label == "Search mail")
    return screen, row, page, panel, field, bus


@pytest.mark.parametrize("kit", ["Gecko", "Chromium"])
def test_search_origin_uses_the_live_document_and_field(monkeypatch, kit):
    s, r, page, _, field, bus = fixture(monkeypatch, kit=kit)
    bound = URL, page.acc, field.acc
    bus.asked.clear()
    assert s.search_origin(r) == bound
    assert all(method not in ("GetText", "SetTextContents", "DoAction") for _, _, method in bus.asked)
    field.text = "Amber Finch"
    s.read()
    assert s.search_origin(r) is None
    assert s.search_origin(next(row for row in s.rows if row.id == r.id)) == bound


@pytest.mark.parametrize("layout", ["nested", "same", "empty", "sibling", "toolbar"])
def test_search_origin_rejects_fields_outside_the_top_document(monkeypatch, layout):
    s, r, *_ = fixture(monkeypatch, layout)
    assert s.url == URL and s.host == "mail.google.com" and not s.partial
    assert s.search_origin(r) is None


@pytest.mark.parametrize("change", [
    "missing page", "missing field", "private", "partial", "native", "stale row", "secret", "disabled",
    "new document", "lost URL", "removed field", "moved field", "moved panel", "changed role", "new document ancestor",
    "disabled field", "hidden field", "read-only", "hidden page", "defunct page", "changed label", "changed hint",
    "changed placeholder", "dead bus", "privacy changed",
])
def test_search_origin_fails_closed_on_stale_or_incomplete_state(monkeypatch, change):
    s, r, page, panel, field, bus = fixture(monkeypatch)
    assert s.search_origin(r) == (URL, page.acc, field.acc)
    match change:
        case "missing page": s._pagenode = None
        case "missing field": s._nodes.pop(r.id)
        case "private": s._private = True
        case "partial": s.partial = True
        case "native": s.is_browser = False
        case "stale row": s.read()
        case "secret": r.secret = True
        case "disabled": r.enabled = False
        case "new document": page.url = URL + "other"
        case "lost URL": page.url = ""
        case "removed field": bus.all.pop(field.acc)
        case "moved field": field.up = page
        case "moved panel": panel.up = page.up
        case "changed role": field.role = S.SECRET
        case "new document ancestor": panel.role = S.WEB
        case "disabled field": field.states &= ~(S.ENABLED | S.SENSITIVE)
        case "hidden field": field.states &= ~S.SHOWING
        case "read-only": field.states |= S.READ_ONLY
        case "hidden page": page.states &= ~S.SHOWING
        case "defunct page": page.states |= S.DEFUNCT
        case "changed label": field.name = "Message"
        case "changed hint": field.about = "Post"
        case "changed placeholder": field.attrs = {"placeholder-text": "Post"}
        case "dead bus": bus.dead = True
        case "privacy changed": s.is_private = lambda look: look.host == "mail.google.com"
    assert s.search_origin(r) is None


@pytest.mark.parametrize("kind", ["popup", "lookalike", "private", "delayed", "stop", "changed"])
def test_chrome_omnibox_and_delayed_focus(monkeypatch, kind):
    field = Thing(61, "Search mail", (20, 165, 340, 25), text="", states=ON | S.EDITABLE | S.FOCUSABLE)
    internal = "chrome://omnibox-popup.top-chrome/omnibox_popup_aim.html"
    if kind == "lookalike":
        internal = "https://omnibox-popup.top-chrome/omnibox_popup_aim.html"
    popup = Thing(S.WEB, "Omnibox", (0, 40, 800, 50), url=internal)
    page = Thing(S.WEB, "Inbox", (0, 100, 800, 500), [field], url=URL)
    w = window(popup, page)
    bus = Bus(monkeypatch, w, kit="Chromium", name="Chromium")
    s = S.AtspiScreen(w.acc, is_private=lambda look: kind == "private" and look.url == URL)
    if kind == "private":
        with pytest.raises(S.Trouble, match="private"):
            s.read()
        assert s.private_now and not s.url and not s.rows
        assert not any(t is field for t, *_ in bus.asked)
        return
    s.read()
    row = next(r for r in s.rows if r.label == "Search mail")
    bound = s.search_origin(row)
    if kind == "lookalike":
        assert s.url == internal and not bound
        return
    assert s.url == URL and bound == (URL, page.acc, field.acc)
    if kind == "popup":
        return

    original = bus.answer
    states = []

    def delayed(acc, interface, method, *args):
        if acc == field.acc:
            if method == "GrabFocus":
                states.append("requested")
                return True
            if states and method == "GetState":
                states.append("read")
                if len(states) == 2 and kind == "stop":
                    s.stopped = lambda: True
                if len(states) == 3:
                    field.states |= S.FOCUSED
                    if kind == "changed":
                        page.url = "https://unrelated.invalid/"
        return original(acc, interface, method, *args)
    bus.answer = delayed
    if kind == "delayed":
        s.set_search(row, bound, "Amber Finch", lambda: True)
        assert field.text == "Amber Finch"
    else:
        with pytest.raises(S.Halt if kind == "stop" else S.Unsure):
            s.set_search(row, bound, "Amber Finch", lambda: True)
        assert field.text == ""
    assert states.count("requested") == 1
    assert sum(m == "SetTextContents" for _, _, m in bus.asked) == int(kind == "delayed")


def test_unsupported_direct_edit_never_types_or_retries(monkeypatch):
    s, row, _, _, field, bus = fixture(monkeypatch, kit="Chromium")
    origin = s.search_origin(row)
    original = bus.answer
    writes = []

    def unsupported(acc, interface, method, *args):
        if acc == field.acc and method == "GrabFocus":
            field.states |= S.FOCUSED
            return True
        if acc == field.acc and method == "SetTextContents":
            writes.append(acc)
            return S.No("org.freedesktop.DBus.Error.UnknownMethod")
        return original(acc, interface, method, *args)

    bus.answer = unsupported
    s.hands = object()  # Any call to send keys fails the test.
    with pytest.raises(S.Unsure, match="direct editing"):
        s.set_search(row, origin, "Amber Finch", lambda: True)
    assert writes == [field.acc] and field.text == ""


@pytest.mark.parametrize("change", ["published", "stop", "focus", "value", "url", "missing"])
def test_firefox_waits_for_exact_text_without_reapplying(monkeypatch, change):
    s, row, page, _, field, bus = fixture(monkeypatch)
    origin = s.search_origin(row)
    original = bus.answer
    reads = []
    writes = []

    def delayed(acc, interface, method, *args):
        if acc == field.acc:
            if method == "GrabFocus":
                field.states |= S.FOCUSED
                return True
            if method == "SetTextContents":
                writes.append(acc)
                return True
            if method == "GetText" and writes:
                reads.append(acc)
                if len(reads) == 1:
                    if change == "stop":
                        s.stopped = lambda: True
                    if change == "focus":
                        field.states &= ~S.FOCUSED
                    if change == "url":
                        page.url = "https://other.invalid/"
                    if change == "value":
                        return "Other text"
                    return ""
                if change != "missing":
                    field.text = "Amber Finch"
        return original(acc, interface, method, *args)

    bus.answer = delayed
    if change == "published":
        s.set_search(row, origin, "Amber Finch", lambda: True)
        assert len(reads) == 2 and field.text == "Amber Finch"
    else:
        with pytest.raises(S.Halt if change == "stop" else S.Unsure):
            s.set_search(row, origin, "Amber Finch", lambda: True)
        assert field.text == ""
    assert writes == [field.acc]

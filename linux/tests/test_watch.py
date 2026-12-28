"""Waiting for something in a window, and what reads like a no."""
import pytest
from fake import FakeScreen, form, row

from terp.core import Trouble
from terp.watch import Watch, bad, ongoing


def bar(v): return FakeScreen([row(9, "progress", "Copying", v)])


def test_ongoing_watch_requires_confirmed_clear_and_confirmed_reappearance():
    s = FakeScreen([row(1, "text", "Ready")])
    w = Watch(s, shows="Failed", repeat=True)
    w.since -= 7 * 3600
    def read(label, partial=False):
        s.swap(1, label=label)
        s.partial = partial
        return w.look()[0]
    assert read("Failed") == "nothing"
    assert read("Failed") == "happened"
    for label, partial in [("Failed", False), ("Ready", True), ("Ready", True), ("Failed", False),
                           ("Ready", False), ("Failed", False), ("Failed", False)]:
        assert read(label, partial) == "nothing"
    assert read("Ready") == read("Ready") == read("Failed") == "nothing"
    assert read("Failed") == "happened"
    s.key += 1
    assert read("Failed") == "lost"


def test_ongoing_watch_ignores_old_text_and_secret_fields():
    s = FakeScreen([row(1, "text", "Failed")])
    w = Watch(s, shows="Failed", repeat=True)
    assert w.look()[0] == w.look()[0] == "nothing"
    s.rows = [row(2, "field", "Failed", secret=True)]
    assert all(w.look()[0] == "nothing" for _ in range(4))
    s.rows = [row(1, "text", "Failed")]
    assert w.look()[0] == "nothing" and w.look()[0] == "happened"


@pytest.mark.parametrize("phrase,other", [("C++ build failed", "C build failed"), ("C# build failed", "C build failed"),
                                          ("Error 1.2", "Error 1 2"), ("Build failed!", "Build failed"),
                                          ("Build Succeeded", "Build: Succeeded")])
def test_ongoing_watch_keeps_literal_punctuation(phrase, other):
    s = FakeScreen([row(1, "text", other)])
    requested = ongoing(f'Tell me every time this window says "{phrase}"')
    assert requested == phrase
    w = Watch(s, shows=requested, repeat=True)
    assert not w.present
    assert w.look()[0] == w.look()[0] == "nothing"
    s.swap(1, label=f"Log: {phrase.upper()}.")
    assert w.look()[0] == "nothing" and w.look()[0] == "happened"


@pytest.mark.parametrize("switch", [1, 2])
def test_ongoing_watch_rejects_tab_change_during_registration(switch):
    s = FakeScreen([row(1, "tab", "Log", selected=True)])
    s.tab_identity = lambda: "original"
    s.partial = True
    def change(screen):
        if screen.reads == switch:
            screen.tab_identity = lambda: "other"
            screen.partial = False
    s.on_read = change
    with pytest.raises(Trouble, match="tab"):
        Watch(s, shows="Failed", repeat=True)
    assert s.reads == switch


@pytest.mark.parametrize("replacement", ["other-tab", None])
def test_ongoing_watch_loses_the_native_tab_even_when_its_row_is_reused(replacement):
    s = FakeScreen([row(1, "tab", "Log", selected=True), row(2, "text", "Ready")])
    s.tab_identity = lambda: "original-tab"
    w = Watch(s, shows="Failed", repeat=True)
    s.swap(2, label="Failed")
    assert w.look()[0] == "nothing"
    # A new read can reuse the row number and label for a different accessible.
    s.on_read = lambda screen: setattr(screen, "tab_identity", lambda: replacement)
    assert w.look()[0] == "lost"


def test_ongoing_watch_requires_one_selected_tab_and_stays_on_it():
    s = FakeScreen([row(1, "tab", "First"), row(2, "tab", "Second")])
    with pytest.raises(Trouble):
        Watch(s, shows="Failed", repeat=True)
    s.swap(1, selected=True)
    w = Watch(s, shows="Failed", repeat=True)
    assert w.look()[0] == "nothing"
    s.swap(1, selected=False)
    s.swap(2, selected=True)
    assert w.look()[0] == "lost"
    s.swap(1, selected=True)
    with pytest.raises(Trouble):
        Watch(s, shows="Failed", repeat=True)


def test_a_bar():
    s = bar("40%")
    w = Watch(s)
    assert w.what == "Copying in Notes" and w.look()[0] == "nothing"
    s.swap(9, value="100%")
    assert w.look()[0] == "nothing"                 # once may be a window being drawn anew
    assert w.look() == ("happened", "It's done in Notes")


def test_gone_too_early():
    s = bar("12%")
    w = Watch(s)
    s.rows = []
    w.look()
    what, t = w.look()
    assert what == "happened" and "12%" in t and "check" in t and "done" not in t


def test_only_for_a_moment():
    s = bar("90%")
    w, old = Watch(s), s.rows
    for rows in ([], old, []):
        s.rows = rows
        assert w.look()[0] == "nothing"


def test_words():
    s = FakeScreen(form())
    with pytest.raises(Trouble):
        Watch(s, shows="Save draft")
    with pytest.raises(Trouble):
        Watch(s, gone="nowhere")
    with pytest.raises(Trouble):
        Watch(s)
    w = Watch(s, shows="Build complete")
    for label, what in (("Build not complete.", "nothing"), ("Build completed", "nothing"), ("Build complete.", "happened")):
        s.rows = form() + [row(7, "text", label)]
        w.look()
        assert w.look()[0] == what
    w = Watch(s, gone="Build complete")
    s.rows = form()
    s.partial = True
    w.whole -= 99
    w.look()
    assert w.look()[0] == "nothing"                 # it may only not have been read
    s.partial = False
    w.look()
    assert w.look()[0] == "happened"


def test_one_time_appearance_matches_consecutive_visible_words():
    s = FakeScreen([row(1, "text", "Rebuild: Succeeded"), row(2, "text", "Build: Not Succeeded"),
                    row(3, "text", "Build: Succeeded", secret=True), row(4, "field", "Notes", "Build: Succeeded")])
    w = Watch(s, shows="Build Succeeded")
    assert w.look()[0] == w.look()[0] == "nothing"
    s.swap(1, label="Build: Succeeded")
    s.partial = True
    assert w.look()[0] == "nothing" and w.look()[0] == "happened"


def test_one_time_registration_and_disappearance_agree_on_punctuation():
    s = FakeScreen([row(1, "text", "Build: Succeeded")])
    with pytest.raises(Trouble, match="already says"):
        Watch(s, shows="Build Succeeded")
    w = Watch(s, gone="Build Succeeded")
    s.swap(1, label="BUILD:", value="Succeeded!")
    assert w.look()[0] == w.look()[0] == "nothing"
    s.rows = []
    assert w.look()[0] == "nothing" and w.look()[0] == "happened"


def test_own_typing_is_no_news():
    s = FakeScreen(form())
    w = Watch(s, shows="Build complete")
    s.swap(1, value="Build complete")
    w.look()
    assert w.look()[0] == "nothing"


def test_a_window_that_is_gone():
    s = FakeScreen(form())
    w = Watch(s, shows="Ready")
    s.gone = Trouble("gone")
    assert [w.look()[0] for _ in range(5)] == ["nothing"] * 4 + ["lost"]


@pytest.mark.parametrize("t", ["Invalid date", "The name is already taken", "Could not be sent", "Bitte geben Sie einen Namen ein", "Must be a number"])
def test_a_no(t): assert bad(t)


@pytest.mark.parametrize("t", ["Saved", "No errors", "0 problems found", "Without any issues", "3 orders", "Ada, Brass gear, 2"])
def test_no_no(t): assert not bad(t)

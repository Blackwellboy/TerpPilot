"""Delayed local replies with a real Pilot, app event queue and disposable History."""
from types import SimpleNamespace
import threading

import pytest

from fake import FakeBrain, FakeDesktop, FakeScreen, FakeServices
from terp import wiring
from terp.app import Assistant, Next
from terp.core import Outcome
from terp.pilot import Pilot
from terp.services.history import History
from terp.services.store import Settings, Store


@pytest.fixture
def session(tmp_path, monkeypatch):
    settings = Settings(Store(tmp_path))
    settings.set(brain="server", server_model="before", speaks=False)
    with monkeypatch.context() as m:
        # Drive the real worker queue manually to choose completion order.
        m.setattr(wiring, "own_log", lambda: None)
        m.setattr(wiring, "threading", SimpleNamespace(
            Event=threading.Event, Lock=threading.Lock, RLock=threading.RLock,
            Thread=lambda **kw: SimpleNamespace(start=lambda: None)))
        parts = wiring.Parts(settings)
    parts.desktop = FakeDesktop(FakeScreen([], app="Worksheet"))
    parts.services = FakeServices()
    parts.services.history = History(Store(tmp_path))
    parts.shut = lambda s: False
    app = parts.app = Assistant(parts)
    settings.on_change(parts._changed)
    return app


def process(app, until=lambda: True):
    for _ in range(50):
        if until() and app._line.empty():
            return
        fn, args, kw = app._line.get(timeout=3)
        fn(*args, **kw)
    pytest.fail("the synthetic app did not settle")


def workers(app, reverse=False):
    while not app.parts.work.empty():
        jobs = []
        while not app.parts.work.empty():
            jobs.append(app.parts.work.get_nowait())
        for fn, args in reversed(jobs) if reverse else jobs:
            fn(*args)


@pytest.mark.parametrize("boundary", ["none", "model", "clear", "unrelated"])
@pytest.mark.parametrize("approved", [False, True])
def test_late_reply_belongs_to_its_original_task(session, boundary, approved):
    app, parts = session, session.parts
    entered, release = threading.Event(), threading.Event()
    replies, prompts, effects = [], [], []

    def late(text):
        if approved:
            if not app.approve("Apply the practice edit?"):
                return "Declined"
            effects.append("applied")
        entered.set()
        app._do(lambda: None)
        assert release.wait(4)
        return "First result marigold."

    def plan(text):
        prompts.append(text)
        return {"do": "think"}

    def make(thinking, web):
        if not thinking:
            return FakeBrain(plan, plan)
        return FakeBrain(late if not entered.is_set() else "Second result.", "Second result.")

    parts.brains = wiring.Brains(make, parts.settings)
    parts.pilot = Pilot(parts.desktop, parts.services, parts.brains.planner, parts.brains.thinker,
                        emit=app.tell, reflex=None)
    parts.events["pilot"].set()
    try:
        app.request("Describe practice sunflower", done=replies.append)
        if approved:
            process(app, lambda: app.phase == "holding" or bool(replies))
            assert app.phase == "holding", replies
            app._reply(True, by_hand=True)
        process(app, lambda: entered.is_set() or bool(replies))
        assert entered.is_set(), replies
        if boundary == "clear":
            app.clear_history()
        elif boundary == "model":
            parts.settings.set(server_model="after")
        elif boundary == "unrelated":
            parts.settings.set(bar=not parts.settings.bar)
        app.request("Explain practice maple", done=replies.append)
        process(app)
        workers(app)
    finally:
        release.set()
    process(app, lambda: len(replies) == 2)
    workers(app)
    assert [o.say for o in replies] == ["First result marigold.", "Second result."]
    assert effects == (["applied"] if approved else [])
    assert len(prompts) == 2
    assert app.line == "Second result."
    rows = History(parts.services.history.store).all()
    assert rows[0]["goal"] == "Explain practice maple"
    assert ("marigold" in repr(rows)) == (boundary != "clear")
    for prior in ("sunflower", "marigold"):
        assert (prior in prompts[1]) == (boundary in ("none", "unrelated"))
        assert (prior in repr(app.talk_)) == (boundary in ("none", "unrelated"))


@pytest.mark.parametrize("fresh", [False, True])
def test_clear_orders_deferred_history_writes(session, fresh):
    app = session
    app._remember(Next("old goal"), Outcome("done", "old result"), "", False)
    app.clear_history()
    process(app)
    if fresh:
        app._remember(Next("new goal"), Outcome("done", "new result"), "", False)
    # Three workers can otherwise reach disk in a different order than submission.
    workers(app, reverse=True)
    assert [r["goal"] for r in History(app.parts.services.history.store).all()] == (["new goal"] if fresh else [])


def test_old_completion_cannot_replace_a_different_job(session):
    app = session
    app.job = current = Next("current")
    app._ended(Next("earlier"), Outcome("done", "old result"), False, "", False)
    workers(app)
    assert app.job is current and not app.talk_ and not app.history()


@pytest.mark.parametrize("boundary", ["model", "clear"])
def test_reset_before_queued_completion_cannot_seed_next_job(session, boundary):
    app = session
    app.phase, app.job = "working", Next("previous request")
    app.waiting.append(Next("new request"))
    prompts, began = [], threading.Event()

    def work(n, quick, more, talk, pen):
        prompts.append((n.goal, talk))
        began.set()

    app._work = work
    app._do(app._ended, app.job, Outcome("answer", "previous result"), False, "", False)
    # The UI event sits behind the completion, which can start another job.
    if boundary == "clear":
        app.clear_history()
    else:
        app.parts.settings.set(server_model="after")
    process(app)
    assert began.wait(2) and prompts == [("new request", ())]
    app._ended(app.job, Outcome("answer", "new result"), False, "", False)
    assert app.talk_ == ["user: new request", "terp: new result"]
    workers(app)
    expected = ["new request"] if boundary == "clear" else ["new request", "previous request"]
    assert [r["goal"] for r in History(app.parts.services.history.store).all()] == expected


def test_clear_while_an_old_write_is_blocked(session):
    app = session
    history = app.parts.services.history
    entered, release = threading.Event(), threading.Event()
    save = history.add

    def slow(*args, **kw):
        if args[0] == "old goal":
            entered.set()
            assert release.wait(3)
        return save(*args, **kw)

    history.add = slow
    app._remember(Next("old goal"), Outcome("answer", "old result"), "", False)
    task, args = app.parts.work.get_nowait()
    writer = threading.Thread(target=task, args=args, daemon=True)
    writer.start()
    try:
        assert entered.wait(2)
        app.clear_history()
        process(app)
        app._remember(Next("new goal"), Outcome("done", "new result"), "", False)
        workers(app)
    finally:
        release.set()
        writer.join(3)
    workers(app)
    assert not writer.is_alive()
    assert [r["goal"] for r in History(history.store).all()] == ["new goal"]


class HistoryPanel:
    """Real settings and Face callbacks. Substitute dialog, widgets and event scheduling."""

    def __init__(self, app):
        from terp.face import Face
        from terp.ui import Ui
        from terp.ui.settings import Window

        self.errors, self.rows, self.answers = [], [], []
        face = Face.__new__(Face)
        face.app = app
        host = face.ui = Ui.__new__(Ui)
        host._look, host._do = face.look, face.do
        host._aside = lambda run, then, wrong: then(run())
        host.refresh = lambda what: self.draw() if what == self.window.page else None
        host.note = self.errors.append
        host.show = lambda state, text: self.errors.append(text)
        app.on_event(face.event)
        win = self.window = Window.__new__(Window)
        win.host, win.page, win.turn = host, "history", 1
        win.draw = self.draw
        win._sure = lambda title, text, yes, confirm: self.answers.append(confirm)
        self.hold = SimpleNamespace(get_children=lambda: [], show_all=lambda: None)
        self.draw()

    def draw(self, again=False):
        self.window.turn += 1
        self.window._later("history", self.hold, self.render)

    def render(self, rows):
        self.rows.append([r["goal"] for r in rows])
        return []

    def clear(self):
        self.window._clear_history()
        self.answers.pop()()


@pytest.fixture
def panel(session):
    session.parts.services.history.add("old row", Outcome("answer", "old answer"))
    pane = HistoryPanel(session)
    assert pane.rows == [["old row"]]
    return pane


def test_clear_before_app_dispatch_and_cancel(session, panel):
    panel.window._clear_history()
    panel.answers.pop()  # cancel
    process(session)
    workers(session)
    panel.draw()
    assert panel.rows[-1] == ["old row"]
    panel.clear()
    assert panel.rows[-1] == []
    assert not session.history()
    process(session)
    workers(session)
    assert not session.history()


def test_blocked_clear_and_fresh_history_on_panel(session, panel):
    history = session.parts.services.history
    entered, release = threading.Event(), threading.Event()
    change = history.store.change

    def blocked(*args, **kwargs):
        entered.set()
        assert release.wait(4)
        return change(*args, **kwargs)

    history.store.change = blocked
    panel.clear()
    process(session)
    writer = threading.Thread(target=workers, args=(session,), daemon=True)
    writer.start()
    try:
        assert entered.wait(2)
        assert History(history.store).all()[0]["goal"] == "old row"
        assert not session.parts.history()
        panel.draw()
        assert panel.rows[-1] == []
        session._remember(Next("fresh row"), Outcome("answer", "new answer"), "", False)
    finally:
        release.set()
        writer.join(3)
    assert not writer.is_alive()
    process(session)
    assert panel.rows[-1] == ["fresh row"]
    assert [r["goal"] for r in History(history.store).all()] == ["fresh row"]


def test_panel_stale_callback_at_confirmation(session, panel):
    old = []
    host = panel.window.host
    normal = host._aside
    host._aside = lambda run, then, wrong: old.append((then, run()))
    panel.draw()
    panel.rows.clear()
    host._aside = lambda run, then, wrong: old.append((then, run))
    panel.clear()
    host._aside = normal
    panel.draw()  # redraw even before the clear worker starts
    assert len(old) == 2
    then, rows = old.pop(0)
    then(rows)
    assert ["old row"] not in panel.rows
    then, run = old.pop()
    panel.window.page = "brain"
    panel.window.turn += 1
    then(run())
    process(session)
    workers(session)
    process(session)
    assert panel.window.page == "brain" and ["old row"] not in panel.rows


def test_reader_started_before_clear_returns_after_new_write(session, panel):
    history = session.parts.services.history
    entered, release = threading.Event(), threading.Event()
    read = history.all
    result = []

    def slow():
        rows = read()
        if not entered.is_set():
            entered.set()
            assert release.wait(4)
        return rows

    history.all = slow
    reader = threading.Thread(target=lambda: result.append(session.parts.history()), daemon=True)
    reader.start()
    try:
        assert entered.wait(2)
        panel.clear()
        process(session)
        session._remember(Next("fresh row"), Outcome("answer", "ok"), "", False)
        workers(session)
    finally:
        release.set()
        reader.join(3)
    assert not reader.is_alive() and result == [[]]
    assert [r["goal"] for r in session.history()] == ["fresh row"]


def test_second_clear_while_first_is_writing(session, panel):
    history = session.parts.services.history
    clear = history.clear
    between = []

    def overlap():
        history.clear = clear
        clear()
        panel.clear()
        process(session)
        history.add("earlier save", Outcome("answer", "ok"))
        between.append(session.history())

    history.clear = overlap
    panel.clear()
    process(session)
    workers(session)
    process(session)
    assert between == [[]] and not session.history()


def test_failed_clear_reports_and_allows_retry(session, panel):
    history = session.parts.services.history
    clear = history.clear

    def fail():
        raise OSError("synthetic disk error")

    history.clear = fail
    panel.clear()
    process(session)
    workers(session)
    process(session)
    assert panel.errors and "history" in panel.errors[-1].lower()
    assert [r["goal"] for r in session.history()] == ["old row"]
    history.clear = clear
    panel.clear()
    process(session)
    workers(session)
    process(session)
    assert not session.history() and panel.rows[-1] == []

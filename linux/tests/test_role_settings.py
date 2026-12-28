"""Linux local model roles. Build request bodies only, without probing a server."""
from queue import SimpleQueue

import pytest

from terp import brains, wiring
from terp.services.store import Settings, Store


A = "http://127.0.0.1:18001/v1"
B = "http://127.0.0.1:18002/v1"


def options(model):
    path, body = model.body([{"role": "user", "content": "practice"}])
    assert path == "/chat/completions"
    return model.address, body["model"], body.get("reasoning_effort")


@pytest.mark.parametrize("address", [A, B])
@pytest.mark.parametrize("planner,thinker", [
    ("low", "high"), ("high", "low"), ("none", "medium"), ("high", ""), ("", "high"), ("", ""),
])
def test_explicit_effort_is_role_local(tmp_path, address, planner, thinker):
    # The direct mapping is a core API. The desktop Settings format is tested below.
    roles = dict(brain=dict(use="local", address=A, model="shared", effort=planner),
                 thinker=dict(use="local", address=address, model="shared", effort=thinker))
    Store(tmp_path).save("roles", roles)
    for s in (roles, Store(tmp_path).load("roles", {})):
        plan = brains.pick(s, "planner", rules="test")
        think = brains.pick(s, "thinker", rules="test")
        assert options(plan) == (A, "shared", planner or "none")
        assert options(think) == (address, "shared", thinker or None)
        assert plan.thinks is False and think.thinks is True
        assert plan.effort == planner and think.effort == thinker
        assert s == roles


def test_fresh_thinker_follows_model_but_not_planner_effort():
    s = dict(brain=dict(use="local", address=A, model="first", effort="medium", thinks=False))
    for address in (A, B, A):
        s["brain"]["address"] = address
        assert options(brains.pick(s, "thinker", rules="test")) == (address, "first", None)
        assert options(brains.pick(s, "planner", rules="test")) == (address, "first", "medium")
    s["thinker"] = dict(effort="high")
    assert options(brains.pick(s, "thinker", rules="test")) == (A, "first", "high")
    assert options(brains.pick(s, "planner", rules="test")) == (A, "first", "medium")


def parts_for(settings):
    # Keep the real work queue paused. No worker, discovery, warm-up, or device.
    p = wiring.Parts.__new__(wiring.Parts)
    p.settings, p.app, p.fake, p.work = settings, None, "", SimpleQueue()
    p.brains = wiring.Brains(p._brain, settings)
    settings.on_change(p._changed)
    return p


def flush(p):
    while not p.work.empty():
        fn, args = p.work.get_nowait()
        fn(*args)


def roles(p):
    return [options(m) for m in (p.brains.planner(), p.brains.thinker(), p.brains.thinker(web=True))]


def test_local_settings_round_trip(tmp_path):
    s = Settings(Store(tmp_path))
    s.set(brain="server", server_address=A, server_model="shared")
    for changes, expected in [
        ({}, [(A, "shared", "none"), (A, "shared", None), (A, "shared", None)]),
        (dict(server_thinker="other", server_thinks=True),
         [(A, "shared", None), (A, "other", None), (A, "other", None)]),
        (dict(server_address=B, server_model="new", server_thinker="", server_thinks=False),
         [(B, "new", "none"), (B, "new", None), (B, "new", None)]),
        (dict(server_address=A, server_model="shared", server_thinker="other"),
         [(A, "shared", "none"), (A, "other", None), (A, "other", None)]),
    ]:
        if changes:
            s.set(**changes)
        restarted = Settings(Store(tmp_path))
        assert not restarted.wrong
        assert roles(parts_for(s)) == roles(parts_for(restarted)) == expected
        s = restarted


@pytest.mark.parametrize("change", ["thinking", "server", "thinker", "reload", "twice"])
def test_change_takes_effect_before_cleanup(tmp_path, change):
    s = Settings(Store(tmp_path))
    s.set(brain="server", server_address=A, server_model="old", server_thinker="analysis")
    p = parts_for(s)
    assert roles(p) == [(A, "old", "none"), (A, "analysis", None), (A, "analysis", None)]
    closed = []
    for slot, model in p.brains.kept.items():
        model.close = lambda key=slot: closed.append(key)
    if change == "reload":
        Settings(Store(tmp_path)).set(server_thinks=True, server_address=B)
        assert s.refresh()
    elif change == "thinker":
        s.set(server_thinker="dedicated")
    elif change == "thinking":
        s.set(server_thinks=True)
    else:
        s.set(server_address=B, server_model="new", server_thinker="", server_thinks=True)
        if change == "twice":
            s.set(server_address=A, server_model="replacement")
    expected = roles(parts_for(Settings(Store(tmp_path))))
    assert not closed
    assert roles(p) == expected
    current = dict(p.brains.kept)
    flush(p)
    assert sorted(closed) == ["planner", "thinker", "web"]
    assert p.brains.kept == current
    assert roles(p) == expected


@pytest.mark.parametrize("slot", ["planner", "thinker", "web"])
def test_lookup_itself_can_notice_a_new_server(tmp_path, slot):
    s = Settings(Store(tmp_path))
    s.set(brain="server", server_address=A, server_model="before")
    p = parts_for(s)
    roles(p)
    Settings(Store(tmp_path)).set(server_address=B, server_model="after", server_thinks=True)
    # brain_choice refreshes the file during a warm lookup, after taking the old reference.
    first = p.brains.planner() if slot == "planner" else p.brains.thinker(web=slot == "web")
    assert options(first) == (B, "after", None)
    flush(p)
    assert p.brains.kept[slot] is first


def test_change_during_construction_retires_only_the_old_result(tmp_path):
    s = Settings(Store(tmp_path))
    s.set(brain="server", server_address=A, server_model="first")
    p = parts_for(s)
    made, closed = [], []

    def make(thinking, web):
        model = p._brain(thinking, web)
        model.close = lambda: closed.append(model.name)
        made.append(model)
        if len(made) == 1:
            s.set(server_address=B, server_model="second")
        return model

    p.brains.make = make
    assert options(p.brains.planner()) == (B, "second", "none")
    flush(p)
    assert closed == ["first"] and p.brains.planner() is made[1]
    s.set(server_model="second")
    assert p.work.empty()
    p.brains.reset()
    assert closed == ["first", "second"]

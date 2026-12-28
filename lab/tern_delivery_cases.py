"""Delivery checks for tern_test. Nothing outside the in-memory pane and transcript."""
import hashlib
import io
import json
import threading
import time
from unittest.mock import Mock, patch

from agent_connect.adapters import tern
from agent_connect.core import ConnectError


LINK = "a" * 32


def refused(f):
    try:
        f()
    except ConnectError:
        return True
    return False


def run(check):
    from agents import Agents

    pane = dict(pane=2, pid=99, state="working", title="Login", command="claude", cwd=r"C:\work",
                revision=1, said="Private old text")
    ad = tern.TernAdapter()
    card = dict(v=1, connection=LINK, window="1-9", at=time.time(), agents=[pane])
    with (patch.object(tern, "folder", return_value="fixture"),
          patch.object(tern.os, "listdir", return_value=["1-9.json"]),
          patch.object(tern.mailbox, "load", return_value=card),
          patch.object(tern.mailbox, "hand_over", return_value={"status": "accepted"}) as hand):
        try:
            ad.list()
        except ConnectError as e:
            check("a live legacy bridge requires an update", "connect tern" in str(e))
        else:
            check("a live legacy bridge requires an update", False)
        card.update(v=2)
        row = ad.list()[0]
        ad.send(row, "Hello")
        check("the message requires a matching bridge", hand.call_args.args[2]["bridge"] == 2)
        card.update(v=1)
        check("a legacy bridge cannot take over a send", refused(lambda: ad.send(row, "Again")) and hand.call_count == 1)
    panes = [pane]
    ad._cards = lambda: [{"connection": LINK, "window": "1-9", "agents": panes, "at": time.time()}]
    ad._ask = Mock(return_value={"status": "queued"})
    row = ad.list()[0]
    one = ad.send(row, "First question")
    check("already at work when queued is no proof of delivery", ad.landed(row, one) == "queued")
    ad._ask.return_value = {"status": "accepted"}
    two = ad.send(row, "Second question")
    pane.update(state="idle", revision=2, said="Private latest reply")
    check("one change at idle cannot answer two questions",
          ad.landed(row, one) == "queued" and ad.landed(row, two) == "dispatched"
          and refused(lambda: ad.answer(row, one)) and refused(lambda: ad.answer(row, two)))
    check("no reply in a listing, marker or receipt", ad._ask.call_count == 2
          and "Private" not in repr((row, ad.list(), ad.marker(row), one, two)))
    ad._ask.return_value = {"said": pane["said"]}
    check("explicit read goes to the live pane", ad.read(row)[0]["text"] == pane["said"]
          and ad._ask.call_args.kwargs == dict(op="read", connection=LINK, pane=2, pid=99, omp="", text="", cwd=pane["cwd"],
                                                tab="Login", command_hash=hashlib.sha256(b"claude").hexdigest()))
    pane.update(pid=100)
    check("a different process does not receive the read", refused(lambda: ad.read(row)) and ad._ask.call_count == 3)
    pane.update(pid=99, failed=True)
    check("a failed queued delivery is not working", refused(lambda: ad.landed(row, one)))
    pane.update(state="working", failed=False)
    ad._ask.return_value = {}
    check("missing dispatch evidence", refused(lambda: ad.send(row, "No receipt")))

    def start(window, **kwargs):
        panes.append(dict(pane, pane=3, pid=101))
        return {"pane": 3}

    with patch.object(tern.os.path, "isdir", return_value=True), patch.object(ad, "_ask", start):
        new = ad.new("Start", model="claude", cwd=pane["cwd"], sender="TerpPilot")
        check("new pane at work is only a queued prompt",
              new["receipt"]["dispatch_only"] and ad.landed(new, new["receipt"]) == "queued")
    panes.pop()

    a = Agents.__new__(Agents)
    a.turn, a.off, a.lock = 0, threading.Event(), threading.Lock()
    a.hub, a.destination_reads, a.kept, a.last = {"tern": ad}, {"tern": threading.Lock()}, [], {}
    a.veiled, a.still_open = lambda _: False, lambda c, **kw: c
    a.book, a.push, a.settle, a.follow = Mock(), Mock(), Mock(), Mock()
    for status in ("queued", "accepted"):
        ad._ask.return_value = {"status": status}
        spoken = a.deliver(row, "What happened?", True)
        check("spoken receipt says only what Tern confirmed: " + status,
              "Tern" in spoken and status in spoken and "check" in spoken.lower()
              and a.push.call_args.kwargs["waiting"] is False and a.book.call_args.args[2] is False
              and not a.follow.called and "read out" not in ad._ask.call_args.kwargs["text"], spoken)
    recipients(check, pane)
    history(check, pane, ad)
    partial_retry(check)


def partial_retry(check):
    """One dispatch and one failure. Retrying must preserve both the pane and the receipt."""
    from types import SimpleNamespace
    import agents

    phrase = "Ask Lantern and Acorn in Tern to check the steps"
    host = SimpleNamespace(order=phrase, said=phrase, approve=lambda *a, **k: True, push=Mock(), log=Mock())
    for status in ("queued", "accepted"):
        pane = dict(pane=3, pid=93, cwd=r"C:\Alpha", command="codex", title="Lantern", state="working")
        other = dict(pane, pane=4, pid=94, title="Acorn")
        terminal = tern.TernAdapter()
        terminal._cards = lambda: [dict(window="10-1", connection=LINK, at=time.time(), agents=[pane, other])]
        sent = []

        def hand(window, **body):
            if body["pane"] == 4:
                raise ConnectError("No dispatch")
            sent.append(body["pane"])
            return dict(status=status)

        terminal._ask = hand
        with patch.object(agents.parts, "stays", return_value=True):
            service = agents.Agents(host, agents.Hub({"tern": terminal}))
        service.private, service.session_rules = lambda *args: False, lambda: ()
        service.book, service.follow = Mock(), Mock()
        try:
            def ask(names):
                try:
                    return True, service.serve(dict(do="agent", act="ask", to=names, text="Check all six steps"))
                except agents.pc.Trouble as e:
                    return False, str(e)

            for change in ({}, dict(pid=95), dict(cwd=r"C:\Beta")):
                pane.update(pid=93, cwd=r"C:\Alpha")
                sent.clear()
                service.partly = None
                ok, first = ask(["Lantern in Tern", "Acorn in Tern"])
                pane.update(change)
                retried, said = ask("Lantern in Tern")
                check(f"partial retry keeps {status} and pane identity: {change}",
                      not ok and status in first and sent == [3] and not service.follow.called
                      and (not retried if change else retried and status in said and "will come" not in said
                           and "has it already" not in said), said)
        finally:
            service.close()


def recipients(check, pane):
    ad = tern.TernAdapter()
    cards = [{"connection": LINK, "window": "2-2", "agents": [pane]}]
    ad._cards = lambda: cards
    ad._ask = Mock(return_value=dict(status="accepted", shown=True, said="Here"))
    row = ad.list()[0]

    def blocked(target):
        ad._ask.reset_mock()
        return (refused(lambda: ad.send(target, "Hello")) and refused(lambda: ad.show(target))
                and refused(lambda: ad.read(target)) and not ad._ask.called)

    mirror = dict(connection=LINK, window="1-1", agents=[dict(pane)])
    cards.append(mirror)
    check("mirrored windows never fall back to raising the first one", "window" in ad.show(row) and ad._ask.call_args.kwargs["notify"])
    ad.send(row, "Hello")
    ad.read(row)
    check("exact replicas use the original window despite a different order",
          len(ad.list()) == 1 and len(ad._ask.call_args_list) == 3
          and all(call.args == ("2-2",) and call.kwargs["pid"] == 99 and call.kwargs["tab"] == "Login"
                  for call in ad._ask.call_args_list))
    for change in (dict(pid=100), dict(title="Billing"), dict(cwd=r"C:\other"), dict(command="claude --resume other")):
        mirror["agents"] = [dict(pane, **change)]
        check("conflicting replica refuses all operations: " + next(iter(change)), refused(ad.list) and blocked(row))
    mirror["agents"] = [dict(pane)]
    cards.pop(0)
    check("a moved pane is no longer the chosen window", blocked(row))
    for change in (dict(pid=0), dict(title="Billing"), dict(cwd=r"C:\other"), dict(command="claude --resume other"),
                   dict(omp="other.jsonl")):
        cards[:] = [dict(connection=LINK, window="2-2", agents=[dict(pane, **change)])]
        check("recipient changed before dispatch: " + next(iter(change)), blocked(row))
    cards[:] = [dict(connection=LINK, window="2-2", agents=[dict(pane, pid=None)])]
    unknown = ad.list()[0]
    check("a missing process is not authority", blocked(unknown))
    cards[0]["agents"] = [pane]
    check("a later process cannot inherit that authority", blocked(unknown))


def resume(check, ad, row, receipt, pane):
    import agents

    a = agents.Agents.__new__(agents.Agents)
    a.host, a.hub, a.follow, a.book, a._hold = Mock(), Mock(apps={"tern"}), Mock(), Mock(), Mock()
    a.veiled = lambda c: False
    saved = json.loads(json.dumps(dict(conv=row, receipt=receipt, since=time.time())))
    old = dict(app="tern", id=row["id"], name=row["title"], text="hidden", at=time.time(), answer=True)
    with patch.object(agents.pc, "news") as news:
        pane.update(pid=100)
        other = ad.list()[0]
        rows = {("tern", row["id"]): other}
        a.take_up(dict(open=[saved], kept=[old]), rows)
        target = a.follow.call_args.args[0]
        check("a recycled pane cannot inherit a saved answer",
              target == row and refused(lambda: ad.answer(target, receipt)))
        check("saved name-only Tern messages are not restored or spoken",
              not a._hold.called and news.called and "hidden" not in str(news.call_args))
        try:
            a.keep("tern", row["title"], None, "hidden", True)
        except agents.ChangedThread:
            pass
        check("the queue cannot take a Tern pane by name", not a._hold.called)
        pane.update(pid=99)
        check("the original recipient can still answer", ad.answer(target, receipt)["text"] == "Second result")
        for conv, proof in ((dict(row, _binding=None), receipt), (row, dict(receipt, id=None)),
                            (row, dict(receipt, dispatch_only=True))):
            a.take_up(dict(kept=[], open=[dict(saved, conv=conv, receipt=proof)]), rows)
        check("incomplete saved bindings are refused", a.follow.call_count == 1)
        a.hub = {"tern": ad}
        a.off, a.look = threading.Event(), Mock(return_value=[dict(rows=[other])])
        mine = dict(conv=target, receipt=receipt, gone=Mock(), since=time.time())
        mine["gone"].wait.side_effect = [False, True]
        with patch.object(ad, "landed", side_effect=agents.NotOpen("closed")):
            a.stay(mine, True, "")
        check("losing the window never rebinds an active watch by pane number",
              mine["conv"] == row and not a.look.called and not a.host.log.called)


def history(check, pane, ad):
    ident = "01a2b618-907c-76ee-baf8-48b0e83a7d89"
    path = rf"C:\fixture\sessions\work\2026_{ident}.jsonl"
    pane.update(omp=path, command="omp", state="idle")
    data = bytearray()
    parent = None

    def append(**entry):
        data.extend((json.dumps(entry, ensure_ascii=False) + "\n").encode())

    def message(role, text):
        nonlocal parent
        key = str(len(data))
        append(type="message", id=key, parentId=parent, message=dict(role=role, content=text))
        parent = key

    def opened(name, mode="r", **kw):
        assert name == path
        return io.BytesIO(data) if mode == "rb" else io.StringIO(data.decode())

    append(type="session", id=ident, cwd=pane["cwd"])
    append(type="title", title="Full title")
    for _ in range(501):
        message("user", "Check again")
        message("assistant", "Old result")
    with (patch.object(tern.omp, "open", opened, create=True),
          patch.object(tern.os.path, "getmtime", lambda _: len(data)),
          patch.object(tern.os.path, "getsize", lambda _: len(data))):
        row = ad.list()[0]
        ad._ask.return_value = {"status": "queued"}
        size = len(data)
        one, two = [ad.send(row, "Check again", sender="TerpPilot", note="for him") for _ in range(2)]
        frames = [c.kwargs["text"] for c in ad._ask.call_args_list[-2:]]
        check("an old identical question cannot prove this send", one["size"] == two["size"] == size
              and ad.landed(row, one) == "queued" and not ad.answer(row, two)["seen"])
        pane.update(failed=True)
        check("a failed OMP delivery cannot start an answer watch", refused(lambda: ad.answer(row, one)))
        pane.update(failed=False)
        message("user", frames[0])
        message("assistant", "First result")
        check("even past 1,000 messages the answer belongs only to the echoed reference",
              ad.landed(row, one) == "landed" and ad.answer(row, one)["text"] == "First result"
              and ad.landed(row, two) == "queued" and not ad.answer(row, two)["seen"])
        message("user", frames[1])
        message("assistant", "Second result")
        check("two identical questions get distinct replies",
              [ad.answer(row, r)["text"] for r in (one, two)] == ["First result", "Second result"])
        plain = ad.send(row, "Check again")
        message("user", "Check again")
        message("assistant", "Unattributable")
        check("verbatim text stays verbatim and its echo proves no identity",
              ad._ask.call_args.kwargs["text"] == "Check again" and plain["dispatch_only"]
              and ad.landed(row, plain) == "queued" and refused(lambda: ad.answer(row, plain)))
        pane.update(title="Completed")
        check("a title change cannot authorize a read but the verified answer still belongs to this history",
              refused(lambda: ad.read(row)) and ad.answer(row, two)["text"] == "Second result")
        pane.update(title="Login")
        resume(check, ad, row, two, pane)
        pane.update(cwd=r"C:\other")
        check("a pane that no longer matches the transcript cannot claim its reply", refused(lambda: ad.answer(row, two)))
        pane.update(cwd=r"C:\work")
        active = [pane]
        ad._cards = lambda: [dict(connection=LINK, window="1-9", at=time.time(), agents=active)]

        def start(window, **kwargs):
            active.append(dict(pane, pane=4, pid=101, title="Starting", omp="", state="working"))
            message("user", kwargs["text"])
            return {"pane": 4}

        with patch.object(tern.os.path, "isdir", return_value=True), patch.object(ad, "_ask", start):
            new = ad.new("Check again", model="omp", cwd=pane["cwd"], sender="TerpPilot")
        receipt = new["receipt"]
        check("a new OMP is pending before it has a file", ad.landed(new, receipt) == "queued")
        active[-1].update(omp=path, title="Finished", state="idle")
        message("assistant", "Fresh result")
        check("a new OMP can finish with a later verified history",
              ad.landed(new, receipt) == "landed" and ad.marker(new) and ad.answer(new, receipt)["text"] == "Fresh result")
        ad._ask.reset_mock()
        check("receipt tracking grants no new explicit authority",
              refused(lambda: ad.read(new)) and refused(lambda: ad.show(new))
              and refused(lambda: ad.send(new, "Hello")) and not ad._ask.called)
        active[-1].update(omp="substitute.jsonl")
        check("tracked history cannot switch again", refused(lambda: ad.answer(new, receipt)))
        active.pop()
        pane.update(pid=0)
        with patch.object(tern.omp, "open", side_effect=AssertionError("remote file accessed")):
            check("a remote path is not a local history", not ad.list()[0]["_file"])

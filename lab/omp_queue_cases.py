"""Saved OMP requests, using only synthetic session cards and an in-memory queue."""
import json
import time
from types import SimpleNamespace as Fake
from unittest.mock import patch

import agents
from agent_connect.core import IDLE
from agent_connect.mailbox import Uncertain


def run(check):
    connection, project = "1" * 32, r"C:\work\shop"
    closed = dict(app="omp", id="one", title="Login", extra=project, place="shop", state=IDLE,
                  status="closed", _connection=connection, _file=project + r"\one.jsonl", _binding=None, _pid=0)
    live = dict(closed, status="idle", _pid=7, _binding=[7, 123, connection, "target"])
    sent, spoken, asked, resumed = [], [], [], []
    app = Fake(connection=lambda: connection, close=lambda: None)
    host = Fake(log=lambda *a, **kw: None, push=lambda **kw: None, live=True)
    rows = dict(app="omp", ok=True, rows=[live])
    with patch.object(agents.parts, "stays", return_value=True), patch.object(agents.pc, "later"), \
            patch.object(agents.pc, "news", side_effect=lambda host, text: spoken.append(text)):
        a = agents.Agents(host, agents.Hub({"omp": app}))
        a.keeper = Fake(is_alive=lambda: True)     # advance one pass at a time below
        a.veiled = lambda r: False
        a.look = lambda **kw: [rows]
        a.book = lambda *args, **kw: Fake()
        a.follow = lambda target, *args, **kw: resumed.append(target)
        a.seen = lambda *args: "landed"
        a.approve = lambda *args, **kw: asked.append(args) or True
        app.send = lambda target, text, **kw: sent.append((target["_pid"], text)) or {"text": text}

        def step():
            with patch.object(a.off, "wait", side_effect=[False, True]):
                a.hand_over()

        def queue():
            a.kept.clear()
            a.keeper = Fake(is_alive=lambda: True)
            a.keep("omp", "Login", closed, "check the button", True)
            return json.loads(json.dumps(a.kept))

        try:
            for target in (None, dict(closed, _file=""), dict(closed, _connection=""), dict(closed, extra="")):
                try:
                    a.keep("omp", "Login", target, "work", True)
                except agents.pc.Trouble:
                    pass
                check("a name or incomplete session cannot be queued", not a.kept)
                a.kept.clear()
            for changes in (dict(extra=r"D:\folder\work\shop"), dict(_file=r"D:\folder\work\shop\one.jsonl"),
                            dict(_connection="2" * 32), dict(title="Different")):
                for restart in (False, True):
                    saved = queue()
                    if restart:
                        a.kept.clear()
                        a.take_up(dict(kept=saved, open=[]), {})
                    rows.update(rows=[dict(live, **changes)])
                    step()
                    check("a changed session never gets a queued message " + str((list(changes), restart)),
                          not sent and not asked and not a.kept)
            saved = queue()
            check("the queue need not store full project paths", all(k not in saved[0] for k in ("extra", "_file", "_connection")))
            del saved[0]["_omp_scope"]
            a.kept.clear()
            a.take_up(dict(kept=saved, open=[]), {})
            rows.update(rows=[live])
            step()
            check("an old queue without a verified destination fails closed", not sent and not asked and not a.kept)
            saved = queue()
            a.kept.clear()
            a.take_up(dict(kept=saved, open=[]), {})
            rows.update(partial=True)
            step()
            rows.update(partial=False, rows=[live, dict(live, _pid=8)])
            step()
            check("partial and ambiguous lists leave the message waiting", not sent and not asked and len(a.kept) == 1)
            rows.update(rows=[live])
            step()
            check("the restored request needs approval, then uses the reopened process",
                  sent == [(7, "check the button")] and len(asked) == 1 and not a.kept)
            check("the question names the whole OMP project", asked[0] == ("check the button", f"Login ({project})", "omp"))
            sent.clear()
            queue()
            with patch.object(a, "look", side_effect=[[rows], [dict(rows, rows=[dict(live, _binding=[8])])]]):
                step()
            check("a swap between finding and dispatching does not send", not sent and len(a.kept) == 1)

            def stopped(target, text, *, cancelled, **kw):
                a.kept.clear()
                check("Stop still applies at bridge pickup", cancelled())
                raise agents.ConnectError("Stopped")

            with patch.object(app, "send", stopped):
                step()
            check("no repeated send after Stop", not a.kept and not sent)
            queue()
            with patch.object(app, "send", side_effect=Uncertain("omp")) as send:
                step()
                step()
            check("a lost receipt is neither a success nor an invitation to retry",
                  send.call_count == 1 and not a.kept and "confirm delivery" in spoken[-1] and "did not go out" not in spoken[-1])
            resumed.clear()
            item = dict(conv=closed, receipt=dict(text="check"), since=time.time())
            rows.update(rows=[dict(live, extra=r"D:\folder\work\shop")])
            a.take_up(dict(kept=[], open=[item]), {("omp", "one"): rows["rows"][0]})
            check("an answer is not restored against a different project", not resumed)
            rows.update(rows=[live])
            a.take_up(dict(kept=[], open=[item]), {})
            check("an open answer can resume on the same history", resumed == [live])
            mine = dict(conv=live, receipt=item["receipt"], owed={"text": "I will check"}, later=False)
            msgs = [dict(role="inbox", text="check"), dict(role="agent", text="I will check"),
                    dict(role="inbox", text="another question"), dict(role="agent", text="wrong answer")]
            app._mine = lambda *args: (0, msgs)
            check("an unrelated inbox reply cannot fulfill an earlier promise", a.after(app, mine, dict(done=True)) is None)
            msgs.pop(2)
            msgs[1]["text"] = "answer to something else"
            answer = a.after(app, mine, dict(done=True))
            check("a missing promise anchor does not expose other answers", not answer["done"] and not answer["text"])
        finally:
            a.close()

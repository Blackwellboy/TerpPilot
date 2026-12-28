"""OMP through the ordinary agent dispatcher. No files, bridge, model or window."""
import time
from types import SimpleNamespace as Fake
from unittest.mock import Mock, patch

import agents
from agent_connect.core import IDLE, ThreadList


def run(check):
    sent, cards, changes, events, private = [], [], [], [], set()
    connection = "1" * 32
    project = r"C:\work\shop"
    login = dict(app="omp", id="one", title="Login", extra=project, place="shop", state=IDLE,
                 updated=time.time(), status="idle", _connection=connection, _file="one.jsonl",
                 _binding=[71, 1000, connection, "target"])
    rows = [login]

    def approve(what, *args, **kwargs):
        cards.append("\n".join((what, *kwargs.get("many", ()))))        # its heading and its lines
        if changes:
            changes.pop()()
        return host.yes

    def launch(text, title, cwd, expected_connection, **kwargs):
        sent.append((title, cwd, text, expected_connection))
        return dict(login, id="new", title=title, receipt={})

    host = Fake(approve=approve, log=lambda *a, **k: None, push=lambda **k: events.append(k),
                desktop=Fake(open=events.append), terppilot=Fake(guest=None), yes=False)
    app = Fake(connection=lambda: connection, close=lambda: None, new=launch, partial=False,
               list=lambda limit: ThreadList([dict(r) for r in rows], limit, partial=app.partial),
               send=lambda r, text, **k: sent.append((r["id"], text)) or {})
    privacy = Fake(all=lambda: (), stamp=1, hides=lambda app, title="": title in private)
    with patch.object(agents.privacy, "names", privacy), patch.object(agents.parts, "stays", return_value=True):
        a = agents.Agents(host, agents.Hub({"omp": app}))
        a.book = lambda *x, **k: Fake(along=lambda *x: None)
        a.follow = lambda *x, **k: None
        a.seen = lambda *x: "landed"

        def request(order, text="go on", to="OMP", act="ask", spoken=None, **more):
            host.said, host.order = spoken or order, order
            sent.clear()
            cards.clear()
            try:
                a.serve(dict(do="agent", act=act, to=to, text=text, **more))
            except agents.pc.Trouble:
                return False
            return True

        try:
            for order in ("tell OMP to go on", "ask o m p to go on", "send go on to oh my pi"):
                check(order, request(order) and sent == [("one", "go on")] and not cards)
            check("only his current words count", not request("tell OMP to go on", spoken="tell OMP to go on later")
                  and not sent and len(cards) == 1)
            check("old words do not prevent a new, explicit order",
                  request("tell OMP to go on", spoken="tell OMP to go on user: an older question") and sent == [("one", "go on")] and not cards)
            for order in ("tell OMP not to go on", "tell OMP to go on tomorrow", "check on OMP",
                          "tell Codex to go on", "tell OMP to GO ON"):
                check(order + " cannot silently become go on", not request(order) and not sent
                      and len(cards) == 1 and all(x in cards[0] for x in ("go on", "Login", project, "OMP")))
            for setting, where in (("guest", host.terppilot), ("by_phone", host)):
                with patch.object(where, setting, True, create=True):
                    check(setting + " needs his yes", not request("tell OMP to go on") and not sent and len(cards) == 1)
            check("a quoted briefing is shown too", not request("tell OMP to go on", pack="other words")
                  and not sent and len(cards) == 1 and "other words" in cards[0])
            host.yes = True
            check("his yes permits the text he saw", request("check on OMP") and sent == [("one", "go on")] and len(cards) == 1)
            for folder in (project, r"C:\work\blog"):          # what looks like a password takes the rest of the title with it, and not the folder
                rows[0] = dict(login, title="Reset password: admin flow", extra=folder)
                check("a password in the name, and the folder is still there: " + folder, request("check on OMP") and len(cards) == 1
                      and "admin flow" not in cards[0] and f"password: (not kept) ({folder}) in OMP" in cards[0])
            rows[0] = login
            for order in ("open OMP", "switch to the login chat in oh my pie"):
                check(order + " sends nothing", not request(order) and not sent and not cards)
            rows.append(dict(login, id="two", title="Payment", _file="two.jsonl"))
            host.yes = False
            name = "the Login chat in OMP"
            check("his last OMP chat is no permission", not request("tell OMP to go on") and not sent and len(cards) == 1)
            check("he named a single chat", request("tell the Login chat in oh my pie to go on", to=name)
                  and sent == [("one", "go on")] and not cards)
            check("same app, wrong chat", not request("tell the Payment chat in OMP to go on", to=name)
                  and not sent and len(cards) == 1)
            rows[1] = dict(rows[1], title="The Login chat", extra=r"C:\work\secret", place="secret")
            private.add("secret")
            check("a hidden namesake cannot make the other chat unambiguous",
                  not request("tell the Login chat in OMP to go on", to=name) and not sent and len(cards) == 1
                  and "secret" not in cards[0])
            private.clear()
            rows.pop()
            # The planner lost the spoken provider. A namesake in a different
            # app is not the recipient even when the message is verbatim.
            other = dict(app="claude", id="elsewhere", title="Login", state=agents.WORKING,
                         extra=project, updated=time.time(), status="active")
            claude = Fake(list=Mock(return_value=[other]), read=Mock(return_value=[]),
                          send=lambda r, text, **k: sent.append((r["id"], text)) or {})
            with patch.dict(a.hub.apps, claude=claude):
                rows[0] = dict(login, title="Payment")
                for recipient in ("Login", "Login in Claude"):
                    check("a missing OMP recipient cannot become " + recipient,
                          not request("Tell Login in OMP to check the build", text="check the build",
                                      to=recipient, act="send") and not sent)
                check("the explicit OMP recipient still gets his exact order",
                      request("Tell Payment in OMP to check the build", text="check the build",
                              to="Payment in OMP", act="send") and sent == [("one", "check the build")] and not cards)
                check("the other app remains available by name",
                      request("Tell Login in Claude to check the build", text="check the build",
                              to="Login in Claude", act="send") and sent == [("elsewhere", "check the build")] and not cards)
                rows[0] = dict(login, status="waiting", state=agents.NEEDS_YOU)
                other.update(title="Invoice", state=agents.NEEDS_YOU)
                with patch.object(app, "read", return_value=[], create=True):
                    scoped_status(check, a, claude, other)
                rows[0] = login
            host.yes = True
            app.partial = True
            check("incomplete list", not request("tell OMP to go on") and not sent)
            app.partial = False
            rows[0] = dict(login, _connection="")
            check("a disconnected chat gets nothing", not request("tell OMP to go on") and not sent and not cards)
            rows[0] = login
            private.add(project)
            check("private workspace", not request("tell OMP to go on") and not sent and not cards)
            private.clear()
            changes.append(lambda: rows.__setitem__(0, dict(login, _binding=[72, 2000, connection, "other"])))
            check("no replacement during approval", not request("check on OMP") and not sent and len(cards) == 1)
            rows[0] = login
            view = a.list()[0]["agents"][0]["view"]
            click = dict(do="send", app="OMP", id="one", view=view, text="Yes, exactly 52.")
            sent.clear()
            cards.clear()
            a.clicked(dict(click, do="open"))
            check("open on the panel cannot send even if the composer holds text",
                  events[-1] == "OMP" and not sent and not cards)
            a.clicked(click)
            check("he typed it on this card", sent == [("one", click["text"])] and not cards)
            for key, changed in (("title", "Changed"), ("_file", "another.jsonl"),
                                 ("_binding", [71, 1000, connection, "new target"])):
                rows[0] = dict(login, **{key: changed})
                a.clicked(click)
                check("a stale panel cannot address another chat: " + key,
                      sent == [("one", click["text"])] and not events[-1]["ok"])
            rows[0] = login
            with patch.object(agents.Path, "is_dir", return_value=True):
                def start():
                    return request("start a new OMP chat", act="new", title="Prices", folder=project)
                for name in ("shop", project, "Prices"):
                    private.add(name)
                    check("private new chat " + name, not start() and not sent and not cards)
                    private.clear()
                check("new chat asks about title, folder and text", start() and len(cards) == 1
                      and all(x in cards[0] for x in ("Prices", project, "go on", "OMP"))
                      and sent == [("Prices", project, "go on", connection)])
                check("a new one too, and in the folder only the secret is left out", request("start a new OMP chat", act="new", title="Reset password: admin flow", folder=r"C:\work\token=abc12345678\shop")
                      and len(cards) == 1 and r'"Reset password: (not kept)" in C:\work\token=(not kept)\shop' in cards[0])
                long_title = "X" * 45 + " sk-" + "FAKE" * 8
                check("hide keys before shortening the preview, keep the original title for the app",
                      request("start a new OMP chat", act="new", title=long_title, folder=project)
                      and len(cards) == 1 and "FAKE" not in cards[0] and project in cards[0]
                      and sent == [(long_title[:60], project, "go on", connection)])
                changes.append(lambda: private.add("shop"))
                check("made private during approval", not start() and not sent and len(cards) == 1)
                private.clear()
                changes.append(lambda: setattr(app, "connection", lambda: "2" * 32))
                check("new connection needs new permission", not start() and not sent and len(cards) == 1)
        finally:
            a.close()


def scoped_status(check, a, claude, other):
    """The global panel can have an unrelated answer and an unsent message."""
    a.host.said = a.host.order = "Which of my OMP sessions need me?"
    question = a.quick("which of my omp sessions need me")
    check("which of my OMP sessions need me is a local question",
          question and question.get("act") == "waiting" and question.get("app") == "omp")
    waiting = a.quick("which sessions in omp are waiting")
    check("the trailing provider still filters waiting", waiting and waiting.get("app") == "omp")
    pending = dict(app="claude", name="Unsent report", title="Unsent report", at=time.time())
    for act in ("waiting", "status"):
        unseen = dict(conv=other, text="Outside answer", pos=0, heard=False)
        claude.list.reset_mock()
        claude.read.reset_mock()
        with patch.object(a, "answers", {("claude", other["id"]): unseen}), patch.object(a, "kept", [pending]):
            heard = a.serve(dict(do="agent", act=act, app="omp"))
            check(act + " for OMP leaves other questions, messages and answers alone",
                  "Login" in heard and not any(x in heard for x in ("Invoice", "Outside answer", "Unsent report"))
                  and not unseen["heard"] and not claude.list.called and not claude.read.called)
            a.host.said = a.host.order = "Who needs me?"
            all_agents = a.serve(dict(do="agent", act="waiting"))
            check("global waiting can still announce the answer after " + act,
                  "Outside answer" in all_agents and "Unsent report" in all_agents and unseen["heard"])
            a.host.said = a.host.order = "Which of my OMP sessions need me?"

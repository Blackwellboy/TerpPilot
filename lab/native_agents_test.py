"""Offline Windows voice routing through Agents, Hub and HermesAdapter.

The ACP peer and T3 host are synthetic. Nothing opens a real app or account.
Run with python -B lab/native_agents_test.py
"""
import tempfile
import threading
import time
import unittest
from functools import partial
from pathlib import Path
from unittest.mock import patch

from here import SCRATCH
from agents_test import App, Host
from hermes_test import FakeACP, REPLY
import agentlog
import agents
import horizon
import host
import pc
import privacy
import tongue
import words
from agent_connect.adapters.hermes import HermesAdapter
from agent_connect.core import IDLE, ThreadList, frame_text
from agent_connect.hub import Hub


class T3(App):
    def __init__(self):
        super().__init__("t3", [])
        # Shared id with the first standalone session. The misleading title is newer.
        for key, title, by in (("decoy", "Hermes", "codex"), ("session-1", "Mercury", "hermes")):
            self.rows.append(dict(app="t3", id=key, by=by, title=title, place="Shop", _project="shop",
                                  state=IDLE, status="open", extra="", steps=0, updated=time.time() - len(self.rows)))

    def new(self, text, title=None, **kwargs):
        return super().new(text, title=title or "(untitled)", **kwargs)

    def list(self, limit=20):
        return ThreadList([dict(r) for r in self.rows], limit)


class VoiceHost(Host):
    def approve(self, what, item="", *, many=None, **options):
        self.asked.append((what, many or [item]))
        return self.yes


class NativeAgents(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory(dir=SCRATCH))).resolve()
        self.home, self.data = root / "home", root / "data"
        self.home.mkdir()
        self.data.mkdir()
        self.work = self.data / "agents" / "hermes"
        self.mode, self.wires, self.prompts, self.stop = "ok", [], [], threading.Event()
        self.hermes = HermesAdapter(home=self.home, data=self.data, argv=["fake"], factory=partial(FakeACP, self))
        self.t3 = T3()
        self.host = VoiceHost("Ask Hermes to check the build", yes=True)
        self.host.data = self.data
        self.enterContext(patch.object(privacy, "names", privacy.Names(root / "private.txt")))
        self.enterContext(patch.object(agentlog, "BOOK", agentlog.Book()))
        self.enterContext(patch.object(agentlog.sent.BOOK, "windows", return_value=({}, {})))
        self.enterContext(patch.object(agents.parts, "stays", return_value=True))
        self.service = agents.Agents(self.host, Hub(dict(hermes=self.hermes, t3=self.t3)))
        self.addCleanup(self.service.close)
        self.ask = dict(act="ask", to="Hermes", text="Check the build.")

    def seed(self, title="Mercury"):
        self.work.mkdir(parents=True, exist_ok=True)
        return self.hermes.new("Previous question", title=title, cwd=self.work, wait=self.mode != "slow")

    def no_dispatch(self, step, *, expect_approval=False):
        before = len(self.prompts), len(self.t3.sent)
        try:
            self.service.serve(step)
        except pc.Trouble:
            pass
        if expect_approval:
            self.assertTrue(self.host.asked, "the approval boundary was never reached")
        self.assertEqual((len(self.prompts), len(self.t3.sent)), before)
        self.assertFalse(self.service.kept, "a rejected action cannot become deferred delivery")

    def voiced(self, source):
        # Follow the actual add-on path, including voice normalization.
        self.host.said = source
        self.host.addons = {"agents": self.service}
        step = host.Host.quick(self.host, source, None)
        self.host.asked = []   # VoiceHost uses this list to record approvals.
        return step

    def practice(self, plan):
        from types import SimpleNamespace
        import injection_test as rig
        import pilot
        from horizon_script import Script
        window = rig.Page(dict(label="Do not click"), title="Practice", url="https://practice.invalid")
        desktop = SimpleNamespace(describe=lambda _: "", current=lambda: window, known=lambda _: window,
                                  windows=list, rolling=lambda: False)
        p = pilot.TerpPilot(rig.Driver(window), Script(plan), lambda *args, **kw: False)
        connected = p.host = host.Host.__new__(host.Host)
        connected.s = SimpleNamespace(terppilot=p, epoch=1, state="live", alone=True)
        connected.data, connected.desktop = self.data, desktop
        connected.addons, connected.seen = {"agents": self.service}, {}
        connected.push, connected.log, connected.approve = self.host.push, self.host.log, self.host.approve
        connected.say, connected.know = self.host.say, self.host.know
        self.service.host = connected
        self.t3.projects = lambda: [dict(id="shop", title="Shop", folder=str(self.data))]
        return p, window, desktop

    def test_split_order_does_not_dispatch_its_first_piece(self):
        import pilot
        p, window, desktop = self.practice(lambda _: [dict(do="ask", say="Which app should open Chrome?")])
        with patch.object(self.hermes, "new", wraps=self.hermes.new) as new:
            result = p.run("Ask Hermes to write README.md and open Chrome", window, pilot.LOCAL_TURNS, desktop)
            new.assert_not_called()
            self.assertFalse(self.wires or self.host.asked or self.t3.sent or window.did)
            self.assertGreater(result["calls"], 0, result)

    def test_spoken_examples_through_the_pilot_without_a_planner_or_click(self):
        import pilot
        def unexpected(_):
            raise AssertionError("a direct address should not require a model")
        p, window, desktop = self.practice(unexpected)
        with patch.object(self.t3, "new", wraps=self.t3.new) as create:
            for goal in ("Ask Hermes to draft a test plan.", "Start a T3 Code thread to review my changes."):
                result = p.run(goal, window, pilot.LOCAL_TURNS, desktop, quick=True)
                self.assertIsNotNone(result, goal)
                self.assertEqual((result["status"], result["calls"]), ("done", 0), result)
                self.assertEqual([s["do"] for s in result["steps"]], ["agent"])
            create.assert_called_once()
            self.assertEqual(create.call_args.kwargs["cwd"], "shop")
            self.assertTrue(self.wires[0].started.wait(2))
            self.assertEqual(self.prompts[0][0]["text"], frame_text("draft a test plan.", agents.ME, agents.ASKED))
            self.assertFalse(window.did)

    def test_silent_first_minute_does_not_lose_the_reply_or_resend(self):
        # Run the real answer watcher with logical minutes between its ticks.
        self.mode = "quiet"
        with patch.object(self.service, "wait_for") as watched:
            message = self.service.serve(self.ask)
        self.assertIn("when it replies", message)
        self.assertNotIn("confirmation", message)
        row, what, run = watched.call_args.args
        self.assertEqual(what, "answer")
        wire = self.wires[0]
        self.assertTrue(wire.started.wait(2))
        receipt = row["receipt"]
        self.assertEqual(self.hermes.landed(row, receipt), "pending")
        self.assertFalse(self.hermes.answer(row, receipt)["seen"])
        gone = threading.Event()
        start = time.time()
        mine = dict(conv=row, gone=gone, later=False, **watched.call_args.kwargs)
        with patch.object(agents, "time", wraps=time) as clock:
            clock.time.return_value = start
            ticks = 0
            def tick(_):
                nonlocal ticks
                ticks += 1
                clock.time.return_value += 61
                if ticks == 2:
                    wire.release.set()
                    self.assertTrue(self.hermes._chats[row["id"]].recent[-1].finished.wait(2))
                return ticks > 5
            with patch.object(gone, "wait", tick):
                run(mine)
        self.assertEqual(len(self.prompts), 1)
        arrived = [p["text"] for p in self.host.pushed if p.get("do") == "answer"]
        self.assertEqual(arrived, [REPLY + "1"])
        self.assertIn("Hermes Chat 1", " ".join(self.host.spoken))

    def test_completed_hermes_rpc_cannot_promise_another_spontaneous_reply(self):
        self.mode = "promise"
        with patch.object(self.service, "wait_for") as watched:
            self.service.serve(self.ask)
        row, _, run = watched.call_args.args
        self.assertTrue(self.hermes._chats[row["id"]].recent[-1].finished.wait(2))
        gone = threading.Event()
        with patch.object(gone, "wait", side_effect=[False, False, False, False, True]):
            run(dict(conv=row, gone=gone, later=False, **watched.call_args.kwargs))
        self.assertEqual(self.service.answers[("hermes", row["id"])]["text"], "I'm on it.")
        self.assertFalse(any(p.get("more") for p in self.host.pushed if p.get("do") == "answer"))

    def test_stopping_the_spoken_request_during_hermes_lookup_prevents_start(self):
        from types import SimpleNamespace
        session = self.host.s = SimpleNamespace(epoch=1)
        original = self.hermes.list
        def interrupted(*args, **kwargs):
            session.epoch += 1
            return original(*args, **kwargs)
        with patch.object(self.hermes, "list", interrupted):
            self.no_dispatch(self.ask)
        self.assertFalse(self.host.asked)
        self.assertFalse(self.wires)

    def test_explicit_project_watch_reads_only_standalone_hermes(self):
        self.seed()
        scope = horizon.project_scope("Watch my Hermes Agent sessions in project hermes until I say stop")
        self.assertEqual((scope.app, scope.name), ("hermes", "hermes"))
        with patch.object(self.t3, "list", side_effect=AssertionError("another host was contacted")):
            got = scope.read(self.service)
        self.assertEqual([r["title"] for app in got for r in app["rows"]], ["Mercury"])
        self.assertEqual(len(self.wires), 1)
        self.assertFalse(self.t3.sent)

    def test_voice_examples_round_trip(self):
        text = "Check ISO-8601 and don't edit README.md."
        step = self.voiced("Ask Hermes to " + text)
        self.assertEqual(step, dict(do="agent", act="ask", to="Hermes", text=text))
        self.service.serve(step)
        self.assertTrue(self.wires[0].started.wait(2))
        self.assertEqual(self.prompts[0][0]["text"], frame_text(text, agents.ME, agents.ASKED))
        self.assertIn(str(self.work), self.host.asked[0][1])
        step = self.voiced("Ask Hermes in T3 Code to review both options.")
        self.assertEqual(step, dict(do="agent", act="ask", to="Hermes in T3 Code", text="review both options."))
        self.service.serve(step)
        self.assertEqual([(r[0], r[1]) for r in self.t3.sent], [("session-1", "review both options.")])
        self.assertEqual(len(self.prompts), 1)

    def test_hesitations_belong_to_the_address_only(self):
        for source, target, literal in (
                ("Hey TerpPilot, ask Hermes, uh, to write um literally.", "Hermes", "write um literally."),
                ("hey terra pilot can you ask hermes uh to draft a test plan please", "hermes", "draft a test plan please"),
                ('Ask Hermes, um, in T3 Code to spell "uh", please.', "Hermes in T3 Code", 'spell "uh", please.')):
            with self.subTest(source=source):
                self.assertEqual(self.voiced(words.names(source)), dict(do="agent", act="ask", to=target, text=literal))
        step = self.voiced("Start a, uh, new T3 Code thread with Hermes in the Lamp Um Shop project to read README.md.")
        self.assertEqual(step, dict(do="agent", act="new", app="Hermes in T3 Code", folder="Lamp Um Shop",
                                    exact_project=True, text="read README.md."))

    def test_name_repairs_stop_at_the_prompt_for_both_ears(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        import ears

        literal = 'compare t3-code with t3code, spell "git hub" and check OpenChrome.py.'
        for address, target in (
                ("Ask Hermes to ", "Hermes"),
                (". Ask Hermes in t3-code to ", "Hermes in T3 Code"),
                ("Terra Pilot, please tell Hermes Agent to ", "Hermes Agent"),
                ("Hey Turp Pilot, can you ask Hermes, uh, in tee tree coat to ", "Hermes in T3 Code"),
                ("Okay, TerpPilot, ask tea three chord, um, to ", "T3 Code")):
            with self.subTest(address=address):
                source = address + literal
                segment = SimpleNamespace(text=source, no_speech_prob=0, avg_logprob=-.1, tokens=[])
                model = SimpleNamespace(transcribe=lambda *a, **k: ([segment], None), judge=None)
                screen = Mock()
                screen.mend.return_value = "Ask Hermes to change the message."
                local = ears.read(model, range(4 * ears.RATE), likely=screen)
                screen.mend.assert_not_called()
                self.assertEqual(local, ears.clean(source))
                self.assertEqual(words.names(local), local)
                self.assertEqual(words.native_address(local)["msg"], literal)
                self.assertEqual(self.voiced(local), dict(do="agent", act="ask", to=target, text=literal))

    def test_name_repairs_cannot_select_a_different_t3_project(self):
        import ears

        literal = "fix t3-code/package.json."
        for address, project, decoy in (
                ("Start a T3 Code thread in ", "Cloud Code", "Claude Code"),
                ("Hey Terra Pilot, start a new tee three code thread with Hermes in the ", "Terra Pilot", "TerpPilot"),
                ("Open a Hermes chat in tea tree coat in the ", "t3code", "T3 Code")):
            with self.subTest(project=project):
                self.t3.projects = lambda: [dict(id="wrong", title=decoy, folder=str(self.home)),
                                            dict(id="right", title=project, folder=str(self.data))]
                heard = ears.clean(address + project + " project to " + literal)
                step = self.voiced(words.names(heard))
                self.assertEqual((step["folder"], step["text"]), (project, literal))
                with patch.object(self.t3, "new", wraps=self.t3.new) as create:
                    self.service.serve(step)
                    create.assert_called_once()
                    self.assertEqual(create.call_args.kwargs["cwd"], "right")
                    self.assertEqual(create.call_args.args[0], literal)
        self.assertFalse(self.wires)

    def test_whisper_can_join_the_article_to_t3_only_in_the_address(self):
        import ears

        for prefix in ("Start AT3 code thread", "Hey TerpPilot, open at3code chat"):
            with self.subTest(prefix=prefix):
                heard = ears.clean(prefix + " with Hermes in the AT3 project to check at3-code/file.txt.")
                self.assertEqual(self.voiced(heard), dict(do="agent", act="new", app="Hermes in T3 Code",
                                                         folder="AT3", exact_project=True, text="check at3-code/file.txt."))
        plain = ears.clean("Start AT3 code thread to review my changes.")
        self.assertEqual(self.voiced(plain), dict(do="agent", act="new", app="T3 Code", text="review my changes."))
        literal = "explain how to start AT3 code thread to test this."
        self.assertEqual(self.voiced(ears.clean("Ask Hermes to " + literal))["text"], literal)
        for text in ("Start AT3 simulator.", "Open AT3 Code thread.txt", "Type start AT3 code thread to check this."):
            self.assertIsNone(words.native_address(text, heard=True))

    def test_ordinary_name_repairs_still_apply_outside_a_native_request(self):
        for source, expected in (
                ("Ask cloud code to check git hub.", "Ask Claude Code to check GitHub."),
                ("Type Ask Hermes to check git hub.", "Type Ask Hermes to check GitHub."),
                ("Ask Hermes to check git hub.\n", "Ask Hermes to check GitHub.\n"),
                ("She told me to ask Hermes to compare git hub.", "She told me to ask Hermes to compare GitHub."),
                ("Ask T3 Chat to review git hub.", "Ask T3 Chat to review GitHub."),
                ("Open tea three code.", "Open T3 Code.")):
            with self.subTest(source=source):
                self.assertIsNone(words.native_address(source, heard=True))
                self.assertEqual(words.names(source), expected)

    def test_t3_example_starts_once_in_the_resolved_project(self):
        step = self.voiced("Start a T3 Code thread to review my changes.")
        self.assertEqual(step, dict(do="agent", act="new", app="T3 Code", text="review my changes."))
        self.t3.projects = lambda: [dict(id="shop", title="Shop", folder=str(self.data))]
        with patch.object(self.t3, "new", wraps=self.t3.new) as create:
            said = self.service.serve(step)
            self.assertIn("T3 Code started a thread in Shop", said)
            self.assertNotIn("(untitled)", said)
            self.assertNotIn("review my changes", said)
            create.assert_called_once()
            self.assertEqual(create.call_args.args[0], "review my changes.")
            self.assertEqual(create.call_args.kwargs["cwd"], "shop")
        self.assertFalse(self.wires)

    def test_spoken_project_and_provider_reach_the_same_explicit_target(self):
        self.t3.projects = lambda: [dict(id="other", title="Docs", folder=str(self.home)),
                                    dict(id="shop", title="Lamp Shop", folder=str(self.data))]
        for said in ("Start a Hermes thread in T3 Code", "Start a T3 Code thread with Hermes"):
            step = self.voiced(said + " in the Lamp Shop project to check README.md.")
            self.assertEqual(step, dict(do="agent", act="new", app="Hermes in T3 Code",
                                        folder="Lamp Shop", exact_project=True, text="check README.md."))
            with patch.object(self.t3, "new", wraps=self.t3.new) as create:
                self.service.serve(step)
                create.assert_called_once()
                self.assertEqual(create.call_args.kwargs["cwd"], "shop")
                self.assertEqual(create.call_args.kwargs["model"], "Hermes")
            prompt, details = self.host.asked[0]
            self.assertIn("Hermes", prompt)
            self.assertIn(str(self.data), details)
            self.assertIn("check README.md.", details)
        self.assertFalse(self.wires)

    def test_spoken_project_needs_one_exact_visible_match(self):
        step = self.voiced("Start a T3 Code thread in the Shop project to review changes.")
        archive = dict(id="archive", title="Shop Archive", folder=str(self.data))
        shop = dict(id="shop", title="Shop", folder=str(self.home))
        hidden = dict(shop, id="private", folder=str(self.home / "Confidential"))
        privacy.names.add("Confidential")
        for projects in ([archive], [hidden, archive], [shop, hidden], [shop, dict(archive, title="SHOP")]):
            self.t3.projects = lambda: projects
            with self.subTest(projects=projects), patch.object(self.t3, "new", wraps=self.t3.new) as create:
                self.no_dispatch(step)
                create.assert_not_called()
                self.assertFalse(self.host.asked)
        self.t3.projects = lambda: [archive, shop]
        with patch.object(self.t3, "new", wraps=self.t3.new) as create:
            self.service.serve(step)
            create.assert_called_once()
            self.assertEqual(create.call_args.kwargs["cwd"], "shop")

    def test_hidden_folder_blocks_a_visibly_named_project(self):
        hidden = self.home / "Confidential"
        hidden.mkdir()
        self.t3.projects = lambda: [dict(id="shop", title="Shop", folder=str(hidden))]
        self.t3.rows[-1]["extra"] = str(hidden)
        privacy.names.add("Confidential")
        self.assertTrue(self.service.veiled(self.t3.rows[-1]))
        step = self.voiced("Start a T3 Code thread in the Shop project to check README.md.")
        with patch.object(self.t3, "new", side_effect=AssertionError("private project received a request")):
            self.no_dispatch(step)
        self.assertFalse(self.host.asked)

    def test_an_article_can_be_part_of_the_project_name(self):
        plain = dict(id="plain", title="Bridge", folder=str(self.data))
        titled = dict(id="titled", title="The Bridge", folder=str(self.home))
        step = self.voiced("Start a T3 Code thread in The Bridge project to read package.json.")
        self.t3.projects = lambda: [titled, plain]
        with patch.object(self.t3, "new", wraps=self.t3.new) as create:
            self.no_dispatch(step)
            create.assert_not_called()
            self.assertFalse(self.host.asked)
            self.t3.projects = lambda: [titled]
            self.service.serve(step)
            create.assert_called_once()
            self.assertEqual(create.call_args.kwargs["cwd"], "titled")
        self.t3.projects = lambda: [titled, plain]
        step = self.voiced("Start a T3 Code thread in Bridge project to review package.json.")
        with patch.object(self.t3, "new", wraps=self.t3.new) as create:
            self.service.serve(step)
            create.assert_called_once()
            self.assertEqual(create.call_args.kwargs["cwd"], "plain")

    def test_a_correction_never_goes_to_the_first_recipient(self):
        first = "Start a T3 Code thread in the Sun project to review package.json"
        guess = dict(act="new", app="T3 Code", folder="Sun", text="review package.json")
        self.t3.projects = lambda: [dict(id="sun", title="Sun", folder=str(self.data))]
        with patch.object(self.t3, "new", wraps=self.t3.new) as create:
            for rest in (", actually ask Hermes instead.", ", no, I meant Moon.", ", ask Hermes to test the change.",
                         ". Uh, could you tell T3 Code to work on the tests?", " – wait, I meant a different project.",
                         " no I meant the Moon project", ", scratch that."):
                with self.subTest(rest=rest):
                    self.assertIsNone(self.voiced(first + rest))
                    # Even if the planner tries just the first clause.
                    with self.assertRaisesRegex(pc.Trouble, "Nothing was sent"):
                        self.service.serve(guess)
            self.assertIsNone(self.voiced("Ask Hermes to review this. No, I meant Hermes in T3 Code."))
            with self.assertRaisesRegex(pc.Trouble, "Nothing was sent"):
                self.service.serve(self.ask)
            create.assert_not_called()
            self.assertFalse(self.wires or self.t3.sent or self.host.asked)

    def test_a_quoted_example_and_file_names_are_part_of_the_message(self):
        body = 'compare main.py and main.js with “Review it, actually ask T3 Code instead.”'
        self.assertEqual(self.voiced("Ask Hermes to " + body), dict(do="agent", act="ask", to="Hermes", text=body))
        self.assertIsNone(self.voiced('Ask Hermes to say "yes".'))

    def test_direct_voice_does_not_guess_the_recipient(self):
        for said in ("Don't ask Hermes to do that.", "Type Ask Hermes to write a poem.",
                     "Ask T3 Chat to explain this.", "Ask Hermes to say yes.",
                     "Ask Hermes to copy my password.", "Ask Hermes to review and then send it.",
                     "Ask Hermes to compare the results, then please ask T3 Code to review.",
                     "Ask Hermes to look and, could you tell T3 Code to make a change.",
                     "Ask Hermes to look and, uh, please ask T3 Code to make a change.",
                     "Hey TerpPilot, tell Hermes to say, um, yes.",
                     "Ask Hermes to look and ask T3 Code to make a change.", "Stop waiting."):
            with self.subTest(said=said):
                step = self.voiced(said)
                self.assertFalse(isinstance(step, dict) and step.get("act") in {"ask", "new", "cancel", "send"}, step)
        self.assertFalse(self.wires)
        self.assertFalse(self.t3.sent)

    def test_spoken_stop_and_session_watches(self):
        for said in ("Stop, Hermes.", "Stop Hermes", "Please cancel the Hermes Agent task."):
            with self.subTest(said=said):
                self.assertIsNone(words.called_off(said, "review the patch"))
                self.assertEqual(self.voiced(said), dict(do="agent", act="cancel", to="Hermes"))
        self.assertEqual(words.called_off("Stop.", "review the patch"), "")
        for name in ("Hermes", "Hermes Agent", "T3 Code", "T three code"):
            self.assertEqual(horizon.watching(f"Monitor {name} until I say stop"), "sessions")
        self.assertNotEqual(horizon.watching("Monitor T3 Chat until I say stop"), "sessions")

    def test_host_before_title_or_recency(self):
        self.seed()
        for name, app in (("Hermes", "hermes"), ("Mercury in Hermes", "hermes"),
                          ("Hermes in T3 Code", "t3"), ("Hermes Agent in T3 Code", "t3")):
            with self.subTest(name=name):
                row = self.service.find(name, reach=True)
                self.assertEqual((row["app"], row["id"]), (app, "session-1"))
        for name in ("T3 Chat", "Hermes in T3 Chat"):
            with self.subTest(name=name), self.assertRaises(pc.Trouble):
                self.service.find(name, reach=True)
        self.t3.rows.pop()
        with self.assertRaises(pc.Trouble):
            self.service.find("Hermes in T3 Code", reach=True)

    def test_dispatch_and_history_use_the_same_host(self):
        self.t3.rows[-1]["extra"] = str(self.data)
        self.seed()
        for name in ("Hermes", "Hermes in T3 Code"):
            self.host.said = f"Tell {name} to check the build"
            self.service.serve(dict(self.ask, act="send", to=name))
        self.assertTrue(self.wires[-1].started.wait(2))
        self.assertEqual([wire.calls for wire in self.wires],
                         [["session/new", "session/prompt"], ["session/load", "session/prompt"]])
        self.assertEqual(self.t3.sent, [("session-1", self.ask["text"], agents.ME, agents.NOTE)])
        self.assertEqual(self.host.asked, [
            ("Send to Hermes Agent", ["Mercury", str(self.work), self.ask["text"]]),
            ("Send to Hermes in T3 Code", ["Mercury in Shop", str(self.data), self.ask["text"]])
        ])
        for name, label in (("hermes", "Hermes Agent"), ("hermes in t3 code", "T3 Code")):
            step = self.service.quick(f"what did you tell {name}")
            self.assertEqual(step["of"], f"{label}/session-1")

    def test_spoken_reply_names_hermes_without_reading_a_placeholder_title(self):
        for title in ("(untitled)", "New thread"):
            self.service.arrived(dict(self.t3.rows[-1], title=title), "Finished.", "Finished.")
            self.assertEqual(self.host.spoken[-1], "Hermes in T3 Code says: Finished.")

    def test_spoken_repeat_does_not_cross_hosts_or_read_a_decoy_titled_hermes(self):
        for row in (self.seed(), *self.t3.rows):
            self.service.answers[row["app"], row["id"]] = dict(conv=row, at=time.time(), heard=True, text="Earlier")
        for who, app in (("Hermes", "hermes"), ("Hermes in T3 Code", "t3"), ("the Hermes thread in T3 Code", "t3")):
            with self.subTest(who=who):
                step = self.voiced(f"What did {who} say?")
                self.assertEqual((step["act"], step["of"]), ("more", [app, "session-1"]))
        self.assertIsNone(self.voiced("What did T3 Code say?"))  # two providers
        privacy.names.add("Mercury")
        self.assertIsNone(self.voiced("What did Hermes in T3 Code say?"))
        self.assertIsNone(self.voiced("What did Hermes say?"))

    def test_hosted_digest_uses_the_provider_not_the_title(self):
        self.seed()
        self.service.look()
        self.host.said = "Catch me up on the Hermes thread in T3 Code"
        step = self.service.quick(self.host.said.lower())
        self.assertEqual(step["act"], "catchup")
        rows, _, _, one, _, _ = self.service.went_there(step, None)
        self.assertTrue(one)
        self.assertEqual([(r["app"], r["id"], r["by"]) for r in rows], [("t3", "session-1", "hermes")])
        for name in ("Hermes in T3 Code", "Hermes Agent in T3 Code"):
            with self.subTest(name=name):
                row = self.service.find(name, digest=True)
                self.assertEqual((row["app"], row["by"]), ("t3", "hermes"))

    def test_missing_hosted_digest_cannot_substitute_a_decoy_or_standalone(self):
        self.seed()
        self.t3.rows.pop()
        self.service.look()
        self.host.said = "Catch me up on the Hermes thread in T3 Code"
        step = dict(act="catchup", to=["the hermes thread in t3 code"])
        with self.assertRaises(pc.Trouble):
            self.service.went_there(step, None)
        self.assertFalse(self.host.asked)

    def test_two_hosted_digests_need_a_name_even_after_recent_use(self):
        self.t3.rows.append(dict(self.t3.rows[-1], id="other", title="Venus", updated=time.time()))
        self.service.last["t3"] = self.t3.rows[-1], time.time()
        self.service.look()
        with self.assertRaises(pc.Trouble):
            self.service.find("the Hermes thread in T3 Code", digest=True)
        row = self.service.find("the Mercury Hermes thread in T3 Code", digest=True)
        self.assertEqual((row["id"], row["by"]), ("session-1", "hermes"))

    def test_forget_with_agents_on_names_only_the_held_hermes_file(self):
        self.seed()
        refs = self.data / "hermes_chats.json"
        held = []
        with refs.open("rb"):
            self.assertFalse(self.service.forget(1, held=held)[1])
        self.assertEqual(held, [refs.name])
        self.assertTrue(self.service.forget(1)[1])
        self.assertFalse(refs.exists())

    def test_forget_with_agents_on_drops_cached_hermes_destinations(self):
        row = self.seed()
        self.service.look()
        self.service.meant = self.service.last["hermes"] = row, time.time()
        self.service.shown_hermes[row["id"]] = row
        self.assertTrue(self.service.forget(0)[1])
        self.assertFalse(self.hermes.list())
        self.assertNotIn("hermes", self.service.last)
        self.assertFalse(self.service.shown_hermes)
        self.assertIsNone(self.service.meant)
        self.assertNotIn("hermes", [app["app"] for app in self.service.known])
        self.assertFalse((self.data / "hermes_chats.json").exists())

    def test_follow_up_does_not_jump_to_another_standalone_chat(self):
        self.service.last["hermes"] = self.seed(), time.time()
        self.seed("Artemis")
        privacy.names.add("Mercury")
        self.no_dispatch(self.ask)
        self.assertFalse(self.host.asked)
        self.hermes.forget(0)
        self.no_dispatch(self.ask)
        self.assertFalse(self.host.asked)

    def test_follow_up_does_not_jump_to_another_t3_thread_or_provider(self):
        step = self.voiced("Ask Hermes in T3 Code to check the build.")
        original = dict(self.t3.rows[-1], _binding=["old", None])
        self.service.last["t3"] = original, time.time()
        for change in (dict(id="different"), dict(_project="moved"), dict(_binding=["other", None])):
            self.t3.rows[-1] = dict(original, **change)
            with self.subTest(change=change):
                self.no_dispatch(step)
                self.assertFalse(self.host.asked)
        self.t3.rows[-1] = dict(original, title="Generated title")
        self.service.serve(step)
        self.assertEqual(self.t3.sent[0][0], "session-1")

    def test_translate_approval_labels_but_never_the_request_or_folder(self):
        self.addCleanup(tongue.use, tongue.code)
        warning = "Hermes can use its own tools in this folder."
        with patch.object(self.host, "approve", wraps=self.host.approve) as ask:
            for lang in ("es", "de", "fr", "pt", "it"):
                with self.subTest(lang=lang):
                    tongue.use(lang)
                    self.service.approve(warning, "Demo", "hermes", workspace=self.work)
                    what, lines = self.host.asked[-1]
                    self.assertNotEqual(tongue.card(what), what)
                    self.assertTrue(ask.call_args.kwargs["literal_lines"])
                    self.assertNotEqual(tongue.about(warning), warning)
                    self.assertEqual(lines, [str(self.work), tongue.about(warning), warning])
                    self.service.approve(warning, "Demo", "t3", thread={"place": "Shop"})
                    what, lines = self.host.asked[-1]
                    self.assertNotEqual(tongue.card(what), what)
                    self.assertTrue(ask.call_args.kwargs["literal_lines"])
                    self.assertEqual(lines, ["Demo (Shop)", warning])

    def test_first_ask_requires_approval_and_uses_a_neutral_folder(self):
        self.service.serve(self.ask)
        self.assertTrue(self.host.asked)
        self.assertIn("hermes", str(self.host.asked).lower())
        self.assertIn(str(self.work), self.host.asked[0][1])
        self.assertIn(self.ask["text"], self.host.asked[0][1])
        self.assertTrue(self.work.is_dir())
        self.assertTrue(self.wires[0].started.wait(2))
        self.assertEqual([wire.calls for wire in self.wires], [["session/new", "session/prompt"]])
        self.assertEqual(self.prompts, [[dict(type="text", text=frame_text(self.ask["text"], agents.ME, agents.ASKED))]])
        self.assertFalse(self.t3.sent)

    def test_first_ask_declined(self):
        self.host.yes = False
        self.no_dispatch(self.ask, expect_approval=True)
        self.assertFalse(self.wires)

    def test_stop_during_first_approval(self):
        def approve(*args, **kw):
            self.host.asked.append(args)
            self.service.stop()
            return True
        self.host.approve = approve
        self.no_dispatch(self.ask, expect_approval=True)
        self.assertFalse(self.wires)

    def test_privacy_change_while_approving_a_new_chat(self):
        def approve(*args, **kw):
            self.host.asked.append(args)
            privacy.names.add("Hermes Agent")
            return True
        self.host.approve = approve
        self.no_dispatch(self.ask, expect_approval=True)
        self.assertFalse(self.wires)

    def test_profile_change_during_first_approval(self):
        def approve(*args, **kw):
            self.host.asked.append(args)
            self.hermes._home = self.data / "different-profile"
            return True
        self.host.approve = approve
        self.no_dispatch(self.ask, expect_approval=True)
        self.assertFalse(self.wires)

    def test_private_chat_is_not_an_empty_app(self):
        self.seed()
        privacy.names.add("Mercury")
        self.no_dispatch(self.ask)
        self.assertEqual(len(self.wires), 1)

    def test_hidden_provider_disappears_from_both_hosts(self):
        privacy.names.add("Hermes Agent")
        self.no_dispatch(self.ask)
        self.assertFalse(self.wires)
        rows = [r for a in self.service.look() for r in a["rows"]]
        self.assertFalse(any(r.get("by") == "hermes" for r in rows))
        with self.assertRaises(pc.Trouble):
            self.service.find("Hermes in T3 Code", reach=True)

    def test_approval_does_not_transfer_to_a_changed_provider(self):
        self.host.by_phone = True  # force explicit desktop confirmation
        self.host.said = "Tell Hermes in T3 Code to check the build"
        def approve(*args, **kw):
            self.host.asked.append(args)
            self.t3.rows[-1]["by"] = "codex"
            return True
        self.host.approve = approve
        self.no_dispatch(dict(self.ask, to="Hermes in T3 Code"), expect_approval=True)

    def test_stop_at_session_creation_and_load_blocks_the_prompt(self):
        original = FakeACP.rpc
        def interrupted(peer, method, *args, **kwargs):
            result = original(peer, method, *args, **kwargs)
            if method in ("session/new", "session/load"):
                self.service.stop()
            return result
        for method in ("session/new", "session/load"):
            if method == "session/load":
                self.seed()
            with self.subTest(method=method), patch.object(FakeACP, "rpc", interrupted):
                self.no_dispatch(self.ask)
                self.assertEqual(self.wires[-1].calls, [method])
                self.assertTrue(self.wires[-1].closed.is_set())

    def test_stop_hermes_in_t3_explains_the_limit_without_a_planner_or_click(self):
        import pilot
        p, window, desktop = self.practice(lambda _: self.fail("a hosted Stop needs no model"))
        result = p.run("Stop Hermes in T3 Code.", window, pilot.LOCAL_TURNS, desktop, quick=True)
        self.assertEqual((result["status"], result["calls"]), ("fail", 0), result)
        self.assertIn("Use Stop in that T3 Code thread", result["say"])
        self.assertFalse(self.wires or self.host.asked or self.t3.sent or window.did)

    def test_hosted_stop_neither_cancels_standalone_nor_queues_a_message(self):
        self.mode = "slow"
        active = self.seed()
        self.assertTrue(self.wires[0].started.wait(2))
        for goal in ("Stop Hermes in T3 Code.", "Stop, Hermes in T3 Code.", "Cancel the T3 Code thread.",
                     "Interrupt the Hermes Agent session in tee three code."):
            with self.subTest(goal=goal):
                self.assertIsNone(words.called_off(goal, "review the patch"))
                step = self.voiced(goal)
                self.assertEqual(step, dict(do="agent", act="cancel", to="T3 Code"))
                for candidate in (step, dict(act="drop"), dict(self.ask, text="Stop")):
                    with self.assertRaisesRegex(pc.Trouble, "Use Stop in that T3 Code thread"):
                        self.service.serve(candidate)
        self.assertFalse(self.voiced("Stop the T3 Chat thread."))
        self.assertFalse(self.host.asked or self.t3.sent or self.wires[0].notifications)
        self.assertTrue(self.hermes.busy(active))

    def test_conflicting_stop_targets_never_reach_a_live_turn(self):
        self.mode = "slow"
        active = self.seed()
        self.assertTrue(self.wires[0].started.wait(2))
        step = self.voiced("Stop Hermes.")
        for candidate in (dict(act="cancel", app="T3 Code"), dict(step, app="T3 Code"),
                          dict(step, to="T3 Code"), dict(step, pack=True), dict(act="drop"), self.ask):
            with self.subTest(step=candidate), self.assertRaises(pc.Trouble):
                self.service.serve(candidate)
        self.assertFalse(self.host.asked or self.t3.sent or self.wires[0].notifications)
        self.assertTrue(self.hermes.busy(active))

    def test_stop_hermes_cancels_only_its_exact_turn(self):
        self.mode = "slow"
        row = self.seed()
        wire = self.wires[0]
        self.assertTrue(wire.started.wait(2))
        self.host.said = "stop hermes"
        step = self.service.quick(self.host.said)
        self.assertEqual(step["act"], "cancel")
        with patch.object(self.hermes, "cancel", wraps=self.hermes.cancel) as cancel:
            self.assertIn("asked Hermes to stop", self.service.serve(step))
            cancel.assert_called_once()
            self.assertEqual(cancel.call_args.args[0]["_live_turn"], row["receipt"]["id"])
        self.assertEqual(wire.notifications, [("session/cancel", {"sessionId": row["id"]})])
        self.assertFalse(self.hermes.busy(row))
        self.assertEqual(len(self.prompts), 1)
        self.assertFalse(self.t3.sent)

    def test_stop_ignores_idle_chats_but_never_guesses_between_two_running(self):
        self.seed("Earlier")
        self.mode = "slow"
        active = self.seed("Active")
        self.assertTrue(self.wires[1].started.wait(2))
        self.service.serve(self.voiced("Stop, Hermes."))
        self.assertFalse(self.hermes.busy(active))
        self.assertEqual(len(self.host.asked), 1)
        first, second = self.seed("First"), self.seed("Second")
        self.assertTrue(all(w.started.wait(2) for w in self.wires[-2:]))
        self.service.last["hermes"] = (second, time.time())
        with self.assertRaisesRegex(pc.Trouble, "Agents"):
            self.service.serve(self.voiced("Stop Hermes"))
        self.assertTrue(self.hermes.busy(first) and self.hermes.busy(second))
        self.assertFalse(self.host.asked)

    def test_cancelled_spoken_stop_does_not_cancel_a_watched_hermes_turn(self):
        from types import SimpleNamespace
        self.mode = "slow"
        active = self.seed()
        self.assertTrue(self.wires[0].started.wait(2))
        session = self.host.s = SimpleNamespace(epoch=1)
        def approve(*args):
            session.epoch += 1   # The watch remains active when the spoken request is stopped.
            return True
        self.host.approve = approve
        with self.assertRaises(pc.Trouble):
            self.service.serve(self.voiced("Stop Hermes"))
        self.assertEqual(session.epoch, 2)
        self.assertTrue(self.hermes.busy(active))
        self.assertFalse(self.wires[0].notifications)

    def test_stop_approval_does_not_follow_a_replacement_turn(self):
        self.mode = "slow"
        row = self.seed()
        self.assertTrue(self.wires[0].started.wait(2))
        self.host.said = "stop hermes"

        def approve(*args):
            self.host.asked.append(args)
            # A different controller stops the old job and starts another in the same chat.
            self.assertTrue(self.hermes.cancel(row))
            self.hermes.send(self.hermes.list()[0], "Different request", wait=False)
            self.assertTrue(self.wires[1].started.wait(2))
            return True

        self.host.approve = approve
        with self.assertRaises(pc.Trouble):
            self.service.serve(self.service.quick(self.host.said))
        self.assertTrue(self.host.asked)
        self.assertTrue(self.hermes.busy(row))
        self.assertFalse(self.wires[1].notifications)

    def test_old_message_draft_does_not_follow_a_new_t3_provider(self):
        source = self.t3.rows[-1]
        source["_binding"] = ["one", None]
        def card():
            apps = self.service.clicked(dict(do="list"))
            group = next(x for x in apps if x["app"] == "T3 Code")
            return next(x for x in group["agents"] if x["id"] == source["id"])
        before = card()
        self.assertEqual(before["view"], card()["view"])
        self.assertEqual(before["provider"], "Hermes Agent")
        original = dict(source)
        self.service.push("answer", original, text="Reply")
        self.assertEqual(self.host.pushed[-1]["view"], before["view"])
        source.update(by="codex", _binding=["two", None])
        after = card()
        self.assertNotEqual(before["view"], after["view"])
        self.service.push("answer", original, text="Late reply")
        self.assertEqual(self.host.pushed[-1]["view"], "")
        message = dict(do="send", app="T3 Code", id=source["id"], text="Review the build.")
        for stale in (dict(message, view=before["view"]), message):
            self.service.clicked(stale)
            self.assertFalse(self.t3.sent)
        self.service.clicked(dict(message, view=after["view"]))
        self.assertEqual(len(self.t3.sent), 1)
        self.assertFalse(self.wires)

    def test_after_restart_only_the_original_provider_can_resume(self):
        before = dict(self.t3.rows[-1], _binding=["origin", None])
        after = dict(before, _binding=["other", None])
        when = time.time()
        wait = dict(conv=before, since=when, receipt=dict(text="Review."))
        with patch.object(self.service, "follow") as follow, patch.object(self.service, "book"), \
                patch.object(self.service, "_hold") as hold:
            self.service.keep("t3", "Mercury", before, "Review.", True)
            queued = hold.call_args.args[0]
            self.assertEqual(queued["_binding"], before["_binding"])
            self.service.take_up(dict(open=[wait], kept=[queued]), {("t3", before["id"]): after})
            self.assertFalse(follow.called)
            restored = hold.call_args.args[0]
            self.assertTrue(restored["ask"])
            self.assertEqual(restored["by"], "hermes")
            self.assertFalse(self.service.same_t3_destination(restored, after))
            current = dict(before, _binding=["origin", "a new request"])
            self.service.take_up(dict(open=[wait], kept=[]), {("t3", before["id"]): current})
            self.assertEqual(follow.call_count, 1)
        self.assertFalse(self.wires)
        self.assertFalse(self.t3.sent)

    def panel_stop(self):
        apps = self.service.clicked(dict(do="list"))
        host = next(a for a in apps if a["app"] == "Hermes Agent")
        card, = host["agents"]
        self.assertIsInstance(card["live"], str)
        self.assertTrue(card["live"])
        return dict(do="cancel", app=host["app"], id=card["id"], turn=card["live"])

    def test_panel_stop_requires_the_displayed_turn(self):
        self.mode = "slow"
        row = self.seed()
        wire = self.wires[0]
        self.assertTrue(wire.started.wait(2))
        button = self.panel_stop()
        self.assertEqual(button["turn"], row["receipt"]["id"])
        for invalid in (None, "", True, "unrelated"):
            with self.subTest(turn=invalid):
                event = dict(button, turn=invalid)
                if invalid is None:
                    del event["turn"]
                self.service.clicked(event)
                self.assertEqual(self.host.pushed[-1]["do"], "trouble")
                self.assertFalse(wire.notifications)
                self.assertTrue(self.hermes.busy(row))
        self.service.clicked(button)
        self.assertEqual(wire.notifications, [("session/cancel", {"sessionId": row["id"]})])
        self.assertFalse(self.hermes.busy(row))
        self.assertFalse(self.host.asked)

    def test_old_panel_stop_cannot_cancel_the_replacement_even_after_refresh(self):
        self.mode = "slow"
        row = self.seed()
        self.assertTrue(self.wires[0].started.wait(2))
        old = self.panel_stop()
        self.assertTrue(self.hermes.cancel(row))
        self.hermes.send(self.hermes.list()[0], "A new turn", wait=False)
        self.assertTrue(self.wires[1].started.wait(2))
        current = self.panel_stop()
        self.assertEqual(current["id"], old["id"])
        self.assertNotEqual(current["turn"], old["turn"])
        self.service.clicked(old)
        self.assertEqual(self.host.pushed[-1]["do"], "trouble")
        self.assertFalse(self.wires[1].notifications)
        self.assertTrue(self.hermes.busy(row))
        self.service.clicked(current)
        self.assertEqual(self.wires[1].notifications, [("session/cancel", {"sessionId": row["id"]})])


if __name__ == "__main__":
    unittest.main()

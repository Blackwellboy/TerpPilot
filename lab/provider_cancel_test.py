"""Cancellation at SDK boundaries. Synthetic packets only, no sockets or real keys.

    python lab/provider_cancel_test.py
"""
import json
import sys
import threading
import unittest
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import httpx
import openai

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import brain, parts, sent

MARK = "Q0FOQ0VMTEVE"
KEPT = "Q09NUExFVEVE"


class Service:
    """A real SDK and a fake transport. Record only the synthetic chat payloads."""
    def __init__(self, routed=False, effort=""):
        self.sent, self.before, self.actions = [], None, []
        url = "https://api.trustedrouter.com/v1" if routed else "https://fake.invalid/v1"
        web = httpx.Client(transport=httpx.MockTransport(self), trust_env=False,
                           event_hooks={"request": [self.preflight, brain.watch_request]})
        self.web = web
        api = openai.OpenAI(api_key="not-a-key", base_url=url, http_client=web, max_retries=0)
        self.model = brain.OpenBrain(parts.ROUTE if routed else "fixture", "Rules.", url,
                                     key="UNUSED", client=api, effort=effort)

    def preflight(self, request):
        if self.before and request.url.path.endswith("/chat/completions"):
            action, self.before = self.before, None
            action()

    def __call__(self, request):
        if request.url.path.endswith("/models"):
            row = dict(id=parts.ROUTE, object="model", created=1, owned_by="test",
                       architecture=dict(input_modalities=["text", "image"]),
                       trustedrouter=dict(default_min_privacy_tier=3))
            return httpx.Response(200, json=dict(object="list", data=[row]))
        self.sent.append(json.loads(request.content))
        kind = self.actions.pop(0) if self.actions else "answer"
        if kind == "reject":
            return httpx.Response(400, json={"error": {"message": "unsupported reasoning_effort"}})
        event = dict(id="x", object="chat.completion.chunk", created=1, model="fake",
                     choices=[dict(index=0, delta=dict(content="first"), finish_reason="stop")])
        if kind == "route_error":
            event["choices"][0]["finish_reason"] = None
            error = dict(error=dict(code="400", message="No route candidates match the requested provider filters"))
            return httpx.Response(200, headers={"content-type": "text/event-stream"},
                                  text=f"data: {json.dumps(event)}\n\ndata: {json.dumps(error)}\n\n")
        return httpx.Response(200, headers={"content-type": "text/event-stream"},
                              text=f"data: {json.dumps(event)}\n\ndata: [DONE]\n\n")


class ProviderCancellation(unittest.TestCase):
    def test_cancelled_header_check_also_stops_the_body(self):
        cancelled = threading.Event()
        pending = brain.PendingReply(cancelled.is_set)
        cancelled.set()
        with self.assertRaises(RuntimeError):
            pending.trace("http11.send_request_headers.started", {})
        cancelled.clear()  # a fresh question starts
        with self.assertRaises(RuntimeError):
            pending.trace("http11.send_request_body.started", {})
        brain.PendingReply(cancelled.is_set).check()

    def service(self, **options):
        s = Service(**options)
        self.addCleanup(s.model.kill)
        return s

    def test_withdrawn_question_stays_out_of_later_requests(self):
        for during_list in (True, False):
            with self.subTest(during_list=during_list):
                s = self.service(routed=during_list)
                b, book = s.model, sent.Book()
                settings = dict(use="api", maker="openai", address=str(b.client.base_url), model=b.name)
                with patch.object(sent, "BOOK", book):
                    sent.watch(b, settings, "Rules.")
                    b.ask("answered before")
                    kept = []

                    def cancel(request):
                        if request.url.path.endswith("/models" if during_list else "/chat/completions"):
                            kept.append(b.drop())

                    hooks = s.web.event_hooks["request"]
                    with patch.dict(s.web.event_hooks, request=[cancel, *hooks]):
                        self.assertEqual(b.ask("withdrawn text", picture=MARK)["text"], "")
                    receipt = book.list[-1].calls[-1]
                    self.assertTrue(receipt.dropped)
                    if during_list:
                        self.assertTrue(receipt.kept)
                    self.assertEqual(len(s.sent), 1)
                    for question in ("unrelated", "another"):
                        self.assertEqual(b.ask(question)["text"], "first")
                    self.assertEqual(len(s.sent), 3)
                    for request in s.sent[1:]:
                        history = json.dumps(request["messages"])
                        self.assertIn("answered before", history)
                        self.assertNotIn("withdrawn text", history)
                        self.assertNotIn(MARK, history)
                    self.assertEqual(kept, [False])
                    self.assertEqual(b.place, 3)

    def test_drop_after_busy_response_keeps_planner_context(self):
        s = self.service()
        b = s.model
        busy = httpx.Response(429, request=httpx.Request("POST", "https://fake.invalid"))
        error = openai.APIStatusError("busy", response=busy, body=None)
        with patch.object(b.client.chat.completions, "create", side_effect=error) as create, \
                patch.object(brain.busy.Tries, "rest", side_effect=lambda delay: b.drop() and False):
            self.assertEqual(b.ask("received before cancellation", picture=MARK)["text"], "")
        self.assertEqual(create.call_count, 1)
        self.assertTrue(b.keeps)
        self.assertEqual(b.ask("next")["text"], "first")
        history = json.dumps(s.sent[0]["messages"])
        self.assertIn("received before cancellation", history)
        self.assertNotIn(MARK, history)

    def test_partial_cancel_retires_only_that_picture(self):
        for routed in (False, True):
            with self.subTest(routed=routed):
                s = self.service(routed=routed)
                b = s.model
                b.ask("answered", picture=KEPT)
                result = b.ask("interrupted", lambda _: b.drop(), picture=MARK)
                self.assertEqual(result["text"], "first")
                self.assertTrue(b.dropped)
                for ask in ("next", "again"):
                    self.assertEqual(b.ask(ask)["text"], "first")
                self.assertEqual(len(s.sent), 4)
                payloads = [json.dumps(req["messages"]) for req in s.sent]
                self.assertEqual([p.count(KEPT) for p in payloads], [1, 1, 1, 1])
                self.assertEqual([p.count(MARK) for p in payloads], [0, 1, 0, 0])

    def test_drop_in_sdk_before_transport(self):
        s = self.service()
        s.before = s.model.drop
        self.assertEqual(s.model.ask("interrupted", picture=MARK)["text"], "")
        self.assertEqual(s.model.ask("next")["text"], "first")
        self.assertEqual((len(s.sent), MARK in json.dumps(s.sent)), (1, False))

    def test_old_sdk_worker_stays_cancelled_after_a_new_question(self):
        s = self.service()
        resume = threading.Event()
        workers = []

        def waiting():
            workers.append(threading.current_thread())
            s.model.drop()
            resume.wait(3)

        s.before = waiting
        try:
            self.assertEqual(s.model.ask("old", picture=MARK)["text"], "")
            self.assertEqual(s.model.ask("new")["text"], "first")
        finally:
            resume.set()
        workers[0].join(2)
        self.assertFalse(workers[0].is_alive())
        self.assertEqual((len(s.sent), MARK in json.dumps(s.sent)), (1, False))

    def test_retry_only_before_output(self):
        s = self.service(effort="low")
        b = s.model
        s.actions.append("reject")
        self.assertEqual(b.ask("safe")["text"], "first")
        self.assertEqual([req.get("reasoning_effort") for req in s.sent], ["low", None])

        s = self.service(effort="low")
        b = s.model
        delivered = []

        def stream(**request):
            yield SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content="click 1\n"), finish_reason=None)])
            response = httpx.Response(400, request=httpx.Request("POST", "https://fake.invalid"))
            raise openai.APIStatusError("unsupported reasoning_effort", response=response, body=None)

        with patch.object(b.client.chat.completions, "create", side_effect=stream) as create:
            with self.assertRaises(brain.Down):
                b.ask("one step", delivered.append)
        self.assertEqual((create.call_count, delivered), (1, ["click 1\n"]))

    def test_verified_route_error_after_output_cannot_resend(self):
        s = self.service(routed=True)
        b = s.model
        b.ask("answered", picture=KEPT)
        s.actions.append("route_error")
        delivered = []
        with self.assertRaises(brain.Unchecked):
            b.ask("now?", delivered.append)
        self.assertEqual((len(s.sent), delivered), (2, ["first"]))

    def test_anthropic_cancel_on_last_delta(self):
        for why in ("end_turn", "pause_turn"):
            with self.subTest(stop_reason=why):
                sent = []

                @contextmanager
                def stream(**request):
                    sent.append(json.dumps(request["messages"], default=vars))
                    piece = SimpleNamespace(type="text", text="first")
                    reply = SimpleNamespace(content=[piece], stop_reason=why if len(sent) == 1 else "end_turn")
                    yield SimpleNamespace(text_stream=iter(["first"]), get_final_message=lambda: reply)

                b = brain.AnthropicBrain("fixture", "Rules.", client=SimpleNamespace(messages=SimpleNamespace(stream=stream)))
                with self.assertRaisesRegex(RuntimeError, "dropped"):
                    b.ask("interrupted", lambda _: b.drop(), picture=MARK)
                self.assertEqual(b.ask("next")["text"], "first")
                self.assertEqual((len(sent), MARK in sent[-1]), (2, False))
                sent.clear()
                self.assertEqual(b.ask("normal")["text"], "firstfirst" if why == "pause_turn" else "first")
                self.assertEqual(len(sent), 2 if why == "pause_turn" else 1)


if __name__ == "__main__":
    unittest.main()

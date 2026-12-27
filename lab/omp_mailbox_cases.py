"""Deterministic races at the mailbox boundary. No bridge, files or real sleeps."""
import json
from types import SimpleNamespace
from unittest.mock import patch

from agent_connect import mailbox
from agent_connect.core import ConnectError


def run(check):
    def send(receipt=None, *, refuse=False, reply=False, claim=True, stop=None, locked=0, both=False):
        files, letters = {}, []
        clock = SimpleNamespace(now=0., attempts=0)
        clock.time = clock.monotonic = lambda: clock.now

        def write(path, data):
            files[path] = data
            if path.endswith(".msg"):
                letters.append(json.loads(data))
                clock.base = path[:-4]

        def remove(path):
            if path.endswith(".msg"):
                clock.attempts += 1
                if clock.attempts > 40:
                    raise AssertionError("unbounded withdrawal")
                if clock.attempts <= locked:
                    raise PermissionError()
            if files.pop(path, None) is None:
                raise FileNotFoundError()

        def sleep(seconds):
            clock.now += seconds
            if clock.now > 7:
                raise AssertionError("unbounded wait")
            if claim:
                files.pop(clock.base + ".msg", None)
                # A claim is not acceptance. Delay the answer well beyond the old 300 ms grace.
                if receipt is not None and clock.now >= .6:
                    # Tern may be partway through writing the receipt when we first see it.
                    files[clock.base + (".no" if refuse else ".yes")] = None if reply and clock.now < .7 else receipt
                    if both:
                        files[clock.base + ".no"] = {"why": "another session"}

        clock.sleep = sleep
        fake = SimpleNamespace(remove=remove, path=SimpleNamespace(join=mailbox.os.path.join, exists=files.__contains__))
        with (patch.object(mailbox, "time", clock), patch.object(mailbox, "os", fake),
              patch.object(mailbox, "write", write), patch.object(mailbox, "load", files.get)):
            try:
                result = mailbox.hand_over("box", "chat", {"text": "hello"}, "tern" if reply else "omp",
                                           wait=1, reply=reply, cancelled=lambda: stop is not None and clock.now >= stop)
            except ConnectError as e:
                result = e
        check("one publication with a deadline", len(letters) == 1 and letters[0]["until"] - letters[0]["at"] == 1000)
        return result, clock, files

    result, _, files = send({"ok": True})
    check("OMP accepts only after its receipt", result == {"ok": True} and not files)
    result, _, files = send({"why": "another session"}, refuse=True)
    check("a late refusal still refuses", type(result) is ConnectError and "another session" in str(result) and not files)
    for receipt in (None, {}, {"ok": 1}, {"ok": False}, {"ok": True, "why": "refused"}):
        result, _, _ = send(receipt)
        check(f"no proven acceptance from {receipt}", isinstance(result, mailbox.Uncertain))
    result, _, files = send({"ok": True}, both=True)
    check("conflicting acknowledgments prove neither outcome", isinstance(result, mailbox.Uncertain) and not files)
    result, _, _ = send({"why": "unknown", "uncertain": True}, refuse=True)
    check("a failed confirmation is not proof of refusal", isinstance(result, mailbox.Uncertain) and "not sent" not in str(result))
    result, clock, _ = send(stop=.1)
    check("Stop after claim does not promise withdrawal", isinstance(result, mailbox.Uncertain) and clock.now < .5)
    result, clock, files = send(claim=False, stop=.1, locked=2)
    check("Stop can still withdraw after a short Windows read", str(result) == mailbox.STOPPED and not files and clock.attempts == 3)
    for stop in (.1, None):
        result, clock, files = send(claim=False, stop=stop, locked=100)
        check("a persistent lock leaves a veto and a bounded, uncertain result",
              isinstance(result, mailbox.Uncertain) and files.get(clock.base + ".stop") == "stop"
              and 1 < clock.attempts < 25 and clock.now <= (stop or 1) + .6)
    for receipt in ({"status": "queued"}, {"pane": 5}, {"shown": True}, {"said": "ready"}):
        result, _, files = send(receipt, reply=True)
        check("Tern keeps its own receipt", result == receipt and not files)

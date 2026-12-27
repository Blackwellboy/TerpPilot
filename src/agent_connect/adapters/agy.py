"""Antigravity adapter: wraps the vendored agy-connect client (agy_client.py)."""
from __future__ import annotations

import os
from typing import List, Optional
from pathlib import Path

from ..core import (NEEDS_YOU, WORKING, Adapter, ConnectError, NotOpen, ThreadList, frame_text, parse_frame, receipt_for,
                    rest_state, strip_frame)
from . import agy_client
from .agy_client import Agy, AgyError, AgyGone

_ROLE_MAP = {"message": "inbox"}


class AgyAdapter(Adapter):
    name = "agy"
    verbs = ("ls", "read", "status", "send", "ask", "watch", "new")

    def __init__(self):
        self._agy: Optional[Agy] = None

    def _do(self, what):
        """Ask the running app. If it restarted since last time, find it again, once."""
        for again in (True, False):
            try:
                if self._agy is None:
                    self._agy = Agy()
                return what(self._agy)
            except AgyGone as e:
                had, self._agy = self._agy, None
                if not (again and had):
                    raise NotOpen(f"agy: {e}")
            except AgyError as e:
                raise ConnectError(f"agy: {e}")

    def available(self) -> bool:
        try:
            return bool(agy_client.discover_all())
        except Exception:
            return False

    def doctor(self) -> dict:
        hubs = agy_client.discover_all()
        out = {"app": "agy", "running": bool(hubs), "hubs": len(hubs)}
        if hubs:
            out.update(pid=hubs[0].pid, port=hubs[0].port, version=hubs[0].version,
                       conversations=len(Agy(hubs[0]).conversations()))
        return out

    @staticmethod
    def _conv(r: dict) -> dict:
        state = (NEEDS_YOU if r.get("waiting") else WORKING if r.get("working") or r.get("status") not in ("IDLE", "UNKNOWN")
                 else rest_state(r.get("modified")))
        return {"app": "agy", "id": r["id"], "title": strip_frame(r.get("title") or ""), "status": r.get("status") or "?",
                "state": state, "updated": r.get("modified") or "", "steps": r.get("steps") or 0,
                "extra": r.get("workspace") or "", "_uri": r.get("uri") or ""}

    def list(self, limit: int = 20) -> List[dict]:
        rows = [self._conv(r) for r in self._do(lambda a: a.conversations()) if not r.get("archived")]
        return ThreadList(rows, limit)

    def resolve(self, ident: str) -> dict:
        return self._conv(self._do(lambda a: a.resolve(ident)))

    def marker(self, conv: dict):
        s = self._do(lambda a: a.summary(conv["id"]))
        return (s.get("steps"), s.get("status"))

    def read(self, conv: dict, last: int = 20, full: bool = False, since: int = 0) -> List[dict]:
        cid = conv["id"]
        if since:
            steps = [n for i, s in enumerate(self._do(lambda a: a.raw_steps(cid, since)))
                     if (n := agy_client.normalize(s, i, full))][-last:]
        else:
            reply = self._do(lambda a: a.read({"id": cid}, last=last, full=full))
            if (reply.get("conversation") or {}).get("id") != cid:
                raise ConnectError("agy: that conversation changed")
            steps = reply.get("steps", [])
        out = []
        for s in steps:
            role, text, who = _ROLE_MAP.get(s.get("role"), s.get("role") or "system"), s.get("text") or "", s.get("sender")
            if role in ("user", "inbox") and parse_frame(text):
                role, who, text = "inbox", parse_frame(text), strip_frame(text)
            if s.get("tools"):
                text = (text + "  " if text else "") + "(" + ", ".join(s["tools"]) + ")"
            out.append({"role": role, "text": text, "at": s.get("at") or "", "sender": who})
        return out

    def busy(self, conv: dict) -> bool:
        s = self._do(lambda a: a.summary(conv["id"]))
        return s.get("status") != "IDLE" or s.get("working", False)

    def send(self, conv: dict, text: str, sender: Optional[str] = None, note: str = "", wait: bool = True, *, cancelled=None) -> dict:
        steps = self._do(lambda a: a.summary(conv["id"]))["steps"]
        receipt = receipt_for(text, base=steps)         # only what comes after this counts as the answer
        message = frame_text(text, sender, note)

        def dispatch(client):
            # Both the summary and rediscovery after a restart can outlast Stop.
            if cancelled and cancelled():
                raise ConnectError("Stopped, so nothing was sent.")
            return client.send(conv, message, sender)

        self._do(dispatch)
        return receipt

    def _mine(self, conv: dict, receipt: dict):
        msgs = self.read(conv, last=10 ** 6, full=True, since=receipt.get("base", 0))      # all of it: after long work the message is far back
        tail = " ".join(receipt["text"].split())[-60:]
        return next((i for i, m in enumerate(msgs) if m["role"] in ("user", "inbox")
                     and " ".join(m["text"].split()).endswith(tail)), -1), msgs

    def new(self, text: str, title: Optional[str] = None, model: Optional[str] = None, sender: Optional[str] = None,
            note: str = "", cwd: Optional[str] = None, wait: bool = True, *, cancelled=None) -> dict:
        folder = Path(cwd).as_uri() if cwd and os.path.isdir(cwd) else None
        prompt = frame_text(text, sender, note)

        def dispatch(client):
            if cancelled and cancelled():
                raise ConnectError("Stopped, so nothing was sent.")
            options = {"cancelled": cancelled} if cancelled is not None else {}
            return client.new(prompt, model=model, title=title, folder=folder, **options)

        res = self._do(dispatch)
        # After acceptance a Stop or a missing summary cannot undo delivery.
        # Never search for another chat with that title.
        conv = {"app": "agy", "id": res["id"], "title": title or text[:60], "status": "RUNNING", "updated": "", "steps": 0, "extra": ""}
        if not (cancelled and cancelled()):
            try:
                conv = self._conv(self._do(lambda a: a.summary(res["id"])))
            except ConnectError:
                pass
        return {**conv, "title": title or conv["title"], "state": WORKING, "receipt": receipt_for(text)}

    def discard(self, conv: dict) -> None:
        self._do(lambda a: a.delete(conv["id"]))

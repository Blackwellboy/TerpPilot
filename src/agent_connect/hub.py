"""All apps at once, kept warm: for programs that stay open and ask often.

    hub = Hub()
    hub.list()                      # [{"app", "ok", "why", "rows"}], every app asked at the same time
    hub["codex"].send(conv, ...)     # the one adapter per app, with its connection already open
"""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as Late, wait as wait_for
from threading import Lock
from typing import Dict, List, Optional
from weakref import WeakKeyDictionary

from .core import Adapter, ConnectError, ThreadList, app_names, canonical_app, get_adapter


def plain(e: Exception) -> str:
    """The reason without the app's name in front, which the caller shows anyway."""
    text = str(e) or e.__class__.__name__
    head, sep, rest = text.partition(": ")
    return rest if sep and head in app_names() else text


class _Ticket:
    """The watch owns a ticket. Only the hub keeps its reply."""
    def __init__(self, name: str):
        self.name = name


def _too_shallow(job, limit):
    """A clipped panel read supersedes stale alerts but cannot cover a deeper watch."""
    if not job.done() or job.cancelled() or job.exception() is not None:
        return False
    rows = job.result()
    return isinstance(rows, ThreadList) and rows.partial and rows.limit < limit


class Hub:
    def __init__(self, adapters: Optional[Dict[str, Adapter]] = None):
        self.apps = adapters or {n: get_adapter(n) for n in app_names()}
        self._pool = ThreadPoolExecutor(2 * len(self.apps), thread_name_prefix="agents")
        self._asking: dict = {}
        self._lock = Lock()
        self._late: WeakKeyDictionary = WeakKeyDictionary()
        self._visibility = None

    def __getitem__(self, app: str) -> Adapter:
        return self.apps[app if app in self.apps else canonical_app(app)]

    def visibility(self, revision, hidden):
        """Never collect a delayed reply across a change of privacy rules."""
        with self._lock:
            if revision != self._visibility:
                self._visibility = revision
                self._late.clear()
            elif hidden:
                for ticket in list(self._late):
                    if ticket.name in hidden:
                        del self._late[ticket]

    def _request(self, name, limit, pending):
        """Keep one read per app. Only its watch can collect a late reply.
        Keep the ticket opaque. A standing order holds no rows or messages."""
        with self._lock:
            ticket = pending.get(name) if pending is not None else None
            if ticket is not None and ticket.name == name and ticket in self._late:
                self._refresh(name)
                if not _too_shallow(self._late[ticket], limit):
                    return ticket, self._late[ticket]
            current = self._asking.get(name)
            if current and not current.done():
                # A different call started this read. Wait for the adapter,
                # never use that result to choose a new target.
                return None, current
            self._refresh(name)                 # before replacing even a reply that arrived after its caller left
            job = self._pool.submit(self.apps[name].list, limit)
            self._asking[name] = job
            ticket = _Ticket(name)
            if pending is not None:
                self._late[ticket] = job        # other reads can finish while this poll waits for the remaining apps
            return ticket, job

    def _refresh(self, name):
        """Under the lock, retain the latest completed list or loss of access
        for each watch. An unfinished read or a timeout cannot erase an alert."""
        job = self._asking.get(name)
        if job is None or not job.done() or job.cancelled():
            return
        error = job.exception()
        if error is None or isinstance(error, ConnectError):
            for ticket in self._late:
                if ticket.name == name:
                    self._late[ticket] = job

    def list(self, limit: int = 60, wait: float = 6.0, only: Optional[List[str]] = None,
             pending: Optional[dict] = None) -> List[dict]:
        """One slow or closed app never holds up or breaks the others.
        A partial list can be displayed but cannot establish a unique target."""
        names = [n if n in self.apps else canonical_app(n) for n in only] if only else list(self.apps)
        end, out = time.monotonic() + wait, []
        jobs = {n: self._request(n, limit, pending) for n in dict.fromkeys(names)}
        for n, (ticket, job) in jobs.items():
            if pending is not None:
                pending.pop(n, None)
            if ticket is None:
                # Wait for the adapter to be free, never past the common
                # deadline. Do not queue an abandoned request behind it.
                wait_for([job], timeout=max(0.0, end - time.monotonic()))
                if job.done() and time.monotonic() < end:
                    ticket, job = jobs[n] = self._request(n, limit, pending)
                if ticket is None and pending is not None:
                    # The adapter was busy. Retry later without claiming
                    # another caller's reply or starting a queued read.
                    pending[n] = None
            if ticket is not None and not job.done():
                wait_for([job], timeout=max(0.0, end - time.monotonic()))
        if pending is not None:
            # A single-app refresh may have resolved an alert while another
            # app was slow. Collect all the watch's replies after the waits.
            with self._lock:
                for n, (ticket, job) in jobs.items():
                    if ticket is not None:
                        if ticket not in self._late:  # hidden while another app was slow
                            jobs[n] = None, job
                            continue
                        self._refresh(n)
                        latest = self._late[ticket]
                        if _too_shallow(latest, limit):
                            # The panel refreshed during the wait for a different
                            # app. Request a fresh deep read on the next poll.
                            pending[n] = None
                            jobs[n] = None, latest
                        else:
                            jobs[n] = ticket, latest
        for n, (ticket, job) in jobs.items():
            try:
                if ticket is None:
                    raise Late
                # Keep a ticket only if the reply is unfinished. An adapter
                # can itself raise TimeoutError and needs a new read next time.
                if not job.done():
                    if pending is not None:
                        pending[n] = ticket
                    raise Late
                rows = job.result()
                # A newer target search can supersede a delayed watch read.
                # Don't widen the watch's baseline when that search went deeper.
                if len(rows) > limit:
                    rows = ThreadList(rows, limit)
                reply = {"app": n, "ok": True, "why": "", "rows": rows}
                if getattr(rows, "partial", False):
                    reply["partial"] = True
                out.append(reply)
            except Late:
                out.append({"app": n, "ok": False, "why": "it did not answer in time", "rows": []})
            except ConnectError as e:
                out.append({"app": n, "ok": False, "why": plain(e), "rows": []})
            except Exception as e:                  # an update of the app changed something under us
                out.append({"app": n, "ok": False, "why": f"it answered in a way I do not know ({e.__class__.__name__})", "rows": []})
        return out

    def warm(self) -> None:
        """Open every connection, so the first real question does not pay for it."""
        self._pool.submit(self.list)

    def close(self) -> None:
        self._pool.shutdown(wait=False, cancel_futures=True)
        for a in self.apps.values():
            a.close()

"""The program itself: one of it at a time, the socket, and the window if there is one."""
from __future__ import annotations

import logging
import os
import queue
import re
import resource
import signal
import sys
import threading
import time
from typing import Any, Callable

from . import __version__, guests, ipc
from .app import Assistant, Next, sentence
from .core import Outcome, Trouble, cut, flat

log = logging.getLogger("terp")
OFF = "Other programs may not use this PC through TerpPilot. The user can allow it in the settings: Let other agents use this PC."
SHOWN = ("phase", "question", "asked", "source", "open", "muted", "quiet", "speaking", "dictating", "failed", "busy", "mood", "since", "shortcut", "shortcut_note", "voice", "voice_note", "ready", "locked")


def _visible(state: dict, agent: bool, hand: bool) -> dict:
    if agent:
        return dict(phase=state["phase"], busy=state["busy"])
    return {k: state[k] if k != "question" or hand else "" for k in SHOWN}


class _Feed:
    def __init__(self, agent: bool, hand: bool):
        self.agent, self.hand = agent, hand
        self.pending: queue.Queue[dict] = queue.Queue(32)
        self.closed = threading.Event()
        self.last: dict = {}

    def publish(self, state: dict) -> None:
        # Called on the app thread. Never wait for a reader or drop a
        # transition silently. A slow client can reconnect for a snapshot.
        if not self.closed.is_set() and (view := _visible(state, self.agent, self.hand)) != self.last:
            try:
                self.pending.put_nowait(view)
                self.last = view
            except queue.Full:
                self.closed.set()


class Desk:
    """What comes in over the socket. It never hands out what the user said, noted or wrote."""

    def __init__(self, app: Assistant, window: Callable[[], bool] = lambda: False):
        self.app, self.window, self.seen = app, window, 0.0
        self.guests = guests.Guests()
        self.theirs: set[Next] = set()
        self._jobs = threading.Lock()
        self._feeds: set[_Feed] = set()
        self._feed_lock = threading.Lock()
        if watch := getattr(app, "watch", None):
            watch(self._publish)
        if hear := getattr(app.settings, "on_change", None):
            hear(self.changed)

    def changed(self, names: set[str]) -> None:
        if "agents" in names and not self.app.settings.get("agents"):               # switched off: everybody is locked out at once
            with self._feed_lock:
                for feed in self._feeds:
                    if feed.agent:
                        feed.closed.set()
            with self._jobs:
                self.guests = guests.Guests()                       # an answer still in flight cannot grant access again
                pending = tuple(self.theirs)
            for n in pending:
                self.app.cancel(n)

    def _publish(self) -> None:
        with self._feed_lock:
            if self._feeds:
                state = self.app.state()
                for feed in self._feeds:
                    feed.publish(state)

    def _status(self, view: dict, agent: bool) -> dict:
        reply = dict(ok=True, version=__version__, state=view)
        if not agent:
            a = self.app
            reply.update(pid=os.getpid(), parts=dict(a.parts.told(), window="yes" if self.window() else "no"),
                         took=dict(a.parts.took), problems=[dict(part=p, why=sentence(w)) for p, w in list(a.parts.problems.items())])
        return reply

    def _subscribe(self, peer: ipc.Peer, agent: bool, send: Callable[[dict], bool], connected: Callable[[], bool]) -> None:
        feed = _Feed(agent, not agent and peer.by_hand())
        with self._feed_lock:
            # Register and snapshot together, before any potentially slow
            # status formatting or I/O. Reserve room for ordinary commands.
            full = len(self._feeds) >= ipc.GUESTS // 2
            if not full:
                view = feed.last = _visible(self.app.state(), agent, feed.hand)
                self._feeds.add(feed)
        if full:
            send(dict(ok=False, error="Too many status subscribers."))
            return
        try:
            previous = None
            while connected() and not feed.closed.is_set():
                if agent and not self.app.settings.get("agents"):
                    return
                current = self._status(view, agent)
                # Recheck after formatting. A queued view may still carry
                # a question the reader can no longer see.
                if view.get("question") and (not feed.hand or not peer.by_hand()):
                    with self._feed_lock:
                        feed.hand = False
                    current["state"] = view = dict(view, question="")
                if current != previous:
                    if previous is None:
                        message = current
                    else:
                        message = dict(event="state", state=view)
                        for k in ("parts", "took", "problems"):
                            if current.get(k) != previous.get(k):
                                message[k] = current[k]
                    if feed.closed.is_set() or not send(message):
                        return
                    previous = current
                    if feed.closed.is_set() or not connected():
                        return
                try:
                    view = feed.pending.get(timeout=.5)
                except queue.Empty:
                    # Check idle disconnects and startup details that change
                    # outside Assistant.watch. Never wait for another request.
                    pass
        finally:
            with self._feed_lock:
                self._feeds.discard(feed)

    def allowed(self, peer: ipc.Peer) -> bool:
        """May it start something? The user at a terminal may, and other programs if the user said so."""
        return bool(self.app.settings.get("agents")) or peer.by_hand()

    def handle(self, m: dict, peer: ipc.Peer, tell: Callable[[dict], bool]) -> dict | ipc.Subscription:
        cmd, a = m["cmd"], self.app
        if cmd == "ping":
            return dict(ok=True)
        if m.get("agent") and not a.settings.get("agents"):
            return dict(ok=False, error=OFF)
        if cmd == "status":
            agent = bool(m.get("agent"))
            return self._status(_visible(a.state(), agent, not agent and peer.by_hand()), agent)
        if cmd == "subscribe":
            agent = bool(m.get("agent"))
            return ipc.Subscription(lambda send, connected: self._subscribe(peer, agent, send, connected))
        if cmd == "talk":
            a.toggle()
        elif cmd == "hold":
            a.key(True)
        elif cmd == "release":
            a.key(False)
        elif cmd == "stop":
            a.stop()
        elif cmd == "mute":
            a.mute()
        elif cmd == "quit":
            a.quit()
        elif cmd == "type":
            if not self.window():
                return dict(ok=False, error='There is no window to type in. Use: terppilot do "..."')
            a.show("type")
        elif cmd == "show":
            if not self.window():
                return dict(ok=False, error="There is no window.")
            a.show(str(m.get("page") or "home")[:20])
        elif cmd in ("do", "say", "undo"):
            return self.do(m, peer, tell)
        elif cmd in ("look", "act", "check"):
            return self.guest(cmd, m, peer, tell)
        elif cmd in ("question", "yes", "no"):
            return self.answer(cmd, m, peer)
        else:
            return dict(ok=False, error="That is no command I know.")
        return dict(ok=True)

    def answer(self, cmd: str, m: dict, peer: ipc.Peer) -> dict:
        s = self.app.state()
        if s["phase"] != "holding":
            return dict(ok=False, error="There is no question open.")
        if not peer.by_hand():                              # not even with `agents` on: only the user says yes
            return dict(ok=False, error="Only you can answer that. Use the buttons or your own terminal.")
        if cmd == "question":
            seen = self.seen == s["asked"]           # that there is a bar does not say that anybody saw this question in it
            self.seen = s["asked"]
            return dict(ok=True, question=s["question"], asked=s["asked"], seen=seen)
        if m.get("asked") != s["asked"]:
            return dict(ok=False, error="Another question has taken its place. Look at it first.")
        if cmd == "yes" and time.time() - s["asked"] < .6:
            return dict(ok=False, error="That question came up just now. Look at it first.")
        self.app.answer(cmd == "yes", s["asked"])
        return dict(ok=True)

    def do(self, m: dict, peer: ipc.Peer, tell: Callable[[dict], bool]) -> dict:
        group = self.guests
        if not self.allowed(peer):
            return dict(ok=False, error=OFF)
        text = "undo that" if m["cmd"] == "undo" else str(m.get("text") or "").strip()
        if not text:
            return dict(ok=False, error="There is nothing to do in that.")
        # "stop" is always understood. A yes is not: while a question is open, this waits its turn like anything else.
        from . import words
        hand = not m.get("agent") and peer.by_hand()
        if words.is_stop(text) and hand:
            self.app.stop()
            return dict(ok=True)
        v = words.verdict(text)                             # "undo that" is a no only where there is a question
        if v == "yes" or v and self.app.state()["phase"] == "holding":
            return dict(ok=False, error="An answer does not go this way. Use the buttons or run `terppilot yes` or `terppilot no` in your own terminal.")
        if not m.get("wait") and self.app.state()["phase"] == "holding":
            return dict(ok=False, error="TerpPilot waits for a yes or a no first.")
        source = "you" if hand else (str(m.get("source") or "")[:30] or "a script")
        more: dict[str, Any] = {}
        if not hand:                                        # whatever it says about itself: only the user's own hand needs no letting in
            who, program, key = self.known(m, peer)
            try:
                group.guest(key)
            except Trouble as e:
                return dict(ok=False, error=sentence(e))
            source, more = who, dict(group=group, program=program)
        if not m.get("wait"):
            if hand:
                self.app.request(text, source=source)
            else:
                if self._request(text, source, done=lambda o: guests.note(who, program, "do", o), **more) is None:
                    return dict(ok=False, error=OFF)
            return dict(ok=True)
        o = self.follow(text, source, tell, **more)
        if more:
            guests.note(who, program, "do", o)
        return dict(ok=o.status in ("done", "answer"), outcome=dict(status=o.status, say=o.say, steps=o.steps, ms=o.ms, used_model=o.used_model))

    def _request(self, text: str, source: str, done: Callable[[Outcome], None], group: guests.Guests | None = None, program: str = "", **more: Any) -> Next | None:
        """Keep a guest's job until it actually ends, even when the caller does not wait."""
        if group is None:
            return self.app.request(text, source=source, done=done, **more)
        enter = group.enter(source, program)
        finished, n = False, None

        def revoked() -> bool:
            return group is not self.guests or not self.app.settings.get("agents")

        def admitted(p: Any) -> Outcome | None:
            # Refuse entry locally. A general Stop here would also forget
            # queued user requests. finish reports cancellation to the guest.
            if revoked():
                return Outcome("declined", OFF, aloud=False)
            result = enter(p)
            return Outcome("declined", OFF, aloud=False) if revoked() else result

        def finish(o: Outcome) -> None:
            nonlocal finished
            with self._jobs:
                if finished:
                    return
                finished = True
                # Never return the old job's view, controls or picture after
                # access was withdrawn, even if the switch is already back on.
                if revoked():
                    message = " ".join(x for x in ("Access was switched off.", getattr(o, "guest_progress", ""), "Check before retrying.") if x)
                    o = Outcome("stopped", message, ms=o.ms, aloud=False)
                if n is not None:
                    self.theirs.discard(n)
            done(o)

        if revoked():
            done(Outcome("declined", OFF, aloud=False))
            return None
        if stream := more.get("told"):
            def while_allowed(what: str, details: dict) -> None:
                if not revoked():
                    stream(what, details)
            more["told"] = while_allowed
        n = self.app.request(text, source=source, done=finish, enter=admitted, **more)
        with self._jobs:
            if finished:                                          # the job can finish before request returns
                return n
            if not revoked():
                self.theirs.add(n)
                return n
        self.app.cancel(n)                                        # switched off while request was posting the job
        return n

    def follow(self, text: str, source: str, tell: Callable[[dict], bool], **more: Any) -> Outcome:
        """One request to its end, or until whoever asked is gone."""
        over, got = threading.Event(), []

        def told(what: str, more_: dict) -> None:
            tell(dict(event=what, **more_))

        def done(o: Outcome) -> None:
            got.append(o)
            over.set()
        n = self._request(text, source, told=told, done=done, **more)
        while not over.wait(1):
            if not tell(dict(event="still")):               # whoever asked is gone
                if n is not None:
                    self.app.cancel(n)
                over.wait(5)
                break
        return got[0] if got else Outcome("stopped", "Stopped")

    def known(self, m: dict, peer: ipc.Peer) -> tuple[str, str, str]:
        """Who asks: what it calls itself, the program that is behind it, and which of its sessions."""
        program = guests.program(getattr(peer, "pid", 0))
        who = cut(flat(re.sub(r"[^\w .-]", "", str(m.get("source") or ""))), 30) or cut(os.path.basename(program), 30) or "a script"
        return who if who != "you" else "a script", program, f"{program}|{str(m.get('client') or '')[:40]}"

    def guest(self, cmd: str, m: dict, peer: ipc.Peer, tell: Callable[[dict], bool]) -> dict:
        """Another agent looks, acts or checks. Also one that is started by hand in a terminal needs the switch: what it is told may go to a model."""
        group = self.guests
        if not self.app.settings.get("agents"):
            return dict(ok=False, error=OFF)
        who, program, key = self.known(m, peer)
        try:
            for k in ("window", "find", "shows", "gone", "name"):
                if not isinstance(m.get(k), (str, int, type(None))) or len(str(m.get(k))) > 400:
                    raise Trouble(f"“{k}” has to be a short text")
            steps = guests.steps_of(m.get("steps")) if cmd == "act" else []
            g = group.guest(key)
        except Trouble as e:
            return dict(ok=False, status="error", error=sentence(e))
        if len(self.theirs) >= 8:
            return dict(ok=False, status="error", error="Too many requests of other programs are waiting already. Wait until one has ended.")
        window, at = m.get("window"), []

        def work(p: Any) -> Outcome:
            if group is not self.guests or not self.app.settings.get("agents"):
                return Outcome("declined", OFF, aloud=False)
            w = guests.Work(p, g)
            try:
                return w.look(window, str(m.get("find") or ""), bool(m.get("picture"))) if cmd == "look" else w.act(steps, window) if cmd == "act" else \
                    w.check(window, m.get("shows"), m.get("gone"), m.get("name"), guests.seconds(m.get("seconds")))
            finally:
                at.append(getattr(p.screen, "app", ""))
        where = f"“{cut(flat(window), 40)}”" if isinstance(window, str) and window.strip() and not window.isdigit() else "a window"
        does = f"looks at {where}" if cmd == "look" else f"checks {where}" if cmd == "check" else f"{len(steps)} step{'s' * (len(steps) > 1)} in {where}"
        o = self.follow(does, who, tell, group=group, program=program, work=work)
        guests.note(who, program, cmd, o, at[0] if at else "", [s.act for s in steps])
        return dict(ok=o.status in ("done", "answer"), **guests.answer(o))


def _thrifty() -> None:
    """Each job has a thread of its own, and glibc keeps a heap for each of them. Two heaps are enough, and save many megabytes in long use."""
    try:
        import ctypes
        ctypes.CDLL(None).mallopt(-8, 2)                    # M_ARENA_MAX
    except (OSError, AttributeError):                       # another C library
        pass


def run(window: bool = True, quiet: bool = False, fake: str = "") -> int:
    from .wiring import Parts
    resource.setrlimit(resource.RLIMIT_CORE, (0, resource.getrlimit(resource.RLIMIT_CORE)[1]))      # a crash must not leave what was said, typed and read on the disk
    face: Any = None
    # The socket comes first: whoever finds it taken ends here, before anything has been touched.
    box: dict[str, Desk] = {}
    ready = threading.Event()

    def handle(m: dict, peer: ipc.Peer, tell: Callable[[dict], bool]) -> dict | ipc.Subscription:
        if not ready.wait(10):
            return dict(ok=False, error="TerpPilot is still starting.")
        return box["desk"].handle(m, peer, tell)
    try:
        server = ipc.Server(handle)
    except OSError as e:
        print(sentence(str(e)), file=sys.stderr)
        return 1
    _thrifty()
    app = Assistant(Parts(fake=fake))
    box["desk"] = Desk(app, lambda: face is not None and face.up)
    app.unseen = lambda: face is None or not face.up or getattr(face.ui, "kind", "") == "wayland"       # GNOME lets no window stay on top
    app.settings_open = lambda: face is not None and bool(getattr(face.ui, "settings_open", False))
    log.info("start %s window=%s", __version__, window)
    for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(s, lambda *_: app.quit())
    try:
        if window:
            try:
                from .face import Face
                face = Face(app, quiet)
            except Exception as e:                          # no GTK, no display: the voice and the command line still work
                from .app import trace
                app.parts.problems["window"] = f"it did not start ({type(e).__name__})"
                log.error("window: %s", trace(e))
                print("There is no window: " + sentence(str(e)) + " TerpPilot goes on without it.", file=sys.stderr)
        app.start()
        ready.set()
        if face:
            face.run()                                  # until quit
        while not app.over.wait(.5):                        # short waits, so that signals are heard
            pass
    finally:
        server.close()
        end = threading.Timer(8, lambda: os._exit(0))       # nothing may keep a closed program alive
        end.daemon = True
        end.start()
        app.close()
        log.info("end")
    return 0

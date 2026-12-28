"""The wire to the teammate's body: one helper program, JSON lines both ways. body/main.js says which.

Every goal and every halt gets a number of its own, and what comes back about an older one is dropped: "done" for the wood must not pass for the iron.
Nobody waits here. Starting the helper and writing to it happen in a thread of their own."""
import json
import queue
import subprocess
import threading
import time


class Link:
    SILENT, DEAF = 10, 4        # seconds without any line, and without an answer to a halt. After that it is ended

    def __init__(self, command, heard, lost):
        """heard(event, goal): something about the goal that is running, or the last one. lost(why): it is gone and nobody sent it away. Once for each time."""
        self.command, self.extra, self.heard, self.lost = command, [], heard, lost         # extra: which world
        self.lock, self.id, self.out, self.old = threading.Lock(), 0, None, 0       # out: what is still to be written to the body that is running. old: how many late events were dropped
        self.rest()

    def rest(self):
        self.there, self.state, self.goal, self.can, self.asked = False, {}, None, (), 0.0      # asked: since when a halt waits for its answer

    def send(self, t, **more):
        """A goal starts the body if there is none. A halt without one has nothing to do."""
        with self.lock:
            if self.out is None:
                if t != "goal":
                    return
                self.rest()
                self.out = queue.Queue()
                threading.Thread(target=self.run, args=(self.out,), daemon=True).start()
            self.id += 1
            self.goal, self.asked = (dict(more, id=self.id), 0.0) if t == "goal" else (None, time.monotonic())
            self.out.put(dict(more, t=t, id=self.id))

    def tell(self, id, **more):
        """Something about the goal that is running. It stays the same goal, and nothing is said about one that is over."""
        with self.lock:
            if self.out is not None and self.goal and self.goal["id"] == id:
                self.out.put(dict(more, t="tell", id=id))
                return True
        return False

    def leave(self, wait=0):
        """It goes, and nothing it still says counts."""
        with self.lock:
            out, self.out, thread = self.out, None, getattr(self, "thread", None)
            self.rest()
        if out:
            out.put(None)
            wait and thread and thread.join(wait)

    def run(self, out):
        p, why, self.thread = None, "", threading.current_thread()
        try:
            p = subprocess.Popen([*self.command, *self.extra], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
            self.at = time.monotonic()
            threading.Thread(target=self.read, args=(p.stdout, out), daemon=True).start()
            round_ = time.monotonic()
            while not why:
                try:
                    line = out.get(timeout=.25)
                except queue.Empty:
                    line = {}
                if line is None:
                    break
                now = time.monotonic()
                if now - round_ > 3:            # the PC was asleep, or far too busy: the body could not answer either, so it gets its time from now on
                    self.at, self.asked = now, self.asked and now
                round_, asked = now, self.asked
                why = "ended" if p.poll() is not None else "silent" if now - self.at > self.SILENT else "deaf" if asked and now - asked > self.DEAF else ""
                if line and not why:
                    p.stdin.write(json.dumps(line).encode() + b"\n")
                    p.stdin.flush()
        except FileNotFoundError:
            why = "missing"
        except OSError:
            why = "ended"
        if p:
            try:
                if why in ("silent", "deaf"):
                    p.kill()
                p.stdin.close()                 # the body ends by itself when this closes
                p.wait(2)
            except (OSError, subprocess.TimeoutExpired):
                p.kill()
        with self.lock:
            mine = self.out is out
            if mine:
                self.out = None
                self.rest()
        if mine:
            self.lost(why)

    def read(self, lines, out):
        for line in lines:
            try:
                m = json.loads(line)
            except ValueError:
                continue
            with self.lock:
                if self.out is not out:
                    return                      # it was sent away
                self.at = time.monotonic()
                if not isinstance(m, dict) or m.get("t") not in ("hello", "state", "event"):
                    continue
                if m["t"] == "hello":
                    self.there, self.can = True, tuple(map(str, m.get("can") or ()))
                elif m["t"] == "state":
                    self.state = m
                if m["t"] != "event":
                    continue
                if m.get("id") != self.id:
                    self.old += 1
                    continue
                goal, self.asked = self.goal, 0.0
                if m.get("is") in ("done", "failed", "died"):
                    self.goal = None
            self.heard(m, goal)

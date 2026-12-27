"""Tern adapter: the agents that run in the terminal Tern, whichever they are (Claude Code, Codex, OMP, Copilot ...).

- who there is: a card that TerpPilot's plugin (bridges/tern) keeps for each window in the plugin's data folder, with a new
  time every few seconds. One that has grown old belongs to a window that is closed.
- write, open, start: a letter in the same folder. The plugin uses Tern's own way to prompt an agent, which keeps what he has
  half written there. Nothing is typed into a shell.
- read: an OMP session has a file with all of it. Of the others Tern gives the last thing they said, and no more.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import List, Optional

from .. import mailbox, procs
from ..core import DONE, IDLE, NEEDS_YOU, WORKING, Adapter, ConnectError, History, NotOpen, ThreadList, frame_text, receipt_for
from .omp import OmpAdapter

EXE = "tern.exe"
PLUGIN = Path(__file__).resolve().parents[1] / "bridges" / "tern"
_STALE = 15                 # seconds. The plugin writes at least every four
_STATES = {"working": WORKING, "waiting_input": NEEDS_YOU}
_KINDS = (("claude", "claude"), ("codex", "codex"), ("agy", "agy"), ("antigravity", "agy"), ("grok", "grok"), ("omp", "omp"), ("hermes", "hermes"))
MISSING = "it is not connected yet. Run: python src/terppilot.py connect tern"


def _own(*names: str) -> str:
    return os.environ.get("TERN_CONFIG_DIR") or os.path.join(os.environ.get(names[0]) or os.path.expanduser("~"), "Tern")


def folder() -> str:
    return os.path.join(_own("LOCALAPPDATA"), "plugin-data", "terppilot")


def plugin() -> str:
    return os.path.join(_own("APPDATA"), "plugins", "terppilot")


def program() -> Optional[str]:
    own = os.path.join(os.environ.get("LOCALAPPDATA") or "", "Programs", "Tern", "tern.com")       # .com is the one for consoles
    return own if os.path.isfile(own) else shutil.which("tern")


def _kind(command, omp) -> str:
    """Whose agent it is, by the names used here."""
    if omp:
        return "omp"
    m = re.match(r'\s*(?:"([^"]*)"|(\S*))', str(command or ""))
    first = re.split(r"[\\/]", m[1] or m[2] or "")[-1].lower().removesuffix(".exe")
    return next((name for start, name in _KINDS if first.startswith(start)), first)


class TernAdapter(Adapter):
    name = "tern"
    verbs = ("ls", "read", "status", "send", "ask", "watch", "new", "show")

    def __init__(self):
        self._newest: dict = {}         # pane -> when the last message went there from here
        self._turns: dict = {}          # (window, pane) -> (its state, since when), because Tern does not say when

    def connected(self) -> bool:
        return os.path.isfile(os.path.join(plugin(), "plugin.toml")) or os.path.isfile(plugin() + ".path")

    def available(self) -> bool:
        return bool(program())

    def doctor(self) -> dict:
        out = {"app": "tern", "program": program() or "(none)", "connected": self.connected(), "running": bool(procs.pids(EXE))}
        cards = self._cards()
        return dict(out, windows=len(cards), agents=sum(len(c["agents"]) for c in cards))

    # ------------------------------------------------------------------ who there is

    def _cards(self) -> List[dict]:
        out, box = [], folder()
        try:
            names = [n for n in os.listdir(box) if re.fullmatch(r"\d+-\d+\.json", n)]
        except FileNotFoundError:
            return out
        except OSError as e:
            raise ConnectError("tern: could not list its agents") from e
        for name in names:
            path = os.path.join(box, name)
            for _ in range(5):                      # Tern writes it in place, so a look can come in the middle
                card = mailbox.load(path)
                if card or not os.path.exists(path):
                    break
                time.sleep(.02)
            if not card or card.get("v") != 1 or card.get("window") != name[:-5] or not isinstance(card.get("at"), (int, float)):
                continue
            card["agents"] = [a for a in card.get("agents") or [] if isinstance(a, dict) and type(a.get("pane")) is int]
            if abs(time.time() - card["at"]) < _STALE:
                out.append(card)
            elif time.time() - card["at"] > 3600:   # its window crashed. A PC that slept brings the others back
                try:
                    os.remove(path)
                except OSError:
                    pass
        return out

    def _conv(self, window: str, a: dict) -> dict:
        key, state, now = (window, a["pane"]), str(a.get("state") or "?"), time.time()
        had = self._turns.get(key)
        if not had or had[0] != state:
            # An agent seen for the first time can have been idle for days: only one that was seen at work is done now.
            self._turns[key] = had = state, now if had else 0.0
        cwd, file = str(a.get("cwd") or ""), str(a.get("omp") or "")
        # Claude Code puts a star in front of its title, OMP its own sign, and only OMP's file has the whole title.
        title = file and OmpAdapter.titled(file) or re.sub(r"^[^\w(]+", "", str(a.get("title") or ""))
        rest = DONE if state == "idle" and had[1] and now - had[1] < 3600 else IDLE
        return {"app": "tern", "id": str(a["pane"]), "title": " ".join(title.split()) or os.path.basename(cwd.rstrip("\\/")) or "(unnamed)",
                "status": state, "state": _STATES.get(state, rest), "updated": had[1], "steps": 0, "extra": cwd, "by": _kind(a.get("command"), a.get("omp")),
                "_binding": [a["pane"], a.get("pid")], "_window": window, "_pane": a["pane"], "_pid": a.get("pid") or 0, "_file": file, "_mark": str(a.get("mark") or "")}

    def list(self, limit: int = 20) -> List[dict]:
        cards = self._cards()
        if not cards:
            if procs.pids(EXE) and not self.connected():
                raise NotOpen("tern: " + MISSING)
            raise NotOpen("tern: Tern is not open")
        rows: dict = {}                             # two windows can show the same agent
        for card in cards:
            for a in card["agents"]:
                if a.get("state") != "exited":
                    rows.setdefault(a["pane"], self._conv(card["window"], a))
        return ThreadList(sorted(rows.values(), key=lambda r: (r["state"] not in (WORKING, NEEDS_YOU), -r["updated"])), limit)

    def _now(self, conv: dict) -> dict:
        found = [self._conv(c["window"], a) for c in self._cards() for a in c["agents"] if a["pane"] == conv["_pane"] and a.get("state") != "exited"]
        if not found:
            raise NotOpen("tern: that agent is closed")
        now = next((r for r in found if r["_window"] == conv.get("_window")), found[0])
        if now["_pid"] and conv["_pid"] and now["_pid"] != conv["_pid"]:        # the number comes a moment after the start
            raise ConnectError("tern: that agent changed")
        return now

    # ------------------------------------------------------------------ read

    def read(self, conv: dict, last: int = 20, full: bool = False) -> List[dict]:
        now = self._now(conv)
        if now["_file"]:
            return OmpAdapter().read({"id": "", "_file": now["_file"]}, last=last, full=full)
        said = str(self._ask(now["_window"], op="said", pane=now["_pane"], text="").get("said") or "") if now["_mark"] else ""
        return History([{"role": "agent", "text": said if full or len(said) <= 1500 else said[:1500] + " …", "at": "", "sender": None}] if said else [], clipped=True)

    def marker(self, conv: dict):
        now = self._now(conv)
        return now["status"], now["_mark"], now["_file"] and os.path.getsize(now["_file"])

    def busy(self, conv: dict) -> bool:
        return self._now(conv)["state"] in (WORKING, NEEDS_YOU)

    def landed(self, conv: dict, receipt: dict) -> str:
        """Tern took it: it says so itself. Where all of it can be read, look there as well."""
        now = self._now(conv)
        if now["_file"]:
            return super().landed(conv, receipt)
        # At work can still be the work before it.
        return "landed" if receipt.get("status") == "accepted" else "queued"

    def _mine(self, conv: dict, receipt: dict, msgs: Optional[List[dict]] = None):
        return OmpAdapter()._mine({"id": "", "_file": self._now(conv)["_file"]}, receipt, msgs)

    def answer(self, conv: dict, receipt: dict) -> dict:
        now = self._now(conv)
        if now["_file"]:
            pos, msgs = self._mine(conv, receipt)
            return OmpAdapter.reply(msgs, pos, now["state"] in (WORKING, NEEDS_YOU), "tern")
        new = now["_mark"] != receipt.get("before")
        # The last thing it said is all there is. Until that is another text it is the answer to something else, and one that
        # answers with the very same words has been seen at work since.
        if now["state"] == WORKING:
            receipt["worked"] = True
        if now["state"] not in (IDLE, DONE) or not (new or receipt.get("worked")):
            return {"seen": True, "done": False, "text": ""}
        if self._newest.get(now["_pane"], receipt["at"]) > receipt["at"]:
            raise ConnectError("tern: it was sent something else before it had answered, so I cannot tell which answer is whose. Look there")
        text = self.read(conv, full=True)
        if not text:
            raise ConnectError("tern: it is done, but Tern does not tell me what it wrote. Look there")
        return {"seen": True, "done": True, "text": text[-1]["text"]}

    # ------------------------------------------------------------------ write

    def _ask(self, window: str, wait: float = 6.0, cancelled=None, **what) -> dict:
        return mailbox.hand_over(folder(), window, dict(what, window=window), "tern", wait=wait, reply=True, cancelled=cancelled)

    def send(self, conv: dict, text: str, sender: Optional[str] = None, note: str = "", wait: bool = True, *, cancelled=None) -> dict:
        now = self._now(conv)
        receipt = receipt_for(text, before=now["_mark"], size=os.path.getsize(now["_file"]) if now["_file"] and os.path.isfile(now["_file"]) else 0)
        receipt["status"] = self._ask(now["_window"], cancelled=cancelled, op="send", pane=now["_pane"], text=frame_text(text, sender, note)).get("status")
        self._newest[now["_pane"]] = receipt["at"]
        return receipt

    def show(self, conv: dict) -> None:
        now = self._now(conv)
        if self._ask(now["_window"], op="show", pane=now["_pane"], text="").get("shown") is not True:
            raise ConnectError("tern: it did not come up")

    def new(self, text: str, title: Optional[str] = None, model: Optional[str] = None, sender: Optional[str] = None,
            note: str = "", cwd: Optional[str] = None, wait: bool = True, *, cancelled=None) -> dict:
        """model: the agent to start, as its command. Without it, the one that he chose in Tern's settings."""
        if not cwd or not os.path.isdir(cwd):
            raise ConnectError("tern: which folder should it work in?")
        self.list()                                 # says what is wrong if nothing can be started
        window = max(self._cards(), key=lambda c: c["at"])["window"]
        receipt = receipt_for(text, before="", status="accepted")
        pane = self._ask(window, cancelled=cancelled, op="new", text=frame_text(text, sender, note), cwd=cwd, **({"command": model} if model else {})).get("pane")
        if type(pane) is not int:
            raise ConnectError("tern: it did not say which agent it started. Look in Tern before you try again")
        end = time.monotonic() + 20
        while time.monotonic() < end:
            for c in self._cards():
                for a in c["agents"]:
                    if a["pane"] == pane and (a.get("pid") or a.get("omp") or time.monotonic() > end - 15):
                        return {**self._conv(c["window"], a), "title": title or text[:60], "state": WORKING, "receipt": receipt}
            time.sleep(.2)
        raise ConnectError("tern: it opened a tab, but the agent did not start in time. Look in Tern")


def change(*, remove: bool = False) -> List[str]:
    """Puts the plugin into Tern with Tern's own command, or takes it away. Says what it did, a line for each."""
    exe = program()
    if not exe:
        raise ConnectError("tern: I could not find Tern on this PC")
    there, manifest = os.path.isdir(plugin()), os.path.join(plugin(), "plugin.toml")
    if there:
        try:
            with open(manifest, encoding="utf-8") as f:
                ours = 'name = "TerpPilot"' in f.read()
        except OSError:
            ours = False
        if not ours:
            raise ConnectError(f"tern: {plugin()} is not from TerpPilot, so I changed nothing")
    elif remove:
        return ["Tern was not connected."]
    argv = [exe, "plugin", *(("remove", "terppilot") if remove else ("install", str(PLUGIN), *(["--force"] if there else [])))]
    try:
        p = subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=90,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError) as e:
        raise ConnectError(f"tern: its command did not answer ({e.__class__.__name__})") from e
    if p.returncode or os.path.isdir(plugin()) == remove:
        why = (p.stderr or p.stdout).strip().splitlines()
        raise ConnectError("tern: " + (why[-1][:300] if why else "it did not say why that failed"))
    if remove:
        return ["Tern is disconnected."]
    return [f"Tern is {'up to date' if there else 'connected'}. Its agents can be reached now, also those that are open already."]

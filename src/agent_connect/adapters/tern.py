"""Tern adapter: the agents that run in the terminal Tern, whichever they are (Claude Code, Codex, OMP, Copilot ...).

- who there is: a card that TerpPilot's plugin (bridges/tern) keeps for each window in the plugin's data folder, with a new
  time every few seconds. One that has grown old belongs to a window that is closed.
- write, open, start: a letter in the same folder. The plugin uses Tern's own way to prompt an agent, which keeps what he has
  half written there. Nothing is typed into a shell.
- read: an OMP session has a file with all of it. Of the others Tern gives the last thing they said, and no more.
"""
from __future__ import annotations

import hashlib
import ntpath
import os
import re
import shutil
import stat
import subprocess
import tempfile
import time
import uuid
from pathlib import Path
from typing import List, Optional

from .. import mailbox, procs
from ..core import (DONE, IDLE, NEEDS_YOU, WORKING, Adapter, ConnectError, History, NotOpen, ThreadList, frame_text,
                    receipt_for)
from . import omp

EXE = "tern.exe"
PLUGIN = Path(__file__).resolve().parents[1] / "bridges" / "tern"
_STALE = 15                 # seconds. The plugin writes at least every four
_BRIDGE = 2                 # pane binding, explicit reads, no replies in shared status
_STATES = {"working": WORKING, "waiting_input": NEEDS_YOU}
_KINDS = (("claude", "claude"), ("codex", "codex"), ("agy", "agy"), ("antigravity", "agy"), ("grok", "grok"), ("omp", "omp"), ("hermes", "hermes"))
MISSING = "it is not connected yet. Run: python src/terppilot.py connect tern"
_FILES = ("plugin.toml", "window.luau")
_TOKEN = b"__TERPPILOT_CONNECTION__"
# Only the two unmodified files from the first bridge can be upgraded.
_LEGACY = ("32c8a1cf32de799dcbbdbfbace41230e212b68d911b2fa3de7e8311c6d85e853",
           "f65b17420b359f68eef8886460bd6308154112da7fc43afc868ebd4f89828829")
_CHANGED = "tern: the Tern connection changed. Check Tern before trying again"
_UNKNOWN = "tern: I couldn't verify the terppilot plugin. Please check for a link, a local edit or another plugin with that name"


def _own(*names: str) -> str:
    return os.environ.get("TERN_CONFIG_DIR") or os.path.join(os.environ.get(names[0]) or os.path.expanduser("~"), "Tern")


def folder() -> str:
    return os.path.join(_own("LOCALAPPDATA"), "plugin-data", "terppilot")


def plugin() -> str:
    return os.path.join(_own("APPDATA"), "plugins", "terppilot")


def program() -> Optional[str]:
    own = os.path.join(os.environ.get("LOCALAPPDATA") or "", "Programs", "Tern", "tern.com")       # .com is the one for consoles
    return own if os.path.isfile(own) else shutil.which("tern")


def _bundle():
    manifest, source = ((PLUGIN / name).read_bytes() for name in _FILES)
    if source.count(_TOKEN) != 1:
        raise ConnectError("tern: TerpPilot's copy of the plugin is incomplete")
    return manifest, source


def stage(destination: Path, token: str):
    """Tern installs this private copy, never the template or the previous connection."""
    if not re.fullmatch("[0-9a-f]{32}", token):
        raise ValueError("invalid Tern connection")
    manifest, source = _bundle()
    destination.mkdir(parents=True)
    (destination / _FILES[0]).write_bytes(manifest)
    (destination / _FILES[1]).write_bytes(source.replace(_TOKEN, token.encode()))


def _plain(path, *, directory):
    info = path.lstat()
    if (getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
            or not (stat.S_ISDIR if directory else stat.S_ISREG)(info.st_mode)
            or not directory and info.st_nlink != 1):
        raise ConnectError(_UNKNOWN)


def _installed() -> str:
    """Empty, original bridge, or the installed v2 token. Anything else is untouchable."""
    root = Path(plugin())
    if not root.is_absolute() or ".." in root.parts or root.drive.startswith("\\\\"):
        raise ConnectError(_UNKNOWN)
    try:
        try:
            for parent in reversed(root.parents):
                _plain(parent, directory=True)
            # Tern also supports a .path pointing at somebody else's plugin.
            try:
                root.with_suffix(".path").lstat()
            except FileNotFoundError:
                pass
            else:
                raise ConnectError(_UNKNOWN)
            _plain(root, directory=True)
        except FileNotFoundError:
            return ""
        with os.scandir(root) as entries:
            if {entry.name for entry in entries} != set(_FILES):
                raise ConnectError(_UNKNOWN)
        contents = []
        for name in _FILES:
            path = root / name
            _plain(path, directory=False)
            with path.open("rb") as f:
                contents.append(f.read(256 * 1024))
        if tuple(hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest() for data in contents) == _LEGACY:
            return "original"
        manifest, source = _bundle()
        before, _, after = source.partition(_TOKEN)
        token = contents[1][len(before):len(before) + 32]
        if (contents[0] == manifest and re.fullmatch(b"[0-9a-f]{32}", token)
                and contents[1] == before + token + after):
            return token.decode()
    except OSError as e:
        raise ConnectError(_UNKNOWN) from e
    raise ConnectError(_UNKNOWN)


def connection() -> str:
    try:
        link = _installed()
    except ConnectError:
        return ""
    return "" if link == "original" else link


def _kind(command, omp) -> str:
    """Whose agent it is, by the names used here."""
    if omp:
        return "omp"
    m = re.match(r'\s*(?:"([^"]*)"|(\S*))', str(command or ""))
    first = re.split(r"[\\/]", m[1] or m[2] or "")[-1].lower().removesuffix(".exe")
    return next((name for start, name in _KINDS if first.startswith(start)), first)


class _TernHistory(omp.OmpAdapter):
    """The live Tern pane identifies its OMP history, even without a separate OMP connection."""

    def header(self, path, pid, cwd):
        # A remote pane's path is on its own host. Never open it here.
        if not pid or not cwd or not re.match(r"^[A-Za-z]:[\\/]", path) or not path.endswith(".jsonl"):
            return None
        ids = omp._ID.findall(ntpath.basename(path))
        if len(ids) != 1:
            return None
        try:
            head = self._head(path, os.path.getmtime(path))
        except OSError:
            return None
        if (head and head[2] == ids[0] and head[1]
                and ntpath.normcase(ntpath.normpath(head[1])) == ntpath.normcase(ntpath.normpath(cwd))):
            return head
        return None

    def _path(self, conv):
        if not self.header(conv["_file"], conv["_pid"], conv["extra"]):
            raise ConnectError("tern: I could not verify that pane's OMP history")
        return conv["_file"]


class TernAdapter(Adapter):
    name = "tern"
    verbs = ("ls", "read", "status", "send", "ask", "watch", "new", "show")

    def __init__(self):
        self._turns: dict = {}          # (window, pane) -> (its state, since when), because Tern does not say when

    def connection(self) -> str:
        return connection()

    def connected(self) -> bool:
        return bool(self.connection())

    def available(self) -> bool:
        return bool(program())

    def doctor(self) -> dict:
        out = {"app": "tern", "program": program() or "(none)", "connected": self.connected(), "running": bool(procs.pids(EXE))}
        cards = self._cards()
        return dict(out, windows=len(cards), agents=sum(len(c["agents"]) for c in cards))

    # ------------------------------------------------------------------ who there is

    def _cards(self) -> List[dict]:
        out, box = [], folder()
        link = connection()
        if not link:
            return out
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
            if not card or card.get("window") != name[:-5] or not isinstance(card.get("at"), (int, float)):
                continue
            if abs(time.time() - card["at"]) < _STALE:
                if card.get("v") != _BRIDGE or card.get("connection") != link:
                    raise ConnectError("tern: update the plugin with python src/terppilot.py connect tern and reload the Tern windows")
                card["agents"] = [a for a in card.get("agents") or [] if isinstance(a, dict) and type(a.get("pane")) is int]
                out.append(card)
            elif time.time() - card["at"] > 3600 and card.get("connection") == link:
                try:
                    os.remove(path)
                except OSError:
                    pass
        if connection() != link:
            raise ConnectError(_CHANGED)
        return out

    def _conv(self, window: str, a: dict, link=None) -> dict:
        key, state, now = (window, a["pane"]), str(a.get("state") or "?"), time.time()
        had = self._turns.get(key)
        if not had or had[0] != state:
            # An agent seen for the first time can have been idle for days: only one that was seen at work is done now.
            self._turns[key] = had = state, now if had else 0.0
        cwd, file = str(a.get("cwd") or ""), str(a.get("omp") or "")
        pid = a.get("pid") if type(a.get("pid")) is int and a["pid"] > 0 else 0
        command = hashlib.sha256(str(a.get("command") or "").encode()).hexdigest()
        tab = str(a.get("title") or "")
        # Claude Code puts a star in front of its title, OMP its own sign, and only OMP's file has the whole title.
        head = file and _TernHistory().header(file, pid, cwd)
        title = head and head[0] or re.sub(r"^[^\w(]+", "", tab)
        rest = DONE if state == "idle" and had[1] and now - had[1] < 3600 else IDLE
        return {"app": "tern", "id": str(a["pane"]), "title": " ".join(title.split()) or os.path.basename(cwd.rstrip("\\/")) or "(unnamed)",
                "status": state, "state": _STATES.get(state, rest), "updated": had[1], "steps": 0, "extra": cwd, "by": _kind(a.get("command"), a.get("omp")),
                "_binding": [a["pane"], pid, command, cwd, tab, file, head[0] if head else None, link, window],
                "_connection": link,
                "_window": window, "_pane": a["pane"], "_pid": pid,
                "_omp": file, "_file": file if head else "", "_revision": a.get("revision", 0), "_failed": a.get("failed") is True}

    def _rows(self, cards, pane=None, window=None):
        """A pane can be visible in two windows, but they must agree on who it is."""
        rows, seen = {}, set()
        for card in sorted(cards, key=lambda c: c["window"]):
            for a in card["agents"]:
                key = a["pane"]
                if a.get("state") == "exited" or pane is not None and key != pane:
                    continue
                row = self._conv(card["window"], a, card.get("connection"))
                if ((key, card["window"]) in seen or
                        key in rows and rows[key]["_binding"][:-1] != row["_binding"][:-1]):
                    raise ConnectError("tern: that pane is ambiguous. Check the Tern windows")
                seen.add((key, card["window"]))
                if key not in rows or card["window"] == window:
                    rows[key] = row
        return rows

    def list(self, limit: int = 20) -> List[dict]:
        cards = self._cards()
        if not cards:
            if procs.pids(EXE) and not self.connected():
                raise NotOpen("tern: " + MISSING)
            raise NotOpen("tern: Tern is not open")
        rows = self._rows(cards)
        return ThreadList(sorted(rows.values(), key=lambda r: (r["state"] not in (WORKING, NEEDS_YOU), -r["updated"])), limit)

    def _now(self, conv: dict, *, tracking=False, cards=None) -> dict:
        now = self._rows(self._cards() if cards is None else cards, conv["_pane"], conv["_window"]).get(conv["_pane"])
        if not now:
            raise NotOpen("tern: that agent is closed")
        if (not conv.get("_pid") or now["_pid"] != conv["_pid"] or now["_window"] != conv["_window"]
                or now["_connection"] != conv.get("_connection")
                or now["_binding"][:4] != conv.get("_binding", [])[:4]):
            raise ConnectError("tern: that agent changed or I could not verify its process")
        # OMP may choose a title while answering and publish its first file
        # after start(). Only a receipt watch follows those transitions. Pin
        # the first verified file and still require the exact echoed ref.
        if tracking and now["by"] == "omp":
            history = conv.get("_file") or conv.get("_pending_omp")
            if history and now["_file"] == history:
                return now
            if not history and "_pending_omp" in conv and (not conv["_omp"] or conv["_omp"] == now["_omp"]):
                conv["_pending_omp"] = now["_file"]
                return now
            if history:
                raise ConnectError("tern: that agent changed")
        if any(now[k] != conv.get(k) for k in ("_binding", "_file", "_omp")):
            raise ConnectError("tern: that agent changed")
        return now

    # ------------------------------------------------------------------ read

    def read(self, conv: dict, last: int = 20, full: bool = False) -> List[dict]:
        now = self._now(conv)
        if now["_file"]:
            return _TernHistory().read(now, last=last, full=full)
        said = self._to(now, op="read", text="").get("said")
        if not isinstance(said, str):
            raise ConnectError("tern: it did not return a message. Reconnect the Tern plugin")
        return History([{"role": "agent", "text": said if full or len(said) <= 1500 else said[:1500] + " …", "at": "", "sender": None}] if said else [], clipped=True)

    def marker(self, conv: dict):
        now = self._now(conv, tracking=True)
        return now["status"], now["_revision"], now["_failed"], now["_file"] and os.path.getsize(now["_file"])

    def busy(self, conv: dict) -> bool:
        return self._now(conv)["state"] in (WORKING, NEEDS_YOU)

    def _mine(self, conv: dict, receipt: dict, msgs=None):
        return self._on_pane(self._now(conv, tracking=True), receipt, msgs)

    @staticmethod
    def _on_pane(now: dict, receipt: dict, msgs=None):
        # The position is relative to this exact slice, including after long tool runs.
        pos, history = -1, []
        if now["_file"] and receipt.get("id") and not receipt.get("dispatch_only"):
            pos, history = _TernHistory()._mine(now, receipt, msgs)
        if pos < 0 and now["_failed"]:
            raise ConnectError("tern: Tern reported a delivery problem. Check there before trying again")
        return pos, history

    def landed(self, conv: dict, receipt: dict) -> str:
        """try_ask reports dispatch or queue admission, not acknowledgement by the agent."""
        if self._mine(conv, receipt)[0] >= 0:
            return "landed"
        if receipt.get("status") == "queued":
            return "queued"
        return "dispatched" if receipt.get("dispatch_only") and receipt.get("status") == "accepted" else ""

    def answer(self, conv: dict, receipt: dict) -> dict:
        now = self._now(conv, tracking=True)
        # For other agents Tern's wait returns the last text at idle. A second
        # question can be pending when the first turn ends, with no turn ID.
        if receipt.get("dispatch_only") or not receipt.get("id") or now["by"] != "omp":
            raise ConnectError("tern: I can't tell which message it answered. Ask me to read the latest message in Tern")
        pos, msgs = self._on_pane(now, receipt)
        return omp.OmpAdapter.reply(msgs, pos, now["state"] in (WORKING, NEEDS_YOU), "tern")

    # ------------------------------------------------------------------ write

    def _ask(self, window: str, wait: float = 6.0, cancelled=None, **what) -> dict:
        box, link = folder(), what.get("connection")

        def revoked():
            return (cancelled and cancelled()) or not link or connection() != link or folder() != box

        if revoked():
            raise ConnectError(mailbox.STOPPED)
        return mailbox.hand_over(box, window, dict(what, window=window, bridge=_BRIDGE), "tern", wait=wait, reply=True, cancelled=revoked)

    def _to(self, now: dict, **what) -> dict:
        pane, pid, command, cwd, tab, file, _, link, window = now["_binding"]
        return self._ask(window, connection=link, pane=pane, pid=pid, command_hash=command, cwd=cwd, tab=tab, omp=file, **what)

    def send(self, conv: dict, text: str, sender: Optional[str] = None, note: str = "", wait: bool = True, *, cancelled=None) -> dict:
        now = self._now(conv)
        try:
            size = os.path.getsize(now["_file"]) if now["_file"] else 0
        except OSError as e:
            raise ConnectError("tern: I couldn't check that OMP session, so nothing was sent") from e
        outgoing, refs = omp.frame_message(text, sender, note) if now["_file"] else (frame_text(text, sender, note), {})
        # A verbatim send has no reference. Two identical queued prompts
        # could otherwise both claim the first echo at this byte offset.
        receipt = receipt_for(text, size=size, dispatch_only=not refs, **refs)
        receipt["status"] = self._to(now, cancelled=cancelled, op="send", text=outgoing).get("status")
        if receipt["status"] not in ("accepted", "queued"):
            raise ConnectError("tern: I couldn't verify dispatch. Check Tern before trying again")
        return receipt

    def show(self, conv: dict, *, notify: bool = False) -> str:
        cards = self._cards()
        now = self._now(conv, cards=cards)
        notify = notify or len(cards) != 1
        receipt = self._to(now, op="show", text="", notify=notify)
        if receipt.get("shown") is not True:
            raise ConnectError("tern: it did not come up")
        if notify:
            if receipt.get("notified") is True:
                return "I selected the tab. Click the Tern notification to bring its window forward."
            return "I selected the tab in Tern, but I could not verify which window to bring forward."
        return ""

    def new(self, text: str, title: Optional[str] = None, model: Optional[str] = None, sender: Optional[str] = None,
            note: str = "", cwd: Optional[str] = None, wait: bool = True, *, cancelled=None,
            expected_connection: Optional[str] = None) -> dict:
        """model: the agent to start, as its command. Without it, the one that he chose in Tern's settings."""
        if not cwd or not os.path.isdir(cwd):
            raise ConnectError("tern: which folder should it work in?")
        cards = self._cards()
        if not cards:
            raise NotOpen("tern: " + (MISSING if not self.connected() else "Tern is not open"))
        self._rows(cards)                       # check for conflicting identities in this same snapshot
        card = max(cards, key=lambda c: c["at"])
        window, link = card["window"], card.get("connection")
        if expected_connection is not None and link != expected_connection:
            raise ConnectError(_CHANGED)
        # start() retains the prompt until the new agent can receive it.
        outgoing, refs = (omp.frame_message(text, sender, note) if not model or _kind(model, None) == "omp"
                          else (frame_text(text, sender, note), {}))
        receipt = receipt_for(text, size=0, status="queued", **refs)
        pane = self._ask(window, connection=link, cancelled=cancelled, op="new", text=outgoing, cwd=cwd, **({"command": model} if model else {})).get("pane")
        if type(pane) is not int:
            raise ConnectError("tern: it did not say which agent it started. Look in Tern before you try again")
        end = time.monotonic() + 20
        while time.monotonic() < end:
            if cancelled and cancelled():
                raise mailbox.Uncertain("tern")
            row = self._rows(self._cards(), pane, window).get(pane)
            if row and row["_connection"] != link:
                raise ConnectError(_CHANGED)
            if row and row["_window"] == window and (row["_pid"] or time.monotonic() > end - 15):
                receipt["dispatch_only"] = row["by"] != "omp" or not row["_pid"] or not refs
                if not receipt["dispatch_only"] and not row["_file"]:
                    row["_pending_omp"] = ""
                return {**row, "title": title or text[:60], "receipt": receipt}
            time.sleep(.2)
        raise ConnectError("tern: it opened a tab, but the agent did not start in time. Look in Tern")


def change(*, remove: bool = False) -> List[str]:
    """Puts the plugin into Tern with Tern's own command, or takes it away. Says what it did, a line for each."""
    exe = program()
    if not exe:
        raise ConnectError("tern: I could not find Tern on this PC")
    there = _installed()
    if remove and not there:
        return ["Tern was not connected."]
    if not remove and there and there != "original":
        return ["The Tern plugin is up to date. Reload any Tern windows still using an older plugin."]

    def run(*args):
        if _installed() != there:
            raise ConnectError(_CHANGED)
        p = subprocess.run([exe, "plugin", *args], capture_output=True, stdin=subprocess.DEVNULL, timeout=90,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if p.returncode:
            raise ConnectError("tern: Tern's plugin command failed. Check the installed plugin before trying again")

    expected = ""
    try:
        if remove:
            run("remove", "terppilot")
        else:
            expected = uuid.uuid4().hex
            with tempfile.TemporaryDirectory(prefix="terppilot-tern-") as tmp:
                copy = Path(tmp) / "terppilot"
                stage(copy, expected)
                run("install", str(copy), *(["--force"] if there else []))
    except (OSError, subprocess.SubprocessError) as e:
        raise ConnectError(f"tern: I could not change the Tern plugin ({e.__class__.__name__})") from e
    if _installed() != expected:
        raise ConnectError("tern: I could not verify that the plugin changed. Check the installed plugin")
    if remove:
        return ["Tern is disconnected. Reload any windows still running the plugin."]
    return ["The Tern plugin is installed. Reload any open Tern windows to use it."]

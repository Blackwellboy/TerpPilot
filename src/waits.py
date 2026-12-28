"""When one of his other agents waits for him, or has gone quiet: he is told once, and what Claude Code asks he can answer right here.

- Nudge decides when there is something to tell. Plain rules with a clock of their own, no model.
- `terppilot.py hook` is what Claude Code itself runs the moment it puts a permission question (its official PermissionRequest hook). It hands the
  question over and waits. The same question stays open in Claude Code, and whoever is answered first counts.
- A yes is for that one step, exactly as shown. Never "always", and nothing is changed about the step. What cannot be shown whole is not asked here.
- The hook stands in Claude Code's own settings file. It is written there only after he has seen the exact lines and said yes.
"""
import difflib
import json
import os
import re
import sys
import time
import unicodedata
from pathlib import Path

import pc
import words

WAITS, QUIET, GAP = 120, 1200, 480      # seconds: until a waiting one is told, until a silent one is, and between two times that he is told anything
OLD = 1800                              # one that had been waiting this long when TerpPilot started: he knows
ROOM = 5500                             # characters a card shows whole
SPOKEN = 160                            # a longer command is not read out
HIS = {"AskUserQuestion", "ExitPlanMode"}       # these want an answer in words, and a yes is none
RISK = re.compile(r"(?i)(?<![\w-])(?:rm|rmdir|del|erase|remove-item|format|shutdown|sudo|kill(?:all)?|taskkill|drop (?:table|database)|git (?:push|reset|clean|checkout|rebase)|publish|deploy|curl|wget|iwr|iex|invoke-\w+|chmod|reg (?:add|delete))(?![\w-])(?: (?:-{1,2}|/)[\w-]+)*")
HOLE = re.compile(r"[^\S\n]{60}|(?:[^\S\n]*\n){6}")       # so much of nothing hides what comes after it
ECHO = re.compile(rf"(?i)\b(?:{'|'.join(map(re.escape, sorted(words.YES | words.AGAINST | {'ok', 'okay'})))})\b")       # read out, it could pass for his own answer


# ---- when to say something ---------------------------------------------------
class Nudge:
    """One line for each time that an agent waits, never two. What is in front of him gets three times as long: he may be reading it, but a terminal can also show another tab."""

    def __init__(self):
        self.since = {}                 # (app, id) -> what it does, since when, does he know, was it shown on the bar

    def look(self, rows, now, mark=lambda r: None, front=lambda r: False, apps=None, when=lambda r: 0):
        """rows: every agent, with its state. mark: something that changes whenever a working one writes. apps: those that answered; what the others do is not known.
        Gives (those to tell him about now, those that were shown to him and go on again)."""
        due, over, there = [], [], set()
        for r in rows:
            key, waits = (r["app"], r["id"]), r["state"] == "needs_you"
            if not waits and r["state"] != "working":
                continue
            there.add(key)
            does, x = "" if waits else mark(r) or "working", self.since.get(key)
            if x is None or x["does"] != does:
                if x and x["shown"]:
                    over.append(r)
                at = min(now, when(r) or now) if waits else now
                x = self.since[key] = dict(does=does, at=at, told=now - at > OLD, shown=False)
            x["row"], limit = r, WAITS if waits else QUIET
            if not x["told"] and now - x["at"] >= limit and (now - x["at"] >= 3 * limit or not front(r)):
                due.append(r)
        for key in [k for k in list(self.since) if k not in there and (apps is None or k[0] in apps)]:
            x = self.since.pop(key)
            if x["shown"] and "row" in x:
                over.append(x["row"])
        return due, over

    def knows(self, key, shown=False):
        """He knows about this one."""
        x = self.since.setdefault(key, dict(does="", at=time.time(), shown=False))
        x.update(told=True, shown=shown or x["shown"])

    def minutes(self, r, now):
        return int(now - self.since.get((r["app"], r["id"]), {}).get("at", now)) // 60


def line(due, name, minutes):
    """What is said about them. name: how one of them is called."""
    n = lambda r: f"{minutes(r)} minutes"
    need, still = [r for r in due if r["state"] == "needs_you"], [r for r in due if r["state"] == "working"]
    if len(due) == 1:
        return f"{name(due[0])} has been waiting for you for {n(due[0])}." if need else f"{name(due[0])} is still working, but has written nothing for {n(due[0])}. It may be stuck."
    listed = lambda rows: ", ".join(name(r) for r in rows[:3]) + (f" and {len(rows) - 3} more" if len(rows) > 3 else "")
    return " ".join(x for x in (f"Waiting for you: {listed(need)}." if need else "", f"Working, but silent for a while: {listed(still)}." if still else "") if x)


# ---- what Claude Code asks ----------------------------------------------------
def place(d, name="Claude Code"):
    """Which session: by its folder, as he knows it. The folder comes from another program, so it can hold only letters, digits and the like. name: of the program, by Windows."""
    folder = re.sub(r"[^\w .+-]", " ", words.plain(re.split(r"[\\/]", str(d.get("cwd") or "").rstrip("\\/"))[-1]))
    return name + (f" in {' '.join(folder.split())[:40]}" if folder.strip() else "")


def question(d, caller=None):
    """dict(who, what, item, ask, by) for his card and for the voice, or nothing when it cannot be asked here as it is."""
    import outside                              # here, because it is much larger than this file
    tool, given, who = str(d.get("tool_name") or ""), d.get("tool_input"), place(d, outside.name(caller.name)) if caller else place(d)
    if d.get("hook_event_name") != "PermissionRequest" or not tool or tool in HIS or not isinstance(given, dict):
        return None
    given, more = dict(given), ""
    if tool in ("Bash", "PowerShell"):
        command, about = str(given.pop("command", "")), str(given.pop("description", "") or "")
        what, says = "Run this command", command
        if len(command) > SPOKEN or "\n" in command.strip() or ECHO.search(command):
            risky = list(dict.fromkeys(m[0] for m in RISK.finditer(command) if not ECHO.search(m[0])))[:4]
            ask = f"wants to run a command that I do not read out. All of it is on your screen.{' In it: ' + ', '.join(risky) + '.' if risky else ''}"
        else:
            ask = f"wants to run: {command.strip().rstrip('.')}."
        more = f"What it says about it: {about}" if about else ""
    elif tool in ("Write", "Edit") and given.get("file_path"):
        path = str(given.pop("file_path"))
        what = "Write this file" if tool == "Write" else "Change this file"
        name, does = re.split(r"[\\/]", path)[-1][:60], "write" if tool == "Write" else "change"
        parts = [path, str(given.pop("content", ""))] if tool == "Write" else [path, f"Instead of: {given.pop('old_string', '')}", f"Now: {given.pop('new_string', '')}"]
        says, ask = "\n".join(parts), f"wants to {does} the file {name}. All of it is on your screen."
    else:
        called = re.fullmatch(r"mcp__(.+?)__(.+)", tool)
        called = f"{called[2]} from {called[1]}" if called else tool
        what, says, ask = f"Use {called}"[:120], "", f"wants to use {words.plain(called)[:60]}. What for is on your screen."
    given = {k: v for k, v in given.items() if tool.startswith("mcp__") or v is not False and v not in (None, "")}      # its own tools: off is as good as not there. Elsewhere "dry_run": false is the whole point
    item = "\n".join(x for x in (says, json.dumps(given, ensure_ascii=False, indent=1) if given else "", more) if x)       # whatever else it asks for is there as well
    if not item or len(item) > ROOM or HOLE.search(item) or words.BLANK.search(item) or any(unicodedata.category(x) in ("Cf", "Cc", "Co", "Cs", "Zl", "Zp") and x not in "\n\t" for x in item.replace("\r\n", "\n")):
        return None                             # too long to judge, or with something in it that the eye does not see
    by = caller.where.split("\n")[0 if caller.signed else -1] if caller else ""
    return dict(who=who, what=what, item=item, by=by, ask=f"{who} {ask} Should I let it do that?")      # not "go ahead": that would be a yes when it comes back through the microphone, and his own "go ahead" would pass for it


# ---- Claude Code's settings file ------------------------------------------------
def settings():
    return Path(os.path.realpath(Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "settings.json"))


def entry(client):
    """The one hook. Without a window of its own, and the terminal keeps its question all the while."""
    python = Path(sys.executable)
    quiet = python.with_name("pythonw.exe")
    return dict(type="command", command=str(quiet if quiet.is_file() else python), args=[str(client), "hook"], timeout=600)


def ours(hook):
    args = hook.get("args") if isinstance(hook, dict) else None
    return isinstance(args, list) and args[-1:] == ["hook"] and len(args) == 2 and re.split(r"[\\/]", str(args[0]))[-1] == "terppilot.py"


def changed(text, client=None):
    """The settings with the hook in them, or without it when there is no client. Everything else stays as it is."""
    try:
        d = json.loads(text) if text.strip() else {}
        groups = d.setdefault("hooks", {}).setdefault("PermissionRequest", [])
        kept = [g if not any(map(ours, g["hooks"])) else dict(g, hooks=[h for h in g["hooks"] if not ours(h)]) for g in groups]
    except (ValueError, AttributeError, KeyError, TypeError):
        raise pc.Trouble("Claude Code's settings file is not written the way I know it, so I leave it alone")
    kept = [g for g in kept if g["hooks"]]
    if client:
        kept.append(dict(hooks=[entry(client)]))
    d["hooks"]["PermissionRequest"] = kept
    if not kept:
        del d["hooks"]["PermissionRequest"]
    if not d["hooks"]:
        del d["hooks"]
    if text.strip() and json.loads(text) == d:
        return text
    return laid(text, d)


def laid(text, d):
    """d written the way the file is: its own indent, one entry a line."""
    step = re.search(r'\n([ \t]+)"', text)
    return json.dumps(d, ensure_ascii=False, indent=step[1] if step else 2) + ("\n" if text.endswith("\n") or not text else "")


def load(path):
    """The file as it is: (text, line ending, mark at the start)."""
    try:
        raw = path.read_bytes()
        text = raw.decode("utf-8-sig")
    except FileNotFoundError:
        return "", "\n", b""
    except (OSError, UnicodeDecodeError):
        raise pc.Trouble("Claude Code's settings file cannot be read")
    return text.replace("\r\n", "\n"), "\r\n" if "\r\n" in text else "\n", raw[:3] if raw.startswith(b"\xef\xbb\xbf") else b""


def installed(client):
    try:                                    # wherever it stands: another program may have added its own after it
        return any(entry(client) in g["hooks"] for g in json.loads(load(settings())[0])["hooks"]["PermissionRequest"])
    except (pc.Trouble, ValueError, KeyError, TypeError):
        return False


def difference(old, new):
    """The lines that go and the lines that come, and no others: what else is in there can be private."""
    return [x for x in difflib.unified_diff(old.splitlines(), new.splitlines(), n=0, lineterm="") if not x.startswith(("---", "+++", "@@"))]


def install(client, allow):
    """Puts the hook into Claude Code's settings, or takes it out when client is None. allow(what, item) shows him the exact change. Gives whether it is as he wanted."""
    path = settings()
    if client and installed(client):
        return True
    old, end, mark = load(path)
    new = changed(old, client)
    if new == old:
        return True
    same = laid(old, json.loads(old)) if old.strip() else old        # written by hand, with several entries in a line: those would all stand there as new, and one can be a password
    item = "\n".join([str(path), *difference(same, new), *(["Nothing else in it changes, but the whole file gets one entry a line."] if same != old else [])])
    if len(item) > ROOM:
        raise pc.Trouble("the change to Claude Code's settings file is too long to show you, so I leave it alone")
    if not allow("Change Claude Code's settings file", item):
        return False
    if load(path) != (old, end, mark):
        raise pc.Trouble("Claude Code's settings file has changed while I asked, so I did not touch it. Try it again")
    save(path, mark + new.replace("\n", end).encode("utf-8"))
    if load(path)[0] != new:
        raise pc.Trouble("I could not write Claude Code's settings file")
    return True


def save(path, data):
    """Whole or not at all, and to the byte."""
    temp = path.with_name(path.name + ".terppilot")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temp.write_bytes(data)
        pc.patient(lambda: temp.replace(path))
    except OSError:
        temp.unlink(missing_ok=True)
        raise pc.Trouble("I could not write Claude Code's settings file")

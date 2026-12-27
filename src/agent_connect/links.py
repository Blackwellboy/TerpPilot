"""The local Agents panel can offer one reviewed, project- or profile-scoped change.

No settings text goes to the panel, the voice planner or a log. A review lives
on one panel connection, can be used once, and contains no copy of the files.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
import secrets
import time
from pathlib import Path

from . import link_files, t3_tools
from .adapters.hermes import default_home
from .core import DESKTOP_TOOLS, ConnectError

_SKILL = Path(__file__).parent / "skills" / "terppilot" / "SKILL.md"
_CHANGED = "Something changed since you opened this. Review the connection again."
_PRIVATE = "This app or project is on your private list."
_CANNOT = "I couldn't check this connection. Open the app and try again."


def _id(*fields):
    return hashlib.sha256(json.dumps(fields, default=str, sort_keys=True).encode()).hexdigest()


def _probe(command, args):
    """Exercise our own launcher and discover tools. Never call one or start an agent."""
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    async def check():
        local = StdioServerParameters(command=command, args=args, cwd=str(Path(args[0]).parent))
        with open(os.devnull, "w") as quiet:
            async with asyncio.timeout(15), stdio_client(local, errlog=quiet) as pipes, ClientSession(*pipes) as session:
                await session.initialize()
                found = [tool.name for tool in (await session.list_tools()).tools]
                return sorted(found) == sorted(DESKTOP_TOOLS)
    return asyncio.run(check())


class _Blocked(Exception):
    """Only fixed, non-sensitive strings reach the user."""


class Links:
    def __init__(self, hub, data, private, *, launch=None, probe=None, active=None):
        import terppilot
        self.hub, self.data, self.private = hub, Path(data), private
        self.launch, self.probe = launch or (lambda: terppilot.bridge(self.data)), probe or _probe
        self.active = active or (lambda: True)
        self.review = None

    def _check(self, app, title=""):
        if not self.active():
            raise _Blocked("Open Agents again when TerpPilot is ready.")
        if self.private(app) or title and self.private(app, title):
            raise _Blocked(_PRIVATE)

    def _projects(self):
        ad = self.hub["t3"]
        try:
            runtime = ad.runtime_key()
            version = re.match(r"v?(\d+)\.(\d+)\.(\d+)\b", runtime[3])
            if not version or tuple(map(int, version.groups())) < (0, 1, 18):
                raise _Blocked("Update T3 Code to 0.1.18 or later for project tools.")
            projects = ad.projects(fresh=True)
            if runtime != ad.runtime_key():
                raise _Blocked(_CHANGED)
        except ConnectError:
            raise _Blocked("Open T3 Code and choose a local project, then try again.") from None
        self._check("t3")
        choices = {}
        ids = set()
        for project in projects:
            if project["id"] in ids:
                raise _Blocked("I couldn't tell two T3 Code projects apart. Reopen T3 Code.")
            ids.add(project["id"])
            if not project["title"].strip() or not project["folder"] or self.private("t3", project["title"]):
                continue
            if self.private("t3", project["folder"]) or self.private("t3", Path(project["folder"]).name):
                continue
            choices[_id(runtime, project)] = dict(project)
        if not choices:
            raise _Blocked("Open a project in T3 Code first. Private projects stay hidden.")
        return runtime, choices

    def _plan(self, app, project, *, cleanup=False):
        """Resolve all paths here, including the interpreter, from the current installation."""
        self._check(app)
        if app == "t3":
            runtime, choices = self._projects()
            home = Path(runtime[0])
            conf = home / "userdata" / "settings.json"
            if not project:
                # Read the file only once, even for hundreds of projects. The
                # selection is re-resolved from scratch before review and save.
                settings = (link_files.read(conf) or b"").decode("utf-8")
                scopes = t3_tools.entry_scopes(settings, (p["id"] for p in choices.values()))
                self._check(app)
                return dict(state="projects", projects=[
                    dict(key=k, title=p["title"], folder=p["folder"], entry=scopes.get(p["id"], ""))
                    for k, p in choices.items()]), None, []
            if project not in choices:
                raise _Blocked(_CHANGED)
            target = choices[project]
            scope, folder = target["title"], target["folder"]
            # Keep the display title in the review, never in the durable identity.
            ref = target["id"]
            identity = _id(app, os.path.normcase(home), ref, os.path.normcase(os.path.normpath(folder)))
        else:
            if project:
                raise _Blocked(_CHANGED)
            try:
                runtime = self.hub["hermes"].profile_key()
            except ConnectError:
                raise _Blocked("Open Hermes Agent once and check that its ACP component is installed.") from None
            home = Path(runtime[0])
            conf = home / "config.yaml"
            scope = "Default profile" if home == default_home() else home.name
            folder = str(home)
            self._check(app, home.name)
            self._check(app, folder)
            identity = _id(app, os.path.normcase(home))
            ref = ""
        self._check(app, scope)
        command, args = self.launch()
        source = link_files.read(conf)
        if not home.is_dir():
            raise _Blocked("Finish setting up the app first, then open it and try again.")
        owner = self.data / "agent_links" / (identity + ".json")
        record = link_files.read(owner)
        launcher = _id(command, args)
        owned = set()
        original = {}
        skill_digest = None
        if record:
            receipt = json.loads(record)
            if receipt.get("owner") != identity or not set(receipt.get("added", ())) <= {"server", "skill"}:
                raise _Blocked("I couldn't confirm which connection belongs here. Check the settings in the app.")
            owned = set(receipt["added"])
            original = receipt.get("original", {})
            skill_digest = receipt.get("skillDigest")
        text = (source or b"").decode("utf-8")

        def configure(value, remove=False):
            if app == "t3":
                return t3_tools.configure(value, command, args, project=ref, remove=remove, keep=original.get("parents", 0))
            try:
                from .hermes_tools import configure as hermes_configure
            except ImportError:
                raise _Blocked("Hermes setup needs PyYAML. Close TerpPilot and run update.cmd in its folder.") from None
            return hermes_configure(value, command, args, remove=remove)

        state, proposed = configure(text)
        # A previous installation never owns a server at a new path. Once
        # that entry has been removed the user can review a fresh setup.
        if record and receipt.get("launcher") != launcher and state != "absent":
            raise _Blocked("TerpPilot moved. Check the existing server in the app before reconnecting.")
        if app == "t3" and state == "conflict":
            raise _Blocked("In T3 Code, check Settings → Tools for a terppilot entry or a saved preference. I left your settings unchanged.")
        if state in ("invalid", "conflict"):
            raise _Blocked("Check the terppilot entry in " + conf.name + ". I won't overwrite custom or ambiguous settings.")
        skill = home / "skills" / "terppilot" / "SKILL.md"
        before = bundle = None
        custom_skill = previous_skill = False
        if app == "hermes":
            before, bundle = link_files.read(skill), _SKILL.read_bytes()
            # Upgrades change the bundled file. Only the bytes we installed
            # can belong to us, even if a later edit matches today's bundle.
            if "skill" in owned and before is not None:
                if skill_digest == hashlib.sha256(before).hexdigest():
                    previous_skill = before != bundle
                else:
                    owned.discard("skill")
            custom_skill = before is not None and before != bundle and not previous_skill
            if custom_skill:
                if state != "ready" or "server" not in owned:
                    raise _Blocked("There is already a different /terppilot skill. Check it in Hermes before connecting.")
                # Its owner can still disconnect our exact server. Never
                # update, recommend or remove the locally modified command.
                owned.discard("skill")
        adding = set()
        if state == "absent":
            adding.add("server")
        if bundle and before is None:
            adding.add("skill")
        present = owned - adding
        partial = app == "hermes" and bool(present and adding)
        if cleanup and not partial:
            raise _Blocked(_CHANGED)
        if "server" in adding and not cleanup:
            # Remember only the skeleton. Settings, environment and secrets stay in the host.
            original = dict(file="missing" if source is None else "present" if source else "empty")
            if app == "t3":
                original["parents"] = t3_tools.existing_depth(text, ref)
        if adding and not cleanup:
            action = "link"
            parts = adding
            owned.update(adding)
            if "skill" in adding:
                skill_digest = hashlib.sha256(bundle).hexdigest()
        else:
            parts = present if state in ("ready", "check_settings") else present - {"server"}
            if not bundle:
                parts.discard("skill")
            action = "unlink" if parts else ""
            owned = owned - parts - adding
        after = source
        inherited = ("inherited", "disabled_inherited", "check_inherited")
        manual = state == "disabled_manual"
        if "server" in parts:
            if action == "unlink":
                ok, proposed = configure(text, remove=True)
                if ok != state or text == proposed:
                    # The host may have re-formatted YAML. A semantic match is
                    # enough for discovery, but never for destructive editing.
                    if cleanup:
                        raise _Blocked("Remove the terppilot entry in Hermes. Its formatting changed.")
                    manual = True
                    parts, action = set(), ""
                    proposed = text
            if not manual:
                resulting = configure(proposed, remove=app == "t3" and action == "unlink")[0]
                if resulting not in (("absent", *inherited) if action == "unlink" else ("ready",)):
                    raise _Blocked("I couldn't verify the proposed settings.")
                after = proposed.encode("utf-8")
                if action == "unlink" and proposed == ("{}" if app == "t3" else ""):
                    if original.get("file") == "missing":
                        after = None
                    elif original.get("file") == "empty":
                        after = b""
        changes = [(conf, source, after)]
        if bundle:
            updated = (bundle if action == "link" else None) if "skill" in parts else before
            changes.append((skill, before, updated))
        phase = "cleanup" if cleanup else "review" if adding else "linked"
        if state in ("disabled_manual", "disabled_inherited"):
            phase = "disabled"
        elif state in ("check_settings", "check_inherited"):
            phase = "check_settings"
        public = dict(state=phase, action=action, scope=scope, folder=folder,
                      files=[str(path) for path, old, new in changes if old != new], config=str(conf),
                      manual=manual, inherited=state in inherited, parts=sorted(parts), command=command, args=args)
        if custom_skill:
            public["customSkill"] = True
        if previous_skill:
            public["previousSkill"] = True
        if partial and not cleanup:
            public["partial"] = True
        if action == "unlink":
            public["remaining"] = resulting in inherited if "server" in parts else state != "absent"
        updated_owner = dict(owner=identity, launcher=launcher, original=original, added=sorted(owned))
        if "skill" in owned:
            updated_owner["skillDigest"] = skill_digest
        new_record = json.dumps(updated_owner).encode() if owned else None
        changes.append((owner, record, new_record))
        marker = _id(runtime, project, public, [(str(p), *[hashlib.sha256(b).hexdigest() if b is not None else None
                                                          for b in (left, right)]) for p, left, right in changes])
        return public, marker, changes

    def handle(self, request):
        pending, self.review = self.review, None
        try:
            op, app, project = request.get("do"), request.get("app"), request.get("project", "")
            if app not in ("hermes", "t3") or not isinstance(project, str) or op not in ("inspect", "cleanup", "apply", "test"):
                raise _Blocked("Choose Hermes Agent or T3 Code in Agents.")
            if op == "apply" and (not pending or pending[:3] != (app, project, request.get("token"))
                                  or pending[3] < time.monotonic()):
                raise _Blocked(_CHANGED)
            cleanup = op == "cleanup" or op == "apply" and pending[5]
            view, marker, changes = self._plan(app, project, cleanup=cleanup)
            if op in ("inspect", "cleanup"):
                if view.get("action"):
                    view["token"] = secrets.token_urlsafe(24)
                    self.review = app, project, view["token"], time.monotonic() + 180, marker, cleanup
                return view
            if op == "test":
                if view["state"] == "check_settings":
                    raise _Blocked("Review the agent and project settings in T3 Code before testing.")
                if view["state"] == "disabled":
                    raise _Blocked("Check the disabled TerpPilot connection in T3 Code before testing.")
                if view["state"] != "linked":
                    raise _Blocked("Connect this app before checking the tools.")
                try:
                    passed = self.probe(view["command"], view["args"])
                except Exception:
                    passed = False
                if not passed:
                    raise _Blocked("The local tool check failed. Repair TerpPilot and check again.")
                if marker != self._plan(app, project)[1]:
                    raise _Blocked(_CHANGED)
                return dict(state="tested", tools=list(DESKTOP_TOOLS), scope=view["scope"], customSkill=view.get("customSkill", False),
                            previousSkill=view.get("previousSkill", False))
            if not marker or not view.get("action") or marker != pending[4]:
                raise _Blocked(_CHANGED)
            self._check(app, view["scope"])
            link_files.commit(changes)
            if view["action"] == "link":
                return dict(state="linked", scope=view["scope"], installed=True, previousSkill=view.get("previousSkill", False))
            return dict(state="removed", scope=view["scope"], remaining=view["remaining"])
        except (_Blocked, link_files.FileError) as e:
            return dict(state="blocked", why=str(e))
        except Exception:
            return dict(state="blocked", why=_CANNOT)

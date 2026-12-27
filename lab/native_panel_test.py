"""Keyboard → real local panel → reviewed file changes with synthetic app homes.

No Electron window, microphone, provider, user configuration or tool calls.
"""
from here import ROOT, SCRATCH

import asyncio
import json
import os
import secrets
import sys
import tempfile
import threading
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, ROOT)

import aiohttp
from aiohttp import web
from playwright.async_api import async_playwright, expect

import app
from agent_connect import links


async def exercise(root):
    hermes, t3 = root / "Writing", root / "t3"
    hermes.mkdir()
    (t3 / "userdata").mkdir(parents=True)
    hf, tf = hermes / "config.yaml", t3 / "userdata/settings.json"
    hf.write_bytes(b"model: sample\r\nprivate: keep-this-local\r\n")
    tf.write_bytes(b'{"preserve":true}')
    projects = [dict(id="first", title="<Sample> Maps", folder=str(root / "maps")),
                dict(id="other", title="Other", folder=str(root / "other"))]
    hub = dict(hermes=SimpleNamespace(profile_key=lambda: (hermes, ("test",))),
               t3=SimpleNamespace(runtime_key=lambda: (str(t3), 1, 2, "0.1.18"), projects=lambda **kw: projects))
    staff = SimpleNamespace(hub=hub, off=threading.Event(), private=lambda *_: False)
    s = object.__new__(app.Server)
    s.data, s.key, s.others, s.latest = root, secrets.token_hex(8), {}, {}
    s.settings, s.program, s.closed = dict(agents=False), None, threading.Event()
    s.keys, s.holds, s.other_ears = {}, None, lambda: False
    s.session = SimpleNamespace(host=SimpleNamespace(addons=dict(agents=staff)))
    seen, ordinary = [], []
    s.saw, s.asks = seen.append, ordinary.append
    s.latest["agent"] = dict(t="agent", do="list", apps=[])
    server = web.Application()
    server.add_routes([web.get("/panel", s.page), web.get("/live", s.live)])
    runner = web.AppRunner(server)
    await runner.setup()
    try:
        site = web.TCPSite(runner, "127.0.0.1", 0)
        await site.start()
        s.port = runner.addresses[0][1]
        url = f"http://127.0.0.1:{s.port}"
        async with aiohttp.ClientSession() as client:
            async with client.ws_connect(f"{url}/live?k={s.key}&role=overlay", origin=url) as socket:
                await socket.send_json(dict(t="agent link", do="inspect", app="hermes", n=1))
                await socket.send_json(dict(t="test barrier"))
                await socket.close()
                assert not any(x.get("t") == "agent link" for x in seen + ordinary)
                assert not hf.read_bytes().startswith(b"mcp_servers")
        async with async_playwright() as play:
            exe = os.environ.get("TERPPILOT_CHROMIUM") or play.chromium.executable_path
            opts = dict(executable_path=exe) if Path(exe).is_file() else dict(channel="chrome")
            browser = await play.chromium.launch(headless=True, **opts)
            try:
                page = await browser.new_page(reduced_motion="reduce", viewport={"width": 900, "height": 675})
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.set_default_timeout(9000)
                await page.goto(f"{url}/panel?k={s.key}#agents")
                await page.get_by_text("No active chats", exact=True).wait_for()
                find = lambda name: page.get_by_role("button", name=name, exact=True)
                press = lambda name: find(name).press("Enter")
                status = page.locator("#link-status")
                await press("Manage tools: Hermes Agent")
                await expect(status).to_have_text("Connect Writing?")
                await expect(page.locator(".link-info > .path").first).to_have_text(str(hermes))
                assert "keep-this-local" not in await page.locator("body").inner_text()
                assert b"mcp_servers" not in hf.read_bytes()
                await page.get_by_text("Files and command", exact=True).press("Enter")
                await expect(page.locator(".link-info details .path").first).to_have_text(str(hf))
                await press("Connect Hermes")
                await expect(status).to_contain_text("Configured")
                assert b"terppilot" in hf.read_bytes()
                assert s.settings == {"agents": False}
                await press("Test tools")
                await expect(status).to_contain_text("Five tools found", timeout=20000)
                await press("Review access")
                access = page.get_by_role("switch", name="Let other agents use this PC", exact=True)
                await expect(access).to_be_focused()
                await expect(access).to_have_attribute("aria-checked", "false")
                await page.locator("nav [data-page=agents]").press("Enter")
                # A TerpPilot update should not strand the previously bundled command.
                update = root / "updated.md"
                update.write_bytes(links._SKILL.read_bytes() + b"\n")
                with patch.object(links, "_SKILL", update):
                    await press("Manage tools: Hermes Agent")
                    await expect(page.get_by_text("an earlier /terppilot command", exact=False)).to_be_visible()
                    await press("Disconnect")
                    await expect(status).to_contain_text("Disconnect from")
                    await press("Cancel")
                    assert b"terppilot" in hf.read_bytes()
                    await press("Disconnect")
                    await press("Disconnect")
                    await expect(status).to_contain_text("Disconnected")
                assert hf.read_bytes() == b"model: sample\r\nprivate: keep-this-local\r\n"
                assert not (hermes / "skills" / "terppilot" / "SKILL.md").exists()
                await press("Done")
                await expect(find("Manage tools: Hermes Agent")).to_be_focused()
                # Removing the host entry by hand should not force a reinstall to remove the skill.
                await press("Manage tools: Hermes Agent")
                await press("Connect Hermes")
                await expect(status).to_contain_text("Configured")
                hf.write_bytes(b"model: sample\r\nprivate: keep-this-local\r\n")
                await press("Manage")
                await press("Remove remaining setup")
                await expect(status).to_contain_text("Remove the remaining setup")
                await press("Cancel")
                await expect(find("Repair")).to_be_visible()
                await press("Repair")
                await expect(status).to_contain_text("Configured")
                assert b"terppilot" in hf.read_bytes()
                assert (hermes / "skills" / "terppilot" / "SKILL.md").is_file()
                assert s.settings == {"agents": False}
                hf.write_bytes(b"model: sample\r\nprivate: keep-this-local\r\n")
                await press("Manage")
                await press("Remove remaining setup")
                await press("Disconnect")
                await expect(status).to_contain_text("Disconnected")
                assert not (hermes / "skills" / "terppilot" / "SKILL.md").exists()
                assert hf.read_bytes() == b"model: sample\r\nprivate: keep-this-local\r\n"
                await press("Done")
                # An edited command remains the user's, even while withdrawing the tool connection.
                await press("Manage tools: Hermes Agent")
                await press("Connect Hermes")
                await expect(status).to_contain_text("Configured")
                skill = hermes / "skills" / "terppilot" / "SKILL.md"
                skill.write_bytes(b"A local skill")
                await press("Manage")
                await expect(page.get_by_text("Your /terppilot command has changed.", exact=False)).to_be_visible()
                await expect(page.locator(".link-info .try-it")).to_have_count(0)
                await press("Disconnect")
                await press("Disconnect")
                await expect(status).to_contain_text("Disconnected")
                assert skill.read_bytes() == b"A local skill"
                assert hf.read_bytes() == b"model: sample\r\nprivate: keep-this-local\r\n"
                skill.unlink()
                await press("Done")
                await page.set_viewport_size(dict(width=390, height=844))
                projects.extend(dict(id=f"extra-{n}", title="Workbench", folder=str(root / f"box-{n}")) for n in range(8))
                await page.emulate_media(forced_colors="active")
                await press("Manage tools: T3 Code")
                await expect(status).to_have_text("Choose a project")
                search = page.get_by_role("searchbox", name="Find a project or folder")
                await search.fill("nothing here")
                await expect(page.get_by_text("No matching projects", exact=False)).to_be_visible()
                await search.press("Escape")
                await expect(search).to_be_focused()
                await expect(search).to_have_value("")
                await search.fill("BoX-7")
                buttons = page.locator(".pick-project button")
                await expect(buttons).to_have_count(1)
                await expect(buttons.first).to_contain_text("Workbench")
                panel = next(ws for ws, role in s.others.items() if role == "panel")
                await panel.send_json(dict(t="settings", agents=True))
                await page.wait_for_function("() => set.agents === true")
                await expect(search).to_be_focused()
                await expect(search).to_have_value("BoX-7")
                await expect(buttons).to_have_count(1)
                await panel.send_json(dict(t="settings", agents=False))
                await page.wait_for_function("() => set.agents === false")
                await search.fill("sAmPlE")
                await expect(buttons).to_have_count(1)
                project = page.locator(".pick-project button").first
                await search.press("ArrowDown")
                await expect(project).to_be_focused()
                assert tf.read_bytes() == b'{"preserve":true}'
                await project.press("Enter")
                await expect(status).to_have_text("Connect <Sample> Maps?")
                await expect(page.locator(".link-info sample")).to_have_count(0)
                assert await page.locator("#main").evaluate("e=>e.scrollWidth<=e.clientWidth+1")
                projects[0]["folder"] = str(root / "moved")
                await press("Connect project")
                await expect(status).to_have_text("Connection needs attention")
                assert tf.read_bytes() == b'{"preserve":true}'
                await press("Check again")
                await project.press("Enter")
                await press("Connect project")
                await expect(status).to_contain_text("Configured")
                assert b'"first"' in tf.read_bytes() and b'"other"' not in tf.read_bytes()
                await page.keyboard.press("Escape")
                await expect(find("Manage tools: T3 Code")).to_be_focused()
                await press("Manage tools: T3 Code")
                await expect(project).to_contain_text("Project entry")
                await expect(search).to_have_value("")
                await project.press("Enter")
                await press("Disconnect")
                await press("Disconnect")
                await expect(status).to_contain_text("Disconnected")
                assert tf.read_bytes() == b'{"preserve":true}'
                await press("Done")
                # Disabling an agent's own server doesn't disable T3's separate project entry.
                await press("Manage tools: T3 Code")
                await project.press("Enter")
                await press("Connect project")
                await expect(status).to_contain_text("Configured")
                disabled = json.loads(tf.read_bytes())
                disabled["disabledAgentMcpServers"] = ["terppilot"]
                tf.write_text(json.dumps(disabled), encoding="utf-8")
                await press("Manage")
                await expect(status).to_have_text("Check tool settings · <Sample> Maps")
                await expect(page.get_by_text("these tools may still work", exact=False)).to_be_visible()
                for action in ("Test tools", "Review access", "Copy example for T3 Code"):
                    await expect(find(action)).to_have_count(0)
                await press("Disconnect")
                await press("Cancel")
                edited = json.loads(tf.read_bytes())
                edited["projectSettingsOverrides"]["first"]["mcpServers"]["terppilot"]["enabled"] = False
                tf.write_text(json.dumps(edited), encoding="utf-8")
                await press("Check again")
                await expect(status).to_have_text("Disabled in T3 Code · <Sample> Maps")
                await expect(page.get_by_text("Manage this connection in T3 Code", exact=False)).to_be_visible()
                await expect(find("Disconnect")).to_have_count(0)
                assert json.loads(tf.read_bytes()) == edited
                tf.write_text(json.dumps(disabled), encoding="utf-8")
                await press("Check again")
                await press("Disconnect")
                await press("Disconnect")
                await expect(status).to_contain_text("Disconnected")
                assert json.loads(tf.read_bytes()) == {"preserve": True, "disabledAgentMcpServers": ["terppilot"]}
                panel = next(ws for ws, role in s.others.items() if role == "panel")
                # A host disconnect is separate from the PC-wide permission.
                # Only simulate reports from another panel. Never change the switch.
                notice = page.get_by_text("Desktop access is still on", exact=False)
                await expect(notice).to_have_count(0)
                await panel.send_json(dict(t="settings", agents=True))
                await expect(notice).to_be_visible()
                await expect(find("Review access")).to_be_visible()
                await panel.send_json(dict(t="settings", agents=False))
                await expect(notice).to_have_count(0)
                await expect(find("Review access")).to_have_count(0)
                assert s.settings == {"agents": False}
                assert not any(d.get("t") in ("set", "agent link") for d in seen + ordinary)
                # A panel refresh cannot carry a draft to a different provider at the same ID.
                async def present(view, provider):
                    row = dict(id="qa", name="Check login", about="Maps", provider=provider, state="working",
                               last="just now", closed=False, view=view)
                    await panel.send_json(dict(t="agent", do="list", apps=[dict(app="T3 Code", ok=True, agents=[row])]))
                async def reply(view):
                    await panel.send_json(dict(t="agent", do="answer", app="T3 Code", id="qa", view=view,
                                               text="Response from " + view))
                await present("original", "Hermes Agent")
                await expect(page.get_by_text("Hermes Agent · Maps", exact=False)).to_be_visible()
                await reply("original")
                await expect(page.get_by_text("Response from original", exact=False)).to_be_visible()
                await press("Message: Check login")
                field = page.get_by_role("textbox", name="Message Check login")
                await field.fill("Keep this with Hermes")
                await present("other", "Codex")
                await page.wait_for_function("() => apps[0].agents[0].view === 'other'")
                await field.press("Enter")
                await expect(page.get_by_text("Codex · Maps", exact=False)).to_be_visible()
                await reply("original")
                await page.wait_for_function("() => !sent.has('T3 Code/qa')")
                await expect(page.get_by_text("Response from original", exact=False)).to_have_count(0)
                assert not any(d.get("do") == "send" for d in seen + ordinary)
                await press("Message: Check login")
                await expect(field).to_have_value("")
                await field.fill("New request")
                await field.press("Enter")
                await press("Manage tools: Hermes Agent")  # Wait for a response on the same connection.
                await expect(status).to_have_text("Connect Writing?")
                # One socket event has an audit observation and one delivery to the add-on.
                assert len([d for d in seen if d.get("do") == "send"]) == 1
                got = [d for d in ordinary if d.get("do") == "send"]
                assert len(got) == 1 and got[0]["view"] == "other" and got[0]["text"] == "New request"
                await reply("other")
                await expect(page.get_by_text("Response from other", exact=False)).to_be_visible()
                assert not errors, errors
            finally:
                await browser.close()
    finally:
        await runner.cleanup()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=SCRATCH) as tmp:
        asyncio.run(exercise(Path(tmp)))
    print("Real panel, scoped setup, permissions, tool discovery, stale selection and disconnect passed.")

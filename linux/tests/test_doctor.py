import json
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from terp import doctor as d  # noqa: E402


@pytest.fixture(autouse=True)
def own(tmp_path, monkeypatch):
    monkeypatch.setenv("TERPPILOT_HOME", str(tmp_path))
    monkeypatch.setenv("HOME", str(tmp_path / "ada-lovelace"))
    monkeypatch.setenv("USER", "ada-lovelace")
    (tmp_path / "ada-lovelace").mkdir()
    for x in ("DISPLAY", "WAYLAND_DISPLAY", "XDG_CURRENT_DESKTOP", "DBUS_SESSION_BUS_ADDRESS"):
        monkeypatch.delenv(x, raising=False)
    monkeypatch.setenv("DBUS_SESSION_BUS_ADDRESS", "unix:path=/nonexistent")


@pytest.fixture
def server():
    class H(BaseHTTPRequestHandler):
        seen = []

        def do_GET(self):
            H.seen.append(self.headers.get("Authorization"))
            body = json.dumps(dict(data=[dict(id="nomic-embed"), dict(id="qwen:8b")])).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass
    s = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{s.server_port}/v1", H.seen
    s.shutdown()


def test_every_row_has_the_same_shape():
    rows = d.check()
    assert len(rows) > 5
    for r in rows:
        assert set(r) == {"name", "ok", "needed", "detail", "fix"}
        assert isinstance(r["ok"], bool) and r["name"] and bool(r["fix"]) != r["ok"]


def test_one_that_breaks_stops_nothing(monkeypatch):
    def broken():
        raise RuntimeError("no")
    monkeypatch.setattr(d, "CHECKS", (broken, d.system))
    rows = d.check()
    assert not rows[0]["ok"] and not rows[0]["needed"] and any(r["name"] == "Python" for r in rows)


def test_nothing_hangs():
    t = time.monotonic()
    with pytest.raises(TimeoutError):
        d.within(.1, lambda: time.sleep(5))
    assert time.monotonic() - t < 1


def test_json_and_exit_code(capsys, monkeypatch):
    monkeypatch.setattr(d, "CHECKS", (lambda: [d.row("Signed in to Claude", False, "", "sign in"), d.row("Tray", False, needed=False, fix="x")],))
    assert d.main(["--json"]) == 2
    got = json.loads(capsys.readouterr().out)
    assert got["ok"] is False and got["checks"][0]["name"] == "Signed in to Claude"
    monkeypatch.setattr(d, "CHECKS", (lambda: [d.row("Python", False, "", "x")],))
    assert d.main([]) == 1
    monkeypatch.setattr(d, "CHECKS", (lambda: [d.row("Python", True), d.row("Tray", False, needed=False, fix="x")],))
    assert d.main([]) == 0


@pytest.mark.parametrize("text", [
    "/home" "/ada-lovelace/.config/terppilot", "ada-lovelace said", "nothing answers at http://nas.fritz.box:11434/v1/x", "http://192.168.1.20:8080/v1", "https://models.secret-company.com/v1",
    "10.0.0.7 is down", "mail ada" "@lovelace.org", "Bearer abcdefg", "sk-" "ant-api03-abcdefghijklmnop", "fe80:0:0:0:1:2:3:4", "~/projects/terp", "/mnt" "/work/things", "workstation.local"])
def test_the_report_has_nothing_private(text):
    got = d.clean(text)
    assert not re.search(r"(?i)lovelace|192\.168|10\.0\.0|secret|nas\b|abcdefg|fe80|projects|/mnt|workstation", got), got


def test_the_report_keeps_what_helps(monkeypatch):
    monkeypatch.setenv("MY_API_KEY", "hunter2hunter2")
    for text in ("http://127.0.0.1:11434/v1", "Ubuntu 24.04.5 LTS, kernel 6.8.0-45-generic, x86_64", "RemoteDesktop 2, GlobalShortcuts 1", "https://code.claude.com/docs/en/setup", "Python 3.12.3"):
        assert d.clean(text) == text
    assert "hunter2" not in d.clean("it said hunter2hunter2")
    assert "/home" not in d.report([d.row("x", False, "/home" "/someone/x is broken", "")])


def test_setup_keeps_the_server_address_out_of_messages(monkeypatch, capsys):
    monkeypatch.setattr(d, "models_at", lambda *_: None)
    assert d.choose(["brain=local", "address=https://private.example/v1?token=hidden", "model=demo"]) == 0
    out = capsys.readouterr()
    text = out.out + out.err + str(d.brain())
    assert "private.example" not in text and "hidden" not in text


def test_gemini_doctor_suggests_the_listed_id_without_changing_the_model(monkeypatch):
    model = "gemini-3.5-flash"
    full = "models/" + model
    config = dict(brain="server", server_address="https://generativelanguage.googleapis.com/v1beta/openai/",
                  server_key="TEST_KEY", server_model=model)
    monkeypatch.setattr(d, "settings", lambda: config)
    monkeypatch.setattr(d, "kept", lambda: config)
    monkeypatch.setattr(d, "key_of", lambda _: "private-test-value")
    monkeypatch.setattr(d, "models_at", lambda *_: [f"other-{i}" for i in range(48)] + [full])
    asked = []
    monkeypatch.setattr(d, "answer", lambda s: asked.append(s["server_model"]) or d.row("The brain answers", True))

    rows = d.brain(ask=True)
    check = rows[1]
    assert not check["ok"] and check["needed"] and check["detail"] == model
    assert full in check["fix"] and "Settings → Brain → Model" in check["fix"] and "Enter" in check["fix"]
    assert "other-" not in str(rows) and "private-test-value" not in str(rows)
    assert not asked and config["server_model"] == model
    config["server_model"] = full
    assert all(r["ok"] and not r["fix"] for r in d.brain(ask=True))
    assert asked == [full]


@pytest.mark.parametrize("host,listed,ok", [
    ("generativelanguage.googleapis.com", ["gemini-3.5-flash", "models/gemini-3.5-flash"], True),
    ("generativelanguage.googleapis.com", ["models/gemini-3.5-flash-lite"], False),
    ("generativelanguage.googleapis.com.example.org", ["models/gemini-3.5-flash"], False),
    ("example.org", ["gemini-3.5-flash:latest"], True),
])
def test_gemini_doctor_needs_the_right_server_and_a_missing_exact_id(monkeypatch, host, listed, ok):
    config = dict(brain="server", server_address=f"https://{host}/v1beta/openai", server_model="gemini-3.5-flash")
    monkeypatch.setattr(d, "settings", lambda: config)
    monkeypatch.setattr(d, "kept", lambda: config)
    monkeypatch.setattr(d, "models_at", lambda *_: listed)
    check = d.brain()[1]
    assert check["ok"] is ok and bool(check["fix"]) != ok
    assert "models/ prefix" not in check["fix"]


def test_server_brain(server):
    address, seen = server
    assert d.choose([f"address={address}", "brain=local", "model=", "voice=none", "key="]) == 0
    s = d.settings()
    assert (s.brain, s.server_model, s.server_address, s.ears) == ("server", "qwen:8b", address, "off")         # one that only makes vectors is not taken
    assert all(r["ok"] for r in d.brain())
    s.set(server_model="other")
    assert [r["ok"] for r in d.brain()] == [True, False]
    s.set(server_address="http://127.0.0.1:9/v1")
    assert "nothing answers" in d.brain()[0]["detail"]


def test_a_key_does_not_follow_to_another_server(server, monkeypatch):
    address, seen = server
    monkeypatch.setenv("SOME_KEY", "geheim-geheim")

    class Elsewhere(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(302)
            self.send_header("Location", address + "/models")
            self.end_headers()

        def log_message(self, *a):
            pass
    s = HTTPServer(("127.0.0.1", 0), Elsewhere)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    try:
        assert d.models_at(f"http://127.0.0.1:{s.server_port}/v1", "SOME_KEY") is None and not seen
    finally:
        s.shutdown()


def test_a_key_does_not_travel_in_the_open(server, monkeypatch):
    address, seen = server
    monkeypatch.setenv("SOME_KEY", "geheim-geheim")
    d.models_at(address, "SOME_KEY")
    assert seen[-1] == "Bearer geheim-geheim"                           # to this PC itself it may
    asked = []

    class No:
        def open(self, req, timeout):
            asked.append(req)
            raise OSError
    monkeypatch.setattr(d.urllib.request, "build_opener", lambda *a: No())
    d.models_at("http://example.com/v1", "SOME_KEY")
    d.models_at("https://example.com/v1", "SOME_KEY")
    d.models_at("http://localhost.example.com/v1", "SOME_KEY")
    assert [bool(r.headers) for r in asked] == [False, True, False]


def test_a_key_in_the_keyring_counts(server, monkeypatch):
    from terp.brains import keys
    address, seen = server
    monkeypatch.delenv("RING_KEY", raising=False)
    monkeypatch.setattr(keys, "key_get", lambda name: "geheim-geheim" if name == "RING_KEY" else "")
    d.choose([f"address={address}", "brain=local", "model=qwen:8b", "key=RING_KEY"])
    assert all(r["ok"] for r in d.brain()) and seen[-1] == "Bearer geheim-geheim"


@pytest.mark.parametrize("brain,use", [("server", "local"), ("anthropic", "api"), ("claude", "claude")])
def test_the_question_goes_to_the_chosen_brain(monkeypatch, brain, use):
    from terp import brains
    asked = []

    class One:
        def ask(self, text):
            return "mango."

        def close(self): ...
    monkeypatch.setattr(brains, "pick", lambda s: asked.append(s) or One())
    assert d.answer(dict(brain=brain, server_address="http://127.0.0.1:9/v1", server_model="m"))["ok"]
    assert asked[0]["brain"]["use"] == use and (brain != "server" or asked[0]["brain"]["address"] == "http://127.0.0.1:9/v1")


@pytest.mark.parametrize("code, recovery", [("unavailable", "Best available"), ("empty", "Update Codex"), ("list", "sign-in"), ("other", ""), ("untyped", "")])
def test_doctor_only_reports_known_chatgpt_model_issues(monkeypatch, code, recovery):
    from terp import brains, core
    secret = "private-input https://example.invalid/?key=private"
    error = core.Down(secret) if code == "untyped" else brains.codex.ModelIssue("empty" if code == "other" else code)
    error.args = (secret,)                         # even a recognized exception's text is private
    error.code = "unavailable" if code == "untyped" else code

    class One:
        def ask(self, text):
            raise error

        def close(self): ...
    monkeypatch.setattr(brains, "pick", lambda s: One())
    check = d.answer(dict(brain="chatgpt"))
    assert not check["ok"] and "private" not in str(check)
    if recovery:
        assert recovery in check["fix"] and check["detail"] != "The model test failed."
    else:
        assert check["detail"] == "The model test failed."
    assert d.answer(dict(brain="claude"))["detail"] == "The model test failed."


@pytest.mark.parametrize("cli, use, key", [("codex", "chatgpt", "OPENAI_API_KEY"), ("claude", "claude", "ANTHROPIC_API_KEY")])
def test_doctor_checks_the_nvm_installation_with_its_own_node(monkeypatch, cli, use, key):
    from terp import brains
    folder = Path.home() / ".nvm/versions/node/v22.1.0/bin"
    folder.mkdir(parents=True)
    assert str(folder) in brains.program.folders()
    # Neither a system node nor a real provider command may take part.
    monkeypatch.setattr(brains.program, "folders", lambda: [str(folder)])
    monkeypatch.setenv("PATH", str(Path.home() / "empty"))
    monkeypatch.setenv(key, "should-not-be-used")
    node, exe = folder / "node", folder / cli
    node.write_text('#!/bin/sh\nexec /bin/sh "$@"\n')
    exe.write_text("""#!/usr/bin/env node
case "$*" in
    "login status")
        test -z "$OPENAI_API_KEY" || exit 10
        case "$MODE" in
            empty) exit 0 ;;
            unknown) echo 'ChatGPT account could not be verified' >&2 ;;
            out) echo 'Not logged in' >&2 ;;
            key) echo 'Logged in using an API key' >&2 ;;
            *) echo 'Logged in using ChatGPT' >&2 ;;
        esac ;;
    "auth status")
        test -z "$ANTHROPIC_API_KEY" || exit 10
        case "$MODE" in
            out) echo '{"loggedIn":false}'; exit 1 ;;
            key) echo '{"loggedIn":true,"authMethod":"api_key"}' ;;
            legacy) exit 1 ;;
            empty) exit 0 ;;
            unknown) echo '{"loggedIn":true,"authMethod":"other"}' ;;
            *) echo '{"loggedIn":true,"authMethod":"claude.ai"}' ;;
        esac ;;
    "auth --help")
        test -z "$ANTHROPIC_API_KEY" || exit 10
        test "$MODE" = legacy && echo 'login logout' ;;
    *) exit 11 ;;
esac
""")
    node.chmod(0o700)
    exe.chmod(0o700)
    assert d.choose([f"brain={use}", "voice=none"]) == 0
    for mode in ("in", "out", "key"):
        monkeypatch.setenv("MODE", mode)
        assert brains.state(use) == mode
        installed, signed = d.brain()
        assert installed["ok"] and signed["ok"] == (mode == "in")
        assert ("cost extra" in signed["detail"]) if mode == "key" else not signed["detail"]
    for mode in ("empty", "unknown"):
        monkeypatch.setenv("MODE", mode)
        assert brains.state(use) == "unknown"
        signed = d.brain()[1]
        assert not signed["ok"] and not signed["needed"] and "does not say" in signed["detail"]
    if cli == "claude":
        monkeypatch.setenv("MODE", "legacy")
        assert "lacks claude auth status" in d.brain()[1]["detail"]
    node.unlink()
    failed = d.brain()[0]
    assert not failed["ok"] and failed["needed"] and "Node.js" in failed["fix"]
    monkeypatch.setattr(d, "CHECKS", (d.brain,))
    assert d.main([]) == 1                              # setup must not say Ready or just suggest signing in


@pytest.mark.parametrize("use, status, code", [
    ("chatgpt", None, 1), ("chatgpt", (127, "private-output"), 1), ("claude", (126, "private-output"), 1),
    ("chatgpt", (1, "Not logged in"), 2), ("claude", (1, '{"loggedIn":false}'), 2),
    ("chatgpt", (0, "Logged in using an API key"), 2), ("claude", (0, '{"loggedIn":true,"authMethod":"console"}'), 2),
    ("claude", (1, "private-output"), 0), ("claude", (0, "private-output"), 0), ("chatgpt", (0, ""), 0),
    ("claude", (0, '{"loggedIn":true,"authMethod":"private-output"}'), 0),
])
def test_plan_check_never_sends_without_a_verified_account(monkeypatch, capsys, use, status, code):
    from terp import brains
    calls = []
    monkeypatch.setattr(d, "CHECKS", (d.brain,))
    monkeypatch.setattr(d, "kept", lambda: {"brain": use})
    monkeypatch.setattr(d, "settings", d.kept)
    monkeypatch.setattr(d, "program", lambda exe: exe)
    monkeypatch.setattr(brains, "login_status", lambda *a: status)
    monkeypatch.setattr(brains.program, "once", lambda args, *a: calls.append(args) or (0, "login logout private-output"))
    monkeypatch.setattr(brains, "pick", lambda *a: pytest.fail("no prompt, even as a fallback"))
    for ask in (False, True):
        expected = code or int(ask)
        assert d.main(["--json"] + (["--ask"] if ask else [])) == expected
        raw = capsys.readouterr().out
        assert "private-output" not in raw
        data = json.loads(raw)
        assert data["ok"] == (expected == 0)
        if code == 0:
            signed = data["checks"][1]
            assert not signed["ok"] and not signed["needed"]
            if ask:
                test = data["checks"][-1]
                assert test["name"] == "The brain answers" and test["needed"] and not test["ok"]
                assert "not run" in test["detail"] and "Update" in test["fix"] and "login" in test["fix"]
    legacy = use == "claude" and status == (1, "private-output")
    assert calls == ([["claude", "auth", "--help"]] * 2 if legacy else [])


@pytest.mark.parametrize("mode", ["ok", "wrong", "error"])
def test_doctor_only_tests_the_verified_plan_on_explicit_ask(monkeypatch, capsys, mode):
    from terp import brains
    prompts = []

    class One:
        def ask(self, text):
            prompts.append(text)
            if mode == "error":
                raise RuntimeError("private-output")
            return "mango." if mode == "ok" else "private-output"

        def close(self): ...
    monkeypatch.setattr(d, "CHECKS", (d.brain,))
    monkeypatch.setattr(d, "kept", lambda: {"brain": "chatgpt"})
    monkeypatch.setattr(d, "settings", d.kept)
    monkeypatch.setattr(d, "program", lambda exe: exe)
    monkeypatch.setattr(brains, "login_status", lambda *a: (0, "Logged in using ChatGPT private-output"))
    monkeypatch.setattr(brains, "pick", lambda s: One() if s["brain"]["use"] == "chatgpt" else pytest.fail("another provider"))
    assert d.main([]) == 0 and not prompts
    with pytest.raises(SystemExit):
        d.main(["--as"])
    assert not prompts
    assert d.main(["--ask"]) == (0 if mode == "ok" else 1)
    assert len(prompts) == 1 and "MANGO" in prompts[0]
    got = capsys.readouterr()
    assert "The brain answers" in got.out and "private-output" not in got.out + got.err


def test_choose_api():
    assert d.choose(["brain=api", "address=https://api.anthropic.com", "model=m", "key=MY_KEY", "maker="]) == 0
    s = d.settings()
    assert (s.brain, s.anthropic_model, s.anthropic_key) == ("anthropic", "m", "MY_KEY")
    row = [r for r in d.brain() if r["name"].startswith("Key")][0]
    assert not row["ok"] and "MY_KEY" in row["name"]
    assert d.choose(["brain=api", "address=https://openrouter.ai/api/v1", "model=v/m", "key=sk-notaname"]) == 1


def test_no_brain_is_no_mistake():
    rows = d.brain()
    assert len(rows) == 1 and not rows[0]["ok"] and not rows[0]["needed"]
    assert d.choose(["brain=", "voice=local"]) == 0 and d.settings().brain == "claude" and "brain" not in d.kept()
    assert d.choose(["brain=none", "voice=local"]) == 0 and d.settings().brain == "none" and not d.brain()[0]["needed"]


def test_short_commands_only_even_with_a_saved_provider(monkeypatch):
    from fake import FakeBrain, FakeDesktop, FakeScreen
    from terp import brains, wiring
    from terp.core import Down
    from terp.pilot import Pilot

    picked, fake = [], FakeBrain({"do": "done", "say": "A form."})
    monkeypatch.setattr(brains, "pick", lambda s, role="planner", web=False: picked.append(s[role if role == "thinker" else "brain"]["use"]) or fake)
    monkeypatch.setattr(wiring, "own_log", lambda: None)
    settings = d.settings()
    settings.set(brain="chatgpt", thinker="server", server_key="MY_KEY", chatgpt_model="saved", ears="off")
    parts = wiring.Parts(settings, tests=True)
    try:
        pilot = Pilot(FakeDesktop(FakeScreen()), None, parts.brains.planner, parts.brains.thinker)
        parts.brains.warm()
        assert picked == ["chatgpt"] and fake.warmed == 1
        assert d.choose(["brain=none"]) == 0
        parts.brains.warm()                     # the running app has not polled its settings yet
        assert (settings.brain, settings.thinker, settings.server_key, settings.chatgpt_model, settings.ears) == ("none", "server", "MY_KEY", "saved", "off")
        assert d.brain(ask=True)[0]["ok"]
        goal = "tell me what this window is about"
        for cached in (True, False):
            if not cached:
                parts.brains.reset()
            parts.brains.warm()
            out = pilot.run(goal)
            assert out.status == "error" and "Short commands only" in out.say
            with pytest.raises(Down, match="Short commands only"):
                parts.brains.thinker(web=True)
        assert pilot.run("open calculator").status == "done" and pilot.desktop.did == ["open calculator"]
        assert picked == ["chatgpt"] and fake.warmed == 1 and not fake.asked
        assert d.choose(["brain=chatgpt"]) == 0
        assert pilot.run(goal).say == "A form." and len(fake.asked) == 1
    finally:
        parts.close()


def test_the_list_of_packages():
    rows = d.listed()
    assert all(len(r) == 9 for r in rows)
    assert d.there("cmd:nothing-like-this,sh") and not d.there("cmd:nothing-like-this") and d.there("py:json,re") and not d.there("py:nothing_like_this") and not d.there("gi:Nothing-1.0")


@pytest.fixture
def speech_pc(monkeypatch):
    from terp.voice import ears, models
    chosen, here, packages = {}, set(), {"sherpa_onnx"}
    monkeypatch.setattr(d, "settings", lambda: chosen)
    monkeypatch.setattr(models, "have", here.__contains__)
    monkeypatch.setattr(models, "place", lambda name: name)
    vad = SimpleNamespace(create=lambda config: SimpleNamespace(is_speech=lambda w: True, reset=lambda: None))
    monkeypatch.setitem(sys.modules, "sherpa_onnx", SimpleNamespace(VadModel=vad, VadModelConfig=dict, SileroVadModelConfig=dict))
    monkeypatch.setattr(ears, "np", object())
    monkeypatch.setattr(d.importlib.util, "find_spec", packages.__contains__)
    monkeypatch.setattr(d.shutil, "which", lambda _: None)
    monkeypatch.setattr(d.os, "sysconf", lambda key: 4096 if key == "SC_PAGE_SIZE" else 4 * 2 ** 20, raising=False)
    monkeypatch.setattr(d.os, "cpu_count", lambda: 8)
    monkeypatch.delenv("LC_ALL", raising=False)
    monkeypatch.setenv("LANG", "en_US.UTF-8")
    return chosen, here, packages


@pytest.mark.parametrize("language", ["zh", "zh_CN", "ZH-Hant", "zh-TW"])
def test_chinese_recognition_never_offers_english(speech_pc, language):
    chosen, here, _ = speech_pc
    chosen.update(language=language)
    here.update(["vad", "parakeet", "parakeet-many", "alba"])
    for model in ("", "parakeet-many", "whisper", "whisper:small.en"):
        chosen["ears_model"] = model
        rec, reply = d.speech()
        assert not rec["ok"] and not rec["needed"] and "Chinese" in rec["detail"]
        assert all(word in rec["fix"] for word in ("multilingual Whisper", "speech server", "type"))
        assert not reply["ok"] and "Scottish" not in reply["detail"]
        assert not d.wanted()


def test_chinese_whisper_is_configured_without_loading(speech_pc):
    chosen, _, packages = speech_pc
    chosen.update(language="zh", ears="whisper:/private/model", speaks=False)
    packages.clear()
    rec, = d.speech()
    assert not rec["ok"] and "faster-whisper" in rec["detail"]
    packages.add("faster_whisper")
    rec, = d.speech()
    assert rec["ok"] and "not checked" in rec["detail"] and "private" not in str(rec)
    assert not d.wanted()


def test_speech_servers_are_independent(speech_pc):
    chosen, here, _ = speech_pc
    chosen.update(language="zh_CN", voice_address="https://private.example/voice")
    here.update(["vad", "parakeet"])
    rec, reply = d.speech()
    assert not rec["ok"] and reply["ok"] and "private" not in str(reply)
    chosen["ears_address"] = "https://private.example/hear"
    rec, reply = d.speech()
    assert rec["ok"] and "Chinese" in rec["detail"] and "not been tested" in rec["detail"]
    assert "private" not in str(rec) and not d.wanted()
    chosen.update(ears="off")
    rec, reply = d.speech()
    assert rec["ok"] and "type" in rec["detail"] and reply["ok"] and not d.wanted()
    chosen.update(language="en", ears="", voice_address="")
    assert d.wanted() == ["alba"]
    chosen.update(ears_address="", voice_address="https://private.example/voice")
    here.clear()
    assert d.wanted() == ["vad", "stop", "parakeet"]


def test_doctor_reports_the_actual_local_choice(speech_pc):
    chosen, here, _ = speech_pc
    chosen.update(language="de", speaks=False)
    here.add("parakeet")
    assert not d.speech()[0]["ok"]
    assert d.wanted() == ["vad", "parakeet-many"]
    here.add("parakeet-many")
    rec, = d.speech()
    assert rec["ok"] and rec["detail"] == "25 European languages"       # VAD is optional
    chosen.update(language="en", ears_model="moonshine-base")
    assert "fallback" in d.speech()[0]["detail"] and d.wanted() == ["vad", "stop", "moonshine-base"]
    here.add("moonshine-base")
    assert d.speech()[0]["detail"] == "English, half the size"
    assert d.wanted() == ["vad", "stop"]


@pytest.mark.parametrize("source", ["local", "server"])
def test_broken_detector_is_separate_from_recognition(speech_pc, monkeypatch, source):
    chosen, here, _ = speech_pc
    chosen.update(ears=source, speaks=False)
    if source == "server":
        chosen["ears_address"] = "https://private.example/hear"
    here.update(["vad", "parakeet"])
    recognition, = d.speech()
    assert recognition["ok"]
    monkeypatch.setitem(sys.modules, "sherpa_onnx", None)
    rec, warning = d.speech()
    assert rec == recognition and not warning["ok"] and not warning["needed"]
    assert "hands-free" in warning["detail"].lower() and "hold" in warning["fix"].lower()
    assert "private" not in str(warning)
    here.remove("vad")
    assert d.speech() == [recognition]
    here.add("vad")
    chosen.update(ears="off")
    typed, = d.speech()
    assert typed["ok"] and "type" in typed["detail"]


def test_wanted_models_are_ones_everybody_may_use(monkeypatch, speech_pc):
    from terp.voice import models
    for lang in ("en_US.UTF-8", "de_DE.UTF-8", "fr_FR.UTF-8", "ja_JP.UTF-8"):
        monkeypatch.setenv("LANG", lang)
        monkeypatch.delenv("LC_ALL", raising=False)
        names = d.wanted()
        assert names[0] == "vad" and [models.CATALOG[n].use for n in names] == (["vad", "ears", "voice"] if lang[:2] in ("de", "fr") else ["vad", "stop", "ears", "voice"])
        assert not {"lessac", "ryan", "amy"} & set(names)               # their recordings may not be used by everybody for everything


def test_reading_warns_when_a11y_disabled_in_env(monkeypatch):
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-1")
    monkeypatch.setattr(d, "run", lambda *a, **k: "0")
    monkeypatch.setenv("GTK_A11Y", "none")
    monkeypatch.delenv("NO_AT_BRIDGE", raising=False)
    rows = d.reading()
    env_rows = [r for r in rows if r["name"] == "Accessibility in the environment"]
    assert len(env_rows) == 1 and not env_rows[0]["ok"] and not env_rows[0]["needed"]
    assert "GTK_A11Y=none" in env_rows[0]["detail"] and "uwsm/env.d" in env_rows[0]["fix"]
    monkeypatch.delenv("GTK_A11Y", raising=False)
    assert not [r for r in d.reading() if r["name"] == "Accessibility in the environment"]

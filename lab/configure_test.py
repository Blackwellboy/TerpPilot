"""Choosing what it runs on: configure.py, as install.cmd starts it, with a setup file of its own. No model, no window, nothing of his.

    python lab/configure_test.py
"""
import os, socket, subprocess, sys, tempfile, threading, tomllib
from pathlib import Path
SRC, TMP = Path(__file__).resolve().parents[1] / "src", tempfile.TemporaryDirectory(prefix="configure-", ignore_cleanup_errors=True); FILE = Path(TMP.name) / "setup.toml"
SRC = SRC if (SRC / "configure.py").is_file() else SRC.parent           # the workshop has all files in one folder
sys.stdout.reconfigure(encoding="utf-8"); good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


def run(had, *args, base_url=None):
    """What it says, and the file afterwards."""
    FILE.write_text(had, "utf-8")
    # Never discover real keys or check them against the example services.
    env = {k: os.environ[k] for k in ("SYSTEMROOT", "PATH", "TEMP", "TMP") if k in os.environ}
    if base_url:
        env["OPENAI_BASE_URL"] = base_url
    r = subprocess.run([sys.executable, str(SRC / "configure.py"), *args], env=dict(env, TERPPILOT_LAB="configure", TERPPILOT_SETUP=str(FILE)), stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, creationflags=0x08000000 if os.name == "nt" else 0)
    return r.stdout + r.stderr, tomllib.loads(FILE.read_text("utf-8"))


# ---- a_port_that_speaks_no_http: 8080 and 8000 belong to all sorts of programs, and one that only does HTTPS answers with an alert
with socket.create_server(("127.0.0.1", 0)) as door:
    def answer():
        while True:
            try: c, _ = door.accept()
            except OSError: return
            with c: c.recv(4096); c.sendall(b"\x15\x03\x03\x00\x02\x02\x32")
    threading.Thread(target=answer, daemon=True).start()
    said, _ = run("", "--brain", "local", "--address", f"127.0.0.1:{door.getsockname()[1]}", "--yes")
    check("a port where no web server answers: said in plain words, no traceback", "No model answers at" in said and "Traceback" not in said, said[-600:])

# ---- a_table_in_a_list: OpenRouter takes its plugins like that. Without it the file could not be written any more, whatever he wanted to change
had = '[brain]\nuse = "api"\nmaker = "openai"\nkey = "SOME_KEY"\nmodel = "a/b"\naddress = "https://openrouter.ai/api/v1"\nextra = { plugins = [{ id = "web", max_results = 3 }], stop = ["x", "é"] }\n'
said, now = run(had, "--voice", "local")
check("extra with a table in a list: another voice can still be chosen, and it stays", now.get("voice", {}).get("use") == "local" and now["brain"] == tomllib.loads(had)["brain"], (said, now))

# ---- what_he_did_not_name_stays: only another model, or only another key, and the rest of [brain] was gone
said, now = run('[brain]\nuse = "claude"\neffort = "high"\nrules = "full"\n', "--model", "claude-opus-5-6")
check("only another model: how hard it thinks and its rules stay", now["brain"] == dict(use="claude", model="claude-opus-5-6", effort="high", rules="full"), (said, now))
said, now = run('[brain]\nuse = "api"\nmodel = "claude-opus-5-6"\neffort = "high"\n', "--key", "KEY_FROM_WORK", "--yes")
check("only another key: the service, the model and the rest stay", now["brain"] == dict(use="api", maker="anthropic", key="KEY_FROM_WORK", model="claude-opus-5-6", effort="high"), (said, now))
said, now = run('[brain]\nuse = "api"\nmodel = "claude-opus-5-6"\n', "--address", "https://openrouter.ai/api/v1", "--key", "SOME_KEY", "--yes")
check("  another service: its model has to be said", "Say which model" in said and now["brain"]["model"] == "claude-opus-5-6", (said, now))
had = '[brain]\nuse = "api"\nmaker = "openai"\nkey = "SOME_KEY"\nmodel = "a/b"\naddress = "https://openrouter.ai/api/v1"\nrules = "full"\nsees = false\nextra = { plugins = [{ id = "web" }] }\n'
said, now = run(had, "--address", "https://api.openai.com/v1", "--key", "OPENAI_API_KEY", "--model", "gpt-5", "--yes")
check("  another service: keep the rules and screenshot opt-out without the old provider's options", now["brain"] == dict(use="api", maker="openai", key="OPENAI_API_KEY", address="https://api.openai.com/v1", model="gpt-5", rules="full", sees=False), (said, now))
said, now = run(had, "--address", "https://openrouter.ai/api/v1", "--model", "c/d", "--yes")
check("  the same service named again: all of it stays", now["brain"] == {**tomllib.loads(had)["brain"], "model": "c/d"}, (said, now))
said, now = run('[brain]\nuse = "claude"\n', "--maker", "openai", "--yes")
check("  a maker named to a brain that has none: no crash", "Traceback" not in said and now["brain"] == dict(use="claude"), (said, now))
# ---- a_file_that_leaves_things_out: what stands for them has to stay in force as well
said, now = run('[brain]\nuse = "api"\naddress = "https://api.example.com/v1"\nmodel = "a"\n', "--model", "b", "--yes")
check("  a file without a key: only another model, and the key is the same as before", now["brain"] == dict(use="api", maker="openai", key="OPENAI_API_KEY", address="https://api.example.com/v1", model="b"), (said, now))
said, now = run('[brain]\nuse = "api"\n', "--key", "OPENROUTER_API_KEY", "--model", "x/y", "--yes")
check("  a file that names no service: the key says which one it is, and it does not go to Anthropic", now["brain"] == dict(use="api", maker="openai", key="OPENROUTER_API_KEY", address="https://openrouter.ai/api/v1", model="x/y"), (said, now))
for old, named in (('maker = "anthropic"\n', "with"), ("", "without")):
    said, now = run(f'[brain]\nuse = "api"\n{old}key = "ANTHROPIC_API_KEY"\nmodel = "claude-opus-5-6"\n', "--key", "OPENAI_API_KEY", "--yes")
    check(f"  the key of another service alone, {named} a maker in the file: it asks for the model, and that key goes nowhere else", "Say which model" in said and now["brain"]["key"] == "ANTHROPIC_API_KEY", (said, now))
for key in ("AZURE_OPENAI_KEY", "COMPANY_MISTRAL_KEY"):
    said, now = run('[brain]\nuse = "api"\nmaker = "openai"\nkey = "COMPANY_KEY"\naddress = "https://models.company.example/v1"\nmodel = "gpt-a"\n', "--key", key, "--model", "gpt-b", "--yes")
    check(f"  a server of his own stays the one that is asked, whatever the new key is called: {key}", (now["brain"].get("address"), now["brain"]["key"], now["brain"]["model"]) == ("https://models.company.example/v1", key, "gpt-b"), (said, now))
said, now = run(had, "--key", "ANTHROPIC_API_KEY", "--yes")
check("  and the other way round: a key for Anthropic is not sent to OpenRouter", now["brain"]["maker"] == "anthropic" and "address" not in now["brain"] and "extra" not in now["brain"], (said, now))
said, now = run(had, "--key", "OPENROUTER_API_KEY_2", "--yes")
check("  a second key for the same service: all the rest stays", now["brain"]["address"] == "https://openrouter.ai/api/v1" and now["brain"]["model"] == "a/b" and "extra" in now["brain"], (said, now))
said, now = run('[brain]\nuse = "claude"\neffort = "high"\n', "--brain", "chatgpt", "--yes")
check("  another brain begins anew", now["brain"] == dict(use="chatgpt"), (said, now))

# ---- Changing the provider does not grant permission to send screenshots.
old = '[thinker]\nkey = "OLD_THINKER_KEY"\nmodel = "old"\nextra = { temperature = 1 }\nsees = false\n'
implicit = '[brain]\nuse = "api"\nmaker = "openai"\nmodel = "planner"\nextra = { temperature = 0.3 }\n' + old
default = "https://api.openai.com/v1"
for base_url in (None, "https://models.example/team/v1/"):
    explicit = (base_url or default).rstrip("/")
    said, now = run(implicit, "--address", explicit, "--yes", base_url=base_url)
    check("naming the active API address preserves both models and their options",
          now["brain"] == dict(tomllib.loads(implicit)["brain"], key="OPENAI_API_KEY", address=explicit)
          and now.get("thinker") == tomllib.loads(old)["thinker"], (said, now))
said, now = run(implicit, "--address", default, "--model", "new", "--yes", base_url="https://api.openai.com/other/v1")
check("a different path on the same host is still a new service",
      now["brain"] == dict(use="api", maker="openai", key="OPENAI_API_KEY", address=default, model="new")
      and now.get("thinker") == dict(sees=False), (said, now))
said, now = run(had.replace("sees = false", "sees = true") + old, "--address", "https://new.example/v1", "--key", "NEW_KEY", "--model", "new", "--yes")
check("an inherited thinker keeps its own opt-out without forwarding old credentials or options",
      now["brain"] == dict(use="api", maker="openai", address="https://new.example/v1", key="NEW_KEY", model="new", rules="full")
      and now["thinker"] == dict(sees=False), (said, now))
separate = old.replace('[thinker]', '[thinker]\nuse = "api"\nmaker = "openai"\naddress = "https://old.example/v1"')
said, now = run(had + separate, "--key", "ANTHROPIC_API_KEY", "--yes")
check("a change of API keeps an independent thinker at its own destination",
      now["brain"] == dict(use="api", maker="anthropic", key="ANTHROPIC_API_KEY", rules="full", sees=False)
      and now["thinker"] == tomllib.loads(separate)["thinker"], (said, now))
said, now = run(had + separate, "--brain", "chatgpt", "--yes")
check("only the two screenshot opt-outs cross from an API to a plan",
      now["brain"] == dict(use="chatgpt", sees=False) and now["thinker"] == dict(sees=False), (said, now))
said, now = run('[brain]\nuse = "claude"\nsees = false\n', "--brain", "api", "--key", "ANTHROPIC_API_KEY", "--yes")
check("from a plan to an API both jobs still inherit text only",
      now["brain"] == dict(use="api", maker="anthropic", key="ANTHROPIC_API_KEY", sees=False) and "thinker" not in now, (said, now))
said, now = run('[brain]\nuse = "local"\nmodel = "text"\nsees = false\n', "--brain", "chatgpt", "--yes")
check("an existing local opt-out is still respected", now["brain"] == dict(use="chatgpt", sees=False), (said, now))
said, now = run('[brain]\nuse = "local"\nmodel = "text"\n', "--brain", "chatgpt", "--yes")
check("automatic local capability detection stays with that model", now["brain"] == dict(use="chatgpt"), (said, now))

print(f"\n{good} of {good + bad}"); sys.exit(bool(bad))

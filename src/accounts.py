"""The sign-ins this program borrows, Claude Code's and Codex's. They sign people in themselves, in a window of their own and in the browser.

Here they are only asked whether somebody is signed in, and started when he clicks "Sign in". No password, code or key ever passes through here.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import winreg
from pathlib import Path

import parts
import silent

NAMES = dict(claude="Claude", chatgpt="ChatGPT")
PROGRAMS = dict(claude="Claude Code", chatgpt="Codex")
MAIL, ASKED, ASKING = [], [0.0], threading.Lock()     # last known Claude address for outbound privacy only, and when it was asked for
GET = dict(claude=("winget", "install", "-e", "--source", "winget", "--id", "Anthropic.ClaudeCode"), chatgpt=("npm.cmd", "install", "-g", "@openai/codex"))          # as in install.ps1, but whoever has terms asks him himself. Without a source winget asks the Microsoft Store as well, and stops when that one fails


def find(name):
    """Also when it was installed a minute ago: an open terminal still has the old list of folders, and what starts from it too."""
    found = shutil.which(name)
    if found or os.name != "nt":
        return found
    folders = []
    for root, key in ((winreg.HKEY_CURRENT_USER, "Environment"), (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment")):
        try:
            with winreg.OpenKey(root, key) as k:
                folders.append(os.path.expandvars(str(winreg.QueryValueEx(k, "Path")[0])))
        except OSError:
            pass
    return shutil.which(name, path=os.pathsep.join(folders)) if folders else None


def program(who):
    """The program itself, or None. Claude Code: never claude.cmd, which starts it through a shell and loses the pipes."""
    if who == "claude":
        npm = Path(os.environ.get("APPDATA", "")) / "npm/node_modules/@anthropic-ai/claude-code/bin/claude.exe"
        return next((str(p) for p in (npm, Path.home() / ".local/bin/claude.exe", Path(find("claude.exe") or "-")) if p.is_file()), None)
    return find("codex.exe") or find("codex")


def env():
    """This PC's environment for Claude Code, without what a Claude Code that started TerpPilot left in it. Every way to sign in stays: to take one away is not ours to do."""
    off = {"CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_SSE_PORT"}
    return {k: v for k, v in os.environ.items() if k not in off}


def billed(setup=None):
    """Claude Code takes a key in Windows before the plan he is signed in with, and then every call costs money though he chose his plan. He has to know that, and decides himself.
    Not with an address of his own for the service: the key belongs to that one."""
    s, have = setup or parts.now(), env()
    chosen = "ANTHROPIC_API_KEY" in (s["brain"].get("key"), s["thinker"].get("key"))         # its agents may run on that then, too
    return bool(have.get("ANTHROPIC_API_KEY")) and (have.get("ANTHROPIC_BASE_URL") or "api.anthropic.com").split("//", 1)[-1].startswith("api.anthropic.com") and bool("claude" in used(s) or "claude" in ((s.get(x) or {}).get("use") for x in ("helper", "spare")) or parts.addons(["workers"], s) and not chosen)


BILLED = "Claude is billed to your API key, not to your plan"
HOW = "Windows has a key in ANTHROPIC_API_KEY, and Claude Code takes that first. To use your plan, delete that variable (search Windows for 'environment variables') and start me again"


UNFIT = re.compile(r"(?i)lacks AVX|illegal instruction")           # what Claude Code writes on a processor without AVX, before it crashes: PCs from before about 2012, cheap ones until 2020 (Celeron, Pentium), some virtual machines


def state(who, *, plan=False):
    """in, out, key (API billing), missing, unfit (it cannot run on this processor), or unknown when the program itself does not say."""
    exe = program(who)
    if not exe:
        return "missing"
    if who == "claude":
        ASKED[0] = time.time()
    try:
        r = subprocess.run([exe, *(("auth", "status") if who == "claude" else ("login", "status"))], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", stdin=subprocess.DEVNULL, timeout=20, env=os.environ | dict(CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1"), creationflags=0x08000000)
    except (OSError, subprocess.TimeoutExpired):
        return "unknown"
    if r.returncode and (r.returncode & 0xFFFFFFFF == 0xC000001D or UNFIT.search(r.stdout + r.stderr)):      # it ended before it could look: to sign in would end the same way
        return "unfit"
    if who == "claude":
        try:
            info = json.loads(r.stdout)
        except ValueError:
            info = None
        if not isinstance(info, dict):
            return "out" if r.returncode else "unknown"
        # A failed status check cannot undo what Claude already knows. Replace
        # a protected address only when the account switch is confirmed.
        mail = info.get("email")
        if isinstance(mail, str) and re.fullmatch(r"[^@\s]+@[^@\s]+", mail.strip()):
            if not MAIL or (not r.returncode and info.get("loggedIn") is True):
                MAIL[:] = [mail.strip()]
        if info.get("loggedIn") is False or r.returncode:
            return "out"
        if plan and info.get("loggedIn") is True:
            # Older versions report just loggedIn. Respect explicit contrary
            # evidence without changing intentional CLI setups outside the picker.
            def label(field):
                value = info.get(field)
                if value is None:
                    return ""
                if not isinstance(value, str):
                    return "unknown"
                return re.sub(r"[._ -]", "", value.lower()) or "unknown"
            method, subscription = label("authMethod"), label("subscriptionType")
            source = str(info.get("apiKeySource") or "").strip().lower()
            metered = {"api", "apikey", "authtoken", "console", "anthropicconsole", "metered", "payasyougo"}
            if source not in ("", "none") or method in metered or subscription in metered:
                return "key"
            if (method not in ("", "claudeai", "claudeaioauth", "oauth") or
                    subscription not in ("", "pro", "max", "team", "enterprise", "edu") or
                    str(info.get("apiProvider") or "").lower() not in ("", "firstparty", "anthropic")):
                return "unknown"
        return "in" if info.get("loggedIn") is True else "unknown"
    said = (r.stdout + "\n" + r.stderr).lower()
    if "api key" in said:
        return "key"
    if "not logged in" in said or "signed out" in said:
        return "out"
    if not r.returncode and re.search(r"(?m)^\s*logged in (?:using|with|via) chatgpt\.?\s*$", said):
        return "in"
    return "unknown"


def address():
    """The mail address of the Claude account. Claude Code tells it to its model before every conversation, and nothing switches that off. It is only kept in memory, to notice it on its way out."""
    with ASKING:
        if not ASKED[0]:                    # only the very first time is waited for: a program that hangs would hold up every step
            state("claude")
            ASKED[0] = time.time()
        old = time.time() - ASKED[0] > (600 if MAIL else 10)
        if old:                             # he may have signed in as somebody else meanwhile, or it did not answer
            ASKED[0] = time.time()
            threading.Thread(target=state, args=("claude",), daemon=True).start()
    return MAIL[0] if MAIL else ""


def used(s=None):
    s = s or parts.now()
    out = [s[role]["use"] for role in ("brain", "thinker") if s[role]["use"] in NAMES]
    return sorted(set(out + (["chatgpt"] if s["voice"]["use"] == "chatgpt" and not silent.on else [])))


def claude_plan():
    """A quick-setup subscription may still be waiting for Claude Code to be installed."""
    from welcome import override
    if override("claude"):
        return "override"
    how = state("claude", plan=True)
    if override("claude"):
        return "override"
    return {"key": "metered", "unknown": "unverified"}.get(how, how)


def required(who):
    """Check the sign-in he chose. Older and advanced setups may use a paid CLI account."""
    if who == "claude":
        s = parts.now()
        if any(s[role]["use"] == "claude" and s[role].get("plan_only") for role in ("brain", "thinker")):
            return claude_plan()
    return state(who)


def wanting():
    """[(who, state)] for every sign-in that is needed and not there. Both are asked at once: about a third of a second."""
    found = {}
    threads = [threading.Thread(target=lambda w=w: found.update({w: required(w)}), daemon=True) for w in used()]
    [t.start() for t in threads]
    [t.join(25) for t in threads]
    return [(w, found[w]) for w in sorted(found) if found[w] not in ("in", "unknown")]


def words(who, how):
    """(what the bar says, the line under it, is there something to click)."""
    if how == "override":
        return "Check Claude settings", "Separate credentials or routing are active. Review them in Windows or use advanced setup", False
    if how == "metered":
        return "Sign in with a Claude plan", "Claude Code is set to API billing. Choose your subscription instead", True
    if how == "unverified":
        return "Could not verify your Claude plan", "Check the sign-in in Claude Code. I will check again", True
    if how == "missing":
        if getter(who):
            return f"{PROGRAMS[who]} is missing", "Sign in gets it first. It asks before it installs", True
        return f"{PROGRAMS[who]} is missing", "Quit me, run install.cmd again, then start me", False           # it does not run beside this program
    if how == "unfit":
        return f"{PROGRAMS[who]} cannot run here", "This PC's processor lacks AVX, which it needs. Choose another model in the settings", False
    if how == "key":
        if who == "claude":
            return "Sign in with Claude", BILLED, True
        return f"Sign in with {NAMES[who]}", "Codex has an API key now, which costs per use", True
    return f"Sign in to {NAMES[who]}", "Once, in its own window. Then I start", True


def getter(who):
    """What fetches the program when it is missing, or None: then only install.cmd knows a way."""
    return shutil.which(GET[who][0])


def whose(why):
    """Which sign-in would help against this trouble, or "". The sentences are from brain.py, chatgpt.py and voice.py."""
    return "claude" if why.startswith("Claude is signed out") else "chatgpt" if why.startswith(("ChatGPT is signed out", "Codex is signed in with a key", "Codex runs on an API key")) else ""


def login(who):
    return [program(who), *(("auth", "login") if who == "claude" else ("login",))]


def start(who):
    """Its own sign-in, in a window he can see. It opens his browser. A program that is missing is fetched there first, after his yes. Gives what runs in that window, or None."""
    at = Path.home()
    if program(who):
        do = login(who)
    elif getter(who):
        do = [str(Path(sys.executable).with_name("python.exe")), str(Path(__file__).resolve()), who, "--get"]        # pythonw has no window to ask in
        at = Path(__file__).resolve().parent            # Python looks for winget and npm in the folder it stands in first, and in here nobody puts one
    else:
        return None
    return subprocess.Popen(do, cwd=at, env=os.environ | parts.way_out(*["chatgpt.com"] * (who == "chatgpt")), creationflags=0x10)


def get(who):
    """In that window: asks, fetches the program and goes on to its sign-in. True once he is signed in."""
    print(f"\n  {PROGRAMS[who]} is missing. TerpPilot reaches your {NAMES[who]} plan through it.\n")
    if input(f"  Install it now with {GET[who][0].removesuffix('.cmd')}, {GET[who][-1]}? [y/N] ").strip().lower() not in ("y", "yes"):
        return False
    subprocess.run([getter(who), *GET[who][1:]], cwd=Path.home())
    if program(who):
        subprocess.run(login(who), cwd=Path.home())
        return state(who) == "in"
    input("\n  That did not work. The lines above say why.\n  Other way: right-click TerpPilot's icon next to the clock, choose Quit, and run install.cmd again.\n  Press Enter to close this window. ")
    return False


if __name__ == "__main__":              # for the installer: accounts.py claude [--sign-in]. And for the window that start() opens: --get
    if "--get" in sys.argv:
        sys.exit(not get(sys.argv[1]))
    if "--sign-in" in sys.argv and program(sys.argv[1]):
        subprocess.run(login(sys.argv[1]))
    print(state(sys.argv[1]))

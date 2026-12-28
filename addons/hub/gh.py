"""Runs GitHub's own program, and makes what comes back safe to show and to say.

The account is the one gh takes: a token in GH_TOKEN or GITHUB_TOKEN, or else the user's sign-in there. No token is asked for, read or passed on here. What comes back was written by strangers.
"""
import json
import os
import re
import shutil
import subprocess
import threading
import unicodedata

GONE = "(hidden, it looks like a key)"
KEYS = re.compile(r"-----BEGIN [\w ]*PRIVATE KEY-----.*?(?:-----END [\w ]*-----|$)|\b(?:sk|pk|rk)[-_][\w-]{16,}|\bgh[pousr]_\w{20,}|\bgithub_pat_\w{20,}|\bglpat-[\w-]{16,}|\bA(?:KIA|SIA)[A-Z0-9]{16}\b|"
                  r"\bxox[a-z]-[\w-]{10,}|\bAIza[\w-]{30,}|\beyJ[\w-]{8,}\.[\w-]{8,}(?:\.[\w-]*)?|\b(?:hf|npm|pypi)[_-][\w-]{20,}|(?<=bearer )[\w.~+/=-]{12,}|(?<=basic )[\w+/=]{12,}|\b[0-9a-f]{64}\b|(?<=://)[^/\s@]+(?=@)", re.I | re.S)
SETS = re.compile(r"(?i)\b(\w*(?:secret|token|passw(?:or)?d|_pass|account_?key|api_?key|access_?key|private_?key)\w*[\"']?\s?[=:]\s?[\"']?)(?=[^\s\"']*\d)[^\s\"'&]{8,}")
AGAIN = "Look before you try it again"


class Failed(RuntimeError):
    """gh said no. `said` is in its own words, for what only one caller understands."""

    def __init__(self, text, said=""):
        super().__init__(text)
        self.said = said


def mask(text):
    return SETS.sub(rf"\1{GONE}", KEYS.sub(GONE, text))


def sent(text, lines=False):
    """What goes out: without characters that cannot be seen, so that the question shows all there is."""
    text = re.sub(r"\r\n?|[\u2028\u2029\x0b\x0c]", "\n", str(text or ""))
    text = "".join(x if x == "\n" else " " if x == "\t" else "" if unicodedata.category(x) in ("Cc", "Cf", "Cs", "Co", "Cn") and x != "\u200d" else x for x in text)
    return "\n".join(x.rstrip() for x in text.split("\n")).strip() if lines else " ".join(text.split())


def clean(text, most=300):
    """What a stranger wrote, as one line to say: no code, pictures, addresses, or remarks that GitHub does not show."""
    text = re.sub(r"<!--.*?(?:-->|\Z)", " ", str(text or ""), flags=re.S)[:20 * most]       # the beginning is told, so the rest need not be looked through
    text = re.sub(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)?", "", text)
    text = re.sub(r"```.*?(?:```|\Z)|~~~.*?(?:~~~|\Z)", " (some code) ", text, flags=re.S)
    text = re.sub(r"!\[[^\]\n]*\]\([^)\n]*\)|<img\b[^>]*>", " (a picture) ", text, flags=re.I)
    text = re.sub(r"\[([^\]\n]+)\]\([^)\n]*\)", r"\1", text)
    text = re.sub(r"</?[a-z][^<>]{0,200}>", " ", text, flags=re.I)
    text = mask(re.sub(r"https?://\S+", "(a link)", text))
    text = re.sub(r"^[ \t]*(?:#{1,6} |> ?|[-*+] (?:\[[ xX]\] )?)", "", text, flags=re.M)
    text = sent(re.sub(r"`|\*\*|\b[0-9a-f]{40}\b", "", text))
    text = re.sub('["\u201c-\u201f\u2033\uff02]', "'", text)          # it is told between such marks, and must not end them itself
    return text if len(text) <= most else text[:most - 1].rstrip() + "…"


def program():
    """Where gh is. Never the folder TerpPilot runs in, and on Windows never a .cmd: with one of those, a title would go through a shell."""
    windows = os.name == "nt"
    found = shutil.which("gh.exe" if windows else "gh")
    if found and os.path.isabs(found) and os.path.dirname(os.path.normcase(os.path.abspath(found))) != os.path.normcase(os.getcwd()):
        return found
    for base in filter(None, (os.environ.get("ProgramFiles"), os.environ.get("ProgramW6432"))) if windows else ():
        if os.path.isfile(there := os.path.join(base, "GitHub CLI", "gh.exe")):         # installed since TerpPilot was started, so not in its PATH yet
            return there
    raise RuntimeError("GitHub's program gh is not on this PC. Get it from cli.github.com, then type gh auth login in a terminal")


def surroundings(folder):
    """Its surroundings: nothing that makes it ask, page, say its requests, or take another repository or place than the one named."""
    env = {k: v for k, v in os.environ.items() if k.upper() not in ("GH_DEBUG", "DEBUG", "GH_REPO", "GH_FORCE_TTY", "CLICOLOR_FORCE", "GIT_DIR", "GIT_WORK_TREE")}
    return env | dict(GH_HOST="github.com", GH_PROMPT_DISABLED="1", GH_NO_UPDATE_NOTIFIER="1", GH_NO_EXTENSION_UPDATE_NOTIFIER="1", GH_SPINNER_DISABLED="1", NO_COLOR="1", GH_PAGER="", PAGER="",
                      GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0", GIT_CEILING_DIRECTORIES=os.path.dirname(folder))


class Gh:
    WAIT, MOST = 30, 4_000_000

    def __init__(self, folder):
        self.folder, self.command, self.p, self.stopped, self.lock = str(folder), None, None, False, threading.Lock()

    def run(self, *args, send=None, writes=False, part=False):
        """What it prints. part: enough is enough, the rest of a long log is not waited for. writes: when this is cut off, nobody knows whether it went through."""
        if self.stopped:
            raise RuntimeError("Stopped")
        unsure = f". It may have gone through all the same. {AGAIN}" if writes else ""
        kinds = dict(creationflags=subprocess.CREATE_NO_WINDOW) if os.name == "nt" else dict(start_new_session=True)
        with self.lock:
            command = self.command or [program()]
            try:
                p = self.p = subprocess.Popen([*command, *args], cwd=self.folder, env=surroundings(self.folder), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **kinds)
            except OSError as e:
                raise RuntimeError(f"gh does not start: {e.strerror}")
        out, err, full = bytearray(), bytearray(), threading.Event()

        def read(pipe, to, most):
            try:
                while more := pipe.read1(65536):
                    to.extend(more[:max(0, most - len(to))])
                    if to is out and len(to) >= most and not full.is_set():
                        full.set()
                        end(p)
            except (OSError, ValueError):
                pass                            # closed under its hands

        def write():
            try:
                p.stdin.write((send or "").encode("utf-8"))
                p.stdin.close()
            except (OSError, ValueError):
                pass                            # it did not want it; its answer says why
        threads = [threading.Thread(target=f, args=a, daemon=True) for f, a in ((read, (p.stdout, out, self.MOST)), (read, (p.stderr, err, 20_000)), (write, ()))]
        for t in threads:
            t.start()
        if self.stopped:                        # said between the look above and the start
            end(p)
        try:
            code = p.wait(self.WAIT)
        except subprocess.TimeoutExpired:
            end(p)
            raise RuntimeError("GitHub did not answer in time" + unsure)
        for t in threads[:2]:
            t.join(2)                           # a browser it opened can hold on to these
        if self.stopped:
            raise RuntimeError("Stopped" + unsure)
        if full.is_set() and not part:
            raise RuntimeError("GitHub sent more than I can look through")
        if code and not full.is_set():
            raise wrong(code, bytes(err).decode("utf-8", "replace"))
        return bytes(out).decode("utf-8", "replace")

    def json(self, *args, **more):
        text = self.run(*args, **more)
        try:
            return json.loads(text)
        except ValueError:
            raise RuntimeError("gh gave an answer I cannot read" + (f". {AGAIN}" if more.get("writes") else ""))

    def stop(self):
        self.stopped = True
        if self.p:
            end(self.p)


def end(p):
    """It and what it started, and nothing else."""
    if p.poll() is not None:
        return
    try:
        if os.name == "nt":
            subprocess.run([os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "taskkill.exe"), "/T", "/F", "/PID", str(p.pid)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           creationflags=subprocess.CREATE_NO_WINDOW, timeout=5)
        else:
            os.killpg(p.pid, 9)
    except (OSError, subprocess.TimeoutExpired):
        pass
    try:
        p.kill()
    except OSError:
        pass


def wrong(code, said):
    """Why it did not work, and what the user can do about it."""
    low, line = said.casefold(), clean(next((x for x in said.splitlines() if x.strip()), ""), 160)
    if ("http 401" in low or "bad credentials" in low) and (token := next((x for x in ("GH_TOKEN", "GITHUB_TOKEN") if os.environ.get(x)), "")):
        text = f"GitHub does not accept the token in the environment variable {token}, and gh takes that one before your sign-in"
    elif code == 4 or any(x in low for x in ("gh auth login", "http 401", "bad credentials")):
        text = "gh is not signed in to GitHub. Type gh auth login in a terminal and follow it; I never need your password or a token"
    elif "required scopes" in low or "gh auth refresh" in low or "not accessible by" in low:
        text = "your sign-in in gh is not allowed to do that"
    elif "rate limit" in low:
        text = "GitHub wants a break, there were too many requests. Try again in a while"
    elif "own pull request" in low:
        text = "GitHub lets nobody approve their own pull request"
    elif "saml" in low:
        text = "that organisation wants you to sign in again with gh auth login"
    elif "unknown json field" in low or "unknown flag" in low or "unknown command" in low:
        text = "your gh is too old for this. Update it"
    elif "to a pullrequest" in low:
        text = "there is no pull request with that number. It may be an issue"
    elif "could not resolve to" in low or "http 404" in low or "not found" in low:
        text = "GitHub shows no such thing to your account"
    elif any(x in low for x in ("error connecting", "dial tcp", "no such host", "could not resolve host", "i/o timeout", "connection re")):
        text = "GitHub cannot be reached. Is the internet there?"
    else:
        text = f"GitHub's program says: {line}" if line else "gh did not say what went wrong"
    return Failed(text, said)

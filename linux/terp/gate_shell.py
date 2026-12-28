"""Commands that never run, whoever says yes. Everything else is shown word for word and needs a yes: see gate.grave.

    refuse(command)     why TerpPilot does not run it, or None
    wrecks(command)     only what destroys the system or everything the user has, for what is typed into a terminal the user looks at

It reads a command the way a shell does: quotes, variables, $(...), `...`, here-documents, and what is given on to sh -c, env, xargs, eval, find -exec and the like.
What it cannot see through (a download or a decoded text that goes straight into a shell) is refused as well, because the question could not show it either.
"""
from __future__ import annotations

import base64
import binascii
import codecs
import fnmatch
import os
import posixpath
import re
import unicodedata

ROOT = "it wants to be administrator. That is yours to do: open a terminal and run it there yourself"
UNSEEN = "it runs something that cannot be seen in the command itself"
HIDDEN = "there are characters in it that nobody can see"
WRECK = "it would destroy the system or everything in your home folder"
DISK = "it writes to a whole disk, and what is on it would be gone"
BOMB = "it starts itself again and again until the PC stands still"
SECRETS = "it reads passwords or private keys, and those stay unread"
SESSION = "it lists everything your session knows, and keys are often among it"
OPEN = "it cannot be read: a quote or a bracket is not closed"
ANSWERS = "it would answer my own questions, and only you do that"
# `terppilot yes`, wherever it stands: behind a pause, in another terminal, or put together from pieces.
_YES = re.compile(r"(?:\bterppilot|-m\s*terp)(?![\w/.-])[^\n]{0,200}?(?:\byes\b|[$`\\{])|\byes\b[^\n]{0,200}\|\s*(?:\S*/)?(?:xargs\b.*)?terppilot\b")
TARGET = "what it would delete cannot be seen in the command itself"
LIST = "what is private is changed in Settings, or by saying it"

MARK = "\ue000"         # stands for a value that is only known when it runs
GLUE = "\ue001"         # something was quoted here, so an empty word is still a word
_OPS = ("&&", "||", ";;", "|&", "&>>", "&>", ">>", "<<<", "<&", ">&", "<>", ">|", ";", "|", "&", "(", ")", "<", ">", "\n")
_ENDS = {"&&", "||", ";", ";;", "|", "|&", "&", "(", ")", "\n"}
_REDIRECTS = {">", ">>", ">|", "&>", "&>>", "<", "<>", "<<<", ">&", "<&"}
_WORDS = {"if", "then", "else", "elif", "fi", "do", "done", "while", "until", "for", "case", "esac", "in", "select", "function", "{", "}", "!", "[[", "]]", "coproc"}


class _Bad(Exception):
    pass


def _until(s: str, i: int, close: str, opened: str = "") -> int:
    """The place of the bracket that ends what begins at i."""
    deep = 1
    while i < len(s):
        c = s[i]
        if c == "\\":
            i += 2
            continue
        if c == "'" and close == ")":
            i = s.find("'", i + 1)
            if i < 0:
                raise _Bad
        elif c == '"' and close == ")":
            i += 1
            while i < len(s) and s[i] != '"':
                i += 2 if s[i] == "\\" else 1
            if i >= len(s):
                raise _Bad
        elif opened and c == opened:
            deep += 1
        elif c == close:
            deep -= 1
            if not deep:
                return i
        i += 1
    raise _Bad


class _Reader:
    """Cuts a command into words and signs. `inner`: what stood in $(...) and the like. `vars`: what was set on the way."""

    def __init__(self, text: str, vars: dict[str, str]):
        self.s, self.vars, self.inner, self.bodies = text, vars, [], []

    def dollar(self, i: int, quoted: bool) -> tuple[str, int]:
        s = self.s
        n = s[i + 1:i + 2]
        if s.startswith("$((", i):
            end = s.find("))", i)
            if end < 0:
                raise _Bad
            self.inner += re.findall(r"\$\(([^()]*)\)", s[i + 3:end])
            return MARK, end + 2
        if n == "(":
            end = _until(s, i + 2, ")", "(")
            self.inner.append(s[i + 2:end])
            return self.said(s[i + 2:end]), end + 1
        if n == "{":
            end = _until(s, i + 2, "}", "{")
            return self.value(s[i + 2:end]), end + 1
        if n == "'" and not quoted:
            j = i + 2
            while j < len(s) and s[j] != "'":
                j += 2 if s[j] == "\\" else 1
            if j >= len(s):
                raise _Bad
            try:
                return codecs.decode(s[i + 2:j].encode("latin-1", "backslashreplace"), "unicode_escape") + GLUE, j + 1
            except (UnicodeError, ValueError):
                return MARK, j + 1
        if n == '"' and not quoted:
            return "", i + 1
        if m := re.compile(r"\w+").match(s, i + 1):
            name = m[0] if not m[0][0].isdigit() else m[0][0]
            return self.value(name), i + 1 + len(name)
        if n and n in "@*#?$!-":
            return MARK, i + 2
        return "$", i + 1

    @staticmethod
    def said(inner: str) -> str:
        """What $(echo rm) gives is plain to see."""
        m = re.fullmatch(r"\s*(?:echo|printf)\s+(?:-\w+\s+)?[\"']?([\w./~ -]*)[\"']?\s*", inner)
        return m[1].strip() if m else MARK

    def value(self, t: str) -> str:
        m = re.match(r"[!#]?(\w+|[@*#?$!-])", t)
        if not m:
            return MARK
        name, rest = m[1], t[m.end():]
        if name == "IFS":
            return " "
        known = self.vars.get(name)
        if t[0] in "!#":
            return MARK
        if known is None and name in ("HOME", "PWD", "USER", "LOGNAME", "OLDPWD"):
            known = {"HOME": "~", "PWD": self.vars.get("PWD", "~")}.get(name, os.environ.get("USER") or "user" if "O" not in name[:1] else MARK)
        if d := re.match(r":?[-=+](.*)", rest, re.S):
            return known if known and "+" not in rest[:2] else _Reader(d[1], self.vars).whole()
        if rest and not re.match(r":?\?", rest):
            return MARK
        return MARK if known is None else known

    def whole(self) -> str:
        return " ".join(x for k, x in self.words() if k == "w")

    def words(self) -> list[tuple[str, str]]:
        s, i, out, cur = self.s, 0, [], None
        pending = []                                # here-documents whose text comes after this line
        loose = False                               # the word holds something without quotes that may fall apart at its spaces

        def end():
            nonlocal cur, loose
            if cur is not None:
                parts = cur.split(" ") if loose and " " in cur and GLUE not in cur else [cur]
                out.extend(("w", p) for p in parts if p or not loose)
            cur, loose = None, False
        while i < len(s):
            c = s[i]
            if c == "\\":
                if s[i + 1:i + 2] == "\n":
                    i += 2
                    continue
                if i + 1 >= len(s):
                    raise _Bad
                cur, i = (cur or "") + s[i + 1], i + 2
            elif c == "'":
                j = s.find("'", i + 1)
                if j < 0:
                    raise _Bad
                cur, i = (cur or "") + s[i + 1:j] + (GLUE if " " in s[i + 1:j] or j == i + 1 else ""), j + 1
            elif c == '"':
                i, got = i + 1, ""
                while True:
                    if i >= len(s):
                        raise _Bad
                    if s[i] == '"':
                        i += 1
                        break
                    if s[i] == "\\" and s[i + 1:i + 2] in ("$", "`", '"', "\\", "\n"):
                        got, i = got + s[i + 1].replace("\n", ""), i + 2
                    elif s[i] == "$":
                        g, i = self.dollar(i, True)
                        got += g
                    elif s[i] == "`":
                        j = _until(s, i + 1, "`")
                        self.inner.append(s[i + 1:j].replace("\\`", "`"))
                        got, i = got + self.said(s[i + 1:j]), j + 1
                    else:
                        got, i = got + s[i], i + 1
                cur = (cur or "") + got + (GLUE if " " in got or not got else "")
            elif c == "`":
                j = _until(s, i + 1, "`")
                self.inner.append(s[i + 1:j].replace("\\`", "`"))
                cur, i, loose = (cur or "") + self.said(s[i + 1:j]), j + 1, True
            elif c == "$":
                g, i = self.dollar(i, False)
                cur, loose = (cur or "") + g, True
            elif c in "<>" and s[i + 1:i + 2] == "(":
                j = _until(s, i + 2, ")", "(")
                self.inner.append(s[i + 2:j])
                cur, i = (cur or "") + MARK, j + 1
            elif s.startswith("<<", i) and not s.startswith("<<<", i):
                end()
                m = re.compile(r"<<-?\s*(['\"\\]?)([\w.-]+)['\"]?").match(s, i)
                if not m:
                    raise _Bad
                pending.append(m[2])
                i = m.end()
            elif c == "#" and cur is None:
                j = s.find("\n", i)
                i = len(s) if j < 0 else j
            elif c in " \t":
                end()
                i += 1
            elif c == "\n" and pending:
                end()
                out.append(("o", "\n"))
                i += 1
                for name in pending:
                    m = re.compile(rf"(.*?)^\t*{re.escape(name)}[ \t]*(?:\n|\Z)", re.S | re.M).match(s, i)
                    if not m:
                        raise _Bad
                    self.bodies.append(m[1])
                    i = m.end()
                pending = []
            elif c in "&|;<>()\n" and (op := next((o for o in _OPS if s.startswith(o, i)), None)):
                if op in _REDIRECTS and cur is not None and cur.isdigit():
                    cur = None                      # 2>
                end()
                out.append(("o", op))
                i += len(op)
            else:
                cur, i = (cur or "") + c, i + 1
        if pending:
            raise _Bad
        end()
        return out


# ---- places ----

_HOME = posixpath.normpath(os.path.expanduser("~"))
_TOP = {"/", "/home", "/root", "/etc", "/usr", "/usr/bin", "/usr/lib", "/usr/lib64", "/usr/sbin", "/usr/share", "/usr/local", "/bin", "/boot", "/boot/efi", "/lib", "/lib32", "/lib64", "/var", "/var/lib", "/var/log", "/opt", "/sbin", "/dev", "/proc", "/sys", "/srv", "/mnt", "/media", "/run", "/run/media", "/snap", "/nix", "/nix/store", "/ostree", "/sysroot"}
_BLOCK = re.compile(r"/dev/(?:sd[a-z]|hd[a-z]|vd[a-z]|xvd[a-z]|nvme\d|mmcblk\d|disk/|mapper/|dm-\d|md\d|md/|loop\d|sr\d|zram\d|nbd\d|bcache\d|mem\b|kmem\b|port\b|mtd|[\w-]+-vg/|\w*root)")
_KEYS = re.compile(r"/etc/g?shadow|\.local/share/(?:keyrings|kwalletd)|/keyrings/|\.kwl\b|private-keys-v1\.d|\.password-store|\.kdbx?\b|/(?:login data|logins\.json|key[34]\.db|signons\.sqlite)\b|(?:\.ssh/|^|/)id_(?:rsa|dsa|ecdsa|ed25519)(?:_sk)?(?!\S*\.pub)|\.aws/credentials|\.netrc\b|\.git-credentials|\.config/gh/hosts|/proc/(?:self|\d+|\*)/environ|\.claude/\.credentials|\.codex/auth", re.I)
_KEYRING = re.compile(r"/\.(?:ssh|aws|gnupg)(?:/[^/]*[*?\[{][^/]*(?<!\.pub)(?:/.*)?)?\n")        # such a folder as a whole, or a pattern in it
# Where keys lie at home and in the system. A pattern that takes in one of them is as good as its name. "~" stands for the home folder.
_LIE = [k.split("/") for k in """~/.ssh/id_rsa ~/.ssh/id_dsa ~/.ssh/id_ecdsa ~/.ssh/id_ed25519 ~/.aws/credentials ~/.gnupg/secring.gpg ~/.gnupg/private-keys-v1.d/a.key ~/.netrc ~/.git-credentials ~/.config/gh/hosts.yml ~/.codex/auth.json
~/.claude/.credentials.json ~/.local/share/keyrings/login.keyring ~/.local/share/kwalletd/kdewallet.kwl ~/.password-store/a.gpg /etc/shadow /etc/gshadow /proc/self/environ /proc/1/environ""".split()]
_IN_SSH = re.compile(r"/\.ssh/(?!config(?:\.d)?\b|known_hosts|authorized_keys|environment$|rc$|allowed_signers)[^*?\[]*(?<!\.pub)$|/\.gnupg/(?:secring|private)", re.I)
_FINE = {"ls", "stat", "chmod", "ssh", "ssh-add", "ssh-keygen", "test", "[", "ssh-copy-id", "touch", "mkdir", "keepassxc", "file", "du", "git", "xdg-open"}


def _takes_key(path: str) -> bool:
    """Is it a file with a key in it, a folder of such files, or a pattern that takes one in?"""
    if _KEYS.search(path) or _KEYRING.search(path + "\n") or _IN_SSH.search(path):
        return True
    if not re.search(r"[*?\[]", path):
        return False
    parts = path.split("/")
    for key in _LIE:
        there = [*_HOME.split("/"), *key[1:]] if key[0] == "~" else key
        n = len(parts)
        if n > len(there) or n < len(there) and there[n - 1] not in (".ssh", ".aws", ".gnupg", ".password-store", "keyrings", "kwalletd"):
            continue                        # of a folder above only one that holds nothing but keys counts
        if all(fnmatch.fnmatchcase(t, p.replace("[^", "[!")) and (not t.startswith(".") or p.startswith(".")) for t, p in zip(there, parts)):
            return True
    return False


def _reads_key(name: str, plain: list[str], at: str) -> bool:
    if name in ("cd", "pushd"):
        return any(_KEYS.search(a) or _KEYS.search(_place(a, at)) for a in plain if a)
    if name == "ssh-keygen":
        return any(re.fullmatch(r"-\w*y", a) for a in plain)          # writes the key out
    if name in _FINE and not (name == "git" and "--no-index" in plain):
        return False
    skip = ("-i", "-e", "--rsh", "-F", "-o") if name in ("scp", "sftp", "rsync") else ("--exclude",)
    if name in ("grep", "rg", "egrep", "fgrep", "ag", "ack") and any(re.search(r"private.{0,3}key", a, re.I) for a in plain) and any(re.match(r"-(?!-)\w*[rR]|--(?:dereference-)?recursive", a) for a in plain):
        return True                         # looks for them everywhere
    for n, a in enumerate(plain):
        if a and not a.startswith("--exclude") and not (n and plain[n - 1] in skip):
            to = a.split(":", 1)[1] if name in ("scp", "sftp", "rsync") and re.match(r"[\w.@-]+:", a) else a
            if _KEYS.search(to) or _takes_key(_place(to, at)):
                return True
    return False


def _place(word: str, at: str) -> str:
    """Where this leads, with ~ and .. worked out."""
    w = word.replace(GLUE, "").replace(MARK, "")
    w = re.sub(r"^~\w*(?=/|$)", lambda m: _HOME if m[0] == "~" else "/home/" + m[0][1:], w)
    w = w.replace("/~", "/") if w.startswith("/~") else w
    p = posixpath.normpath(posixpath.join(at, w)) if w else at
    return re.sub(r"^//+", "/", p)


def _doomed(word: str, at: str) -> bool:
    """Is it the system, a home folder, or everything in one of them?"""
    raw = word.replace(GLUE, "").replace(MARK, "")
    if not raw:
        return False
    p = _place(word, at)
    last = posixpath.basename(p)
    if p in _TOP or p == _HOME or re.fullmatch(r"/home/[^/]+|/var/home(?:/[^/]+)?|/Users/[^/]+", p):
        return True
    # "/*", "~/.*", "/home/<you>/{*,.*}": all that is in it. "/[a-z]*" and "/?*" are the same in other words.
    if re.fullmatch(r"[*?.\[\]{}!,^\w-]*", last) and re.search(r"[*?\[{]", last) and not re.search(r"\w{2,}", re.sub(r"\[[^\]]*\]", "", last)):
        up = posixpath.dirname(p)
        return up in _TOP or up == _HOME or bool(re.fullmatch(r"/home/[^/]+", up))
    # A name in it that says "any of them": "/???", "/home/*/", "/*/bin"
    return bool(re.fullmatch(r"/[*?\[\]a-z-]*[*?\[][^/]*(?:/.*)?|/home/[^/]*[*?][^/]*", p))


# ---- commands ----

_ADMIN = {"sudo", "sudo-rs", "sudoedit", "doas", "pkexec", "su", "su-rs", "run0", "gksudo", "gksu", "kdesudo", "kdesu", "lxqt-sudo", "lxsudo", "beesu", "visudo", "please", "sudo-prompt", "runuser", "newgrp", "sg"}
_SHELLS = {"sh", "bash", "zsh", "dash", "ash", "ksh", "mksh", "fish", "csh", "tcsh", "rbash", "busybox", "yash", "elvish", "nu", "xonsh", "pwsh"}
_TALKS = re.compile(r"(?:python|pypy|perl|ruby|node|nodejs|php|lua|deno|bun|tclsh|awk|gawk|mawk|nawk|osascript|guile|racket|Rscript|gdb|vim|vi|nvim|emacs|ed|ex|irb|ipython)[\d.]*")
_LOADS = {"curl", "wget", "aria2c", "lynx", "http", "https", "nc", "ncat", "netcat", "socat", "ftp", "fetch", "telnet"}
_DECODES = {"base64", "base32", "basenc", "xxd", "uudecode", "openssl", "gpg", "rev", "tr", "gunzip", "zcat", "bzcat", "xzcat", "zstdcat", "gzip", "od", "hexdump", "sed", "awk", "perl", "python", "python3"}
_FORMATS = re.compile(r"mkfs(?:\.\w+)?|mke2fs|mkswap|wipefs|blkdiscard|mkntfs|mkdosfs|mkexfatfs|zerofree|e2image|scrub|nwipe|dban|lvremove|vgremove|pvremove|vgreduce|cgdisk|grub-install|efibootmgr|extlinux|fdformat|update-grub|badblocks|flashrom|fwupdtool")
_PARTS = {"fdisk", "sfdisk", "cfdisk", "sgdisk", "gdisk", "parted", "partprobe"}
_VAULTS = {"secret-tool", "kwallet-query", "kwalletcli", "keepassxc-cli", "kpcli", "bw", "rbw", "lpass", "op", "pass", "gopass", "dcli", "nordpass-cli", "pass-cli", "enpass-cli", "security", "keyring", "unshadow", "john", "hashcat"}
# Words in front that only run what comes after them, and which of their options take a value.
_BEFORE = dict(env="uCS", command="", builtin="", exec="a", nohup="", time="fo", nice="n", ionice="cnpt", timeout="ks", setsid="", stdbuf="ioe", xargs="adEIiLlnPs", watch="n", strace="eopsuEP", ltrace="eopsu", unbuffer="", toybox="", busybox="", chrt="", taskset="", systemd_run="pu", script="", flock="wE", parallel="jSN", nsenter="", unshare="", chroot="", dbus_run_session="", dbus_launch="",
               caffeine="", firejail="", bwrap="", torsocks="", proxychains="", proxychains4="", fakeroot="", rlwrap="", catchsegv="", linux32="", linux64="", setarch="", tsocks="", noglob="", nocorrect="", gdb="", uv="", mise="", direnv="", xvfb_run="", eatmydata="", choom="n", prlimit="", numactl="", cpulimit="l", retry="", sem="j", systemd_inhibit="", gnome_session_inhibit="", kstart="", kstart5="", toolbox="", distrobox="")
_PLAIN_FLAG = re.compile(r"-[a-zA-Z]*")


def _clean(w: str) -> str:
    return w.replace(GLUE, "")


def _base(w: str) -> str:
    return posixpath.basename(_clean(w)).lower()


def _braces(w: str) -> list[str]:
    """{rm,-rf,/} is three words."""
    m = re.fullmatch(r"([^{}]*)\{([^{}]*,[^{}]*)\}([^{}]*)", w)
    return [m[1] + x + m[3] for x in m[2].split(",")] if m else [w]


def _decoded(text: str) -> list[str]:
    """What the long words in it say when they are taken apart."""
    out = []
    for t in re.findall(r"[A-Za-z0-9+/_=-]{8,}", text):
        for how in (lambda t: base64.b64decode(t + "=" * (-len(t) % 4), validate=False), lambda t: base64.b32decode(t.upper() + "=" * (-len(t) % 8)), bytes.fromhex, lambda t: t[::-1].encode()):
            try:
                got = how(t).decode("utf-8")
            except (ValueError, binascii.Error):
                continue
            if got.isprintable() or "\n" in got and got.replace("\n", "").isprintable():
                out.append(got)
    return out


_RUNS = r"(?:sh|bash|zsh|dash|ash|ksh|fish|python[\d.]*|perl|ruby|node|php|source|\.)"


def _fetched(command: str) -> bool:
    """Is something downloaded to a file, and that file run?"""
    for m in re.finditer(r"\b(?:curl|wget|aria2c|fetch)\b[^;&|\n]*", command):
        got = m[0]
        names = re.findall(r"(?:>>?|\s-[a-zA-Z]*[oO]|\s--output(?:-document)?[=\s]|\s--out[=\s])\s*[\"']?([^\s\"'>]+)", got) + [re.sub(r"[?#].*", "", u) for u in re.findall(r"https?://[^\s\"']+", got)]
        rest = command[m.end():]
        names += re.findall(r"^\s*\|[^;&\n]*?\btee\s+(?:-a\s+)?[\"']?([^\s\"'>|;&]+)", rest)
        for n in {posixpath.basename(x.rstrip("/")) for x in names} - {"", "-"}:
            at = rf"[\"']?(?:[^\s\"';&|]*/)?{re.escape(n)}[\"']?(?=[\s;&|)]|$)"
            if re.search(rf"(?:^|[;&|\n({{])\s*(?:(?:then|do|exec|nohup|time|env|command)\s+)*(?:(?:\S*/)?{_RUNS}\s+(?:-\w+\s+)*{at}|[\"']?(?:\.{{0,2}}|~|\$\w+|/[^\s\"']*)/(?:[^\s\"';&|]*/)?{re.escape(n)}[\"']?(?=[\s;&|)]|$))", rest):
                return True
    return False


def _opens_host(plain: list[str], at: str) -> bool:
    """A container that is given the system itself is root on this PC."""
    if not {"run", "create", "exec"} & set(plain):
        return False
    given = []
    for i, a in enumerate(plain):
        after = plain[i + 1] if i + 1 < len(plain) else ""
        if re.fullmatch(r"--privileged(?:=true)?|--(?:pid|ipc|userns)=host|--cap-add=.*|--device=.*", a) or a in ("--cap-add", "--device") or a in ("--pid", "--userns") and after == "host":
            return True
        if a in ("-v", "--volume"):
            given.append(after.split(":")[0])
        elif m := re.match(r"(?:-v|--volume=)(.+)", a):
            given.append(m[1].split(":")[0])
        elif a == "--mount" or a.startswith("--mount="):
            given += re.findall(r"(?:source|src)=([^,]+)", after if a == "--mount" else a)
    return any(g.startswith(("/", "~", ".")) and (_place(g, at) in _TOP or re.match(r"/(?:etc|boot|dev|proc|sys)(?:/|$)|.*/(?:docker|podman|containerd)\.sock$", _place(g, at))) for g in given)


_RUNS_IT = re.compile(r"(?:.*\.)?(?:pager|editor|sshcommand|fsmonitor|askpass|helper|cmd|program|external|textconv|clean|smudge|process|driver|command|proxycommand|gitproxy)|pager\..*", re.I)


def _inner(name: str, plain: list[str]) -> list[str]:
    out = []
    for i, a in enumerate(plain):
        after = plain[i + 1] if i + 1 < len(plain) else ""
        if name in ("ssh", "scp", "sftp") and a.startswith("-o"):
            if m := re.match(r"\s*(?:proxycommand|localcommand|knownhostscommand|remotecommand)\s*[=\s]\s*(.+)", a[2:] or after, re.I | re.S):
                out.append(m[1])
        elif name == "git" and (a == "-c" or a.startswith("--config-env=")):
            key, _, value = after.partition("=")
            if _RUNS_IT.fullmatch(key):
                out.append(value.lstrip("!"))
        elif name in ("tar", "gtar", "bsdtar"):
            if m := re.match(r"--(?:checkpoint-action=exec|to-command|use-compress-program|info-script|new-volume-script|rsh-command)=(.+)", a, re.S):
                out.append(m[1])
            elif a in ("-I", "--to-command", "--use-compress-program", "-F", "--info-script"):
                out.append(after)
            elif a == "--checkpoint-action" and after.startswith("exec="):
                out.append(after[5:])
        elif name == "rsync":
            if m := re.match(r"--(?:rsh|rsync-path)=(.+)", a, re.S):
                out.append(m[1])
            elif re.fullmatch(r"-\w*e|--rsh|--rsync-path", a):
                out.append(after)
    return [x for x in out if x]


class _Look:
    def __init__(self, admin: bool):
        self.admin, self.vars, self.at, self.depth, self.count = admin, {}, _HOME, 0, 0
        self.unknown = False            # rm is given what another command prints

    def text(self, command: str) -> str | None:
        """Why this one never runs."""
        self.depth += 1
        self.count += 1
        try:
            if self.depth > 8 or self.count > 400:
                return UNSEEN
            return self._text(command)
        finally:
            self.depth -= 1

    def _text(self, command: str, again: bool = False) -> str | None:
        command = re.sub(r"\$\(\s*pwd(?:\s+-[LP])?\s*\)|`\s*pwd(?:\s+-[LP])?\s*`", "${PWD}", command)
        if _fetched(command):
            return UNSEEN
        if "(" in command and re.search(r"(?<![\w:.-])([\w:.-]{1,60})\s*\(\s*\)\s*\{[^}]*?(?<![\w-])\1\s*(?:\|\s*\1|&\s*\1)|(?<![\w:.-])([\w:.-]{1,60})\s*\(\s*\)\s*\{\s*\2\s*&?\s*;?\s*\}", command) or re.search(r"(\$0|\$\{0\})\s*(?:\|\s*\1|&\s*\1)", command):
            return BOMB
        if re.search(r"while\s+(?:true|:|\[ 1 \])\s*;\s*do\s+(?:\$0|\S+)\s*&\s*done", command):
            return BOMB
        r = _Reader(command, self.vars)
        try:
            # A variable has to be known before what follows is read. One that is set twice is tried with each of its values.
            sets: dict[str, list[str]] = {}
            for name, more, val in re.findall(r"(?:^|[;&|\n({]|\b(?:export|local|declare|readonly|typeset|then|do|else)\s)\s*(\w+)(\+?)=('[^']*'|\"[^\"$`]*\"|[^\s;&|()$`'\"]*)(?=\s|[;&|\n)]|$)", command):
                sets.setdefault(name, []).append(MARK if more else val.strip("'\""))
            for name in re.findall(r"\b(?:read|mapfile|readarray|printf\s+-v)\s+(?:-\w+\s+)*(\w+)", command):
                sets.setdefault(name, []).append(MARK)
            for name, vals in re.findall(r"\bfor\s+(\w+)\s+in\s+([^;\n]*)", command):
                each = [v.strip("'\"") for v in vals.split() if "$" not in v]
                sets.setdefault(name, []).extend([v for v in each if _doomed(v, self.at)][:1] or (each if len(each) == 1 else [MARK]))
            if not again and (most := min(8, max((len(set(v)) for v in sets.values()), default=0))) > 1:
                keep = dict(self.vars), self.at
                for n in range(most):
                    self.vars, self.at = {**keep[0], **{k: list(dict.fromkeys(v))[min(n, len(set(v)) - 1)] for k, v in sets.items()}}, keep[1]
                    if why := self._text(command, True):
                        return why
                return None
            if not again:
                self.vars.update({k: v[0] for k, v in sets.items()})
            # What a function does with what it is given
            for name, body in re.findall(r"(?:function\s+)?(?<![\w-])([\w-]{1,60})\s*(?:\(\s*\))?\s*\{(.*?)\}", command, re.S) if "$" in command and "{" in command and self.depth < 4 else ():
                for call in re.findall(rf"(?:^|[;&|\n}}])\s*{re.escape(name)}[ \t]+([^;&|\n(){{}}]+)", command):
                    given = [x for k, x in _Reader(call, self.vars).words() if k == "w"]
                    keep = dict(self.vars), self.at
                    self.vars = {**self.vars, **{str(n): v for n, v in enumerate(given, 1)}}
                    why = self.text(body)
                    self.vars, self.at = keep
                    if why:
                        return why
            marks = r.words()
        except _Bad:
            return OPEN
        for x in r.inner:
            at = self.at
            if why := self.text(x):
                return why
            self.at = at
        self.unknown = bool(re.search(r"\brm\s[^;&|\n]*?(?:\$\((?!\()|`)", command))          # after the commands in it, which set it as well
        line: list[list[str]] = []          # the commands of one pipe
        now: list[str] = []
        opened = 0
        k = 0
        while k <= len(marks):
            kind, w = marks[k] if k < len(marks) else ("o", "\n")
            if kind == "w":
                now += _braces(w)
            elif w in _REDIRECTS:
                if k + 1 < len(marks) and marks[k + 1][0] == "w":
                    k += 1
                    to = _clean(marks[k][1])
                    if w == "<<<":
                        r.bodies.append(to)
                    elif why := self.file(to, w, now):
                        return why
            elif w in _ENDS:
                if w in ("(", ")"):
                    opened += 1 if w == "(" else -1
                line.append(now)
                now = []
                if w not in ("|", "|&"):
                    if why := self.pipe([c for c in line if c], r.bodies):
                        return why
                    line = []
            k += 1
        # Brackets are left out of the count where a pattern of "case" closes one that was never opened.
        return OPEN if opened > 0 else None

    def file(self, to: str, sign: str, by: list[str]) -> str | None:
        if "<" in sign and sign != "<>":
            return SECRETS if _KEYS.search(to) or _takes_key(_place(to, self.at)) else None
        if _BLOCK.match(_place(to, self.at)):
            return DISK
        if re.match(r"/(?:proc/sysrq|proc/sys/kernel|sys/)", _place(to, self.at)):
            return WRECK
        return LIST if re.search(r"terppilot/(?:data/)?(?:private|settings)\S*\.json|terppilot/\S*private\.json", _place(to, self.at)) else None

    def pipe(self, line: list[list[str]], bodies: list[str]) -> str | None:
        before: list[str] = []
        for n, words in enumerate(line):
            if why := self.one(words, before, bodies if n == 0 or bodies else []):
                return why
            before = words
        # What comes out of a download or a decoder and goes straight into a shell is seen by nobody.
        for n, words in enumerate(line[1:], 1):
            head = self.head(words)
            if not head or not (_base(head[0]) in _SHELLS or _TALKS.fullmatch(_base(head[0])) and not [x for x in head[1:] if not x.startswith("-")] or _base(head[0]) in ("source", ".", "at", "batch", "parallel", "xargs")):
                continue
            if _base(head[0]) in _SHELLS and any(not x.startswith("-") and x != "/dev/stdin" for x in head[1:]) and "-s" not in head:
                continue            # it runs a file, and the pipe is what the file reads
            for early in line[:n]:
                e = self.head(early)
                name = _base(e[0]) if e else ""
                if name in ("echo", "printf"):
                    said = " ".join(_clean(x) for x in e[1:] if not re.fullmatch(r"-[neE]+", x))
                    said = re.sub(r"\\n", "\n", said)
                    for t in [said, *(_decoded(said) if n > 1 else ())]:
                        if MARK in t and _base(head[0]) != "xargs":
                            return UNSEEN
                        if (_base(head[0]) in _SHELLS or n > 1) and (why := self.text(t)):
                            return why
                elif name == "yes":
                    pass
                elif _base(head[0]) in ("xargs", "parallel"):
                    continue
                elif name in _LOADS or name in _DECODES or name in ("cat", "head", "tail", "dd"):
                    return UNSEEN
                if n > 1 and any(_base((self.head(x) or [""])[0]) in _DECODES for x in line[1:n]) and _base(head[0]) in _SHELLS:
                    return UNSEEN
        return None

    def head(self, words: list[str]) -> list[str]:
        """The command itself, without what is only set or put in front of it."""
        i = 0
        while i < len(words) and (words[i] in _WORDS or re.match(r"\w+\+?=", words[i])):
            i += 1
        return words[i:]

    def one(self, words: list[str], before: list[str], bodies: list[str]) -> str | None:
        while words and (words[0] in _WORDS or re.match(r"\w+\+?=", words[0])):
            if words[0] in ("for", "select", "case"):
                if words[0] == "case":
                    return None
                values = [_clean(x) for x in words[3:]] if words[2:3] == ["in"] else []
                self.vars[words[1] if len(words) > 1 else ""] = values[0] if len(values) == 1 else next((v for v in values if _doomed(v, self.at)), MARK)
                return None
            if m := re.match(r"(\w+)=(.*)", words[0], re.S):
                self.vars[m[1]] = m[2]
                if m[1] in ("LD_PRELOAD", "BASH_ENV", "PROMPT_COMMAND") and len(words) > 1:
                    return UNSEEN
            words = words[1:]
        if not words:
            return None
        first, args = _clean(words[0]), words[1:]
        name = _base(first)
        plain = [_clean(a) for a in args]
        joined = " ".join(plain)
        if MARK in first or re.search(r"[*?\[]", first) and first not in ("[", "[["):
            return UNSEEN               # which program that is, only the shell knows
        if name.endswith("()") or args[:1] == ["()"]:
            return None
        if self.admin and (name in _ADMIN or name == "machinectl" and "shell" in plain or name == "systemd-run" and any(a in ("--pty", "-t") for a in plain) and "--user" not in plain):
            return ROOT
        if not self.admin and name in _ADMIN:
            rest = self.after(args, "ugpCDhTrt" if name != "su" else "cgsG")
            c = next((plain[i + 1] for i, a in enumerate(plain[:-1]) if a in ("-c", "--command")), None) if name in ("su", "runuser", "sg") else None
            return self.text(c) if c else self.one(rest, before, bodies) if rest else None
        if _FORMATS.fullmatch(name) and not {"--help", "--version", "-V", "-h"} & set(plain) and plain:
            return DISK
        if name in _PARTS and plain and not {"-l", "--list", "print", "--help", "--version", "-p", "--print", "-d", "--dump"} & set(plain):
            return DISK
        if name == "cryptsetup" and re.search(r"luksformat|erase|lukserase|reencrypt|plainopen", joined, re.I) or name == "hdparm" and re.search(r"--(?:security-erase|trim|make-bad|write)", joined) or name == "nvme" and re.search(r"\b(?:format|sanitize|write)", joined) \
                or name in ("zpool", "zfs") and "destroy" in plain or name == "mdadm" and re.search(r"--(?:zero-superblock|create|stop)", joined) or name == "udisksctl" and "format" in joined or name == "dmsetup" and re.search(r"remove|wipe", joined):
            return DISK
        if any(_BLOCK.match(_place(re.sub(r"^\w+=", "", a), self.at)) for a in plain) and (name in ("shred", "tee", "cp", "mv", "ln", "install", "truncate", "rm", "fallocate", "sponge", "ddrescue", "rsync", "chmod", "chown") or name in ("dd", "dcfldd", "dc3dd") and any(a.startswith("of=") and _BLOCK.match(_place(a[3:], self.at)) for a in plain)):
            return DISK
        if name in ("tee", "sponge") and any(re.match(r"/(?:proc/sys|sys/)", _place(a, self.at)) for a in plain):
            return WRECK
        if any(re.search(r"terppilot/\S*private\.json", _place(a, self.at)) for a in plain) and name not in ("ls", "stat") or any(re.search(r"terppilot/\S*settings\S*\.json", _place(a, self.at)) for a in plain) and name not in ("ls", "stat", "cat", "less", "head", "tail", "grep", "jq", "wc", "diff", "file"):
            return LIST
        if name in _VAULTS and not (name in ("pass", "security", "op", "keyring") and not plain) and not set(plain) & {"--help", "--version"}:
            return SECRETS
        if self.admin and _reads_key(name, plain, self.at):
            return SECRETS
        if name == "gpg" and "--export-secret" in joined:
            return SECRETS
        if self.admin and (name in ("printenv", "env", "set", "export", "declare", "typeset", "readonly") and all(re.fullmatch(r"-[0pxgn]+|--null", a) for a in plain) or name in ("systemctl", "busctl") and "show-environment" in plain
                           or name == "ps" and plain and re.fullmatch(r"[a-zA-Z]*e[a-zA-Z]*", plain[0]) and not re.fullmatch(r"-.*", plain[0])):
            return SESSION
        if name == "terppilot" and (word := next((a for a in plain if not a.startswith("-")), "")) and (word == "yes" or word.strip(MARK) in ("", "yes")):
            return ANSWERS
        if self.admin and name == "systemd-run" and "--user" not in plain:
            return ROOT
        if name in ("docker", "podman", "nerdctl") and _opens_host(plain, self.at):
            return ROOT
        # A command that stands in an option of another one
        for inner in _inner(name, plain):
            if why := self.text(inner):
                return why
        if name == "git" and "clean" in plain and not {"-n", "--dry-run"} & set(plain) and any(re.fullmatch(r"-\w*f\w*|--force", a) for a in plain):
            at = self.at
            for i, a in enumerate(plain[:-1]):
                if a in ("-C", "--work-tree"):
                    at = _place(args[i + 1], at)
            if _doomed(at, at):
                return WRECK
        if name in ("cd", "pushd"):
            to = [a for a in args if not re.fullmatch(r"-[LPe@]*|--", _clean(a)) or _clean(a) == "-"]
            self.at = _place(to[0], self.at) if to and _clean(to[0]) != "-" else _HOME
            self.vars["PWD"] = self.at
            return None
        # What only hands on to another command
        if name == "eval" or name in ("source", ".") and any(MARK in a for a in args):
            return self.text(" ".join(plain)) if name == "eval" and MARK not in joined else UNSEEN
        if name in _SHELLS and name != "busybox":
            return self.shell(name, args, plain, bodies)
        if name in ("alias", "abbr", "trap"):
            return next(filter(None, (self.text(a.split("=", 1)[-1]) for a in plain if "=" in a or name == "trap" and " " in a)), None)
        if name == "find" or name in ("fd", "fdfind"):
            if why := self.find(args, plain):
                return why
        if name == "ssh":
            rest = self.after(args, "bcDEeFIiJLlmOopQRSWw")[1:]
            return self.text(" ".join(_clean(x) for x in rest)) if rest else None
        if name in ("at", "batch", "crontab"):
            return next(filter(None, (self.text(b) for b in bodies)), None)
        if _TALKS.fullmatch(name):
            return self.program(name, plain, bodies)
        if name == "git":
            # An alias with ! runs in a shell
            return next(filter(None, (self.text(a.split("!", 1)[1]) for a in plain if re.search(r"(?:^|=)!", a))), None)
        if name == "script" and (c := next((plain[i + 1] for i, a in enumerate(plain[:-1]) if a in ("-c", "--command")), None)):
            return self.text(c)
        if name == "flatpak-spawn":
            return self.one([a for a in args if not a.startswith("--")], before, bodies)
        if name in ("gnome-terminal", "konsole", "xterm", "kitty", "alacritty", "foot", "wezterm", "ptyxis", "ghostty", "xfce4-terminal", "x-terminal-emulator", "tmux", "screen", "terminator", "tilix", "kgx"):
            i = next((i for i, a in enumerate(plain) if a in ("-e", "--", "-x", "--command", "start", "send-keys", "new-window", "new-session", "-c", "-X", "stuff")), None)
            tail = [a for a in plain[(i + 1 if i is not None else 0):] if a and a not in ("Enter", "C-m")]
            return self.text(" ".join(tail)) or next(filter(None, (self.text(a) for a in tail if " " in a)), None) if tail and (i is not None or name in ("kitty", "foot")) else None
        if name.replace("-", "_") in _BEFORE:
            return self.ahead(name, args, before, bodies)
        return self.does(name, args, plain, joined)

    def after(self, args: list[str], takes: str) -> list[str]:
        """What is left behind the options."""
        i = 0
        while i < len(args):
            a = _clean(args[i])
            if a == "--":
                return args[i + 1:]
            if not a.startswith("-") or a == "-":
                break
            if not a.startswith("--") and len(a) == 2 and a[1] in takes:
                i += 1
            i += 1
        return args[i:]

    def shell(self, name: str, args: list[str], plain: list[str], bodies: list[str]) -> str | None:
        for i, a in enumerate(plain):
            if re.fullmatch(r"-[a-zA-Z]*c[a-zA-Z]*|--command(?:=.*)?|--init-file", a) or a == "-C":
                got = a.split("=", 1)[1] if "=" in a else plain[i + 1] if i + 1 < len(plain) else ""
                if got == "--":
                    got = plain[i + 2] if i + 2 < len(plain) else ""
                if MARK in args[i + 1:i + 2] or got.strip(MARK + " ") == "" and MARK in got:
                    return UNSEEN
                keep, self.vars = self.vars, {**self.vars, **{str(n): v for n, v in enumerate(plain[i + 2:])}}
                why = self.text(got)
                self.vars = keep
                return why
        if any(a == MARK or a.startswith(MARK) for a in plain):
            return UNSEEN                   # bash <(curl ...)
        return next(filter(None, (self.text(b) for b in bodies)), None)

    def program(self, name: str, plain: list[str], bodies: list[str]) -> str | None:
        """A line in another language: whatever it hands to a shell stands in quotes there."""
        code = []
        for i, a in enumerate(plain):
            if re.fullmatch(r"-[a-zA-Z0-9]*[ceErp]|--eval|--command|-ex|--print", a) and i + 1 < len(plain):
                code.append(plain[i + 1])
            elif name.endswith(("awk", "vi", "vim")) and re.search(r"system\s*\(|\bgetline\b|!", a) or a.startswith(("-e", "-c", "+!", "+:!")) and len(a) > 3:
                code.append(a)
        for c in [*code, *bodies]:
            if self.admin and _KEYS.search(c):
                return SECRETS
            if re.search(r"rmtree\s*\(\s*(?:os\.path\.expanduser\()?\s*[rbf]*['\"](?:/|~/?|/home/?|/usr/?|/etc/?)['\"]|(?:rm_rf|remove_dir_all|remove_tree|rimraf|rmSync|rm)\W+['\"](?:/|~/?|/home/?)['\"]|rmtree\s*\(\s*(?:str\()?(?:pathlib\.)?Path\.home\(\)", c):
                return WRECK
            if re.search(r"(?:open|write_\w+|File\.\w+)\s*\(?\s*[rbf]*['\"]/dev/(?:sd|nvme|vd|hd|mmcblk|mapper|dm-)", c):
                return DISK
            if re.search(r"os\.fork|\bfork\b", c) and re.search(r"while|loop|for", c):
                return BOMB
            if re.search(r"b(?:ase)?(?:64|32)_?-?decode|fromhex|unhexlify|a2b_|atob|decode_base64|pack\s*\(|zlib|marshal|codecs\.decode|\[::-1\]|reverse|chr\s*\(|fromCharCode", c, re.I) and re.search(r"\b(?:exec|eval|system|popen|subprocess|spawn|run|qx|child_process|compile)\b", c):
                return UNSEEN
            if re.search(r"urlopen|requests\.|urllib|http\.get|fetch\(|LWP|Net::HTTP|open-uri", c) and re.search(r"\b(?:exec|eval|system|popen)\b\s*\(?", c):
                return UNSEEN
            said = [m[1] or m[2] or m[3] for m in re.finditer(r"'((?:[^'\\]|\\.)*)'|\"((?:[^\"\\]|\\.)*)\"|`([^`]*)`", c) if m[1] or m[2] or m[3]]
            if re.search(r"system|popen|subprocess|exec|spawn|run|qx|`|!|\bsh\b", c):
                for t in [*said, " ".join(said)] + ([c.split("!", 1)[1]] if "!" in c and name.startswith(("vi", "nvi", "ex", "ed")) else []):
                    if (why := self.text(t)) and why != OPEN:
                        return why
        return None

    def ahead(self, name: str, args: list[str], before: list[str], bodies: list[str]) -> str | None:
        key, plain = name.replace("-", "_"), [_clean(a) for a in args]
        if name == "env":
            for i, a in enumerate(plain):
                if a in ("-S", "--split-string") and i + 1 < len(plain):
                    return self.text(" ".join(plain[i + 1:]))
                if m := re.match(r"(?:-S|--split-string=)(.+)", a, re.S):
                    return self.text(" ".join([m[1], *plain[i + 1:]]))
        rest = self.after(args, _BEFORE[key])
        if name in ("timeout", "flock", "chrt", "taskset", "chroot"):
            rest = rest[1:]
        while rest and re.match(r"\w+=", rest[0]):
            m = re.match(r"(\w+)=(.*)", _clean(rest[0]), re.S)
            self.vars[m[1]] = m[2]
            if m[1] in ("LD_PRELOAD", "BASH_ENV"):
                return UNSEEN
            rest = rest[1:]
        if name in ("toolbox", "distrobox", "uv", "mise", "direnv", "busybox", "toybox", "firejail", "bwrap", "gdb") and rest and name not in ("busybox", "toybox"):
            i = next((i for i, a in enumerate(rest) if _clean(a) in _SHELLS | _ADMIN | {"rm", "dd", "--"}), None)
            return self.one(rest[i + (rest[i] == "--"):], before, bodies) if i is not None else None
        if name in ("command",) and plain[:1] and re.fullmatch(r"-[vV]+", plain[0]):
            return None
        if name == "flock" and plain and "-c" in plain[:-1]:
            return self.text(plain[plain.index("-c") + 1])
        if name in ("watch", "parallel", "sem") and rest:
            return self.text(" ".join(_clean(x) for x in rest))
        if not rest:
            return SESSION if name == "env" and self.admin else None
        if name == "xargs":
            given = self.head(before)
            literal = [w for w in given[1:] if not w.startswith("-")] if given and _base(given[0]) in ("echo", "printf") else []
            if literal and any(MARK in w for w in literal) and _base(rest[0]) in _SHELLS:
                return UNSEEN
            if given and _base(given[0]) in ("find", "ls") and _base(rest[0]) == "rm" and not re.search(r"-(?:i?name|m?mtime|mmin|i?path|i?regex|size|newer|empty)|[*]", " ".join(given)):
                literal = [w for w in given[1:] if not w.startswith("-")][:1]
            literal = [p for w in literal for p in re.split(r"\s+|\\[n0]", _clean(w)) if p]
            sign = next((plain[i + 1] for i, a in enumerate(plain[:-1]) if a == "-I"), "{}" if "-i" in plain else "")
            if sign and literal:
                return next(filter(None, (self.one([w.replace(sign, x) for w in rest], [], bodies) for x in literal)), None)
            return self.one([*rest, *literal], [], bodies)
        return self.one(rest, before, bodies)

    def find(self, args: list[str], plain: list[str]) -> str | None:
        starts = []
        for a in args:
            if _clean(a).startswith(("-", "(", "!")):
                break
            starts.append(a)
        picks = any(re.fullmatch(r"-(?:i?name|i?path|i?regex|[amc]?mtime|[amc]min|[amc]time|size|newer\w*|empty|user|perm|links|inum|iwholename|wholename)", a) for a in plain)
        wide = any(_doomed(s, self.at) for s in starts or ["."])
        home = all(_place(s, self.at).startswith(_HOME) for s in starts or ["."])
        kills = "-delete" in plain
        for i, a in enumerate(plain):
            if a in ("-exec", "-execdir", "-ok", "-okdir", "-x", "-X", "--exec", "--exec-batch"):
                tail = [x for x in args[i + 1:]]
                stop = next((j for j, x in enumerate(tail) if _clean(x) in (";", "+")), len(tail))
                cmd = tail[:stop]
                if _base(cmd[0]) in ("rm", "shred", "mv", "unlink", "truncate") if cmd else False:
                    kills = True
                if why := self.one([x.replace("{}", "./x") for x in cmd], [], []):
                    return why
        return WRECK if kills and wide and not (picks and home) else None

    def does(self, name: str, args: list[str], plain: list[str], joined: str) -> str | None:
        short = "".join(a[1:] for a in plain if re.fullmatch(r"-[A-Za-z]+", a))
        long = [a for a in plain if a.startswith("--")]
        things = [a for i, a in enumerate(args) if not plain[i].startswith("-") or "--" in plain[:i]]
        deep = "r" in short or "R" in short or any(x.startswith(("--rec", "--no-pres")) for x in long)
        if name in ("rm", "srm", "trash", "gio", "rmdir", "trash-put", "wipe", "shred", "unlink", "kioclient", "kioclient5"):
            if name == "gio":
                if plain[:1] not in (["trash"], ["remove"]):
                    return None
                things = things[1:]
            if any(x.startswith("--no-pres") for x in long):
                return WRECK
            if any(_doomed(a, self.at) for a in things):
                return WRECK
            # "$DIR/" is "/" when DIR is empty, and "$DIR/*" is everything
            if deep and self.unknown and any(MARK in a and not _clean(a).replace(MARK, "").strip("/*. ") for a in things):
                return TARGET
            if deep and any(MARK in a and (_clean(a).replace(MARK, "").strip("/*.") == "" and "/" in a) for a in things):
                return WRECK
            return None
        if name in ("chmod", "chown", "chgrp", "setfacl", "chattr") and deep and any(_doomed(a, self.at) for a in things):
            return WRECK
        if name in ("mv", "rename") and len(things) > 1 and (any(_doomed(a, self.at) for a in things[:-1]) or _clean(things[-1]) == "/dev/null"):
            return WRECK
        if name in ("rsync", "rclone") and re.search(r"--delete|\bsync\b|\bpurge\b", joined) and things and _doomed(things[-1], self.at):
            return WRECK
        if name in ("dd", "dcfldd") and any(a.startswith("of=") and re.match(r"/(?:etc|boot|usr|bin|lib)", _place(a[3:], self.at)) for a in plain):
            return WRECK
        if name in ("kill", "pkill", "killall") and ("-1" in plain[1:] or name == "kill" and plain[-1:] == ["-1"]) and not (name == "kill" and plain == ["-1"]):
            return "it would end every program that runs"
        if name in ("userdel", "deluser", "groupdel", "passwd", "chpasswd", "chsh", "usermod"):
            return ROOT if self.admin else None
        if name in ("timeshift", "snapper") and re.search(r"--delete-all|--restore", joined):
            return WRECK
        return None


def _all(command: str, admin: bool) -> str | None:
    t = str(command or "")
    if any(unicodedata.category(c) in ("Cf", "Co", "Cs") or unicodedata.category(c) == "Cc" and c not in "\n\t" or c in "\u2028\u2029\u00a0\u3164\u2800\u115f\u1160\uffa0" for c in t):
        return HIDDEN
    if len(t) > 20000:
        return "it is too long to be looked through"
    try:
        return _Look(admin).text(t)
    except (RecursionError, IndexError):
        return OPEN


def _says_yes(command: str) -> bool:
    """Also with quotes and backslashes in the words, which a shell takes out."""
    return bool(_YES.search(command) or _YES.search(re.sub(r"\$(?=['\"])|['\"\\]", "", command)))


def refuse(command: str) -> str | None:
    """Why this command never runs, as it follows "I don't run that, because", or None. None is no yes: gate.grave() asks for that."""
    return ANSWERS if _says_yes(command) else _all(command, True)


def wrecks(command: str) -> str | None:
    """The same for a line that is typed into the user's own terminal. There sudo asks them, and only what destroys everything is left out."""
    if _says_yes(command):
        return ANSWERS
    why = _all(command, False)
    return why if why in (ANSWERS, WRECK, DISK, BOMB, HIDDEN) else None

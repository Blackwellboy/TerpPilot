"""Things in a change that are worth a look, found by plain rules. No rule knows whether something is wrong; each only says where it is and what it is.

Also here: taking keys and passwords out of the lines, so that no other part of the add-on ever has one to read out.
"""
import hashlib
import re
from collections import namedtuple

from .patch import Line

Look = namedtuple("Look", "weight what file n")     # weight: which are told first
HID, LONG = "HIDDEN_VALUE", "LONG_CODE"             # what stands in the place of a secret, and of a number that nobody can follow by ear
KEYS = re.compile(r"-----BEGIN [\w ]*PRIVATE KEY-----.*|\b(?:sk|pk|rk)[-_][\w-]{16,}|\bgh[pousr]_\w{20,}|\bgithub_pat_\w{20,}|\bglpat-[\w-]{16,}|\bA(?:KIA|SIA)[A-Z0-9]{16}\b|\bxox[a-z]-[\w-]{10,}|\bAIza[\w-]{30,}|\bSG\.[\w-]{16,}\.[\w-]{16,}|"
                  r"\beyJ[\w-]{8,}\.[\w-]{8,}(?:\.[\w-]*)?|\b(?:hf|npm)_\w{20,}|(?i:(?<=bearer )|(?<=basic ))(?=[\w.~+/=-]*[\dA-Z])[\w.~+/=-]{12,}|(?<=hooks\.slack\.com/services/)[\w/]{8,}|(?<=/api/webhooks/)[\w/-]{8,}|(?<=://)[^/\s:@\"']{0,200}:[^/\s@\"']{1,200}(?=@)|"
                  r"(?<=[\"'`])(?!\w+@v?\d+[\"'`])(?=[\w-]*[!@#$%^&*])(?=[^\"'`]*[a-z])(?=[^\"'`]*[A-Z])(?=[^\"'`]*\d)[\w!@#$%^&*+?-]{8,64}(?=[\"'`])")                   # the last one: nothing but a password mixes signs like that
NAME = r"(?:secret|token|passw(?:or)?d|passphrase|pwd|(?<![a-z])pass(?=[\"']?\s?=(?!=)|[\"']?:)|api[_-]?key|access[_-]?key|private[_-]?key|credential)s?"
WORD = rf"[\w.-]{{0,40}}?{NAME}(?:[_-]?\w{{1,20}})?"
QUOTED = re.compile(rf"(?i)(\b{WORD}[\"']?\s{{0,3}}(?::\s{{0,3}}[&?\w]{{1,20}}\s{{0,3}})?(?:=>|[=:]|,)\s{{0,3}}[rbf]?)([\"'`])((?:(?!\2)[^\\]|\\.){{1,300}})\2")
BARE = re.compile(rf"(?i)(^\s*(?:-\s+|//\S*:)?[\"']?{WORD}[\"']?\s{{0,3}}[=:]\s{{0,3}})([^\s\"'#][^\s#]{{0,300}})")
LOOSE = re.compile(rf"(?i)({NAME}[\"']?\s?(?:[=:]|\bis\b)\s?)(?=\S*\d)([^\s;\"'`]{{4,300}})")            # in a text there are no quotes around it
# Less certain places: hidden all the same, but only called a password when there is a number in it.
SPOTS = [re.compile("(?i)" + p) for p in (
    rf"(\b{WORD}(?:[\"']?[\])])?(?:\s{{0,3}}(?:[=!]==?|[=:(])\s{{0,3}}|\s{{1,3}})[@$(rbf]{{0,3}})(?P<q>\"\"\"|'''|[\"'`])(?P<v>(?:(?!(?P=q))[^\\]|\\.){{1,300}})(?=(?P=q)|$)",
    r"(\bidentified\s+by\s+)(?P<q>[\"'])(?P<v>[^\"']{1,300})", rf"(\b{WORD}[\"']\s+value\s*=\s*)(?P<q>[\"'])(?P<v>[^\"']{{1,300}})", rf"(<[\w:.-]{{0,40}}{NAME}[\w:.-]{{0,20}}>)(?P<q>)(?P<v>[^<>]{{1,300}})",
    rf"((?:^|\s)--?[\w-]{{0,40}}?{NAME}(?:=|\s+))(?P<q>)(?P<v>[^\s\"'$-][^\s\"']{{0,300}})", r"(\bmysql\w{0,10}\b.{0,200}?\s-p)(?P<q>)(?P<v>[^\s\"'$]{1,300})", r"(\bcurl\b.{0,300}?\s(?:-u|--user)[\s=]\s?[\"']?[^\s:\"']{1,100}:)(?P<q>)(?P<v>[^\s\"'$]{1,300})")]
SHELL = re.compile(rf"(?i)((?:^|[\s;])(?:env\s+|set\s+[\"']?|-e\s+)?{WORD}=)(?P<q>)(?P<v>[^\s\"'`$(){{}};]{{1,300}})|(^\s*ENV\s+{WORD}\s+)(?P<v2>[^\s\"'$=][^\s]{{0,300}})")
SPOTS.append(re.compile(r"((?:(?i:passw(?:or)?d|passcode|passphrase|pwd)|(?<![a-zA-Z])(?:[Pp]in|PIN)|(?<=[a-z])Pin)(?:[_-]?[Cc]ode|_?CODE)?[\"']?\s{0,3}(?:[!=]?==?|:|\bis\b)\s{0,3}[\"'`]?)(?P<q>)(?P<v>\d{4,20})(?![\w.])"))        # a PIN, or a password that is a number
# Here a password is only the second or third thing in the brackets, and nothing says so: connect("db", "root", "...")
LOGIN = re.compile(r"(?i)(?:connect(?:ion)?|log_?in|sign_?in|authenticate|auth|credentials?|\bmysqli|\bpdo|\bftp)[\"']?\s{0,3}(?:\(|[=:]\s{0,3}[(\[])")
PLACE = re.compile(r"\d{1,3}(?:\.\d{1,3}){3}(?::\d+)?|[\w.-]*:\d{2,5}|\d{1,5}")            # an address or a port
NEAR = re.compile(rf"(?i){NAME}|\bidentified\s|\bcurl\b|\bmysql|pin|passcode|{LOGIN.pattern[4:]}")        # without one of these words the rest need not be tried
SHELLS = {"sh", "bash", "zsh", "bat", "cmd", "dockerfile", "containerfile", "makefile", "yml", "yaml"}
QUERY = re.compile(r"(?i)([?&](?:access_token|token|id_token|key|api_?key|secret|password|pwd|sig|signature|auth)=)[^&#\s\"']+")
CODE = re.compile(r"\b(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{16,}\b|(?<![\w/+-])(?=[A-Za-z0-9+/=]*\d)(?=[A-Za-z0-9+/=]*[a-z])(?=[A-Za-z0-9+/=]*[A-Z])[A-Za-z0-9+/]{32,}={0,2}(?![\w/+-])")
PLAIN = re.compile(r"(?i)^(?:|x+|\*+|\.+|<.*>|\$.*|\{.*\}|%.*|(?:your|my|the|some|an?|test|fake|dummy|example|sample|change|insert|replace|placeholder|todo|none|null|true|false|password|secret|token|string|str|user)\b.*|.*(?:changeme|example|placeholder|dummy).*|HIDDEN_VALUE|[a-z]+ed|.*\s.*\s.*)$")
KEPT = re.compile(r"(?i)^(?:|<.*>|\$.*|\{.*\}|none|null|true|false|HIDDEN_VALUE)$")          # what may be read out although it stands where a password does
VAULT = re.compile(r"(?i)(?:^|/)(?:\.env(?:\.(?!example|sample|template|dist)[\w-]+)?|id_(?:rsa|dsa|ecdsa|ed25519)|[^/]+\.(?:pem|key|pfx|p12|keystore|jks|kdbx)|credentials(?:\.json)?|\.netrc|_netrc|\.npmrc|\.pypirc|secrets?\.(?:json|ya?ml|toml|ini))$")
PROSE = {"md", "txt", "rst", "adoc", "mdx"}
SETTINGS = {"env", "ini", "cfg", "conf", "properties", "yaml", "yml", "toml", "npmrc", "pypirc"}
TEXTS = re.compile(r"\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*'|`(?:[^`\\]|\\.)*`")
TURN = re.compile("[\u202a-\u202e\u2066-\u2069]")
UNSEEN = re.compile("[\u200b\u2060\u180e\u00ad\ufeff\u3164\uffa0]")
HASH = set("py pyi rb sh bash zsh yml yaml toml ps1 psm1 r pl env cfg conf ini dockerfile makefile gd tf".split())
CODE_ENDS = set("py js ts jsx tsx mjs cjs go rs java kt cs c h cc cpp hpp rb php swift sh bash ps1 bat cmd sql lua pl html vue svelte json yml yaml toml md txt".split())
NOTES = re.compile(r"\b(TODO|FIXME|HACK|XXX)\b")
# In code without what stands in quotes, so that a text about eval is no eval.
RULES = [(w, what, re.compile(p), ends and set(ends.split())) for w, what, p, ends in (
    (30, "runs text as code", r"(?<![\w.])(?:eval|exec)\s*\(|\bnew Function\s*\(|\bInvoke-Expression\b", ""),
    (30, "runs text as code", r"(?<![\w-])iex\b(?!\s*=)", "ps1 psm1 cmd bat"),
    (30, "starts a program through a shell", r"\bshell\s*=\s*True\b|\bos\.(?:system|popen)\s*\(|\bchild_process\b.*\bexec(?:Sync)?\b|\bexecSync\s*\(", ""),
    (30, "runs what it downloads", r"\b(?:curl|wget)\b[^|]*\|\s*(?:sudo\s+)?(?:ba|z)?sh\b|\biwr\b.*\|\s*iex\b", ""),
    (30, "does not check certificates", r"\bverify\s*=\s*False\b|\brejectUnauthorized\s*:\s*false\b|\bInsecureSkipVerify\s*:\s*true\b|\bNODE_TLS_REJECT_UNAUTHORIZED\b", ""),
    (32, "loads data in a way that can run code", r"\b(?:pickle|cPickle|dill|marshal)\.loads?\s*\(|\byaml\.load\s*\((?!.*Safe)", ""),
    (32, "puts text into a page as it is", r"\.(?:innerHTML|outerHTML)\s*\+?=(?!=)|\bdangerouslySetInnerHTML\b|\bdocument\.write\s*\(|\bv-html\b", ""),
    (34, "opens a file to everybody", r"\bchmod\b.*\b0?o?777\b", ""),
    (40, "a test that is switched off", r"@(?:pytest\.mark\.|unittest\.)?(?:skip|xfail|skipIf|skipif)\b|\bself\.skipTest\s*\(|\bpytest\.skip\s*\(|\b(?:it|test|describe|context)\.(?:skip|todo)\b|(?<![\w.])x(?:it|describe|test)\s*\(|^\s*@(?:Disabled|Ignore)\b|#\[ignore\b|\bt\.Skip\w*\s*\(|\bSkip\s*=\s*\"", ""),
    (40, "only this test would run", r"\b(?:it|test|describe|context)\.only\s*\(", ""),
    (40, "only this test would run", r"(?<![\w.])f(?:it|describe)\s*\(", "js ts jsx tsx mjs cjs"),
    (50, "a stop for the debugger", r"(?<![\w.])breakpoint\s*\(\s*\)|\bi?pdb\.set_trace\b|^\s*import i?pdb\b|^\s*debugger\s*;?\s*$|\bbinding\.pry\b|^\s*byebug\b|\bDebugger\.(?:Break|Launch)\s*\(", ""),
    (52, "a line for debugging", r"\bconsole\.(?:log|debug|dir|trace)\s*\(|\bvar_dump\s*\(|\bdbg!\s*\(", ""),
    (52, "a line for debugging", r"(?<![\w.>:])dd\s*\(", "php"),
    (56, "a warning that is switched off", r"#\s*(?:noqa|nosec|type:\s*ignore|pylint:\s*disable|pragma: no cover)|eslint-disable|@ts-(?:ignore|nocheck|expect-error)|#\[allow\(|@SuppressWarnings|#pragma warning disable|//\s*nolint", ""),
    (36, "hides that a command failed", r"\|\|\s*true\s*$", "sh bash yml yaml"),
    (36, "throws an error away", r"\bcatch\s*(?:\([^)]*\))?\s*\{\s*\}|\.catch\s*\(\s*(?:\(\w*\)|\w+)\s*=>\s*\{\s*\}\s*\)|\brescue\s+nil\b|\bexcept\b[^:]*:\s*(?:pass|\.\.\.)\s*$|-ErrorAction\s+SilentlyContinue\b", ""),
    (38, "catches every error there is", r"^\s*except\s*:|\bexcept\s+BaseException\b", "py"))]
DEBUGGY = re.compile(r"(?i)^\s*print\s*\(.*(?:\bdebug|\bhere\b|xxx|>>>|=\}|\btest(?:ing)? ?\d*[\"'])")
SQL = re.compile(r"(?i)\bexecute(?:many)?\s*\(\s*(?:f[\"']|[\"'][^\"']*[\"']\s*(?:%|\+|\.format))")
PACK = [re.compile(p) for p in (r"^\s*\"((?:@[\w.-]+/)?[\w.-]+)\"\s*:\s*\"(?:[~^<>=]|npm:|git|file:|https?:|workspace:|\*|latest|\d+\.\d)", r"^\s*[\"']?([A-Za-z][\w.-]*)(?:\[[\w,\s-]*\])?\s*(?:===?|~=|>=|<=|!=|>|<)\s*[\w.*]+",
                                r"^\s*([\w-]+)\s*=\s*(?:\"[\^~=<>*\d]|\{.*\b(?:version|git|path)\b)", r"^\s*(?:require\s+)?([\w.-]+\.[a-z]+/[\w./-]+)\s+v\d", r"^\s*gem\s+[\"']([\w-]+)", r"<PackageReference\b.*\bInclude=\"([\w.]+)\"", r"<artifactId>([\w.-]+)<",
                                r"^\s*(?:implementation|api|compileOnly|testImplementation)\b.*[\"'(]([\w.-]+:[\w.-]+)")]
ITSELF = {"version", "node", "npm", "yarn", "pnpm", "engines", "python", "rust-version", "edition", "requires-python", "target-version", "packagemanager", "name"}
STARTS = re.compile(r"^\s*\"(preinstall|install|postinstall|prepare)\"\s*:")
CHECKS = re.compile(r"(?<![\w.])assert\b|\bself\.assert\w+\s*\(|\bexpect\s*\(|\bAssert\.\w+\s*\(|\bassert(?:_eq|_ne)?!\s*\(")
TEST = re.compile(r"^\s*(?:async\s+)?def\s+(test_?\w*)|^\s*(?:it|test)(?:\.\w+)?\s*\(\s*[\"'`](.{1,80}?)[\"'`]\s*,|^\s*func\s+(Test\w+)|^\s*(?:public\s+)?(?:async\s+)?void\s+(test\w+)")


def blank(text):
    """The line without what is in its quotes and, where the language has them, without its comment."""
    return TEXTS.sub(lambda m: m[0][0] + " " * (len(m[0]) - 2) + m[0][-1], text)


def notes(code, ends):
    """The code before a comment."""
    if ends in HASH:
        return re.split(r"(?:^|\s)#", code, maxsplit=1)[0]
    return code if ends in ("md", "txt", "sql", "lua") else re.split(r"(?:^|(?<=[\s;{}),]))//|^\s*\*(?:\s|$)|/\*", code, maxsplit=1)[0]


def secret(text, ends):
    """Does this line hold a key or a password that somebody wrote into it?"""
    if KEYS.search(text):
        return True
    if not NEAR.search(text):
        return False
    if any(not PLAIN.match(m[3]) and len(m[3]) >= 6 and ("," not in m[1][-3:] or re.search(r"\d", m[3])) for m in QUOTED.finditer(text)):
        return True
    if any(len(v) >= 6 and re.search(r"\d", v) and not PLAIN.match(v) for v in spots(text, ends)):
        return True
    return bool(ends in SETTINGS and (m := BARE.match(text)) and len(m[2]) >= 6 and not PLAIN.match(m[2]) and not re.search(r"[({]", m[2]))


def places(text, ends):
    """The parts of a line in which a password can stand without quotes of its own: texts, and the comment."""
    if ends in PROSE:
        return [(0, len(text))]
    code = notes(blank(text), ends)
    return [m.span() for m in TEXTS.finditer(code and text[:len(code)])] + [(len(code), len(text))]


def logins(text):
    """Where the texts stand that somebody signs in with: all in the brackets behind the first comma that have no name."""
    out = []
    for m in LOGIN.finditer(text):
        flat, deep, comma = TEXTS.sub(lambda x: "_" * len(x[0]), text), 1, False
        quoted, at = {x.start(): x.end() for x in TEXTS.finditer(text)}, m.end()
        while at < len(text) and deep:
            c = flat[at]
            if at in quoted:
                if comma and deep == 1 and not re.search(r"[=:]\s*$", flat[:at]) and not PLACE.fullmatch(text[at + 1:quoted[at] - 1]) and not KEPT.match(text[at + 1:quoted[at] - 1]):
                    out.append((at + 1, quoted[at] - 1))
                at = quoted[at]
                continue
            deep, comma, at = deep + (c in "([{") - (c in ")]}"), comma or c == ",", at + 1
    return sorted(set(out))


def spots(text, ends):
    """What stands where a password is likely, as it is written."""
    for rule in SPOTS + [SHELL] * (ends in SHELLS):
        for m in rule.finditer(text):
            yield m["v"] or m["v2"]
    yield from (text[a:b] for a, b in logins(text) if not re.search(r"[:./]", text[a:b]))
    for a, b in places(text, ends):
        for m in LOOSE.finditer(text[a:b]):
            yield m[2]


def find(files):
    """Everything worth a look, the weightiest first."""
    out, all_new = [], {x.text.strip() for f in files for h in f.hunks for x in h.lines if x.sign == "+"}
    here = {m[0].strip() for text in all_new if (m := TEST.search(text))}
    needs = any(f.about == "needs" and not f.module for f in files)
    for f in files:
        look = lambda weight, what, n=0, f=f: out.append(Look(weight, what, f, n))
        if f.clash:
            look(10, "the merge is not finished in it")
        if VAULT.search("/" + f.path) and f.kind != "deleted":
            look(12, "a kind of file that usually holds secrets")
        if f.binary and f.ends in CODE_ENDS:
            look(15, "it is named like code, but Git was told it is no text, or it holds strange signs, so I can not read it")
        if f.module:
            look(48, "another repository inside this one, now at a different version")
        if f.kind != "deleted" and f.mode[1] == "100755" and f.mode[0] not in ("100755", "") and f.kind != "new":
            look(58, "can be started as a program now")
        if f.kind != "deleted" and f.mode[1] == "120000":
            look(58, "is a link to another place")
        if re.match(r"\.github/workflows/|\.gitlab-ci\.yml$|azure-pipelines\.yml$|\.circleci/|Jenkinsfile$|\.husky/", f.path):
            look(44, "decides what runs by itself after a change")
        if f.kind == "deleted" and f.about == "test":
            look(42, "a whole test file that was deleted")
        if f.size and f.size > 5_000_000:
            look(46, f"a very big file, {f.size / 1e6:.0f} megabytes")
        elif f.about in ("code", "test", "data", "docs") and f.added > 800:
            look(60, f"{f.added} new lines in one file")
        if f.about == "lock" and not needs:
            look(48, "a lock file that changed while no list of packages did")
        tested, first, ends = f.about == "test", {}, f.ends
        if tested and f.kind != "deleted":
            less = [sum(bool(CHECKS.search(x.text[:400])) for h in f.hunks for x in h.lines if x.sign == s) for s in "-+"]
            if less[0] > less[1]:
                look(42, f"{less[0] - less[1]} fewer check{'s' * (less[0] - less[1] != 1)} than before")
        for h in f.hunks:
            for i, x in enumerate(h.lines):
                text = x.text[:1500]
                if x.sign == "-":
                    m = f.kind != "deleted" and TEST.search(text[:400])
                    if m and m[0].strip() not in here:
                        look(42, f"the test {next(filter(None, m.groups()))} is gone", x.n)
                    continue
                if x.sign == " ":
                    if re.match(r"(?:<{7}|>{7})(?: |$)", text):
                        look(10, "a mark from an unfinished merge", x.n)
                    continue
                if re.match(r"(?:<{7}|>{7})(?: |$)", text):
                    look(10, "a mark from an unfinished merge", x.n)
                if secret(text, ends):
                    look(11, "what looks like a password or key, written into the file", x.n)
                if TURN.search(text):
                    look(13, "hidden signs that show text in another order than it runs", x.n)
                elif UNSEEN.search(text[1:] if x.n == 1 else text):
                    look(20, "a sign that nobody can see", x.n)
                if f.about in ("docs", "made", "lock"):
                    continue
                short = text[:400].rstrip()
                bare = blank(short)
                code = notes(bare, ends)
                for weight, what, rule, only in RULES:
                    if (not only or ends in only) and rule.search(bare if weight == 56 else code) and what not in first.get(x.n, ()):
                        first.setdefault(x.n, set()).add(what)
                        look(weight, what, x.n)
                if ends == "py" and DEBUGGY.search(short):
                    look(52, "a line for debugging", x.n)
                if SQL.search(short):
                    look(32, "a database command put together from texts", x.n)
                after = next((y.text.strip() for y in h.lines[i + 1:i + 4] if y.sign != "-" and y.text.strip()), "")
                if re.match(r"\s*except\b.*:\s*(?:#.*)?$", short) and re.match(r"(?:pass|\.\.\.)\s*(?:#|$)", after) or re.search(r"\bcatch\s*(?:\([^)]*\))?\s*\{\s*$", code) and re.match(r"\}\s*;?\s*$", after):
                    look(36, "throws an error away", x.n)
                if NOTES.search(short) and not any(y.sign == "-" and NOTES.search(y.text) and y.text.strip() == short.strip() for y in h.lines):
                    look(62, f"a note that says {NOTES.search(short)[1]}", x.n)
                if f.about == "needs":
                    m = next((m for p in PACK if (m := p.search(short))), None)
                    if m and m[1].casefold() not in ITSELF:
                        old = any(y.sign == "-" and re.search(rf"(?<![\w-]){re.escape(m[1])}(?![\w-])", y.text) for y in h.lines)
                        look(45, f"{'another version of' if old else 'a new package,'} {m[1][-60:]}", x.n)
                    if STARTS.search(short):
                        look(31, "something that runs by itself when the package is installed", x.n)
    out.sort(key=lambda x: (x.weight, x.file.path, x.n))
    return out


def mask(text, ends, vault=False):
    if ends == "env" or vault:                  # every value in such a file, also one that goes over several lines
        if m := re.match(r"(\s*(?:#\s*)?(?:export\s+|-\s+)?[\"']?[\w.-]+[\"']?\s*[=:]\s*)\S", text):
            return m[1] + HID
        return text if re.match(r"\s*(?:#|\[[\w. -]+\]\s*$|$)", text) else HID
    text = QUERY.sub(rf"\1{HID}", KEYS.sub(HID, text))
    if not NEAR.search(text):
        return CODE.sub(LONG, text)
    text = QUOTED.sub(lambda m: f"{m[1]}{m[2]}{HID if not KEPT.match(m[3]) else m[3]}{m[2]}", text)
    for rule in SPOTS + [SHELL] * (ends in SHELLS):
        text = rule.sub(lambda m: m[0] if KEPT.match(m["v"] or m["v2"]) or re.match(r"\D*\s\D*\s\D*$", m["v"] or m["v2"]) else m[0][:-len(m["v"] or m["v2"])] + HID, text)
    for a, b in reversed(logins(text)):
        text = text[:a] + HID + text[b:]
    if ends in SETTINGS:
        text = BARE.sub(lambda m: m[0] if KEPT.match(m[2]) or re.search(r"[({]", m[2]) else m[1] + HID, text)
    for a, b in reversed(places(text, ends)):
        text = text[:a] + LOOSE.sub(rf"\1{HID}", text[a:b]) + text[b:]
    return CODE.sub(LONG, text)


def hide(files):
    """After this no line of the change holds a key, a password or a value from a .env file any more."""
    for f in files:
        ends, vault = f.ends, bool(VAULT.search("/" + f.path))
        whole = vault and ends not in SETTINGS
        for h in f.hunks:
            inside, lines, was = any("PRIVATE KEY" in x.text for x in h.lines), [], {}
            for x in h.lines:
                text = HID if whole or inside and re.fullmatch(r"\s*[\"']?[A-Za-z0-9+/=]{8,}(?:\\n)?[\"',;]*\s*", x.text) else mask(x.text[:1500], ends, vault)
                lines.append(Line(x.sign, text, x.n))
                if x.sign != " " and text != x.text:
                    h.prints[x.sign, x.n] = hashlib.sha1(x.text.strip().encode("utf-8", "replace")).hexdigest()
                    was.setdefault((x.sign, text.strip()), []).append(h.prints[x.sign, x.n])
            h.veiled = sum(x not in was["-", text] for (sign, text), those in was.items() if sign == "+" and ("-", text) in was for x in those)
            h.lines, h.head = lines, mask(h.head, ends)

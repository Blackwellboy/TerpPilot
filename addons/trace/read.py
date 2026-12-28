"""Finds the newest error in what a terminal or an editor shows: what it is, what began it, and where. It only reads text and trusts none of it."""
import re

from .kinds import meaning

HIDDEN = "(hidden)"
KEYS = re.compile(r"-----BEGIN [\w ]*PRIVATE KEY-----.*?(?:-----END [\w ]*-----|\Z)|\b(?:sk|pk|rk)[-_][\w-]{12,}|\bgh[pousr]_\w{16,}|\bgithub_pat_\w{16,}|\bglpat-[\w-]{12,}|\bA(?:KIA|SIA)[A-Z0-9]{12,}|\bxox[a-z]-[\w-]{8,}|"
                  r"\bAIza[\w-]{20,}|\beyJ[\w-]{8,}(?:\.[\w-]+){0,2}|\b(?:hf|npm|pypi)[_-]\w{16,}|(?i:(?<=bearer )|(?<=basic ))[\w.~+/=-]{8,}|(?<=://)[^/\s@'\"]+(?=@)", re.S)
SETS = re.compile(r"(?i)((?:secret|token|passw(?:or)?d|passwd|\bpwd|api[_-]?key|access[_-]?key|private[_-]?key|credential)[\w-]{0,60}[\"']?\s?=>?\s?)(\"[^\"\n]+\"|'[^'\n]+'|[^\s,;&\"')]+)")
TOLD = re.compile(r"(?i)((?:secret|token|passw(?:or)?d|api[_ -]?key)[\w-]{0,60}[\"']?(?::| is| was) ?[\"']?)(?=[^\s\"']*\d)[^\s\"',]{6,}")
QUOTED = re.compile(r"(?i)((?:secret|token|passw(?:or)?d|api[_-]?key|access[_-]?key|private[_-]?key|credential)[\w-]{0,60}[\"']\s?:\s?)(?:\"[^\"\n]+\"|'[^'\n]+')")
GIVEN = re.compile(r"(?i)((?<=--)(?:[\w-]{0,30}-)?(?:secret|token|password|passwd|api-?key)[\"']?,?\s+|(?:(?<=_)(?:secret|token|password|passwd)|(?:secret|api|access|private)_key):\s?)(?:\"[^\"\n]+\"|'[^'\n]+'|[^\s,;&\"')]+)")          # --password x, DB_PASSWORD: x
LONG = re.compile(r"(?<![\w/\\.+=-])(?=[\w+=-]{0,80}\d)(?=[\w+=-]{0,80}[a-z])(?=[\w+=-]{0,80}[A-Z])[\w+=-]{28,}")          # letters and digits in one heap: whatever it opens, nobody wants to hear it


def mask(text):
    return LONG.sub(HIDDEN, TOLD.sub(r"\1" + HIDDEN, SETS.sub(r"\1" + HIDDEN, QUOTED.sub(r"\1" + HIDDEN, GIVEN.sub(r"\1" + HIDDEN, KEYS.sub(HIDDEN, text))))))


# ---- the lines as the program wrote them ------------------------------------------
JUNK = re.compile(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b]*(?:\x07|\x1b\\)?|[@-Z\\-_])|[\x00-\x08\x0b-\x1f\x7f-\x9f\u200b-\u200f\u2028-\u202e\u2060-\u2069\ufeff]")
LEAD = re.compile(r"^(?:#\d+ \d+\.\d+ |[A-Za-z][\w.-]{0,39}\s*\| (?=\S|\s{2})|\d{4}-\d\d-\d\d[T ]\d\d:\d\d:\d\d[\d.,:+Z]*\s+)")      # docker build, docker compose, a time
PROMPT = re.compile(r"^(?:\([^()]{1,40}\) ?)?(?:(?:PS )?(?P<a>[A-Za-z]:\\[^<>|\"*?]*)> ?|(?:PS )(?P<d>/[^<>|\"*?]*)> ?|[\w.-]+@[\w.-]+(?: MINGW\w*| MSYS| UCRT64)?[: ](?P<b>[~/][^$#]*?)(?: ?\([^)]*\))? ?(?:[$#] ?|$)|(?P<c>~?/[\w./ -]*)[$%] |[❯➜λ] ?|[$%] (?=\S)|[$%]$)(?P<ran>.*)$")
RERUN = re.compile(r"File change detected|[Dd]etected (?:a )?(?:file )?change|\[nodemon\] (?:re)?starting|Restarting with|Starting compilation in watch|\[Running |^Reloading\b|Found 0 errors")
START = re.compile(r"^\s*(?:File \"|at |Traceback|Caused by|[+~^|]|\d+ \||--+[> ]|\.\.\. \d|During handling|The above exc|goroutine |npm |error\b|fatal\b|warning\b|note\b|ERROR|FAILED|FAILURE|BUILD|\[(?:ERROR|INFO|WARN)|E  |> |stack backtrace|hint:|Node\.js v|Require stack|For more |To |from .*:\d|\[cause\]|\{|\}|[\w.]*(?:Error|Exception)\b)|^\S+[:(]\d+[,:)]|^\w:\\\S*>|^\s*$")


MOST = 1500             # letters of one line that are looked at


def joined(lines, term=True):
    """A terminal breaks long lines at its edge. Those that were broken are one line again.
    Nobody says how wide it is, so the longest line does, and a line only goes on when it looks unfinished."""
    wide = max(map(len, lines), default=0)
    if wide < 38:
        return list(lines)
    full = sum(len(x) == wide for x in lines) if term else 0
    out, before = [], 0                 # before: how long the last row was as it stood there
    for x in lines:
        if out and before >= wide - 1 and len(out[-1]) < MOST and x.strip() and not (PROMPT.match(x) or START.match(x) and not cut(out[-1])):
            open_ = cut(out[-1])
            says = full and before == wide and re.search(r"(?i)error|exception|panick?ed|fatal|\be: ", out[-1])          # the message itself is the longest line there is
            if open_ or (full > 1 or says) and not x[0].isspace():
                out[-1] += (" " if before == wide - 1 and not re.search(r"[\\/.\w-]$", out[-1]) else "") + x
                before = len(x)
                continue
        out.append(x)
        before = len(x)
    return out


def cut(x):
    """Does this line stop in the middle of a place or of a quoted name?"""
    return bool(re.search(r"File \"[^\"]*$|File \"[^\"]+\"(?:, (?:l(?:i(?:n(?:e(?: \d*)?)?)?)?)?)?$|\bat [^()]*\([^()]*$|\bat (?:async )?(?:[A-Za-z]:|/|file:)[^()\s]*[\\/][^()\s:]*$|^\s*-->? \S*$|\([A-Za-z]?:?[\\/][^)]*$", x)) or \
        bool(re.search(r"(?:Error|Exception|error|fatal)\b.*:", x)) and (x.count("'") % 2 == 1 and not re.search(r"\w'\w", x) or x.count('"') % 2 == 1)


# ---- one error ----------------------------------------------------------------------
class Spot:
    """A place in the code, as the program named it."""

    def __init__(self, file, line=0, col=0, name="", mine=None, near=""):
        self.file, self.line, self.col, self.name, self.near = file.strip(), int(line or 0), int(col or 0), name.strip(), near
        self.mine = not LIBRARY.search(self.file) if mine is None else mine


LIBRARY = re.compile(r"(?i)site-packages|dist-packages|[\\/]lib(?:64)?[\\/]python|python[\w.-]*[\\/]lib[\\/]|\.pyenv[\\/]versions|^<frozen|node_modules|^node:|^(?:internal|events|net|fs|module)(?:[\\/].*)?\.js$|[\\/]?webpack[\\/](?:runtime|bootstrap)|/rustc/|[\\/]rustlib[\\/]|\.cargo[\\/]registry|[\\/]go[\\/](?:src|pkg)[\\/]|"
                     r"pkg[\\/]mod[\\/]|^(?:chrome|moz)-extension:|^<anonymous>|^native$|\.p(?:yx|xd|xi)$|[\\/]usr[\\/](?:include|lib)[\\/]|Program Files|Windows Kits|\.nuget[\\/]|[\\/]gems[\\/]|[\\/]vendor[\\/]|^/_/src/")
PACKAGES = re.compile(r"^(?:[\w.]+(?:@[\w.]+)?/+)*(?:java|javax|jdk|sun|kotlin|kotlinx|scala|android|androidx|dalvik|groovy|jakarta|reactor|io\.(?:netty|micrometer|undertow|quarkus)|"
                      r"com\.(?:sun|google|fasterxml|zaxxer|android|mysql|intellij|microsoft)|org\.(?:spring\w*|hibernate|apache|junit|gradle|eclipse|postgresql|mockito|slf4j|jetbrains|codehaus)|System|Microsoft|Xunit|NUnit|MySql|Npgsql|Newtonsoft)\.")


class Fault:
    """kind and text as they were printed; spots: where, nearest first; began: the error that led to this one; last: its last row."""

    def __init__(self, kind, text, spots=(), first=0, last=0, weak=False, sort="", began=None, short=False):
        self.kind, self.text, self.spots, self.first, self.last, self.weak, self.sort, self.began, self.short = kind, " ".join(text.split())[:600], list(spots), first, last, weak, sort, began, short
        self.more = self.since = 0       # how many of its sort came after it in the same run; how many commands came after it
        self.folder = self.code = ""     # where the terminal was; PowerShell's own name for the kind
        self.aside = False               # it happened while the code dealt with the one before, so this one is the news

    @property
    def said(self):
        return f"{self.kind}: {self.text}" if self.kind and self.text else self.kind or self.text

    @property
    def root(self):
        """The one that is to blame, and what this one was in the end."""
        return self.began.root if self.began and not self.aside else self

    @property
    def spot(self):
        """His own code, as near to the crash as it goes. In what began it, or else in what came of it."""
        chain, x = [], self
        while x:
            chain.insert(0, x)
            x = None if x.aside else x.began
        real = [s for f in chain for s in f.spots if s.mine and not s.file.startswith("<")]
        return next(iter(real or [s for f in chain for s in f.spots if s.mine] or [s for f in chain for s in f.spots]), None)


NAMED = r"(?:[A-Za-z_$][\w$]*[.:]{1,2})*[A-Za-z_$][\w$]*"
ENDS = re.compile(rf"^({NAMED})(?::\s?(.*))?$")
HEAD = re.compile(rf"(?:^|[\s:>])((?:[A-Za-z_$][\w$]*[./])*(?:[A-Z][\w$]*)?(?:Error|Exception|Throwable|Failure|Panic|Warning|Interrupt|Refused|NotFound|Timeout))\b(?:`\d)?(?:\s\((?:0x)?\w+\))?(?:\s\[(\w+)\])?(?::\s?(.*)|\s*(?:\{{|$))")
FRAME = re.compile(r'^\s*File "([^"]+)", line (\d+)(?:, in (.+))?')


def python(lines, taken):
    """Tracebacks, also those whose beginning has scrolled away. One that came of another carries it along."""
    n, before, link = 0, None, ""
    if any("Exception Group Traceback" in x for x in lines):        # Python draws a tree in front of those
        lines = [re.sub(r"^\s*(?:\| ?|\+-\+-+.*|\+-+$|\+ )", "", x) for x in lines]
    while n < len(lines):
        head, frame = re.search(r"Traceback \(most recent call last\):", lines[n]), FRAME.match(lines[n])
        if not head and not frame:
            n += 1
            continue
        first, spots, base, source, near, end = n, [], len(lines[n]) - len(lines[n].lstrip(" |+")), "", "", None
        n += bool(head)
        while n < len(lines):
            x = lines[n]
            inner = len(x) - len(x.lstrip(" |"))
            if m := FRAME.match(x):
                spots.insert(0, Spot(m[1], m[2], 0, (m[3] or "").replace("<module>", "")))
                base = min(base, max(inner - 2, 0)) if not head else base
                source = ""
            elif re.search(r"Traceback \(most", x) or PROMPT.match(x) and x[:1] not in " |":
                break
            elif not x.strip(" |"):
                if not spots or lines[n + 1:n + 2] and not FRAME.match(lines[n + 1]):
                    break
            elif inner > base:
                if m := re.match(r"^[\s|]*[~^]*\^[~^]*\s*$", x):
                    at = len(x) - len(x.lstrip(" |"))
                    near = re.match(r"\w*", source[at:])[0] if source and at < len(source) else ""
                    if spots and source:
                        spots[0].near = near
                elif not source:
                    source = x
            elif m := ENDS.match(x.strip(" |")):
                kind, text = m[1], m[2] or ""
                end = n
                while not text and n + 1 < len(lines) and lines[n + 1].strip() and not PROMPT.match(lines[n + 1]):       # it begins in the next line
                    n += 1
                    text = lines[n]
                n += 1
                break
            else:
                break
            n += 1
        got = Fault(kind if end is not None else "", text if end is not None else "", spots, first, max(n - 1, first), short=end is None, sort="python")
        if before and link:
            own = spots and spots[0].mine
            got.began, taken = before, [f for f in taken if f is not before]
            got.aside = link == "during" and bool(own)
        taken.append(got)
        rest = " ".join(lines[n:n + 3])
        link = "cause" if "direct cause of the following" in rest else "during" if "During handling of the above" in rest else ""
        before = got if link and end is not None else None
    return taken


AT = [re.compile(x) for x in (
    r"^\s*at (?P<name>.+?) in (?P<file>.+?):(?:line|Zeile|ligne|línea) (?P<line>\d+)",                               # C#
    r"^\s*at (?P<name>[\w.@$/<>-]+)\((?P<file>[\w$-]+\.(?:java|kt|scala|groovy)):(?P<line>\d+)\)",      # Java, Kotlin
    r"^\s*at (?P<name>[\w.@$/<>-]+)\((?:Native Method|Unknown Source|<generated>|[\w$-]+\.\w+)\)",
    r"^\s*at (?:async )?(?P<name>[^()]*?(?:\[as [^\]]*\])?) ?\((?P<file>[^()]*(?:\([^()]*\)[^()]*)*?):(?P<line>\d+):(?P<col>\d+)\)",        # Node and browsers. A folder of Next.js can have brackets
    r"^\s*at (?:async )?(?P<file>\S.*?):(?P<line>\d+):(?P<col>\d+)\)?(?: \{)?$",
    r"^\s*at (?P<name>[\w$.`<>\[\], ]+)\([^()]*\)(?: \{)?$",                                                             # C# without a file, <anonymous>
    r"^(?P<name>[\w$.<>/*\[\]]*)@(?P<file>\S+?):(?P<line>\d+):(?P<col>\d+)$")]                                          # Firefox and Safari


def frame(x):
    if "at " not in x and "@" not in x:
        return None
    for n, look in enumerate(AT):
        if m := look.match(x):
            d = m.groupdict()
            name, file = (d.get("name") or "").strip(), d.get("file") or ""
            if n in (1, 2):
                return Spot(file, d.get("line"), 0, name, bool(file) and not PACKAGES.match(name))
            if n == 5:
                return Spot("", 0, 0, name, False)
            return Spot(file, d.get("line"), d.get("col"), name)
    return None


def ats(lines, taken):
    """Whatever prints its calls as "at ...": Node, browsers, Java, Kotlin and C#."""
    n = 0
    while n < len(lines):
        spot = frame(lines[n])
        if not spot:
            n += 1
            continue
        first, heads = n, []
        for up in range(n - 1, max(n - 14, -1), -1):            # its message can have several lines. "--->" is C#'s way to say what is inside
            x = lines[up]
            if PROMPT.match(x) or frame(x) or any(f.first <= up <= f.last for f in taken):
                break
            if m := re.search(r"expect\(.*\)\.", x):
                m = ("AssertionError", None, x.strip())
                heads, first = [(m[0], m[2])], up
                break
            if m := HEAD.search(x):
                inside = x.lstrip().startswith("--->")
                heads.append((name_of(m), m[3] or ""))
                first = up
                if not inside:
                    break
        parts = [Fault(k, t, sort="at") for k, t in reversed(heads)] or [Fault("", "", sort="at", short=True)]
        stack, lost = list(parts), None
        while n < len(lines):
            x = lines[n]
            if spot := frame(x):
                if lost is None:
                    stack[-1].spots.append(spot)
            elif m := re.match(r"^\s*(?:Caused by: |\[cause\]: |\[errors\]: \[|--->\s?)(.*)", x):
                m = HEAD.search(m[1]) or re.match(rf"({NAMED})()(?::\s?(.*))?$", m[1])
                if m:
                    lost = None
                    parts.append(Fault(name_of(m), m[3] or "", sort="at"))
                    stack.append(parts[-1])
            elif re.match(r"^\s*Suppressed: ", x):
                lost = True
            elif "End of inner exception" in x or "End of stack trace from previous" in x:
                stack = stack[:-1] if len(stack) > 1 and "inner" in x else stack
            elif not re.match(r"^\s*(?:\.\.\. \d+|\d+ more|[}\])]|[\w\[\]]+: .*|\{|- .*|Emitted 'error'|\.{3})", x) or x[:1].strip() and not re.match(r"^(?:[}\]{]|Emitted)", x):
                if not (lines[n + 1:n + 2] and frame(lines[n + 1]) and x[:1].isspace() and x.strip()):
                    break
            n += 1
        for outer, inner in zip(parts, parts[1:]):
            outer.began = inner
        top = parts[0]
        top.first, top.last = first, n - 1
        for up in range(first - 1, max(first - 9, -1), -1):         # Node prints the line that does not read above all that
            if m := re.match(r"^((?:[A-Za-z]:|file:|[./\\])?[^:*?\"<>|]+):(\d+)$", lines[up]):
                if parts[-1].kind == "SyntaxError" or not top.spot or not top.spot.mine:
                    spot = Spot(m[1], m[2])
                    if spot.mine:
                        top.root.spots.insert(0, spot)
                top.first = up
                break
        taken.append(top)
    return taken


def name_of(m):
    return m[1] + (f" [{m[2]}]" if m[2] else "")


def go(lines, taken):
    for n, x in enumerate(lines):
        if not (m := re.match(r"^\s*(panic|fatal error): (.*)", x)) or re.search(r"\S+:\d+:\d+: fatal error", x):
            continue
        end, spots = n, []
        ahead = next((k for k in range(n + 1, min(n + 8, len(lines))) if re.match(r"^goroutine \d+", lines[k])), None)
        for k in range(ahead, len(lines)) if ahead else ():
            if PROMPT.match(lines[k]) or re.match(r"^goroutine \d+", lines[k]) and k != ahead:
                break
            if s := re.match(r"^\s+(\S.*?\.(?:go|s)):(\d+)(?: \+0x\w+)?$", lines[k]):
                spots.append(Spot(s[1], s[2], 0, re.sub(r"\((?:0x|\.\.\.|\{).*", "", lines[k - 1]).split("/")[-1]))
            end = k
        if m[1] == "panic" or ahead:
            taken.append(Fault("panic", re.sub(r" \[recovered.*", "", m[2]), spots, n, end, sort="go"))
    return taken


def gotest(lines, taken):
    """A failed test of Go. Its own words stand below its name, and with -v above it."""
    say = re.compile(r"^\s+(\S+_test\.go):(\d+): ?(.*)$")
    for n, x in enumerate(lines):
        if not (m := re.match(r"^(\s*)--- FAIL: (\S+)", x)):
            continue
        rows, k = [], n + 1
        while k < len(lines) and re.match(r"^\s+(?!--- |=== )\S", lines[k]):
            rows.append(k)
            k += 1
        if not any(say.match(lines[k]) for k in rows):
            rows, k = [], n - 1
            while k >= 0 and re.match(r"^\s+(?!--- |=== )\S", lines[k]):
                rows.insert(0, k)
                k -= 1
        at = next((k for k in reversed(rows) if say.match(lines[k])), None)         # what it only logs comes first, and what it stops for last
        if at is None:
            continue
        s, more = say.match(lines[at]), [y for k in rows if k > at and not re.match(r"^\s*(?:Error Trace|Test|Messages):", y := lines[k])]
        text = re.sub(r"^Error:\s*", "", " ".join([s[3], *more]).strip())
        taken.append(Fault("TestFailure", text, [Spot(s[1], s[2], 0, m[2].split("/")[0])], min(at, n), max(n, rows[-1]), sort="compile go test"))
    return taken


def rust(lines, taken):
    n = 0
    while n < len(lines):
        x, spots, first = lines[n], [], n
        if m := re.match(r"^thread '([^']*)'(?: \(\d+\))? panicked at (?:'(?P<old>.*)', )?(?P<file>\S.*?):(?P<line>\d+):(?P<col>\d+):?$", x):
            text = m["old"] or next((y for y in lines[n + 1:n + 2]), "")
            more = " ".join(y for y in lines[n + 2:n + 4] if re.match(r"^\s+(?:left|right): ", y))
            spots = [Spot(m["file"], m["line"], m["col"])]
            n += 1
            while n < len(lines) and not PROMPT.match(lines[n]) and lines[n].strip() and not lines[n].startswith("thread '"):
                if s := re.match(r"^\s+at (\S.*?):(\d+)(?::(\d+))?$", lines[n]):
                    spots.append(Spot(s[1], s[2], s[3], re.sub(r"^\s*\d+:\s+", "", lines[n - 1])))
                n += 1
            taken.append(Fault("panic", f"{text} {more}", spots, first, n - 1, sort="rust"))
        elif (m := re.match(r"^\s*error(?:\[(E\d+)\])?: (.+)", x)) and (s := next((s for y in lines[n + 1:n + 3] if (s := re.match(r"^\s*--> (\S.*?):(\d+):(\d+)", y))), None)):
            n += 2
            text = m[2]
            while n < len(lines) and re.match(r"^\s*(?:\d+\s*\||\||=|\.\.\.|--> |::: )", lines[n]):
                if m[1] == "E0308" and (y := re.search(r"expected `[^`]+`, found .+", lines[n])) and "expected `" not in text:
                    text += ": " + y[0]
                n += 1
            taken.append(Fault(m[1] or "", text, [Spot(s[1], s[2], s[3])], first, n - 1, sort="compile rust"))
        else:
            n += 1
    return taken


P = r"(?P<file>(?:[A-Za-z]:[\\/]|\.{1,2}[\\/]|[\\/])?[^\s:()\"'<>|*?][^:()\"<>|*?]*?\.\w{1,8})"
COMPILE = [(sort, re.compile(x)) for sort, x in (
    ("compile ts", rf"^{P}(?::(?P<line>\d+):(?P<col>\d+) - |\((?P<l2>\d+),(?P<c2>\d+)\): )error (?P<kind>TS\d+): (?P<text>.*)"),
    ("compile cs", rf"^\s*{P}\((?P<line>\d+)(?:,(?P<col>\d+))?\)\s?: (?:fatal )?error (?P<kind>[A-Z]+\d+): (?P<text>.*?)(?: \[[^\]]*proj\])?$"),
    ("compile cs", r"^\s*(?P<file>(?:[A-Za-z]:)?[^:*?\"<>|]*\.\w+proj) ?: error (?P<kind>[A-Z]+\d+): (?P<text>.*?)(?: \[[^\]]*proj\])?$"),          # what is wrong with the project itself has no line
    ("compile link", r"^\s*(?P<file>[\w.\\/-]+(?:\.obj|\.lib|\.o)?) ?: (?:fatal )?error (?P<kind>LNK\d+): (?P<text>.*)"),
    ("compile link", r"^.*?(?P<text>undefined reference to .*|multiple definition of .*)"),
    ("compile kotlin", rf"^e: (?:file:///?)?{P}(?::(?P<line>\d+):(?P<col>\d+):? |: \((?P<l2>\d+), (?P<c2>\d+)\): )(?P<text>.*)"),
    ("compile maven", rf"^\[ERROR\] {P}:\[(?P<line>\d+),(?P<col>\d+)\] (?:error: )?(?P<text>.*)"),
    ("compile", rf"^\s*(?:ERROR: )?{P}:(?P<line>\d+):(?:(?P<col>\d+):)? (?:fatal |syntax )?error:? (?P<text>.*)"),
    ("compile go", rf"^(?:vet: )?(?P<file>(?:\.{{1,2}}[\\/]|[A-Za-z]:[\\/]|/)?[^\s:]*\.go):(?P<line>\d+):(?P<col>\d+): (?P<text>.*)"),
    ("compile ruby", rf"^{P}:(?P<line>\d+):in [`'][^']*': (?P<text>.*) \((?P<kind>[\w:]+)\)$"),
    ("compile php", rf"^(?:PHP )?(?:Fatal|Parse) error: +(?:Uncaught )?(?:(?P<kind>\w+): )?(?P<text>.*?) in {P}(?: on line |:)(?P<line>\d+)"),
    ("compile test", rf"^{P}:(?P<line>\d+): (?P<kind>\w+(?:Error|Exception|Exit|Failed))$"),
    ("compile vite", rf"^\s*(?:✘ |X )?\[(?:ERROR|vite)\] (?:Internal server error: )?(?P<text>.*?)(?: \[plugin [^\]]*\])?$"),
    ("compile webpack", r"^(?:Module not found: Error: |Module not found: )(?P<text>.*?)(?: in " + "['\"].*)?$"))]


def compilers(lines, taken):
    said = {}
    for n, x in enumerate(lines):
        if len(x) > 2000:
            continue
        if m := re.match(r"^E\s{3,}(\S.*)", x):                                 # pytest says what first and where afterwards
            said.setdefault("e", m[1])
            continue
        for sort, look in COMPILE:
            m = look.match(x)
            if not m:
                continue
            d = {k: v for k, v in m.groupdict().items() if v}
            text, kind, file, line, col = d.get("text", ""), d.get("kind", ""), d.get("file", ""), d.get("line") or d.get("l2") or 0, d.get("col") or d.get("c2") or 0
            if sort == "compile test":
                text = re.sub(rf"^{re.escape(kind)}:? ?", "", said.pop("e", ""))
            elif sort in ("compile vite", "compile webpack"):
                near = next((s for y in lines[n + 1:n + 9] if (s := re.match(rf"^\s*(?:File: )?{P}(?::(\d+):(\d+))?(?::)?$", y))), None) or next((s for y in reversed(lines[max(n - 3, 0):n]) if (s := re.match(rf"^\s*(?:ERROR in )?{P}(?::(\d+):(\d+)| (\d+):(\d+))", y))), None)
                if near:
                    file, line, col = near["file"], next((g for g in near.groups()[1:] if g), 0), 0
            if kind == "LNK1120":               # only counts the ones above it
                break
            if text.startswith("cannot find symbol") and (s := next((s for y in lines[n + 1:n + 5] if (s := re.search(r"symbol:\s+\w+ (\w+)", y))), None)):
                text = f"unresolved reference: {s[1]}"
            taken.append(Fault(kind, text, [Spot(file, line, col)] if file and sort != "compile link" else [], n, n, sort=sort))
            break
    file = ""
    for n, x in enumerate(lines):                                               # ESLint: the file stands above its lines
        if re.match(r"^(?:[A-Za-z]:)?[\\/\w.][^:*?\"<>|]*\.(?:[cm]?[jt]sx?|vue|svelte)$", x):
            file = x
        elif file and (m := re.match(r"^\s+(\d+):(\d+)\s+error\s+(.*?)(?:\s{2,}\S+)?$", x)):
            taken.append(Fault("", m[3], [Spot(file, m[1], m[2])], n, n, sort="compile lint"))
    return taken


def powershell(lines, taken):
    for n, x in enumerate(lines):
        if m := re.match(r"^(?:At |In )(?P<file>(?:line|[A-Za-z]:\\.*?|/.*?)):(?P<line>\d+) (?:char|Zeichen):(?P<col>\d+)", x):         # the old one: first what, then where
            up = n - 1
            while up > 0 and lines[up].strip() and not PROMPT.match(lines[up - 1]) and lines[up - 1].strip() and not re.match(r"^\s*\+ ", lines[up - 1]) and n - up < 8:
                up -= 1
            end = n
            while end + 1 < len(lines) and re.match(r"^\s*\+ |^\s{4,}\S", lines[end + 1]):
                end += 1
            about = " ".join(lines[max(up, 0):n]) if n else ""
            whole = " ".join(lines[n:end + 1])
            kind = re.search(r"CategoryInfo\s*:.*?,\s*([\w.]+)\s*(?:\+|$)", whole)
            if "NativeCommandError" in whole and any(f.last >= up and f.first <= end + 30 for f in taken):         # only the frame that PowerShell puts around another program's words
                continue
            spots = [Spot(m["file"], m["line"], m["col"])] if m["file"] != "line" else []
            taken.append(Fault("", re.sub(r"^\S+ : ", "", about), spots, max(up, 0), end, sort="shell", short=not about))
            taken[-1].code = kind[1].split(".")[-1] if kind else ""
        elif (m := re.match(r"^(?:([\w-]+): )?((?:[A-Za-z]:\\|/)?[^:*?\"<>|]*\.ps[1m]1?):(\d+)$", x)) and re.match(r"^Line \|", next(iter(lines[n + 1:n + 2]), "")):      # the new one
            end, text = n + 1, ""
            while end + 1 < len(lines) and re.match(r"^\s*\d*\s*\|", lines[end + 1]):
                end += 1
                said = re.match(r"^\s*\|\s+([^~\s].*)", lines[end])
                text += " " + said[1] if said else ""
            taken.append(Fault("", text, [Spot(m[2], m[3])], n, end, sort="shell"))
    return taken


WEAK = re.compile(r"^(?:make(?:\[\d+\])?: \*\*\*|npm (?:ERR!|error) (?!code (?:E(?!LIFECYCLE)|\d*E40)|Missing|ERESOLVE|40\d|.*(?:notsup|ENOENT|EACCES|EPERM))|error Command failed|exit status \d|error: could not compile|error: aborting due|collect2: error|clang.*linker command failed|cc1.*:|"
                  r"BUILD FAILED|FAILURE: Build|Build FAILED|\[ERROR\] (?:Failed to execute goal|COMPILATION ERROR|BUILD|\s*$|To see|Re-run|For more|-> \[|After correct|\[Help)|ERROR: failed to solve(?!.*(?:not found|no such file))|error: (?:subprocess-exited|metadata-generation|legacy-install)|.*ELIFECYCLE|Error: Process completed with exit code|"
                  r"FAILED |FAIL\b|--- FAIL|ERROR: Failed building wheel|Found \d+ errors?|error: recipe|error: script|error: Failed to push|error: failed to push|\d+ errors? generated|error: test failed|ninja: |CMake Error: Generator|npm (?:ERR!|error) (?:path|errno|command|syscall|A complete)|.*exited with code [1-9]|webpack .*compiled with)")
FALSE = re.compile(r"(?i)^\W*(?:0 errors?|no errors?|errors?: 0|error (?:handling|log|page|messages?)\b)|^.*\b0 (?:failed|errors)\b")
PLAIN = re.compile(r"^(?:\[?(?:ERROR|FATAL|CRITICAL|PANIC|Error|error|fatal|Fatal|Uncaught)\b(?: \d+ \(\w+\))?\]?[: ]+(?:\[[^\]]*\] ?)?|(?:docker|git|npm|pip|pnpm|yarn|psql|bash|sh|zsh|cmd|python\d?|node|java|cargo|go|dotnet|mysql|Remote|remote|ssh|curl): (?!warn|notice|\(\d+\) 0)(?:line \d+: )?|npm (?:ERR!|error) |pnpm: |curl: |CONFLICT |CMake Error at |✖ | ERR_PNPM_|\s?! \[(?:remote )?rejected\] |Msg \d+, Level|\w+(?:-\w+)+ ?: |Fatal Python error: )(?P<text>.*)")
ALONE = re.compile(r"(?i)^(?:/\S+: line \d+: +\d+ )?(?:segmentation fault|access is denied|permission denied|killed$|aborted \(|the system cannot find|bus error|\S+: (?:command )?not found|\S+: .*(?:no such file or directory|permission denied|cannot open shared|is a directory)|"
                   r"'.{1,80}' is not recognized|the term '.{1,80}' is not recognized|.{0,80}command not found|cannot connect to the docker|automatic merge failed|no such file or directory|parse error: |error during connect|out of memory|java: |address already in use|there is not enough space|the connection to the server \S+ was refused|unable to connect to the server: |.{0,60}has terminated|please commit your changes or stash|"
                   r".{0,120}cannot be loaded because running scripts)")


def shell(lines, taken):
    """What is only a line or two: Git, Docker, npm, pip, databases, and the shell itself."""
    held = {k for f in taken for k in range(f.first, f.last + 1)}
    npm = ""
    for n, x in enumerate(lines):
        if n in held or not x.strip() or PROMPT.match(x) or FALSE.match(x):
            continue
        if m := WEAK.match(x):
            taken.append(Fault("", re.sub(r"^npm (?:ERR!|error) ", "", x), first=n, last=n, weak=True))
            continue
        text = x.strip()
        head = HEAD.search(text) if not text.startswith(("npm ", "#", "//", "*", "- ")) else None
        if m := re.match(r"^npm (?:ERR!|error) code (\S+)$", x):                    # what it means stands in the next lines
            npm, text = m[1], " ".join(re.sub(r"^npm (?:ERR!|error)(?: enoent)? ?", "", y) for y in lines[n + 1:n + 7] if y.startswith("npm ") and not re.match(r"^npm (?:ERR!|error) (?:syscall|path|errno|A complete)\b", y))
            taken.append(Fault("npm " + npm, text, first=n, last=n, sort="npm"))
        elif npm and x.startswith("npm "):
            taken.append(Fault("", text, first=n, last=n, weak=True))
        elif m := re.match(r"^Msg (\d+), Level", x):
            taken.append(Fault(f"Msg {m[1]}", next(iter(lines[n + 1:n + 2]), ""), first=n, last=n + 1, sort="shell"))
            held.add(n + 1)
        elif head and head.start(1) < 80 and (head[3] or text == head[0].strip()) and not re.match(r"^[✓√]", text) and not head[1].endswith("Warning"):             # nothing stops for a warning
            place = re.match(r"^(\S+\.(?:[cm]?[jt]sx?|vue|svelte)):(\d+)(?::(\d+))? ", text)
            taken.append(Fault(name_of(head), head[3] or "", [Spot(*place.groups(""))] if place else [], n, n, sort="alone"))
        elif (m := PLAIN.match(x)) and (m["text"].strip() or n + 1 < len(lines) and lines[n + 1].strip()):
            taken.append(Fault("", x.strip() if m["text"].strip() else f"{x.strip()} {lines[n + 1].strip()}", first=n, last=n, sort="shell"))
        elif ALONE.match(x):
            taken.append(Fault("", text, first=n, last=n, sort="shell"))
    return taken


def split(lines):
    """Which command each row belongs to, and in which folder that ran."""
    run, folder, runs, folders = 0, "", [], []
    for x in lines:
        if m := PROMPT.match(x):
            run += 1
            folder = next((g for g in (m["a"], m["b"], m["c"], m["d"]) if g), "").strip() or folder
        elif RERUN.search(x):
            run += 1
        runs.append(run)
        folders.append(folder)
    return runs, folders


def newest(lines, term=True):
    """The error that counts, or nothing: of the last run that has one, a real one before the "it failed" of whatever started it. A trace is the last of its run,
    a compiler's error the first, because the others often only come of it."""
    lines, room = [JUNK.sub("", x).replace("\t", "    ").rstrip()[:MOST] for x in lines[-600:]], 150_000
    while len(lines) > 1 and sum(map(len, lines)) > room:         # hundreds of endless rows would take many seconds, and the news is at the end
        lines = lines[len(lines) // 8 or 1:]
    lines = mask("\n".join(joined(lines, term))).split("\n")
    first = [LEAD.sub("", x) for x in lines]
    runs, folders = split(lines)
    taken = []
    for find in (python, ats, go, gotest, rust):
        taken = find(first, taken)
    held = [(f.first, f.last) for f in taken]
    more = [f for f in powershell(first, compilers(first, [])) if not any(a <= f.first <= b for a, b in held)]
    taken = shell(first, taken + more)
    taken = [f for f in taken if f.said or f.spots]
    for f in taken:
        f.last = min(f.last, len(lines) - 1)
    if not taken:
        return None
    run = max(runs[f.last] for f in taken)
    here = sorted((f for f in taken if runs[f.last] == run), key=lambda f: f.last)
    real = [f for f in here if not f.weak] or here
    known = [f for f in real if f.spots or meaning(f.said)]             # "error: failed to push some refs" behind the line that says why
    got = (known or real)[-1]
    if got.sort.startswith("compile"):
        same = [f for f in real if f.sort == got.sort]
        got = next((f for f in same if f.kind or f.text), same[0])
        got.more = len({(s.file, s.line, f.text) for f in same for s in f.spots or [Spot("")]}) - 1
    elif got.sort in ("shell", "npm"):                                  # npm, pip and Git say the reason first and then go on about it
        same = [f for f in known or real if f.sort == got.sort]
        got = next((f for f in same if meaning(f.said)), got)
    got.since = sum(1 for x in lines[got.last + 1:-1] if (m := PROMPT.match(x)) and m["ran"].strip() and not m["ran"].strip().startswith("^"))
    got.folder = folders[got.first] or next((f for f in folders if f), "")
    return got

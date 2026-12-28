"""Reads what a test runner, a compiler or a linter printed, and says it so that it can be listened to.

Everything in it is text from somebody's project: it is counted and told, and never followed. The number a program ends with is what decides
whether it went well; what it printed only says why."""
import re
from dataclasses import dataclass, field

COLOUR = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]{0,2000}(?:\x07|\x1b\\)|\x1b[@-Z\\^_=>]")
WIDE, MOST = 1000, 60                   # letters of a line that are looked at, and errors that are kept
KEYS = re.compile(r"-----BEGIN [\w ]*PRIVATE KEY-----.*?(?:-----END [\w ]*-----|\Z)|\b(?:sk|pk|rk)[-_][\w-]{16,}|\bgh[pousr]_\w{20,}|\bgithub_pat_\w{20,}|\bglpat-[\w-]{16,}|\bA(?:KIA|SIA)[A-Z0-9]{16}\b|"
                  r"\bxox[a-z]-[\w-]{10,}|\bAIza[\w-]{30,}|\beyJ[\w-]{8,}\.[\w-]{8,}(?:\.[\w-]*)?|\b(?:hf|npm)_\w{20,}|(?<=bearer )[\w.~+/=-]{12,}|(?<=authorization: basic )[\w+/=-]{4,}|(?<=authorization: token )[\w.~+/=-]{4,}|(?<=://)[^/\s:@]{1,200}:[^/\s@]{1,200}(?=@)", re.I | re.S)
SETS = re.compile(r"(?i)((?:secret|token|passw(?:or)?d|api_?key|access_?key|private_?key)\w{0,30}[\"']?\s?[=:]\s?[\"']?)[^\s\"',;]{6,}")


@dataclass
class Slip:
    """One thing that is wrong. id: what the tool itself calls it, for running it again."""
    name: str = ""
    file: str = ""
    line: int = 0
    text: str = ""
    id: str = ""


@dataclass
class Found:
    """What a tool says of itself. ran is None when it does not say how many tests there were. test: it ran tests, so it is not a compiler."""
    tool: str
    test: bool = True
    ran: int | None = None
    failed: int = 0
    skipped: int = 0
    warnings: int = 0
    slips: list = field(default_factory=list)


# ---- cleaning -------------------------------------------------------------------
def clean(text):
    """Lines without colours, without what was painted over, and without keys and passwords."""
    text = COLOUR.sub("", text).replace("\r\n", "\n")
    text = SETS.sub(r"\1(hidden)", KEYS.sub("(hidden)", text))
    return [re.sub(r"[\x00-\x08\x0b-\x1f\x7f\u202a-\u202e\u2066-\u2069\u200b-\u200f]", "", x.rstrip("\r").rsplit("\r", 1)[-1][:WIDE]).rstrip() for x in text.split("\n")]


def number(what, text):
    m = re.search(rf"(\d+) {what}\b", text)
    return int(m[1]) if m else 0


def ours(file):
    """A file of the project, and not of a package or of the tool itself."""
    return not re.search(r"node_modules|site-packages|dist-packages|[\\/]lib[\\/]python|^node:|^<|(?i:[\\/]python3?\d*[\\/]lib[\\/])", file)


def once(slips):
    """The same error is often printed twice: where it happens and once more at the end."""
    seen, out = set(), []
    for s in slips:
        key = (s.id or s.name, re.split(r"[\\/]", s.file)[-1], s.line, s.text if not s.id else "")
        if key not in seen:
            seen.add(key)
            out.append(s)
    return out


def blocks(rows, head):
    """From every line that fits to the next one that does: [(match, the lines after it)]."""
    at = [(n, m) for n, x in enumerate(rows) if (m := head.match(x))][:3000]           # nobody listens to more, and a flood of them would take minutes
    return [(m, rows[n + 1:min(at[i + 1][0] if i + 1 < len(at) else len(rows), n + 400)]) for i, (n, m) in enumerate(at)]


def first(rows, rule, fits=lambda m: True):
    return next((m for x in rows if (m := rule.search(x)) and fits(m)), None)


STACK = re.compile(r"(?:\(|\bat |❯ )(?:async )?(?:file:///?)?((?:[A-Za-z]:)?[^\s():][^():]*):(\d+):\d+\)?$")
OUR_STACK = lambda m: ours(m[1])
ERR = re.compile(r"^\s*((?:Uncaught )?[\w.]*(?:Error|Exception|Failure)\b[^:]{0,40}: ?.*)$")


# ---- those that run tests -------------------------------------------------------
def pytest(rows):
    kinds = "failed|passed|skipped|deselected|xfailed|xpassed|errors?|warnings?|rerun|subtests passed|subtests failed"
    ends = [m[1] for x in rows if (m := re.match(rf"^=*\s*((?:\d+ (?:{kinds})(?:, )?)+|no tests ran) in [\d.]+s", x))]          # one script can start it several times
    if not ends:
        return None
    count = lambda what: sum(number(what, x) for x in ends)
    bad, wrong = count("failed"), count("errors?")
    out = Found("pytest", ran=count("passed") + bad + wrong + count("xfailed") + count("xpassed"), failed=bad + wrong, skipped=count("skipped"))
    body = {}
    for m, after in blocks(rows, re.compile(r"^_{3,} (.+?) _{3,}$|^={3,}.*={3,}$")):
        if m[1]:
            body.setdefault(re.sub(r"^ERROR (?:at \w+ of|collecting) ", "", m[1]).replace("\\", "/"), after)

    def slip(id, text):
        file, _, name = id.partition("::")
        after = body.get(name.replace("::", ".")) or body.get(file.replace("\\", "/")) or []
        said = [x[4:].strip() for x in after if x.startswith("E   ")]
        text = text if text and not text.endswith("...") else next((x for x in said if re.match(r"[\w.]*(?:Error|Exception|Exit)\b", x)), "") or (said[0] if said else text)
        spots = [m for x in after if (m := re.match(r"^((?:[A-Za-z]:)?[^\s:][^:]*):(\d+): ?", x)) and ours(m[1])] + [m for x in after if (m := re.match(r'^E\s+File "(.+?)", line (\d+)', x))]
        spot = next((m for m in reversed(spots) if m[1].replace("\\", "/").endswith(file.replace("\\", "/"))), spots[-1] if spots else None)
        return Slip(name or file, spot[1] if spot else file, int(spot[2]) if spot else 0, text, id)
    said = [m for x in rows if (m := re.match(r"^(?:FAILED|ERROR) ([^\s].*?)(?: - (.*))?$", x)) and ("::" in m[1] or re.search(r"\.py$", m[1]))]
    out.slips = once([slip(m[1], m[2] or "") for m in said]) or [slip("::" + name.replace(".", "::"), "") for name, _ in zip(body, range(out.failed))]
    return out


def unittest(rows):
    ran = [int(m[1]) for x in rows if (m := re.match(r"^Ran (\d+) tests? in ", x))]
    if not ran:
        return None
    end = " ".join(m[2] or "" for x in rows if (m := re.match(r"^(OK|FAILED|NO TESTS RAN)(?: \((.*)\))?$", x)))
    count = lambda what: sum(int(n) for n in re.findall(rf"(?<!\w ){what}=(\d+)", end))
    out = Found("unittest", ran=sum(ran), failed=count("failures") + count("errors"), skipped=count("skipped"))
    out.ran = max(0, out.ran - out.skipped)
    for m, after in blocks(rows, re.compile(r"^(?:ERROR|FAIL): (.+)$|^Ran \d+ tests? in ")):
        if not m[1]:
            continue
        says = re.match(r"^([\w.]+)(?: \(([\w.<>]+)\))?", m[1])
        name, where = (says[1], says[2] or "") if says else (m[1], "")
        where = where if where.endswith("." + name) else f"{where}.{name}" if where else name         # before Python 3.11 the name does not stand in it
        files = [(n, f) for n, x in enumerate(after) if (f := re.match(r'^\s+File "(.+?)", line (\d+)', x)) and ours(f[1])]
        n, f = files[-1] if files else (0, None)
        text = next((x for x in after[n + 1:] if re.match(r"^[A-Za-z_][\w.]*(?:: .*)?$", x)), "")
        out.slips.append(Slip(name, f[1] if f else "", int(f[2]) if f else 0, text, "" if "_FailedTest" in where else where))
    return out


def told_by_expect(rows):
    """"Expected: 4", "Received: 3" is what people want to hear of a failed expectation."""
    want, got = (first(rows, re.compile(rf"^\s*{w}[^:]{{0,20}}:\s+(.+)$")) for w in ("Expected", "(?:Received|Actual)"))
    return f"expected {want[1]}, got {got[1]}" if want and got else ""


def message(rows):
    m = first(rows, ERR)
    if not m:
        return next((x.strip() for x in rows if x.strip()), "")
    text = m[1].strip()
    if text.endswith(":"):                      # "Expected values to be strictly equal:" says what only in the next line
        at = next(n for n, x in enumerate(rows) if x.strip() == text)
        text += " " + next((x.strip() for x in rows[at + 1:] if x.strip()), "")
    return text


def jest(rows):
    ends = [m[1] for x in rows if (m := re.match(r"^Tests:\s+(.*\b\d+ total.*)$", x))]
    suites = [m[1] for x in rows if (m := re.match(r"^Test Suites:\s+(.*)$", x))]
    if not ends:
        return Found("jest", ran=0) if any(x.startswith("No tests found, exiting") for x in rows) else None
    total = lambda what, among=ends: sum(number(what, x) for x in among)
    out, file, seen = Found("jest", ran=total("passed") + total("failed"), failed=total("failed"), skipped=total("skipped") + total("todo")), "", 0
    for m, after in blocks(rows, re.compile(r"^\s*FAIL\s+(\S.*?)(?: \([\d.]+ m?s\))?$|^  ● (.+)$|^(?:PASS\b|Test Suites:|Summary of all failing)")):
        if m[1]:
            file = m[1].split()[-1]
        elif m[2] and not m[2].startswith(("Console", "Cannot log after")):
            broken = m[2] == "Test suite failed to run"
            spot = first(after, STACK, OUR_STACK)
            text = (told_by_expect(after) if not broken else "") or message(after)
            in_text = re.search(r"\((\d+):\d+\)", text) if broken else None
            seen += broken
            out.slips.append(Slip(re.split(r"[\\/]", file)[-1] if broken else m[2], file if broken or not spot else spot[1], int(in_text[1]) if in_text else int(spot[2]) if spot and not broken else 0, text, file))
    out.slips = list({(s.id, s.name): s for s in reversed(out.slips)}.values())[::-1]         # many failures are told twice
    out.failed = max(out.failed, 0) + min(seen, total("failed", suites))          # a file that does not even load counts as well
    out.ran += out.failed - total("failed")
    return out


def vitest(rows):
    ends = [m[1] for x in rows if (m := re.match(r"^\s*Tests\s+((?:\d+ [\w ]+(?: \| )?)+\(\d+\)|no tests)", x))]
    if not ends:
        return Found("vitest", ran=0) if any(re.match(r"^No test files found", x) for x in rows) else None
    total = lambda what: sum(number(what, x) for x in ends)
    out = Found("vitest", ran=total("passed") + total("failed"), failed=total("failed"), skipped=total("skipped") + total("todo"))
    broken = 0
    for m, after in blocks(rows, re.compile(r"^\s*FAIL\s+(?:\|.*?\|\s+)?(\S.*)$|^⎯{3,}.*$|^\s*Test Files\s")):
        if not m[1]:
            continue
        file, *names = m[1].split(" > ")
        file = file.split(" [ ")[0]
        spot = first(after, re.compile(r"^\s*(?:❯ (?:.* )?|File: )((?:[A-Za-z]:)?[^\s:][^:]*):(\d+):\d+$"), OUR_STACK)
        text = message(after[:3])
        if text.endswith(":"):
            text = message(after[:4])
        broken += not names
        out.slips.append(Slip(" > ".join(names) or re.split(r"[\\/]", file)[-1], spot[1] if spot else file, int(spot[2]) if spot else 0, text.split(" // Object.is")[0], file))
    out.slips = once(out.slips)
    out.failed, out.ran = out.failed + broken, out.ran + broken
    return out


def mocha(rows):
    good = [int(m[1]) for x in rows if (m := re.match(r"^\s+(\d+) passing\b", x))]
    if not good:
        return None
    count = lambda what: sum(int(m[1]) for x in rows if (m := re.match(rf"^\s+(\d+) {what}$", x)))
    out = Found("mocha", failed=count("failing"), skipped=count("pending"))
    out.ran = sum(good) + out.failed
    start = next((n for n, x in enumerate(rows) if re.match(r"^\s+\d+ failing$", x)), len(rows))
    for m, after in blocks(rows[start:], re.compile(r"^  \d+\) (.+)$")):
        title, rest = [m[1]], after
        if not m[1].endswith(":"):
            n = next((n for n, x in enumerate(after[:8]) if x.endswith(":")), -1)
            title, rest = title + [x.strip() for x in after[:n + 1]], after[n + 1:]
        spot = first(rest, STACK, OUR_STACK)
        out.slips.append(Slip(" > ".join(title).rstrip(":"), spot[1] if spot else "", int(spot[2]) if spot else 0, message(rest)))
    return out


def node(rows):
    """Node's own test runner, both ways it prints."""
    tests = [int(m[1]) for x in rows if (m := re.match(r"^(?:#|ℹ) tests (\d+)$", x))]
    if not tests:
        return None
    count = lambda what: sum(int(m[1]) for x in rows if (m := re.match(rf"^(?:#|ℹ) {what} (\d+)$", x)))
    out = Found("node", failed=count("fail") + count("cancelled"), skipped=count("skipped") + count("todo"))
    out.ran = count("pass") + out.failed
    for m, after in blocks(rows, re.compile(r"^\s*not ok \d+ - (.+)$|^\s*ok \d+ - ")):
        if m[1] and not first(after[:14], re.compile("failureType: 'subtestsFailed'")):
            spot, text = first(after[:14], re.compile(r"location: '(.+):(\d+):\d+'")), first(after[:14], re.compile(r"error: (?!\|-)['\"]?(.+?)['\"]?$"))
            long = next((after[n + 1:n + 8] for n, x in enumerate(after[:14]) if re.search(r"error: \|-$", x)), [])
            long = [x.strip() for x in long[:next((n for n, x in enumerate(long) if re.match(r"\s*(?:code|name|stack): ", x)), 8)] if x.strip()]
            out.slips.append(Slip(m[1], spot[1].replace("\\\\", "\\") if spot else "", int(spot[2]) if spot else 0, text[1] if text else " ".join(long[:2])))
    if not out.slips:
        start = next((n for n, x in enumerate(rows) if "failing tests:" in x), len(rows))
        for m, after in blocks(rows[start:], re.compile(r"^test at (.+):(\d+):\d+$")):
            name = first(after[:2], re.compile(r"^✖ (.+?)(?: \([\d.]+ms\))?$"))
            out.slips.append(Slip(name[1] if name else "", m[1], int(m[2]), message(after[1:])))
    return out


def cargo_test(rows):
    ends = [m for x in rows if (m := re.match(r"^test result: \w+\. (\d+) passed; (\d+) failed; (\d+) ignored", x))]
    if not ends:
        return None
    good, bad, skipped = (sum(int(m[n]) for m in ends) for n in (1, 2, 3))
    out, why = Found("cargo", ran=good + bad, failed=bad, skipped=skipped), {}
    for m, after in blocks(rows, re.compile(r"^thread '(.+?)'(?: \(\d+\))? panicked at (?:'(.*)', )?(.+?):(\d+):\d+:?$")):
        end = next((n for n, x in enumerate(after) if not x.strip() or x.startswith("note: ")), 4)
        text = m[2] or re.sub(r"\s+", " ", ", ".join(x.strip() for x in after[:min(end, 4)]))
        why.setdefault(m[1], (m[3], int(m[4]), text))
    out.slips = [Slip(m[1], *why.get(m[1], ("", 0, "")), m[1]) for x in rows if (m := re.match(r"^test (.+?)(?: - should panic)? \.\.\. FAILED$", x))]
    return out


def go_test(rows):
    done = [m for x in rows if (m := re.match(r"^(ok|FAIL)\s+(\S+)\s+(.+)$|^\?\s+\S+\s+(\[no test files\])$", x))]
    bad = [(n, m[1]) for n, x in enumerate(rows) if (m := re.match(r"^\s*--- FAIL: (\S+) \(", x))]
    if not done and not bad:
        return None
    out = Found("go")
    spot = re.compile(r"^\s+([^\s:]+\.go):(\d+): (.*)$")
    above = {name[:at.start()] for _, name in bad for at in re.finditer("/", name)}
    bad = [(n, name) for n, name in bad if name not in above]           # the test in it that failed says more
    for n, name in bad[:MOST]:
        end = next((i for i in range(n + 1, len(rows)) if re.match(r"^\s*(?:---|===|FAIL|ok\s|PASS|panic:)", rows[i])), len(rows))
        begin = next((i for i in range(n - 1, -1, -1) if re.match(rf"^=== RUN\s+{re.escape(name)}$", rows[i])), n)       # with -v it is told while it runs
        m = first(rows[n + 1:end], spot) or first(rows[begin:n], spot)
        out.slips.append(Slip(name, m[1] if m else "", int(m[2]) if m else 0, m[3] if m else "", name.split("/")[0]))
    for m, after in blocks(rows, re.compile(r"^panic: (.+?)(?: \[recovered.*)?$")):
        at = first(after, re.compile(r"^\s+((?:[A-Za-z]:)?\S.*\.go):(\d+)(?: |$)"), lambda m: not re.search(r"[\\/]src[\\/](?:runtime|testing)[\\/]", m[1]))
        blank = next((s for s in out.slips if not s.text), None)
        if blank:
            blank.text, blank.file, blank.line = "panic: " + m[1], at[1] if at else "", int(at[2]) if at else 0
        elif not out.slips:
            out.slips.append(Slip("", at[1] if at else "", int(at[2]) if at else 0, "panic: " + m[1]))
        break
    out.failed = max(len(bad), len(out.slips))
    if not out.failed and any(m[1] == "FAIL" for m in done):
        return None                                     # it did not get as far as a test: the compiler says why
    if not out.failed and not [m for m in done if m[1] == "ok" and "[no tests to run]" not in m[3]]:
        out.ran = 0
    return out


def dotnet(rows):
    ends = [m for x in rows if (m := re.match(r"^\s*(?:Passed|Failed|Skipped)!\s+- Failed:\s+(\d+), Passed:\s+(\d+), Skipped:\s+(\d+), Total:", x))]
    summary = first(rows, re.compile(r"^\s*Test summary: total: \d+, failed: (\d+), succeeded: (\d+), skipped: (\d+)"))
    if ends or summary:
        bad, good, skipped = (sum(int(m[n]) for m in ends or [summary]) for n in (1, 2, 3))
    elif first(rows, re.compile(r"^Total tests: \d+")):
        bad, good, skipped = (sum(int(m[1]) for x in rows if (m := re.match(rf"^\s+{w}: (\d+)$", x))) for w in ("Failed", "Passed", "Skipped"))
    else:
        return Found("dotnet", ran=0) if first(rows, re.compile(r"^No test (?:is available|matches the given)")) else None
    out = Found("dotnet", ran=good + bad, failed=bad, skipped=skipped)
    for m, after in blocks(rows, re.compile(r"^\s*(?:Failed|failed) ([^\s!-].*?) (?:\[[^\]]*\d ?m?s\]|\([\d.,sm ]+\))$|^\s*(?:Passed|Skipped) \S.* \[|^\s*(?:Failed!|Passed!|Total tests:|Test summary:)")):
        if m[1]:
            spot = first(after, re.compile(r" in ((?:[A-Za-z]:)?[^:]+):line (\d+)"))
            n = next((n for n, x in enumerate(after) if x.strip() == "Error Message:"), -1)
            text = next((x.strip() for x in after[n + 1:] if x.strip()), "")
            out.slips.append(Slip(m[1], spot[1] if spot else "", int(spot[2]) if spot else 0, told_by_expect(after[:20]) or text, m[1]))
    return out


def gradle(rows):
    done = first(rows, re.compile(r"^BUILD (SUCCESSFUL|FAILED) in "))
    end = first(rows, re.compile(r"^(\d+) tests? completed, (\d+) failed(?:, (\d+) skipped)?"))
    if not done and not end:
        return None
    if first(rows, re.compile(r"No tests found for given includes")):
        return Found("gradle", ran=0)
    out = Found("gradle")
    if end:
        out.failed, out.skipped = int(end[2]), int(end[3] or 0)
        out.ran = int(end[1]) - out.skipped
    elif not first(rows, re.compile(r"^> Task \S*:test\b(?! NO-SOURCE)")):
        return None                                     # nothing was tested, so there is nothing to say about tests
    for m, after in blocks(rows, re.compile(r"^(?!> )(\S.*?) > (.+) FAILED$")):
        why = first(after[:3], re.compile(r"^\s+(\S.*?) at (\S+\.\w+):(\d+)$"))
        name = m[2].split(" > ")[-1]
        test = f"{m[1]}.{name.removesuffix('()')}" if re.fullmatch(r"\w+(?:\(\))?", name) and re.fullmatch(r"[\w.$]+", m[1]) else ""
        out.slips.append(Slip(name, why[2] if why else "", int(why[3]) if why else 0, why[1].rsplit(".", 1)[-1] if why else "", test))
    return out if out.failed or done[1] == "SUCCESSFUL" else None


def maven(rows):
    ends = [m for x in rows if "Time elapsed" not in x and (m := re.match(r"^(?:\[\w+\] )?Tests run: (\d+), Failures: (\d+), Errors: (\d+), Skipped: (\d+)", x))]
    if not ends:
        return Found("maven", ran=0) if first(rows, re.compile(r"No tests (?:matching pattern .* )?were executed")) else None
    ran, bad, wrong, skipped = (sum(int(m[n]) for m in ends) for n in (1, 2, 3, 4))
    out = Found("maven", ran=ran - skipped, failed=bad + wrong, skipped=skipped)
    for x in rows:
        m = re.match(r"^\[ERROR\]   ([\w$]+)\.([\w$]+)(?:\(.*?\))?(?::(\d+))?(?:->\S+)*(?: » | )?(.*)$", x)
        if m:
            out.slips.append(Slip(m[2], m[1].split("$")[0] + ".java", int(m[3] or 0), m[4], f"{m[1]}#{m[2]}"))
    out.slips = once(out.slips)
    return out


def ctest(rows):
    end = first(rows, re.compile(r"^\d+% tests passed, (\d+) tests? failed out of (\d+)"))
    if not end:
        return Found("ctest", ran=0) if first(rows, re.compile(r"^No tests were found!!!")) else None
    return Found("ctest", ran=int(end[2]), failed=int(end[1]), slips=[Slip(m[1], text=m[2].casefold() if m[2] != "Failed" else "", id=m[1]) for x in rows if (m := re.match(r"^\s+\d+ - (.+?) \(([\w *]+)\)", x))])


# ---- those that read code -------------------------------------------------------
PLACE = r"((?:[A-Za-z]:)?[^\s:(][^:(]*)"
SHAPES = [(re.compile(p), tool) for p, tool in (
    (r"^\s*(?:\d+>)?((?:[A-Za-z]:)?[^\s:(][^:]*?)\((\d+)(?:,\d+)*\) ?: (?:fatal )?(?P<how>error|warning) (?P<code>[A-Z]+\d+) ?: (?P<text>.+?)(?: \[[^\[\]]+proj(?:::.*)?\])?$", "msbuild"),       # tsc, C#, MSVC
    (rf"^\s*{PLACE}:(\d+):\d+ - (?P<how>error|warning)(?: TS\d+)?: (?P<text>.+)$", "typescript"),                      # tsc for people, pyright
    (rf"^{PLACE}:(\d+):(?:\d+:)? (?:fatal )?(?P<how>error|warning): (?P<text>.+)$", "compiler"),                       # gcc, clang, javac, mypy, swift
    (rf"^\[(?P<how>ERROR)\] {PLACE}:\[(\d+),\d+\] (?P<text>.+)$", "maven"),
    (r"^e: (?:file:///?)?((?:[A-Za-z]:)?[^\s:][^:]*):(?: \()?(\d+)[:,] ?\d+\)?:? (?P<text>.+)$", "kotlin"),
    (r"^(?:vet: )?((?:[A-Za-z]:)?[^\s:][^:]*\.go):(\d+):(?:\d+:)? (?P<text>.+)$", "go"),
    (rf"^{PLACE}:(\d+):\d+: (?P<code>[A-Z]+\d+) (?:\[\*\] )?(?P<text>.+)$", "ruff"),                                   # ruff, flake8
    (rf"^(?:.*?ld(?:\.\w+)?: )?{PLACE}:(\d+): (?P<text>undefined reference to .+)$", "linker"))]
NOWHERE = re.compile(r"^\s*(?:\d+>)?((?:[A-Za-z]:)?[^:]{1,200}?) ?: (?:fatal )?error ([A-Z]+\d+) ?: (.+?)(?: \[[^\[\]]+proj\])?$")         # LINK : fatal error LNK1104


def code(rows):
    """Compilers and type checkers: most write file, line and message on one line, in a handful of shapes."""
    out, warned, tool = [], 0, ""
    for x in rows:
        hit = next(((m, t) for rule, t in SHAPES if (m := rule.match(x))), None) if ":" in x else None
        if hit:
            m, t = hit
            got = m.groupdict()
            if (got.get("how") or "error").casefold() == "warning":
                warned += 1
                continue
            file, line = [g for n, g in enumerate(m.groups(), 1) if n not in [m.re.groupindex.get(k) for k in ("how", "code", "text")]][:2]
            tool = tool or t
            out.append(Slip("", file.strip(), int(line), got["text"].strip()))
        elif " error " in x and (m := NOWHERE.match(x)):
            tool = tool or "msbuild"
            out.append(Slip("", "" if m[1].strip().isupper() else m[1].strip(), 0, m[3]))
    out = once(out)
    end = first(rows, re.compile(r"^\s+(\d+) Warning\(s\)"))
    return Found(tool or "compiler", False, failed=len(out), warnings=int(end[1]) if end else warned, slips=out) if out or warned or end else None


def rust(rows):
    out, warned = [], 0
    if not any(re.match(r"^\s*(?:Compiling|Checking|Finished|Updating|Blocking) |^error(?:\[E\d+\])?: ", x) for x in rows):
        return None
    for m, after in blocks(rows, re.compile(r"^(error|warning)(?:\[(\w+)\])?: (.+)$")):
        if m[1] == "warning":
            total = re.search(r"generated (\d+) warnings?", m[3])
            warned += int(total[1]) if total else 0
            continue
        if re.match(r"could not compile|aborting due to|test failed, to rerun|\d+ targets? failed|build failed", m[3]):
            continue
        spot = first(after[:4], re.compile(r"^\s*--> (.+?):(\d+):\d+"))
        out.append(Slip("", spot[1] if spot else "", int(spot[2]) if spot else 0, m[3]))
    out = once(out)
    return Found("cargo", False, failed=len(out), warnings=warned, slips=out)


def eslint(rows):
    end = [m for x in rows if (m := re.match(r"^\W*(\d+) problems? \((\d+) errors?, (\d+) warnings?\)", x))]
    if not end:
        return None
    out, file = Found("eslint", False, failed=sum(int(m[2]) for m in end), warnings=sum(int(m[3]) for m in end)), ""
    for x in rows:
        if re.match(r"^(?:[A-Za-z]:)?[^\s:][^:]*\.\w+$", x):
            file = x
        elif file and (m := re.match(r"^\s+(\d+):\d+\s+error\s+(.+?)(?:\s{2,}\S+)?$", x)):
            out.slips.append(Slip("", file, int(m[1]), m[2]))
    return out


TESTS, READERS = (pytest, unittest, jest, vitest, mocha, node, cargo_test, go_test, dotnet, maven, gradle, ctest), (eslint, rust, code)


def read(text, ended):
    """What came of it. ended: the number the program ended with. Nothing when nobody here knows this kind of output."""
    rows = clean(text)
    tests = [f for f in (tool(rows) for tool in TESTS) if f]
    best = next((f for f in tests if f.failed), None)
    if best is None and ended:                          # the tests are fine or never ran, so something else stopped it
        best = next((f for f in (tool(rows) for tool in READERS) if f and f.failed), None)
    best = best or next(iter(sorted(tests, key=lambda f: -(f.ran or 0))), None) or next((f for f in (tool(rows) for tool in READERS) if f), None)
    if best:
        best.slips = best.slips[:MOST]
    return best


# ---- when nobody knows the output -----------------------------------------------
CHATTER = re.compile(r"^\s*(?:npm (?:error|ERR!|warn|notice)|error Command failed|info Visit|.*ELIFECYCLE|A complete log|make(?:\[\d+\])?: |error: Recipe |ninja: build stopped|\$ |> |at |Picked up |Node\.js v|[\W_]*$)")
MISSING = re.compile(r"^(?:.*?')?([\w@./-]+)' is not recognized as an internal or external command|^(?:/bin/)?sh: (?:\d+: |line \d+: )?([\w@./-]+): (?:command )?not found|No module named '?([\w.]+)'?$|^.*?([\w./-]+): No such file or directory$")


def last(text):
    """The line that most likely says why, out of the end of any output."""
    rows = [x.strip() for x in clean(text) if x.strip()]
    gone = next((m for x in reversed(rows[-40:]) if (m := MISSING.search(x)) and (m[1] or m[2])), None)
    if gone:
        return f"{gone[1] or gone[2]} was not found. The packages of this project may not be installed yet"
    rows = [x for x in rows if not CHATTER.match(x)][-40:]
    return next((x for x in reversed(rows) if re.search(r"(?i)\b(?:error|exception|failed|failure|fatal|cannot|denied|missing)\b|\w+Error\b", x)), rows[-1] if rows else "")


def idle(text):
    """The target for which make did nothing at all, because a file or folder of that name is there."""
    m = re.search(r"^make: ['`]([\w.-]+)' is up to date\.\s*$", "\n".join(clean(text)), re.M)
    return m[1] if m else ""


# ---- out loud -------------------------------------------------------------------
def many(n, what):
    return f"{n} {what}{'s' * (n != 1)}"


def short(text, most=160):
    """One line that can be listened to: no long paths, no numbers in hex, and it ends at a word."""
    text = re.sub(r"(?<![\w:/\\.])(?:[A-Za-z]:)?[\\/]?(?:[\w.@+-]+[\\/]){2,}([\w.@+-]+)", r"\1", " ".join(str(text).split()))
    text = re.sub(r"\b0x[0-9a-fA-F]{6,}\b|\b(?=[0-9a-f]*\d)[0-9a-f]{12,}\b", "a long number", text).replace("`", "").replace(" [ERR_ASSERTION]", "").replace("===", "==").rstrip(" .:,")
    return text if len(text) <= most else text[:most].rsplit(" ", 1)[0].rstrip(" .:,") + " and so on"


def name(raw):
    """"test_handles_empty[None]" is "handles empty, case None"."""
    raw = " ".join(str(raw).split())
    if re.search(r" [›>] ", raw):
        return short(": ".join(x.strip() for x in re.split(r" [›>] ", raw)[-2:]), 80)
    if re.fullmatch(r"[\w.-]+\.(?:py|[cm]?[jt]sx?)", raw):
        return raw                                      # a file that does not even load
    raw, _, case = raw.partition("[")
    raw = raw.replace("/", "::").rstrip(":")
    if " " not in raw:
        raw = re.split(r"::|\.", raw)[-1].split("(")[0] or raw
        raw = re.sub(r"^[Tt]est_*(?=\w)", "", raw) if not re.match(r"^[Tt]est[a-z]", raw) else raw
        raw = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", raw.replace("_", " ").replace("-", " ")).strip()
        raw = raw if raw.isupper() else re.sub(r"\b[A-Z](?=[a-z])", lambda m: m[0].lower(), raw)
    return short(raw + (f", case {case.rstrip(']')}" if case else ""), 80)


def where(slip):
    file = re.split(r"[\\/]", slip.file)[-1]
    return (f"{short(file, 60)} line {slip.line}" if slip.line else short(file, 60)) if file else ""


def one(slip, most=160):
    """"Handles empty, in test_parser.py line 14: assert 3 == 4"."""
    who = name(slip.name) if slip.name else ""
    at = where(slip) if where(slip) != who else ""
    head = ", ".join(x for x in (who, f"in {at}" if at else "") if x)
    text = short(slip.text, most)
    return f"{head}: {text}" if head and text else head or text


def names(slips, most=5):
    said = list(dict.fromkeys(name(s.name) for s in slips if s.name))
    more = len(said) - most
    said = said[:most] if more > 0 else said
    return ", ".join(said) + f" and {more} more" if more > 0 else " and ".join(filter(None, [", ".join(said[:-1]), said[-1]])) if said else ""

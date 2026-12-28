"""What a terminal says about the coding agent in it: which one, how it is doing, and what it wants to know.

These programs draw their screen anew all the time, and only the lowest part is them speaking: the box to type into, or a question in its place.
Everything above is history, and may hold anything at all, such as a file with a pretend question in it. So it is read from the bottom up.
Two mistakes are possible, and they do not weigh the same. A pretend question taken for a real one only means that nothing is typed.
A real one that goes unnoticed could be answered by what is typed. So whoever types asks for free(), which is true only when nothing speaks against it.
"""
import re
import unicodedata
from dataclasses import dataclass, field

NAMES = dict(claude="Claude Code", codex="Codex", gemini="Gemini", copilot="Copilot", opencode="opencode", aider="aider")
SIDES = re.compile(r"^[\s│┃║|]*|[\s│┃║|]*$")
LINE = re.compile(r"^\s{0,2}[╭╰┌└├]?[─━═╌▔▁]{12,}.{0,60}$")                     # may have a name in it: "──── my chat ──"
OPTION = re.compile(r"^\s*(?P<mark>[❯›●>▶]?)\s*(?:\[[ x✔✓]\]\s*)?(?P<n>\d{1,2})[.)]\s+(?P<says>\S.*)$")
FOOT = re.compile(r"(?i)\? for shortcuts|shift\+tab|⇧tab|to cycle\)|\bcontext\b.*(?:left|used)|\d+% (?:left|used|context)|esc to |esc interrupt|esc again|ctrl[+-]\w|⌃\w|tab to |tab twice|enter to |"
                  r"(?:bypass permissions|accept edits|plan mode|auto mode)\b|/ (?:for )?commands|@ to mention|for commands|no sandbox|/model|(?:\w+[-.])+\w+ .*· [~/\\\w]|auto-?update|messages? limit|tokens?\b|\bquota\b")
ASKED = re.compile(r"(?i)\b(?:do you want to|would you like to|may i|allow (?:execution|this|command|edit|access)|apply this change|do you trust|permission required|is this (?:ok|a project you)|implement this plan|"
                   r"run (?:this|shell) command|add .+ to the chat|proceed\?|create new file|edit the files|want(?:s)? to (?:run|use|fetch|edit|execute|read|write))")
YESNO = re.compile(r"(?i)^(?:yes|no|allow|deny|reject|accept|decline|approve|don'?t|modify with|cancel)\b")
TYPED = re.compile(r"(?i)\(y\)es/\(n\)o.*\]:?\s*\S{0,12}$|[\[(]y(?:es)?/n(?:o)?(?:/\w+)*[\])]\s*(?:\[\w+\])?\s*[:?>]?\s*\S{0,5}$")       # the letters are typed: aider, and what installers ask
SECRET = re.compile(r"(?i)(?:pass(?:word|phrase|code)|\bpin|token|api key|(?:verification|security|2fa) code)\b[^\n]{0,60}[:?>]\s*$")
WAITS = re.compile(r"(?i)\b(?:enter to (?:select|submit|confirm)|enter (?:select|choose|confirm|submit|toggle)|esc (?:to cancel(?!, ?\d)|back|skip|dismiss|to exit|to go back))\b|⇆ ?select")       # how a dialog without numbers ends
WORK = re.compile(r"(?i)esc (?:again )?(?:to )?interrupt|\(esc to cancel, ?\d|^\s*(?:[^\w\s] )?thinking\b.*esc to cancel|^\s?[^\w\s●⏺•⎿└├│┃>❯›✦$#-]\s+[^\s(].{0,90}…\s*(?:\(.*)?$|^\s?[^\w\s]\s+waiting for \d+ |^[░█ ]*\s*(?:waiting for|updating repo map)\b")
CANCEL = re.compile(r"(?i)^ ?[^\w\s] .{0,90}\(esc to cancel\b")          # Copilot at work: the sign in front turns, and is now and then the one of an answer
SPINS = re.compile(r"^[\u2801-\u28ff] |^✦ +Working\b")                    # the name of the window while Claude Code, Codex and Gemini work
DONE = re.compile(r"(?i)^\s?[^\w\s●⏺•⎿>❯›$#-]\s+\w+ for (?:\d+[hms] ?)+\b|^\s*[─━ ]*worked for \d")
LIMIT = re.compile(r"(?i)^\W*(?:(?:api )?error:? *)?(?:you(?:['’]ve| have) (?:hit|reached) your\b.{0,40}\blimit|(?:claude|codex|usage|session|weekly|5-hour|daily|rate|quota)\b.{0,30}\blimit (?:reached|exceeded)|usage limit reached|quota exceeded|you exceeded your current quota)")
WRONG = re.compile(r"^\W*(?:API Error|(?:\[API )?Error:|stream disconnected|stream error|unexpected status|Connection (?:error|closed)|Unable to connect|litellm\.\w+)")
BROKE = re.compile(r"(?i)^\W*(?:interrupted(?: by user)?\b|conversation interrupted|request cancelled|\^C ?KeyboardInterrupt)")
SHELL = re.compile(r"^(?:\([\w.-]+\) ?)?(?:PS )?[A-Za-z]:\\[^<>|*?\"]*>|^PS [~/][^>]*>|^[\w.-]+@[\w.-]+:.*[$#%]|^[$%➜] ?$")
# With an exclamation mark there, what is typed runs as a command. So that is no box here.
BOX = dict(claude=r"[❯>›]", codex=r"›", gemini=r"[>*]", copilot=r"[❯>›]", opencode=r"[❯>›]", aider=r"(?:(?:ask|architect|code|context|help|patch|whole|udiff(?:-simple)?|diff(?:-fenced)?|editor-[a-z-]+) ?)?(?:multi ?)?>")       # aider: not every name, or "PS>" and "sqlite>" of a program after it would be one
HINT = re.compile(r"(?i)^(?:ask \w+ to do anyth|ask anything|type your message|type @|enter @|describe a task|try \"|use /\w+|message (?:codex|claude|copilot))|^press .* to edit queued")
TOOL = re.compile(r"^(?:[A-Z][\w. -]{0,40}\(|(?:Bash|Explored|Exploring|Ran|Running|Edited|Added|Deleted|Called|Calling|Viewed|Queued|Searched|Searching|Read|Reading|Messages|Waited|Updated? (?:Plan|Todos)|Update|Write|Web Search|Listed|"
                  r"Questions \d|You (?:approved|denied)|Created|Tip:|Working)\b(?! (?:the|a|an|it|all|your|this|that|and|on)\b))")
CUT = re.compile(r"(?i)\[?… ?\+?\d+ (?:more )?lines|\.\.\. (?:first |last )?\d+ (?:lines )?hidden|too (?:large|long) to|ctrl\+o\)? to (?:expand|show)")
KNOWN = {        # (what only it shows at the very bottom, what it shows anywhere, how it names the window)
    "claude": (r"tab to amend|chat about this|ctrl\+e to explain|⏵⏵|⏸ |tell claude|claude (?:wants|needs)|\bclaude code\b", r"Claude Code v\d|^[⏺●] |⎿ |^[✻✽✶✳✢] ", r"^[✳⠂⠐✶✻] |\bclaude\b"),
    "codex": (r"tell codex|ask codex|press enter to confirm or|⌃g view all|\bgpt-[\w.-]+ .*· |tab to queue message|enter to submit answer|\d+% context left", r"OpenAI Codex|^• |^■ |^› ", r"\bcodex\b"),
    "gemini": (r"@path/to/file|no, suggest changes|\bgemini-[\w.-]+|allow execution of|apply this change\?|press ctrl-o to show|\d+ GEMINI\.md", r"Gemini CLI|^\s?✦ ", r"\bgemini\b|^[◇✋✦] "),
    "copilot": (r"tell copilot|\bcopilot\b|@ to mention files|approve .+ for the rest of the running session|remember this folder for future", r"GitHub Copilot|Copilot CLI|Copilot v\d", r"\bcopilot\b"),
    "opencode": (r"esc interrupt|esc again to interrupt|△ |allow always|ctrl\+p commands|ask anything…", r"^\s*▣ |\bopencode\b", r"\bopencode\b|^OC \|"),
    "aider": (r"\(y\)es/\(n\)o|^(?:[\w-]+ )?> ?$|waiting for (?:\w+/)?[\w.-]+$", r"Aider v\d|^Tokens: [\d.]+k? sent|^Applied edit to |^Repo-map: ", r"\baider\b")}
KNOWN = {who: [re.compile(x, re.I | re.M) for x in three] for who, three in KNOWN.items()}


@dataclass
class Seen:
    who: str
    state: str = "unclear"          # working, ready, asking, limit, error, broken off, unclear
    ask: dict = field(default_factory=dict)     # kind (permission, choice, secret), what, body, options, cut, odd
    answer: str = ""
    cut: bool = False               # the answer begins above what can be read
    why: str = ""                   # the line about a limit or a mistake
    box: tuple = ()                 # first and last line of the place to type
    draft: str = ""                 # what stands in it, as far as that can be told from its own hint
    near: bool = False              # right above it stands something that looks like a question

    @property
    def name(self):
        return NAMES[self.who]


bare = lambda x: SIDES.sub("", x)
rule = lambda x: bool(LINE.match(x)) or bool(x.strip()) and not bare(x).strip("─━═╌▔▁▀▄╭╮╰╯┌┐└┘╹ ")
nothing = lambda x: not bare(x) or rule(x)


def which(rows, title):
    """The agent all this belongs to. What stands at the bottom counts most: a file that is shown further up may talk about any of them."""
    low = []
    for x in reversed(rows):
        if len(low) < 9 and (x := bare(x)):
            low.insert(0, x)
    low, all_ = "\n".join(low), "\n".join(rows)
    points = {who: 5 * bool(foot.search(low)) + 2 * bool(name.search(title)) for who, (foot, _, name) in KNOWN.items()}
    points = {who: n and n + 2 * bool(KNOWN[who][1].search(all_)) for who, n in points.items()}          # the whole screen alone is never enough, and reading it takes the longest
    best = max(points, key=points.get)
    return best if points[best] >= 3 and sum(p == points[best] for p in points.values()) == 1 else None


def place(rows, who, at=None):
    """The box to type into, if it is there and nothing but hints stands below it: (first, last) line."""
    mark = re.compile(rf"^[ │┃|]{{0,3}}{BOX[who]}(?:\s|$)")
    end = len(rows) - 1
    for n in range(end, max(-1, end - 24), -1):
        if who == "opencode" and re.match(r"^\s*[┃│]\s+Ask anything…", rows[n]) or mark.match(rows[n]) and not OPTION.match(bare(rows[n])):
            last = n
            while last < end and rows[last + 1].strip() and not rule(rows[last + 1]) and (at is not None and last < at or rows[last + 1].startswith("  ")) and not FOOT.search(rows[last + 1]):
                last += 1
            under = [x for x in rows[last + 1:] if not nothing(x)]
            if who == "claude" and not (n and rule(rows[n - 1])):          # it always has a line over it. A lone ❯ is what he said before, or part of a question
                return ()
            if len(under) > 6 or any(re.match(r"\W*\d{1,2}[.)]\s", x) or WAITS.search(x) or TYPED.search(x) or re.search(r"(?i)allow (?:once|always)|\breject\b", x) or (ASKED.search(x) or YESNO.match(bare(x))) and not FOOT.search(x) for x in under):
                return ()
            if who == "aider" and last < end or who == "codex" and rows[n][0] == " ":            # Codex has it at the left edge
                return ()
            return n, last
    return ()


def menu(rows):
    """The lowest list of numbered choices with a mark at one of them: the lines they stand on."""
    end, found = len(rows) - 1, []
    n = next((i for i in range(end, max(-1, end - 40), -1) if OPTION.match(bare(rows[i]))), None)
    while n is not None:
        found.insert(0, n)
        if int(OPTION.match(bare(rows[n]))["n"]) == 1:
            break
        n = next((i for i in range(n - 1, max(-1, n - 6), -1) if OPTION.match(bare(rows[i]))), None)
    parts = [OPTION.match(bare(rows[i])) for i in found]
    counted = [int(p["n"]) for p in parts] == list(range(1, len(parts) + 1))
    return found if parts and (counted or len(parts) > 1) and any(p["mark"] for p in parts) else []


def question(rows, first, picks, who):
    """What it wants to know: everything between the beginning of the question and the choices. first: the line of the first choice."""
    q = next((i for i in range(first - 1, max(-1, first - 70), -1) if bare(rows[i]).endswith("?") and (ASKED.search(rows[i]) or i >= first - 6)), None)
    top = next((i for i in range((first if q is None else q) - 1, -1, -1) if re.match(r"^[╭┌]?[─━]{12,}", rows[i])), None)
    if who == "codex":          # here the question stands above what it is about
        start = next((i for i in range(first - 1, -1, -1) if re.match(r"^  (?:Would you|Do you|Question \d|Implement|\S.*\?$)", rows[i])), None)
        far = next((i for i in range(first - 1, -1, -1) if re.match(r"^[•■] ", rows[i])), 0)
        others = [i for i in range(far, first) if i != start and re.match(r"^  (?:Would you like|Do you want)", rows[i])]
        q, body = start, rows[(first if start is None else start) + 1:first]
        if start is not None and re.match(r"^  Question \d", rows[start]):
            q, body = None, rows[start + 1:first]
        found, odd = start is not None, bool(others)
    else:
        found, odd = top is not None, False
        if found and who == "gemini":           # what it is about has a frame of its own inside or before the question
            top = next((i for i in range(top, max(-1, top - 60), -1) if re.match(r"^╭", rows[i])), top)
        if found:                   # between two lines from edge to edge stands one question. Is there a third, somebody drew it
            over = next((i for i in range(top - 1, max(-1, top - 60), -1) if re.match(r"^[⏺●•✦❯>] ?\S", rows[i]) or re.match(r"^─{12,}", rows[i])), None)
            if over is not None and re.match(r"^─{12,}", rows[over]) and who != "gemini":
                top, odd = over, True
        body = rows[(top + 1 if found else max(0, (first if q is None else q) - 20)):first if q is None else q]
        body += rows[q + 1:first] if q is not None else []
    text = [bare(x) for x in body if not nothing(x)]
    text = [x for x in text if not CUT.search(x)]
    cut = not found or any(CUT.search(x) for x in body)
    odd = odd or any(ASKED.search(x) and x.endswith("?") or OPTION.match(x) and OPTION.match(x)["mark"] for x in text)
    options = []
    for at, line in enumerate(picks):
        says = OPTION.match(bare(rows[line]))["says"].strip()
        until = picks[at + 1] if at + 1 < len(picks) else line + 3
        if len(rows[line].rstrip()) > 60:           # a long one goes on in the next line
            says += "".join(" " + bare(x) for x in rows[line + 1:until] if x.startswith("     ") and not nothing(x) and not WAITS.search(x))
        options.append(re.sub(r"\s+\((?:\w|esc|shift\+tab)\)$", "", says))
    what = bare(rows[q]) if q is not None else ""
    if what and q > 0 and not re.match(r"[A-Z\"'(]", what) and text:         # the question itself went over two lines
        what = f"{text.pop()} {what}"
    allows = bool(ASKED.search(what)) or sum(bool(YESNO.match(x)) for x in options) >= max(1, len(options) - 1)
    return dict(kind="permission" if allows else "choice", what=what, body=text, options=options, numbers=[int(OPTION.match(bare(rows[line]))["n"]) for line in picks], cut=cut or not picks or int(OPTION.match(bare(rows[picks[0]]))["n"]) != 1, odd=odd)


def answer(rows, who, end):
    """What it said last, above this line, and whether its beginning is out of sight."""
    if who == "aider":          # nothing marks it, it stands between what he asked and the count of words
        stop = next((i for i in range(end - 1, -1, -1) if re.match(r"^Tokens: ", rows[i])), None)
        if stop is None:
            return "", False
        start = next((i for i in range(stop - 1, -1, -1) if re.match(r"^(?:[\w-]+ ?)?> \S", rows[i])), None)
        return "\n".join(rows[(0 if start is None else start + 1):stop]).strip(), start is None
    if who == "opencode":
        stop = next((i for i in range(end - 1, -1, -1) if re.match(r"^\s*▣ ", rows[i])), None)
        if stop is None:
            return "", False
        start = next((i for i in range(stop - 1, -1, -1) if re.match(r"^\s*(?:[┃│]|[→✱⚙$~] )", rows[i])), None)
        return "\n".join(x.strip() for x in rows[(0 if start is None else start + 1):stop]).strip(), start is None
    marks = dict(claude="⏺●", codex="•", gemini="✦", copilot="●")[who]
    his = re.compile(r"^ ?[❯>›] \S")
    for n in range(end - 1, -1, -1):
        if his.match(rows[n]) and not OPTION.match(bare(rows[n])):
            return "", False                    # he asked something, and nothing came after it yet
        m = re.match(rf"^ ?[{marks}] +(\S.*)$", rows[n])
        if m and not TOOL.match(m[1]):
            out = [m[1]]
            for x in rows[n + 1:end]:
                if x.strip() and not x.startswith("  ") or DONE.match(x) or WORK.search(x) or re.match(r"^\s*[⎿└]", x):
                    break
                out.append(x.strip())
            return "\n".join(out).strip(), False
    top = any(re.search(r"Claude Code v\d|OpenAI Codex|Gemini CLI v|Copilot (?:CLI )?v", x) for x in rows)      # it has only just begun
    return "", not top and not any(his.match(x) for x in rows[:end]) and any(x.startswith("  ") and x.strip() for x in rows[:end])


def inside(rows, first, who):
    """Does a question begin above this box that did not end? Then the box is drawn into it: its real choices can be too mangled to be told, its upper edge stands at the left."""
    for n in range(first - 2, -1, -1):
        x = rows[n]
        if re.match(r"^ ?[⏺●•✦❯›>] \S" if who == "gemini" else r"^[⏺●•✦❯›>] \S|^Tokens: ", x) and not (x.strip()[0] in ("❯›>●" if who == "gemini" else "❯›>") and OPTION.match(x)):          # that one can be a choice
            return False
        if who == "codex" and re.match(r"^  (?:Would you like to (?:run|make|grant)|Do you want to approve|Question \d+/\d|Implement this plan)", x):
            return True
        if who == "claude" and re.match(r"^─{40,}", x) and not any(re.match(rf"^{BOX[who]}(?:\s|$)", y) for y in (rows[n - 1] if n else "", rows[n + 1])):      # not what is left of an older box
            return True
        if who == "gemini" and re.match(r"^\w.*\?$", x):         # its answers stand further to the right
            return True
        if who in ("gemini", "copilot", "aider") and re.match(r"^ ?[╭│╰└]", x):
            return x.strip()[0] in "╭│"
    return False


def ended(rows, at, before):
    """Is the shell back? Then all that stands above is only what was."""
    return bool(SHELL.match(bare(rows[-1])) and (at is None or at >= len(rows) - 1) or SHELL.match(before.strip()))


def there(lines, title="", at=None, before=""):
    """The lines that count, and the agent they belong to, or nothing. at: the line with the cursor, before: what stands in front of it there."""
    rows = [str(x).replace("\u00a0", " ").rstrip() for x in lines]
    while rows and not rows[-1]:
        rows.pop()
    return rows, None if not rows or ended(rows, at, before) else which(rows, title)


def look(lines, title="", at=None, before="", known=None):
    """How the agent in there is, or nothing if there is none. known: which one it was a moment ago, for when what is typed hides what tells it."""
    rows, who = there(lines, title, at, before)
    who = who or known
    if not who or not rows or known and ended(rows, at, before):
        return None
    seen, box, picks = Seen(who), place(rows, who, at), menu(rows)
    low = [x for x in rows[-6:] if not nothing(x)]
    if picks and not (box and box[0] > picks[-1]) and len([x for x in rows[picks[-1] + 1:] if not nothing(x)]) <= 7:
        seen.state, seen.ask = "asking", question(rows, picks[0], picks, who)
        return seen
    if not box:
        ends = bare(rows[-1])
        plain = lambda kind, what, body=(), options=(): dict(kind=kind, what=what, body=list(body), options=list(options), cut=False, odd=False)
        if SECRET.search(ends):
            seen.state, seen.ask = "asking", plain("secret", ends)
        elif TYPED.search(ends):
            over = [bare(x) for x in rows[-5:-1] if x.strip()]
            seen.state, seen.ask = "asking", plain("permission", re.sub(r"\s*\(Y\)es/.*", "", ends) or ends, over[-1:] if who == "aider" else ())
        elif who == "opencode" and (n := next((i for i in range(len(rows) - 1, -1, -1) if "△" in rows[i]), None)) is not None:
            body = [bare(x) for x in rows[n + 1:] if not nothing(x)]
            stop = next((i for i, x in enumerate(body) if re.search(r"Allow once|⇆|enter confirm", x)), len(body))
            seen.state, seen.ask = "asking", plain("permission", bare(rows[n]).lstrip("△ "), body[:stop], [x for x in ("Allow once", "Allow always", "Reject") if any(x in y for y in body)])
        elif any(WORK.search(x) for x in low):
            seen.state = "working"
        elif any(WAITS.search(x) or ASKED.search(x) for x in low):
            seen.state, seen.ask = "asking", plain("choice", next((bare(x) for x in reversed(rows[-14:]) if bare(x).endswith(("?", ":"))), ""))
        return seen
    first, last = box
    seen.box = box
    seen.draft = " ".join(re.sub(rf"^{BOX[who]}\s?", "", bare(x)) if i == 0 else bare(x) for i, x in enumerate(rows[first:last + 1])).strip()
    seen.draft = "" if HINT.match(seen.draft) else seen.draft
    since = next((n for n in range(first - 1, -1, -1) if re.match(r"^[⏺●•✦] \S", rows[n]) and not OPTION.match(rows[n])), 0)          # what stood before its last words is over
    over = [bare(x) for x in rows[since:first] if not nothing(x)][-5:]
    yesno = [m and m[0].casefold() for m in (YESNO.match(re.sub(r"^(?:[^\w\s]\s*)?(?:\d{1,2}[.)]\s*)?", "", x)) for x in over)]       # two different ones: "No test failed" and "No warnings" are no choice
    said = who in ("claude", "copilot") and picks and re.match(r"^[⏺●] ", rows[picks[0]])         # an answer that begins with a list
    seen.near = (inside(rows, first, who) or bool(picks) and not said and all(nothing(x) or FOOT.search(x) or WAITS.search(x) for x in rows[picks[-1] + 1:first]) or
                 any(TYPED.search(x) or WAITS.search(x) and not (who == "copilot" and CANCEL.match(x)) for x in over) or any(x and y and x != y for x, y in zip(yesno, yesno[1:])))
    seen.state = "ready"
    end = first
    if any(WORK.search(x) for x in rows[last + 1:]):
        seen.state = "working"
    for n in range(first - 1, max(-1, first - 30), -1):         # what it is doing stands under the last thing it said
        x = rows[n]
        if who == "copilot" and CANCEL.match(x):
            seen.state, end = "working", n
            break
        if DONE.match(x) or re.match(r"^ ?[⏺●✦] ", x) or re.match(r"^[•] ", x) and not WORK.search(x) and not re.match(r"^• (?:Queued|Messages to)", x) or who != "claude" and re.match(r"^ ?[❯›>] \S", x):        # in Claude Code what he said meanwhile waits below that line
            break
        if WORK.search(x):
            seen.state, end = "working", n
            break
    seen.answer, seen.cut = answer(rows, who, end)
    if seen.state == "ready":
        for x in [x for x in rows[max(0, first - 12):first] if not nothing(x) and not DONE.match(x)][-4:]:
            for what, how in (("limit", LIMIT), ("error", WRONG), ("broken off", BROKE)):
                if how.match(x):
                    seen.state, seen.why = what, re.sub(r"^\W+", "", x)
    if seen.state == "ready" and SPINS.match(title):            # while Codex writes its answer, only the name of the window says that it goes on
        seen.state = "working"
    return seen


def ticks(sign):
    """Is a clock running in the lines that a yes would be about? Then none holds, because they are different ones a second later."""
    if isinstance(sign, tuple):       # earlier versions gave the two halves of the cursor line separately
        before, after, above = sign
        sign = [*above, before + after]
    elif sign and len(sign) >= 2 and sign[-1].startswith(sign[0]):
        sign = sign[1:]              # the prefix only marks the cursor. Read the clock on the complete line.
    return any(WORK.search(x) and re.search(r"\b\d+ ?[ms]\b", x) for x in sign or ())


def behind(term, seen):
    """Is it a choice of a list that stands in what looks like the box? A pale hint behind the cursor is one line, and no yes or no."""
    rest = [bare(term.lines[term.at][len(term.before):]), *map(bare, term.lines[term.at + 1:seen.box[1] + 1])]
    return any(rest[1:]) or bool(YESNO.match(rest[0]))


def guarded(term, seen):
    """TerpPilot drops a yes when the lines at the cursor changed meanwhile. That catches a question that comes up while he is thinking only if the cursor is in the box."""
    return bool(seen.box and seen.box[0] <= term.at <= seen.box[1] and term.sign())


# ---- as it can be said ----------------------------------------------------------
HIDE = [(re.compile(p), to) for p, to in (
    (r"(?i)((?:--?|\b)(?:\w+[-_])?(?:password|passwd|pwd|token|secret|api[-_]?key)[\"']?(?:\s*[=:]\s*|\s+))(?!is\b|for\b|and\b|in\b|or\b|to\b|was\b|has\b|with\b)[\"']?[^\s\"',;]+", r"\1(hidden)"),
    (r"(?<=://)[^/\s:@]*:[^/\s@]+(?=@)", "(hidden)"), (r"(?i)\b(bearer|basic) [\w.~+/=-]{8,}", r"\1 (hidden)"), (r"\b(?:sk|pk|rk|ghp|gho|ghs|xox[abp]|glpat|hf|npm)[-_][\w-]{12,}", "(hidden)"))]


def safe(text):
    """One line, without keys, and without letters that cannot be seen or turn others round."""
    text = "".join(" " if x in "\r\n\t" else "" if unicodedata.category(x) in ("Cc", "Cf", "Co", "Cs") else x for x in str(text))
    for how, to in HIDE:
        text = how.sub(to, text)
    return " ".join(text.split())


def spoken(text):
    """An answer without what nobody wants to hear: marks, long paths, addresses, hashes."""
    text = re.sub(r"(?m)^\s*(?:[-*•◦]|\d+\.)\s+(.*?)[.;,]?\s*$", r"\1.", str(text))
    text = re.sub(r"(?m)^\s*#+\s*(.*?)\s*$", r"\1.", text)
    text = re.sub(r"(?m)^\s*[|┌├└│].*$|^\s*[─═-]{4,}\s*$|^\s*```.*$", " ", text)
    text = safe(re.sub(r"\*\*|__|`", "", text))
    text = re.sub(r"\bhttps?://\S+", "a link", text)
    text = re.sub(r"(?:[A-Za-z]:)?(?:[\w.@~-]*[\\/]){2,}([\w.@-]+)", r"\1", text)
    text = re.sub(r"\b(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{7,64}\b", "a commit", text)
    return re.sub(r"\.{2}(?!\.)", ".", re.sub(r"\s+([.,;:!?])", r"\1", text)).strip()


def sentences(text):
    return [x for x in re.split(r"(?<=[.!?])\s+(?=[\"'(]?[A-Z0-9])", text) if x]


def short(text, most=240):
    """The beginning, whole sentences only, and what it wants to know at the end."""
    parts = sentences(spoken(text))
    if not parts:
        return ""
    out = parts[0] if len(parts[0]) <= most else parts[0][:most].rsplit(" ", 1)[0] + " ..."
    for x in parts[1:3]:
        if len(out) + len(x) > most:
            break
        out += " " + x
    last = parts[-1]
    if last.endswith("?") and last not in out:
        out += f" And it asks: {last if len(last) <= most else last[:most].rsplit(' ', 1)[0] + ' ...'}"
    return out


def cutoff(text, most):
    return text if len(text) <= most else f"{text[:most].rsplit(' ', 1)[0]} ... and {len(text) - most} more characters"


def asks(seen):
    """Its question, with the command word for word, and that he answers it himself."""
    a, name = seen.ask, seen.name
    if a["kind"] == "secret":
        return f"{name} asks for a password or a code. Type that in its window yourself."
    body = [safe(x) for x in a["body"]]
    body = [x for x in body if x and not re.fullmatch(r"(?i)(?:bash|powershell|shell|tool use|edit file|create file|write|fetch|action required|read file)(?: command)?", x)]
    what = safe(a["what"])
    out = f"{name} asks: {what}" if what else f"{name} is asking something"
    out += "" if out.endswith("?") else "."
    edit = re.search(r"(?i)\b(?:edit|create|change|write|overwrite)\b|following edits", what) and not any(re.match(r"\$ ", x) for x in body)
    if edit and len(body) > 3:
        out += f" {len(body)} lines of it are on the screen."
    elif body:
        out += " It shows: " + cutoff(shows := "; next line: ".join(body), 420) + "." * (len(shows) > 420 or not shows.endswith("."))
    if a["cut"]:
        out += " Only a part of it can be seen, so look before you answer."
    if a["odd"]:
        out += " Careful: the text in it looks like a question of its own, so read it on the screen."
    if a["options"]:
        numbers = a.get("numbers") or range(1, len(a["options"]) + 1)        # those on the screen: the first one can be out of sight
        out += " The choices: " + "; ".join(f"{n}, {cutoff(safe(x), 90)}" for n, x in list(zip(numbers, a["options"]))[:6]).rstrip(".") + "." + f" And {len(a['options']) - 6} more, on the screen." * (len(a["options"]) > 6)
    return out + " That is yours to answer, in its window."

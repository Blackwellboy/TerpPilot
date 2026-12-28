"""The pull requests that belong to his threads in T3 Code: how they stand, in a sentence or two.

    asked(text)              what he wants to know about which of them, or nothing. It asks nobody and knows no names
    gather(rows)             each one once, with the threads that it belongs to
    stands(p)                what there is to say about one: "has a failed check"
    every(ps, now)           the same for all of them, what needs him first
    single(p, ask, now)      one, with the yes or no in front that he asked for

T3 Code looks at them by itself every few minutes and keeps what it saw beside the thread. So nothing here goes to the internet, and what people wrote there is not known.
"""
import re
from datetime import date
from urllib.parse import unquote

import words
from agent_connect.core import when

PR = r"(?:(?:pull|poll|pool) request|p ?r)"
SOME = r"(?:(?:pull|poll|pool) requests|p ?r ?s)"
CHAT = r"(?:threads?|chats?|sessions?|conversations?|ones?)"
DIGIT = r"(?:\d+|and|hundred|thousand|" + "|".join(sorted((w for w in words.DIGITS if w.isalpha()), key=len, reverse=True)) + ")"
NUMBER = rf"(?:(?:number|hash|no) )?(?P<n>{DIGIT}(?: {DIGIT})*)"
SO = r"(?:(?:hey|so|ok|okay|and|now|please|can you|could you|would you|just|quickly|tell me|do you know) )*"
END = r"(?: (?:please|now|right now|today|so far|at the moment|again|yet|already|for me|then))*"
# Which of them he means. What is found becomes "@" in the sentence, and the rest of it has to be one of the questions below
WHOSE = [(kind, re.compile(p)) for kind, p in (
    ("n", rf"\b(?:(?:the|my|that|this|our) )?{PR} {NUMBER}\b"),
    ("this", rf"\b(?:this|the current) {CHAT} {PR}\b|\b(?:the |this )?{PR} (?:of|for|from|in|on|behind) (?:this|the current) {CHAT}\b"),
    ("name", rf"\b(?:the |my )?{PR} (?:of|for|from|in|on|behind) (?P<name>(?:the|my) .+? (?:thread|chat|session))\b"),
    ("name", rf"\b(?P<name>(?:the|my) (?:\w+ ){{1,6}}?(?:thread|chat|session))s? {PR}\b"),
    ("all", rf"\b(?:(?:all|any|each|both) (?:of )?)?(?:(?:the|my|our|these|those) )?(?:(?:open|current|other) )?{SOME}\b"),
    ("it", rf"\b(?:the|that|this|my|our) {PR}\b"),
    ("n", rf"(?<=is |as |id ){NUMBER}(?= (?:been |get |got |already )*merged\b)"), ("n", rf"(?<=when ){NUMBER}(?= (?:is|gets|was|has been) merged\b)"), ("n", rf"(?<=merge |erged ){NUMBER}(?={END}$)"))]
CHECKS = r"(?:(?:ci|github) )?(?:checks?|tests?|ci|c i|build|pipeline)"
GREEN = r"(?:green|passing|pass|passed|through|ok|okay)"
OVER = r"(?:done|finish(?:ed)?|completed?)"      # which is no word on how they went
RED = r"(?:red|failing|fail|failed|fails|broken|broke)"
IS = r"(?:is|are|has|have|did|does|do|was|were)"
IN = r"(?:merged|landed|gone in)"
WHO = r"(?:anyone|anybody|someone|somebody|they)"        # who it was T3 Code does not know, so "did Alice approve it" is not for here
ASKS = [(ask, re.compile(f"{SO}(?:{p}){END}")) for ask, p in (
    ("how", r"(?:how (?:is|are|s|re|did)(?: things (?:with|on))?|hows|howre) @(?: (?:doing|going|looking|coming along|getting on|getting along|standing|do))?"),
    ("how", r"(?:what|whats)(?: is| s)? (?:the )?(?:status|state) (?:of|with|on|for) @|(?:the )?status (?:of|on) @|give me (?:the |a )?(?:status|state)(?: update)? (?:of|on|for) @"),
    ("how", r"(?:(?:is there|are there|do we have|have we got|got|have you got) )?any(?: news| updates?| movement| progress|thing new)? (?:on|with|about|from|for) @|(?:where|how) (?:do|does) @ stand"),
    ("how", r"(?:check|look)(?: back)?(?: (?:up|in))* on @|what about @|how about @"),
    ("merged", rf"(?:is|are|was|were|has|have|did) @ (?:been |get |got |already )*(?:{IN}|(?<=get )in)|(?:has|have|did) {WHO} merged? @"),
    ("checks", rf"{IS} (?:all )?(?:of )?(?:the |my |its )?{CHECKS} (?:on|for|of|in|from) @ (?:all )?(?:{GREEN}|(?P<over>{OVER})|(?P<red>{RED}))|{IS} (?:all )?(?:the |my |its )?{CHECKS} (?:all )?(?:{GREEN}|(?P<over2>{OVER})|(?P<red2>{RED})) (?:on|for|of|in|with) @"),
    ("checks", rf"(?:is|are) @ (?:all )?(?:green|passing|(?P<red>{RED}))|how (?:are|did) (?:the )?{CHECKS} (?:on|for|of|in) @(?: (?:doing|going|go|look|looking))?"),
    ("clash", r"(?:(?:is|are) there|does @ have|do @ have|has @ got|have @ got) (?:any |a )?(?:merge )?conflicts?(?: (?:on|in|with|for) @)?|(?:is|are) @ (?:conflicting|in conflict)"),
    ("review", rf"(?:has|have|did) {WHO} (?:review(?:ed)?|(?P<approved>approved?)) @|(?:is|are|has|have|was|were|did) @ (?:been |get |got )?(?:reviewed|(?P<approved2>approved))"),
    ("ready", r"(?:is|are) @ ready(?: to (?:merge|be merged|go(?: in)?|land))?|can (?:i|we|they) merge @|can @ (?:be merged|go in)"))]
WHICH = re.compile(SO + rf"(?:(?:which|what)(?: one)?s?(?: of)? @|{IS} any(?: one)? of @|how many(?: of)? @|(?:(?:do|did) (?:i|we) have|have (?:i|we) got|are there) @)(?: (?:is|are|has|have|was|were|need|needs|do i have|i have|have i got|there|still|already|now|got|get|been|a|any))* ?"
                   rf"(?P<which>open|{IN}|{RED}|green|passing|ready(?: to (?:merge|be merged|go(?: in)?))?|(?:merge )?conflicts?|conflicting|approved|drafts?|running|pending)?" + END)
WAIT = re.compile(SO + r"(?:tell|let|ping|notify|warn|alert|say)(?: me)?(?: know)? (?:when|once|as soon as|if|the (?:moment|second)) (?P<until>.+)")
UNTIL = [(ask, re.compile(f"(?:{p}){END}")) for ask, p in (
    ("merged", rf"@ (?:is |are |gets? |has |have |been |was |goes )*(?:{IN}|in)|{WHO} merges? @"),
    ("red", rf"(?:the |all |any |one of |a )*{CHECKS} (?:on|for|of|in) @ (?:is |are |goes |turns |has |have )*{RED}|@ (?:is |are |goes |turns |has )*{RED}|(?:the |any |a )*{CHECKS} (?:is |are |has |have )*{RED} (?:on|for|of|in) @"),
    ("checks", rf"(?:the |all |its )*{CHECKS} (?:on|for|of|in) @ (?:are |is |have |has |all )*(?:{GREEN}|{OVER})|@ (?:is |are |goes |turns |gets )*(?:green|passing)|(?:the |all |its )*{CHECKS} (?:are |is |have |has |all )*(?:{GREEN}|{OVER}) (?:on|for|of|in|with) @"),
    ("review", rf"@ (?:is |are |gets? |has |been )*(?:approved|reviewed)|{WHO} (?:reviews|approves) @"))]
CHECKS_DONE = re.compile(rf"(?:the |all |all the )?checks (?:are |is |have |has |all )*(?:{GREEN}|{OVER}|{RED})" + END)       # without a pull request: only where nothing else has checks
ARE_THEY = re.compile(SO + rf"{IS} (?:all )?(?:the |my )?checks (?:all )?(?:{GREEN}|(?P<over>{OVER})|(?P<red>{RED}))" + END)
FROM = re.compile(SO + rf"(?:which|what) {CHAT} (?:is|are|has|have|does|did|made|opened|owns|belongs to|goes with|works? on)(?: (?:working on|behind|for))? @(?: (?:in|from|belong to|come from|for|on))?" + END)
OPENS = re.compile(SO + r"(?:open(?: up)?|show(?: me)?|bring up|pull up) @(?: (?:on|in) (?:github|git hub|gitlab|the browser|my browser))?" + END)
THREAD = re.compile(rf"(?:(?:the|that|my) )?(?:(?:{CHAT}|agent) (?:for|of|on|with|behind|from|that (?:has|made|opened|did|works on|is on)) (?:(?:the|that|my|this) )?{PR}(?: {NUMBER})?|{PR} (?P<n2>{DIGIT}(?: {DIGIT})*) {CHAT}|{PR} {CHAT})")
SPEAKS = re.compile(rf"\b(?:{PR}|{SOME}|merge requests?)\b")
PAGE = re.compile(r"(?i)/(?:pulls?|merge_requests|pull-?requests?)/\d")           # its address
COUNT = r"(?:\d+|hundred|thousand|" + "|".join(w for w in words.DIGITS if w != "one") + ")"
FIGURE = re.compile(rf"\b(?:(?:number|no|hash) one|one (?:one|oh|o)|(?<!\bone )(?<!\boh )(?<!\bo )(?:(?:one|oh|o) )*{COUNT})(?: (?:{COUNT}|(?<!\d )one|oh|o|and(?= {COUNT})))*\b")         # "the menu 2 one" is no 21
THEM = re.compile(rf"\b(?:{PR}|{SOME})\b(?: (?:numbers?|hash|no))?(?P<of>(?: (?:also|{DIGIT})\b)+)")         # with their numbers, in what listed() gives
KNOWN = ("how", "merged", "merged_today", "checks", "over", "red", "clash", "review", "approved", "ready", "which", "wait", "thread", "open")
KINDS = {"open": "open", "green": "green", "passing": "green", "approved": "approved", "running": "running", "pending": "running", "merged": "merged", "landed": "merged"}
RECENT, OLD = 86400, 900                        # seconds: merged so short ago it is still news; looked at so long ago that he should know


# A message to an agent that speaks of a pull request, "look at PR 133 and run the tests", against a second order that goes to the agent of that one: "wait, then PR 133 should run the tests".
# There are endless ways to put the second, so only what is known to be the first counts, and the rest is shown before it goes out.
WORK = set("rerun submit create draft publish squash do clean pick follow wrap set bring check recheck review read fix finish merge rebase close reopen open update approve test build deploy revert squash split continue resume complete summarize summarise explain describe investigate inspect compare handle address resolve "
           "watch monitor babysit polish land ship see find keep leave verify audit debug unblock improve document prepare understand reject finalize finalise backport retarget made opened wrote merged closed reviewed fixed broke".split())
ABOUT = set("at on in of for with from about into against behind by".split())
OPENING = WORK | set("to if whether what whats how hows when why which who whos where that about is are did does has can look take run go know for get write post answer add push commit apply not dont make raise start file turn put".split())
ASKING = set("if whether that when once until because why how what which is are was were did does has s after before blocking".split())
ONWARD = set("merge rebase compare backport retarget".split())      # "merge PR 133 to main"
AND = {"and", "then", "also", "plus", "but", "or", "while", "so", "next", "now", "meanwhile", "afterwards", "instead", ",", ";", ":", ""}
# Behind the first "and" or comma something new can begin, so there every word up to the pull request has to be one of these: "and fix the failing tests in PR 133", but not "then have the AI that opened PR 133 ..."
LATER = (WORK | ABOUT | ASKING | set("comment comments test tests checks build summary reviews description title branch conflict conflicts changes change note notes commit commits code diff files docs status error errors bug bugs problem problems question questions "
         "failing failed broken new short quick last latest left rest same all any every each its my the a an some it them up out again please just still really me sure make look take run add post write push get to there not ci pipeline pipelines workflow linter types coverage changelog readme fixes updates dependencies version feedback suggestions base main everything".split())) - {"that", "which", "opened", "made", "wrote", "has"}
TO_ME = re.compile(r"\b(?:(?:tell|let|give|show|send|ask|remind|message|notify|inform|ping|alert) me|let us)\b(?: know)?|\b(?:send|give|show|read|forward|hand|pass|mail|email) (?:it|them|that|this|the \w+(?: \w+)?)(?: back)? to me\b|\ba new (?:tab|window)\b")
TALK = re.compile(r"\b(?:tell|ask(?! for\b)|let|messag|remind|inform|notif|ping|nudg|alert|instruct|command|hand|forward|send|say(?! (?:what|how|if|whether|why|when|where)\b)|speak|talk|typ|past|whoever|whichever|whom|some(?:one|body)|guy|bot|agent|chat|thread|session|conversation|window|instance|worker|assistant|helper|other(?= (?:one )?(?:working|busy|for|with|on|handling|that|who|which|@))|tab|ai|model|person|people)(?:s|e|es|ed|ing|ies|y)?\b|"
                  r"\b(?:the|that|this) ones?\b|\bones? (?:that|who|which|with|for|on|working|handling|doing|behind|about)\b|\b(?:write|post|put|answer|reply|respond)\b(?! (?:to )?(?:(?:it|them)\b(?! (?:in|into|to)\b)|something|a|an|the|its|all|any|every|some|more|new|tests?|docs?|code|feedback|reviews?|comments?|results?|notes?)\b)|"
                  r"\b(?:call|order|pass) (?:(?:it|this|that|a|my)\b|on (?:to|the)\b)|(?!^)\bhave (?:the|my|that|your|@)")
DOES = r"(?:has|had|is|s|was|does|did|do|made|makes|works?|worked|handles|handled|opened|owns|got|wrote)\b"
HAS = rf"(?:who|whos|whose|which(?! @)|that {DOES})\b"
ADDRESS = re.compile(rf"(?!to\b).*, (?:\w+ )?to\b|{HAS}(?:.* to\b|.*@ .)|.*, {HAS}.*@|to\b.*(?<!keep)(?<!start)(?<!stop)(?<! be)(?<! is)(?<! are)(?<!been)(?<!still)(?<!continue)(?<!finish)(?<!carry on)(?<!go on) (?:working|busy|sitting) (?:on|with) @")      # "Claude, who has PR 133, to run the tests" is who it goes to
# "Open a new PR": there is no chat that has it yet
A_NEW = re.compile(rf"(?i)\b(open|make|create|submit|start|draft|raise|prepare|file|push|publish|put|into|as)((?: up| in| it| that| this| them| as| to){{0,2}} (?:a|an|another|one|new|some)(?: (?:new|small|big|short|separate|second|draft|follow|up|clean|quick|single|own|github)){{0,3}} (?:{PR}|{SOME})\b)(?! ?(?:numbers?|numbered|no|hash|#|with|that|{DIGIT})\b)")
STATE = r"(?:failing|failed|broken|open|last|latest|first|second|new|newest|old|other|current|big|small|merged|closed|red|green|draft|whole|right|same)"
PULLS = re.compile(rf"(?<!\S)(?:(?:the|that|this|these|those|my|our|your) (?:{STATE} )*)?(?:{PR}|{SOME}|merge requests?|#)(?!\S)(?: (?:numbers?|no|nr|hash|#)(?!\S))*(?:(?: (?:(?:and|or) )?(?:(?:{PR}|{SOME}|merge requests?|number|#) )?| , (?:# )?)(?!and\b){DIGIT}(?!\S))*")


def spaced(text):
    """"PR133" as two words, however it was written down."""
    return re.sub(r"(?i)\b(pr|p\.r\.|request)(?=#?\d)", r"\1 ", re.sub("[\u2010\u2011]", "-", str(text).replace("\u00ad", "")))         # hyphens that hold a line together, or are not even seen


def bare(text):
    """Only its words: "P.R. 133" and "pull-request" are written in many ways."""
    return " ".join(re.findall(r"[^\W_]+", spaced(text).lower()))


def only_told(message, sent=False):
    """Is every pull request in this message plainly a part of it, and nobody it could be meant for? The words come as he said them. sent: it is a thing, as in "send the summary of PR 133 to Claude"."""
    if len(message) > 3000:
        return False
    text = re.sub(r"\S*/(?:pulls?|merge_requests|pull-?requests?)/(\d+)\S*", r" pr \1 ", spaced(A_NEW.sub(r"\1 something", message)).lower())
    text = re.sub(r"\b(check|clean|pick|follow|wrap|set|bring)(ing|ed)? (?:out|up)\b|\bso (?=long|much|many|far|often|slow)", r"\1", re.sub(r"\b(issue|ticket|bug|item|task)(s?) # \d+", r"\1\2", " ".join(re.findall(r"[^\W_]+|[#,:;]", text))))
    text = re.sub(rf"^(?:know )?that (?!{DOES})", "whether ", re.sub(r"(?: ,)?(?: (?:please|now|thanks))+$", "", text))

    def which(m):
        n = " ".join(re.findall(rf" ({DIGIT})(?!\S)", m[0]))
        if len(re.findall(rf"\b(?:{PR}|{SOME}|requests?)\b", m[0])) > 1 or " , " in m[0] or n and number(n) is None and re.search(r" (?:and|or) ", m[0]):
            return "@@"                         # several of them
        return "@" if not n or number(n) else "@ chat"           # "the PR 133 one"
    t = PULLS.sub(which, text).split()
    if t and t[0] in OPENING and not {"@", "@@"} & set(t) and not ADDRESS.match(" ".join(t)):
        return True                             # only a new one is left out of it
    if TALK.search(TO_ME.sub(" ", " ".join(t))) or not sent and (ADDRESS.match(" ".join(t)) or not t or t[0] not in OPENING and not (t[0] == "@" and t[1:2] and t[1] in ("is", "was", "looks", "has", "needs", "failed", "passed", "still", "can", "will", "should", "must", "isnt", "got") and t[1:3] != ["is", "to"])):
        return False
    for i, w in enumerate(t):
        if w in ("@", "@@"):
            before, earlier, then = t[i - 1] if i else "", t[i - 2] if i > 1 else "", t[i + 1] if i + 1 < len(t) else ""
            if not i and not sent:              # "tell Claude PR 133 is merged"
                continue
            if then == ":" or then == "to" and before not in ONWARD or w == "@@" and then not in ("", "please", "now", "today", "and", "for", "in", "with"):      # "check PR 132 and PR 133 should wait"
                return False
            start = max([k + 1 for k in range(i) if t[k] in AND] or [0])
            clause = t[start:i]
            if start > (t[0] in AND) and not sent and any(x not in LATER for x in clause):
                return False
            if start == (t[0] in AND) and not sent and i > 1:         # up to the first "and" or comma it is what the one he named has to do, whatever the words
                continue
            if not (before in WORK or before in ASKING or before in ABOUT and (earlier not in AND and earlier != "same" or i == 1 and before == "about")
                    or before in ("a", "new", "another", "sure") or before == "to" and (next((x for x in clause if x != "to"), "") in ("push", "commit", "add", "apply") or earlier in ("changes", "change", "fixes", "commits", "updates", "happened")) or before == "get" and then in ("merged", "ready", "done", "finished", "reviewed", "approved", "green", "passing", "fixed", "closed", "landed", "rebased")):
                return False
    return True


def in_text(said, text):
    """Are the pull requests that he speaks of in the message as well? "Have the AI for PR 133 run the tests" becomes "Run the tests", and then it was where the message goes."""
    his, there = titled(said, True) - {"it"} | {int(x.rsplit("/", 1)[1]) for x in re.findall(PAGE.pattern + r"{1,9}", str(said))}, {number(x) for x in figures(text)} | titled(text, True)
    return his - {None} <= there and (bool(there - {None, "it"}) if his else "#" in str(text) or bool(SPEAKS.search(bare(text))))


def figures(text):
    """The numbers that are spoken of in it. "One" by itself is none: "the other one"."""
    return FIGURE.findall(bare(text))


def _cardinal(part):
    """A single group from 1 to 999. words.numbers has already joined 'twenty three'."""
    if m := re.fullmatch(r"([1-9]) hundred(?: (?:and )?([1-9][0-9]?))?", part):
        return int(m[1]) * 100 + int(m[2] or 0)
    return int(part) if re.fullmatch(r"[1-9][0-9]{0,2}", part) else None


def number(said):
    """133 for "133", "one thirty three", "one three three", "one hundred and thirty three" and "13 42"."""
    if re.search(r"\d{10}", str(said).replace(",", "")):          # no pull request, and too much for int()
        return None
    if re.search(r"\d\s*,\s*\d", re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", said)):          # "1, 2"
        return None
    x = words.numbers(said)
    if "thousand" in x:
        # Each side must be a whole cardinal, never a list or spoken digits.
        if x.count("thousand") != 1 or re.search(r"[^a-z0-9\s-]|(?<![a-z])-|-(?![a-z])", said, re.I):
            return None
        i = x.index("thousand")
        high, low = _cardinal(" ".join(x[:i])), " ".join(x[i + 1:])
        if not high or not low:
            return high * 1000 if high else None
        tail = _cardinal(low.removeprefix("and "))
        if not tail or low.startswith("and ") and tail >= 100:
            return None
        return high * 1000 + tail
    if "and" in x and (x.count("and") > 1 or x[x.index("and") - 1] != "hundred" or not x.index("and")):         # "1 and 2" are two of them
        return None
    x = [t for t in x if t != "and"]
    if x.count("hundred") > 1:
        return None
    if "hundred" in x:
        i = x.index("hundred")
        if i > 1 or len(x) > i + 2 or not all(t.isdigit() for t in x if t != "hundred"):
            return None
        return (int(x[0]) if i else 1) * 100 + (int(x[i + 1]) if len(x) > i + 1 else 0)
    if not x or not all(t.isdigit() for t in x):
        return None
    if len(x) == 1 or all(len(t) == 1 for t in x) or len(x) == 2 and (len(x[1]) == 2 and len(x[0]) < 3 or len(x[1]) == 3):
        return int("".join(x)) or None
    return None


def wait_kind(kind, clause):
    """Only the condition, after the thread's name has been taken out."""
    if kind == "checks":
        if re.search(rf"\b{RED}\b", clause):
            return "red"
        if re.search(rf"\b{GREEN}\b", clause):
            return "green"
    if kind == "review" and re.search(r"\bapprove[ds]\b", clause):
        return "approved"
    return kind


def asked(text):
    """What he wants to know: {"ask": "how", "of": "all"}. of: a number, "all", "it", "this" for the thread that is open, or the name of a thread. The words come without punctuation."""
    text = " ".join(spaced(text).replace("'", "").split())
    if len(text) > 160:
        return None
    kind_of = lambda ask, m: next((k.strip("2") for k, v in m.groupdict().items() if v), ask)       # "are they red" is no "are they green"
    if m := ARE_THEY.fullmatch(text):
        return dict(ask=kind_of("checks", m), of="this", bare=True)
    if (m := WAIT.fullmatch(text)) and CHECKS_DONE.fullmatch(m["until"]):
        return dict(ask="wait", until=wait_kind("checks", m["until"]), of="this", bare=True)
    for kind, how in WHOSE:
        if m := how.search(text):
            break
    else:
        return None
    of = number(m["n"]) if kind == "n" else m["name"] if kind == "name" else kind
    if not of:
        return None
    rest = f"{text[:m.start()]}@{text[m.end():]}"
    today = "today" in rest.split()
    if kind == "all" and (w := WHICH.fullmatch(rest)) and (w["which"] or re.search(r"how many|\b(?:have|got|are there)\b", rest)):
        if re.fullmatch(IN, w["which"] or ""):
            return dict(ask="merged_today", of=of) if today else dict(ask="which", of=of, which="merged")
        said = (w["which"] or "open").split()
        return dict(ask="which", of="all", which=next((KINDS[t] for t in said if t in KINDS), "clash" if "conflict" in said[-1] else "red" if re.fullmatch(RED, said[0]) else "ready" if said[0] == "ready" else "draft"))
    if w := WAIT.fullmatch(rest):
        until = next((ask for ask, how in UNTIL if how.fullmatch(w["until"])), None)
        return until and dict(ask="wait", until=wait_kind(until, w["until"]), of=of)
    if FROM.fullmatch(rest):
        return dict(ask="thread", of=of)
    if kind != "all" and OPENS.fullmatch(rest):
        return dict(ask="open", of=of)
    for ask, how in ASKS:
        if q := how.fullmatch(rest):
            return dict(ask="merged_today" if ask == "merged" and today else kind_of(ask, q), of=of)
    return None


def thread_of(said):
    """The pull request in "the thread for PR 133": its number, or "it" for the one that was spoken of. Nothing when he names no pull request."""
    m = THREAD.fullmatch(" ".join(spaced(said).lower().replace("'", "").split())) if len(str(said)) < 160 else None
    return m and (number(m["n"] or m["n2"]) if m["n"] or m["n2"] else "it")


def between(last, sep, word, after, said):
    """What two numbers are to each other: one and the same (""), two of a list ("also"), or the second one is not about the pull request ("beside")."""
    n, m = words.DIGITS.get(last, ""), words.DIGITS.get(word, "")
    both, blank, dash = last.isdigit() and word.isdigit(), not sep.strip(), re.fullmatch(r"\s*[-\u2012-\u2015]+\s*", sep)
    if blank:
        return "" if said or not both else "also"
    if said and sep == "," and both and len(word) == 3 and len(last) < 4:       # "1,234" is how a PC writes down what it hears
        return ""
    if dash and sep == sep.strip():
        return "" if n[1:] == "0" and n != "10" and len(m) == 1 or sep == "-" and not re.search(r"\d", last + word) else "also"
    if dash:                                    # "PR 133 - 2 fixes", which "42 - 43" is not
        return "beside" if not said and re.match(r"\s*[^\W\d_]", re.sub(rf"(?i)^(?:[\s-]*{DIGIT}\b)+", "", after)) else "also"
    return "also" if re.search(r"[,;/&+|#]", sep) or not re.search(r"\s", sep) else "beside"


def listed(text, said=False):
    """With "also" between two numbers that are two: "#42, #43" is no 4243, and "133 (2)" no 1332. said: he spoke, and "13 42" is one number."""
    text = spaced(text); all_of, out, last, i = list(re.finditer(r"[^\W_]+", text)), [], None, 0
    is_one = lambda m: m[0].lower() != "and" and re.fullmatch(DIGIT, m[0].lower())
    while i < len(all_of):
        m, sep = all_of[i], text[last.end() if last else 0:all_of[i].start()]
        if last and is_one(last):
            j = next((j for j in range(i, len(all_of)) if all_of[j][0].lower() not in ("and", "or", "to", "plus")), i)      # "42 and/or 43"
            if j > i and is_one(all_of[j]):
                whole = last[0].lower() in ("hundred", "thousand") and not text[last.end():all_of[j].start()].lower().replace("and", "", 1).strip()
                sep, m, i = " and " if whole else " also ", all_of[j], j
            elif is_one(m) and (how := between(last[0].lower(), sep, m[0].lower(), text[m.end():], said)):
                sep = f" {how} "
        out += [sep, m[0]]
        last, i = m, i + 1
    return "".join(out)


def titled(title, said=False):
    """The pull requests that a title speaks of: {142} for "PR 142 - Fix issue #42", {42, 43} for "PRs #42, #43", {"it"} for "PR reviews". None stands for a number that is not clear."""
    out, name = set(), bare(listed(title, said))
    for m in THEM.finditer(name):
        for part in m["of"].split(" also"):
            if part := re.sub(r"^(?: and)+|(?: and)+$", "", part).strip():
                out.add(None if not said and len(x := words.numbers(part)) == 2 and all(len(y) == 2 for y in x) else number(part))
    return out or ({"it"} if re.search(rf"\b{PR}\b", name) else set())


def besides(title, said=False):
    """What else it speaks of: "login" for "PR 42 and 43 login"."""
    return " ".join(re.sub(r"\b(?:also|beside)\b", " ", THEM.sub(" ", bare(listed(title, said)))).split())


def called(title, n):
    """Is this title just the name of that pull request, as in "PR 133" or "The PR #133 thread"?"""
    name = bare(listed(title))
    return n in (thread_of(name), thread_of(name + " thread")) and titled(title) == {n}


# ---- what there is to say ----------------------------------------------------
def gather(rows):
    """Each one once. The threads it belongs to are in "of", the one that was used last first."""
    out, seen = {}, set()
    for r in sorted(rows, key=lambda r: -when(r.get("updated"))):
        for p in r.get("pulls") or []:
            if not p.get("host") or not p.get("repo"):
                continue  # Numbers alone cannot identify a PR across projects.
            key = p["host"], p["repo"].casefold(), p["n"]
            had = out.setdefault(key, dict(p, of=[], **{"in": []}))
            # A helper can link the same PR as its parent. Keep all privacy
            # labels and the newest snapshot, but name their visible row once.
            if p["at"] > had["at"]:
                had.update(p, of=had["of"], **{"in": had["in"]})
            had["in"].extend(p.get("in") or ())
            link = key, r.get("id") or id(r)
            if link not in seen:
                seen.add(link)
                had["of"].append(r)
    return sorted(out.values(), key=lambda p: -p["n"])


def both(xs):
    return " and ".join(x for x in (", ".join(xs[:-1]), *xs[-1:]) if x)


def since(at, now):
    s = max(0, now - at)
    some = lambda n, what: f"{n} {what}{'s' * (n != 1)} ago"
    return "just now" if s < 90 else some(int(s // 60), "minute") if s < 3600 else some(int(s // 3600), "hour") if s < 86400 else some(int(s // 86400), "day")


def troubled(p):
    return p["state"] == "open" and (p["clash"] or p["checks"] == "failing" or p["review"] == "changes-requested")


def held(p):
    """Something that T3 Code knows of stands in its way."""
    return p["draft"] or troubled(p) or p["behind"] or p["checks"] == "pending" or p["review"] == "review-required"


def ready(p):
    """Checked or approved, and known to have no conflicts."""
    return p["state"] == "open" and not held(p) and p["free"] and (p["checks"] == "passing" or p["review"] == "approved")


def leads_to(p):
    """Is this address really the page of that pull request, or one of its tabs? On GitHub, GitLab, Bitbucket, Azure and their like, also with a server of one's own."""
    m = re.fullmatch(r"https://([\w.-]+(?::\d+)?)/([\w./~%+-]+?)/?", p["url"])
    if not m or p["host"].casefold() not in (m[1].casefold(), m[1].casefold().split(":")[0]):
        return False
    names = lambda text: [unquote(x).casefold() for x in text.split("/")]
    path, repo = names(m[2]), names(p["repo"])
    at = next((i for i in range(1, len(path)) if path[i] == str(p["n"]) and path[i - 1] in ("pull", "pulls", "merge_requests", "pull-requests", "pullrequest", "pullrequests")), 0)
    if not at or len(path) - at > 3 or any(x in ("", ".", "..") or re.search(r"[/\\]", x) for x in path) or not any(repo):
        return False
    before = path[:at - 1]
    bare = lambda some: [x for x in some if x not in ("-", "_git", "projects", "repos")]
    return before[-len(repo):] == repo or bare(before)[-len(bare(repo)):] == bare(repo) != []


def stands(p, now):
    if p["state"] == "merged":
        return f"was merged{' ' + since(p['merged'], now) if 0 < p['merged'] <= now else ''}"
    if p["state"] == "closed":
        return f"was closed{' ' + since(p['closed'], now) if p['closed'] else ''} and not merged"
    checks = {"failing": "a failed check" + (f", {p['failed'][0]}" if len(p["failed"]) == 1 else ""), "pending": "checks that are still running"}.get(p["checks"])
    if troubled(p):
        has = ["conflicts"] * p["clash"] + [checks] * bool(checks)
        return both([f"has {both(has)}"] * bool(has) + ["a review asks for changes" if has else "has a review that asks for changes"] * (p["review"] == "changes-requested"))
    if checks:
        return f"has {checks}{', and is approved' if p['review'] == 'approved' else ''}"
    good = ["is green"] * (p["checks"] == "passing") + ["is approved"] * (p["review"] == "approved")
    good = " and ".join(good).replace("and is", "and")
    if p["draft"]:
        return "is a draft" + (" with green checks" if p["checks"] == "passing" else "")
    if p["behind"]:
        return f"{good + ', but ' if good else ''}{'is ' if not good else ''}behind its base branch"
    if p["review"] == "review-required":
        return f"{good} and waits for a review" if good else "waits for a review"
    return f"{good}, and nothing stands in its way" if good and p["free"] else good or "is open"


def news(p, until, now, it):
    """What he waited for has happened: that comes first, also where something else is more pressing by now. until: what that was, of came() below."""
    how = stands(p, now)
    first = []
    if ("checks" in until or "green" in until) and p["checks"] == "passing" and "green" not in how:
        first.append("has green checks")
    if ("review" in until or "approved" in until) and p["review"] == "approved" and "approved" not in how:
        first.append("is approved")
    return f"{it} {both(first)}. It {how}." if first and p["state"] == "open" else f"{it} {how}."


def old(ps, now):
    """He should know when T3 Code has not looked at an open one for a while."""
    at = min((p["at"] for p in ps if p["state"] == "open"), default=now)
    return "" if now - at < OLD else f" T3 Code last looked at {'it' if len(ps) == 1 else 'them'} {since(at, now)}." if at else " When T3 Code looked at that last I do not know."


def dated(text, p, now):
    """The same for a yes or no: what was so an hour ago is no plain yes."""
    late, plain = old([p], now), re.match(r"(Yes|No|Not yet)\. ", text)
    return f"{plain[1]}, as of {since(p['at'], now)}. {text[plain.end():]}" if late and plain and p["at"] else text + late


def names(ps, full, called):
    return both([called(p) if full else str(p["n"]) for p in ps[:4]] + [f"{len(ps) - 4} more"] * (len(ps) > 4))


def every(ps, now, called, whose="Your threads have"):
    """called: how one is named to him. What needs him comes first, and with a few of them each has its title."""
    opened = [p for p in ps if p["state"] == "open"]
    new = [p for p in ps if p["state"] == "merged" and p["merged"] and 0 <= now - p["merged"] < RECENT]
    if not opened:
        return "None of your pull requests in T3 Code is open." + (f" {names(new, len(new) < 3, called)} {'was' if len(new) == 1 else 'were'} merged since yesterday." if new else "")
    few, bad = len(opened) < 4, [p for p in opened if troubled(p)]
    out = [f"{whose} {len(opened)} open pull request{'s' * (len(opened) != 1)}."] if len(opened) > 1 or bad == [] and new else []
    out += [f"{called(p) if few or len(bad) < 3 else p['n']} {stands(p, now)}." for p in bad[:3]]
    if len(bad) > 3:
        out.append(f"{names(bad[3:], False, called)} {'needs' if len(bad) == 4 else 'need'} a look as well.")
    rest = {}
    for p in opened:
        if p not in bad:
            rest.setdefault(stands(p, now), []).append(p)
    for how, some in sorted(rest.items(), key=lambda x: ("running" in x[0], -len(x[1]))):
        one = len(some) == 1
        many = re.sub(r"\bis\b", "are", re.sub(r"\bits\b", "their", re.sub(r"^has\b", "have", re.sub(r"\bwaits\b", "wait", how.replace("is a draft", "are drafts")))))
        out.append(f"{names(some, few, called)} {how if one else many}.")
    if new:
        out.append(f"{names(new, len(new) < 2, called)} {'was' if len(new) == 1 else 'were'} merged since yesterday.")
    return " ".join(out) + old(opened, now)


def merge_status(ps, now, called):
    """'Are they merged yet?' asks about every one, regardless of its merge date."""
    out = []
    for state, one, many in (("merged", "was merged", "were merged"), ("open", "is still open", "are still open"),
                             ("closed", "was closed without merging", "were closed without merging")):
        some = [p for p in ps if p["state"] == state]
        if some:
            out.append(f"{len(some)} {one if len(some) == 1 else many}: {names(some, True, called)}.")
    unknown = [p for p in ps if p["state"] not in ("merged", "open", "closed")]
    if unknown:
        out.append(f"I cannot tell whether {names(unknown, True, called)} {'was' if len(unknown) == 1 else 'were'} merged.")
    return " ".join(out) + old([p for p in ps if p["state"] == "open"], now)


def merges(ps, now, called, today=False):
    """Today starts at local midnight. A missing date proves neither inclusion nor exclusion."""
    span = "today" if today else "in the last week"
    some, unknown = [], []
    for p in ps:
        if p["state"] != "merged":
            continue
        at = p["merged"]
        if not 0 < at <= now:
            unknown.append(p)
        elif (date.fromtimestamp(at) == date.fromtimestamp(now) if today else now - at < 7 * RECENT):
            some.append(p)
    out = []
    if some:
        out.append(f"{len(some)} {'was' if len(some) == 1 else 'were'} merged {span}: {names(some, True, called)}.")
    if unknown:
        out.append(f"T3 Code shows {names(unknown, True, called)} as merged, but I cannot tell whether that was {span}.")
    if not out:
        out.append(f"None of your pull requests in T3 Code was merged {span}.")
    return " ".join(out) + old(ps, now)


def those(ps, which, now, called):
    """"Which of my pull requests are failing"."""
    if which == "merged":
        return merges(ps, now, called)
    is_it = {"open": lambda p: p["state"] == "open", "red": lambda p: p["checks"] == "failing", "green": lambda p: p["checks"] == "passing",
             "clash": lambda p: p["clash"], "ready": ready, "approved": lambda p: p["review"] == "approved", "draft": lambda p: p["draft"], "running": lambda p: p["checks"] == "pending"}[which]
    opened = [p for p in ps if p["state"] == "open"]
    some = [p for p in opened if is_it(p)]
    one = len(some) == 1
    what = {"open": "open", "red": "failing", "green": "green", "clash": "in conflict", "ready": "ready to be merged", "approved": "approved", "draft": "a draft" if one else "drafts", "running": "waiting for checks"}[which]
    if not some:
        return f"None of your pull requests in T3 Code is {'a draft' if which == 'draft' else what}." + old(opened, now)
    return f"{len(some)} {'is' if one else 'are'} {what}: {names(some, True, called)}." + old(opened, now)


def single(p, ask, now, called):
    """The yes or no that he asked for, and how it stands."""
    opened, how = p["state"] == "open", stands(p, now)
    it, say = f"Pull request {called(p)}", lambda text: dated(text, p, now)
    if ask == "merged_today" and p["state"] == "merged":
        if not 0 < p["merged"] <= now:
            return merges([p], now, called, today=True)
        return f"Yes. {it} was merged today." if date.fromtimestamp(p["merged"]) == date.fromtimestamp(now) else f"No. {it} was merged before today."
    if ask in ("merged", "merged_today"):
        return say(f"{'Yes' if p['state'] == 'merged' else 'Not yet' if opened else 'No'}. {it} {how}.")
    if not opened or ask not in ("checks", "red", "over", "clash", "review", "approved", "ready"):
        return say(f"{it} {how}.")
    if ask in ("checks", "red", "over"):
        said = {"passing": "The checks are green", "failing": "A check failed" + (f": {both(p['failed'][:3])}" if p["failed"] else ""), "pending": "The checks are still running"}.get(p["checks"], "T3 Code knows of no checks there")
        good = p["checks"] in {"checks": ("passing",), "red": ("failing",), "over": ("passing", "failing")}[ask]
        return say(f"{'Yes. ' if good else '' if not p['checks'] else 'Not yet. ' if p['checks'] == 'pending' else 'No. '}{said} on {called(p)}.")
    if ask == "clash":
        return say(f"{'Yes. ' if p['clash'] else 'No. ' if p['free'] else ''}{it} {'has conflicts with its base branch' if p['clash'] else 'has no conflicts' if p['free'] else 'may have some: that is not worked out yet'}.")
    if ask in ("review", "approved"):
        return say({"approved": f"Yes. {it} is approved", "changes-requested": f"{'Yes' if ask == 'review' else 'No'}. A review of {called(p)} asks for changes", "review-required": f"Not yet. {it} waits for a review"}.get(p["review"], f"I see no approval on {called(p)}, and none is needed there") + ".")
    if ready(p) or held(p):
        return say(f"{'Yes' if ready(p) else 'No' if troubled(p) or p['draft'] else 'Not yet'}. {it} {how}.")
    return say(f"I cannot say yet. {it} {how}, and whether it has conflicts is not worked out." if not p["free"] else f"Nothing that T3 Code knows of stands in its way, but {called(p)} has no checks and no review.")


# ---- waiting for something ---------------------------------------------------
def came(p, until):
    """Only closing or merging ends every wait. A failed check may pass on a retry."""
    if p["state"] != "open":
        return p["state"] in ("merged", "closed")
    return {"merged": False, "red": p["checks"] == "failing", "green": p["checks"] == "passing", "checks": p["checks"] in ("passing", "failing"),
            "approved": p["review"] == "approved", "review": p["review"] in ("approved", "changes-requested")}[until]


STEP = """{"do":"agent","act":"pulls","of":133,"ask":"how"}  tells him how it stands: checks, reviews, conflicts, merged. of: its number, also "133 in lamp-shop" when two repositories have it, or several [133, 134], "all", "it" for the one just spoken of, "this" for that of the open thread, or the name of a thread.
"ask":"merged_today" checks for a merge today. "ask":"wait","until":"merged" tells him when that happens. until: merged, checks (finished), green (passed), red (failed), review (either decision), approved (approval only). "ask":"open" opens it in his browser.
What people wrote there it does not know. For comments, or work on it, ask the thread: "to":["the thread for PR 133 in T3 Code"]."""
WAITS_FOR = {"merged": "is merged", "red": "has a failed check", "green": "has green checks", "checks": "has its checks done", "review": "is reviewed", "approved": "is approved"}

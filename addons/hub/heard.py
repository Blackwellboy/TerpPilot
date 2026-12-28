"""What was said, when it can only mean GitHub. It comes from speech recognition: "poll request", "p r", "forty two"."""
import re

ONES = {w: n for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())} | dict(oh=0)
TENS = {w: 10 * n for n, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}


def number(text):
    """42 for "42", "#42", "forty two", "four two" and "number 42"; "one twenty three" is 123. None when it is not a number and nothing else."""
    words = re.sub(r"[#,-]", " ", str(text).casefold()).split()
    while words and words[0] in ("number", "hash", "no", "nr"):
        words = words[1:]
    if not words:
        return None
    if all(w.isascii() and w.isdigit() for w in words):
        whole = len(words) == 1 or len(words[0]) <= 3 and all(len(w) == 3 for w in words[1:]) or all(len(w) == 1 for w in words)
        n = int("".join(words)) if whole and sum(map(len, words)) <= 9 else 0
        return n or None
    if len(words) > 1 and all(ONES.get(w, 10) < 10 for w in words):            # digit by digit
        return int("".join(str(ONES[w]) for w in words)) or None if len(words) <= 6 else None
    parts, big, last = [], 0, ""                # "one twenty three": the parts stand beside each other; hundred and thousand close one
    for w in words:
        if w == "and" and last in ("hundred", "thousand"):
            pass
        elif w == "a" and not last:
            parts = [1]
        elif w in ONES and ONES[w] and last in TENS and ONES[w] < 10:
            parts[-1] += ONES[w]
        elif (w in ONES and ONES[w] or w in TENS) and (last in ("", "and", "hundred", "thousand") or len(parts) == 1 and not big and parts[0] < 100):
            parts.append(ONES.get(w) or TENS[w])
        elif w == "hundred" and parts and parts[-1] < 100 and last not in ("hundred", "and", "thousand"):
            parts[-1] *= 100
        elif w == "thousand" and parts and not big and last not in ("and", "thousand"):
            big, parts = 1000 * sum(parts), []
        else:
            return None
        last = w
    if last == "and" or last == "a":
        return None
    beside = len(parts) == 2 and parts[0] < 100
    if beside and not 10 <= parts[1] < 100:
        return None
    return big + (parts[0] * 100 + parts[1] if beside else sum(parts)) or None


PR = r"(?:(?:pull|poll|pool|full) requests?|p ?rs?)"
ONE = rf"{PR} ((?:number |hash )?[a-z0-9 ]{{1,40}})"
THAT = rf"(?:the|this|that|my) {PR}"
ON = rf"(?: (?:on|in|of|for|from) (?:{ONE}|{THAT}))?"
CHECKS = r"(?:checks|c ?i|pipeline|ci checks|github checks|github actions)"
RULES = [(re.compile(p), s) for p, s in (
    (rf"(?:(?:are|is) there |do i have |have i got |what |which )?(?:any |the |my )?(?:open |new )?{PR}(?: are| is)? (?:waiting(?: (?:for|on) (?:me|my review))?|(?:for me )?to review|that need my review|i (?:need|have) to review)", dict(act="waiting")),
    (rf"(?:show me |list |what are |how are |read me )?my (?:own )?open {PR}", dict(act="mine")),
    (rf"(?:what(?:'s| is)|show me what is|is anything|is there anything) assigned to me (?:on|in) (?:github|git hub)", dict(act="assigned")),
    (r"(?:which|what) issues are assigned to me(?: (?:on|in) (?:github|git hub))?", dict(act="assigned", kind="issue")),
    (rf"(?:which|what) {PR} are assigned to me(?: (?:on|in) (?:github|git hub))?", dict(act="assigned", kind="pr")),
    (r"is (?:my|the) (?:build|ci|c i|pipeline) (?:green|red)(?: yet| again)?|(?:did|have) (?:my|the) (?:(?:github |ci |c i )?checks (?:pass|passed)|(?:github |ci |c i )checks gone through)(?: yet)?|is (?:ci|c i) (?:green|red|passing|done)(?: yet)?", dict(act="checks", mine=True)),
    (rf"(?:are|did|have) (?:my |the |all |all the )?(?:(?:ci |github )?checks (?:green|red|pass|passed|passing)(?: yet)?{ON}|(?:ci |github )checks (?:done|through|ok)(?: yet)?{ON}|checks (?:done|through|ok)(?: yet)? (?:on|in|of|for|from) (?:{ONE}|{THAT}))|(?:how are|what about) the checks (?:on|of|for) (?:{ONE}|{THAT})|is (?:{ONE}|{THAT}) green(?: yet)?", dict(act="checks")),
    (rf"why (?:did|do|are|is|have) (?:my |the )?(?:(?:ci |github )?{CHECKS} (?:fail|failed|failing|red|broken){ON}|(?:(?:ci |github )check (?:fail|failed|failing){ON}|check (?:fail|failed|failing) (?:on|in|of|for|from) (?:{ONE}|{THAT})))|why (?:is|did) (?:{ONE}|{THAT}) (?:red|fail|failing)|(?:what|which checks?) failed (?:in ci|in c i|on github|on (?:{ONE}|{THAT}))", dict(act="why")),
    (rf"what(?:'s| is| has) (?:new|happening|going on|happened|changed) (?:in|on|with) (?:{ONE}|{THAT})|(?:tell me about|how is|what is|what's|summari[sz]e|read me|what about) {ONE}", dict(act="show")),
    (rf"(?:read(?: me)?|what are|show me|tell me) (?:the |all the |all )?(?:code review comments{ON}|reviews? comments (?:on|in|of|for|from) (?:{ONE}|{THAT}))|(?:read(?: me)?|what are) the reviews? (?:on|of|for|from) (?:{ONE}|{THAT})|what did (?:the )?reviewers? (?:say|write) (?:on|in|of|for|from|about) (?:{ONE}|{THAT})", dict(act="reviews")),
    (rf"approve (?:{ONE}|{THAT})", dict(act="approve")),
    (rf"merge (?:{ONE}|{THAT})", dict(act="merge")),
    (rf"(?:re ?run|run|restart|retry)(?: all)?(?: the| my)? failed (?:ci |github )?(?:checks?|jobs)(?: again)?{ON}", dict(act="rerun")),
    (rf"open {ONE}(?: (?:in (?:the|my) browser|on github))?", dict(act="open")),
    (r"(?:make|open|create|start) (?:a|the|me a) (?:new )?(?:pull|poll|pool|full) request (?:from|for|out of|with) (?:this|my|the current) branch", dict(act="create")))]
HINT = re.compile(r"request|assigned|\bp ?rs?\b|check|\bbuild\b|\bc ?i\b|pipeline|review|failed")


def step(text):
    if len(text) > 120 or not HINT.search(text):
        return None
    for rule, does in RULES:
        if m := rule.fullmatch(text):
            said = next(filter(None, m.groups()), None)
            n = number(re.sub(r" (?:in (?:the|my) browser|on github)$", "", said)) if said else None
            return None if said and n is None else dict(do="hub", **does, **(dict(n=n) if n else {}))
    return None

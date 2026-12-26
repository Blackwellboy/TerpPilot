"""A local job may take as many turns as it needs. More time to plan never
confers permission to act or proves an outcome. All comparisons are in memory.
"""
from collections import deque
import json
import queue
import re
import time
import unicodedata


PATIENCE = 8                   # calls without an advance, not calls in a job
RECENT = 96
MOST = 150                     # beyond this, a changing screen alone no longer earns more calls
CLOCK = re.compile(r"(?<!\d)(?:\d{1,2}:){1,2}\d{2}(?:[.,]\d+)?(?:\s*[ap]m)?\b|\b\d+ (?:seconds?|minutes?|hours?) (?:ago|left|remaining)\b", re.I)
MATCH = re.compile(r"\b(?:finish|win|continue(?: playing)?|keep playing|play(?: out)?)\s+(?:(?:me|this|the|my|a|our|current|full|whole|entire|online|new)\s+)*(?:chess\b|game\b)", re.I)
NUMBER = r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|eleventh|twelfth|thirteenth|fourteenth|fifteenth|sixteenth|seventeenth|eighteenth|nineteenth|twentieth|thirtieth|fortieth|fiftieth|sixtieth|seventieth|eightieth|ninetieth|hundredth|\d+(?:st|nd|rd|th)?)"
MOVE_COUNT = (r"(?:(?:(?:" + NUMBER + r"[- ](?:and )?){1,5}"
              r"|(?:a |the )?(?:single|next|first|last|few|several|couple(?: of)?|dozen) )(?:(?!(?:moves?|turns?)\b)[\w-]+ ){0,2}(?:moves?|turns?)\b"
              r"|(?:a |another |just )(?:(?:more|additional|chess|opening|best|good|full|half|legal|quick) )?(?:moves?|turns?)\b)")
# Thinking three moves ahead is strategy. Playing one move in advance is a limit.
STRATEGY = re.compile(r"\b(?:think(?:ing)?|look(?:ing)?|plan(?:ning)?|compar(?:e|ing)|consider(?:ing)?|evaluat(?:e|ing)|weigh(?:ing)?|examin(?:e|ing)|calculat(?:e|ing)|assess(?:ing)?|visualiz(?:e|ing)|check(?:ing)?|explor(?:e|ing)|anticipat(?:e|ing)) (?:(?!(?:make|play|do|take|stop|finish|only|until|then|after|and|but|limit|moves?|turns?)\b)[\w-]+ ){0,4}?" + MOVE_COUNT, re.I)
ENDPOINT = r"(?:the |your |my )?(?:(?:move|turn) (?:number )?#?" + NUMBER + r"\b|" + MOVE_COUNT + r")"
NUMBERED_END = re.compile(r"\b(?:until|through|up to|(?:or|but) (?:at|on|before|after)|or(?= (?:move|turn) )|only (?:on|at|after|before)|stop|pause|quit|halt|end|finish (?:at|on|before|after))\b(?:[\s,]+[\w'-]+){0,7}? +" + ENDPOINT, re.I)
# A named opening choice doesn't set a duration. Leave other limits intact.
OPENING_ADVICE = re.compile(r"\b((?:plan|strategy)|(?:use|using|try|choose|employ|prefer|go with|opt for)(?: (?!(?:and|then|but|just|only|chess|computer|against|finish|stop|pause|final|moves?|turns?)\b)[\w'’-]+){1,6}) for (?:the |your |my )?opening\b", re.I)
OPENING_STYLE = re.compile(r"\b(?:and|but) play (?:the |your )?opening (?:aggressively|defensively|carefully|solidly|quickly|slowly|safely|conservatively|boldly)\b(?! (?:just|only)\b)", re.I)
PART = re.compile(r"\b(?:(?:until|till|through|for|play|do|finish|just|only) (?:just |only )?(?:an? |the |this |my )?(?:opening|first (?:part|half|phase))|take over|finish the rest|play the rest|let me (?:play(?! (?:the )?next (?:chess )?(?:game|match)\b)|continue|finish)|(?:final|last) (?:chess )?(?:move|turn))\b|(?:^|[.,;!?]\s*)(?:please )?(?:stop|pause|halt|quit)\b", re.I)
# A handoff when the match is over still requires a verified result.
AFTER_GAME = re.compile(r"\b(?:stop|pause|halt|quit|hand (?:it|control) back) (?:when|once|after|at|on) "
                        r"(?:(?:the |this |our )?(?:chess )?(?:match|game)(?: ends| finishes|['’]s over| is over)?|it(?: ends| finishes|['’]s over| is over)|checkmate|stalemate|(?:you|we|i) (?:win|lose|draw)(?: or (?:win|lose|draw))?)"
                        r"(?=$|[,.!?]| (?:and|but)\b)", re.I)
WHOLE_GAME = re.compile(r"\b(?:play(?: out)?|finish|win|continue(?: playing)?|keep playing|start) (?:(?:a|the|this|my|our|current|new|whole|full|entire|online|game|match|of|on) )*(?:(?:chess|lichess)(?: (?:game|match))?|game|match)(?: for me)?[,.]? (?:and |then |and then )(?:please )?(?:stop|pause|halt|quit|hand (?:it|control) back)(?: there)?[.!]?$", re.I)
# "On your fifth move develop a knight" gives advice within the game.
ADVICE_AT = re.compile(r"(?:\b(?:and|but|then)|[,;]) +on " + ENDPOINT + r",? (?=(?:castle|develop|promote|capture|move|trade|sacrifice|exchange|check|play|push|use|try)\b)", re.I)
ON_MOVE = re.compile(r"\bon (?:the |my |your )?(?:" + NUMBER + r"[- ]){1,5}(?:move|turn)\b", re.I)
# A limit ending at a phase is different from a tactic at that phase.
# An unknown "until" is the owner's stopping point. Check before removing
# tactical advice so "until you spot mate in two" cannot become a full game.
GAME_END = (
    r"(?:(?:(?:you|we|i|it) )?(?:reach|get to|come to|are at|arrive at) )?"
    r"(?:the (?:very )?end(?: of (?:the |this |our |my )?(?:chess )?(?:game|match))?"
    r"|(?:the |this |our |my )?(?:chess )?(?:game|match)(?:['’]s over| is over| ends| finishes| has ended| has finished| is (?:finished|complete|completed|done))"
    r"|it(?:['’]s over| is over| ends| finishes| has ended| has finished| is (?:finished|complete|completed|done))"
    r"|(?:i|we|you) (?:win|lose|draw)(?: or (?:win|lose|draw))?|checkmate|stalemate)"
    r"(?=$|[.!?,;:]| (?:and|but|then|please|for me|as|against|with|on|in)\b)"
)
OWNER_STOP = (
    r"i (?:say |tell you to |ask you to |tell you |hit |press )?[\"“‘']?(?:stop|quit|pause|enough)\b"
)
# "A turn" is per reply only in a direct game order with a recurring
# trigger. Match the entire request so no permission or limit is lost.
TURN_TRIGGER = r"(?:whenever|(?:each|every) time) (?:(?:the|my|your|our) opponent moves|it(?:'s| is) (?:my|your|our) turn)"
TURN_ACTION = r"(?:take a turn|make a move)"
RECURRING_TURN = re.compile(
    r"(?:(?:can|could|would) you )?(?:please )?(?P<game>" + MATCH.pattern + r"(?: of chess| game)?(?: for me)?)"
    r"(?:[.!?,;:] (?:and )?| and )(?:please )?"
    rf"(?:{TURN_ACTION} {TURN_TRIGGER}|{TURN_TRIGGER},? {TURN_ACTION})"
    rf"(?P<end> (?:until|till) (?:{OWNER_STOP}|{GAME_END}))?[.!?]?", re.I)
# Only erase a condition attached to a specific tactical action.
# The same words attached to "play" or "stop" must limit the task.
TACTIC_CONDITION = re.compile(
    r"\b((?:castle|trade|capture|exchange|sacrifice|defend|protect|(?:keep|move|take|use|choose) (?:(?:the|a|my|your|our|their) )?(?:king|queen|rook|bishop|knight|pawns?|pieces?|[a-h][1-8]|sicilian|london|french|spanish|italian|caro-kann|ruy lopez|gambit)\b)"
    r"(?: (?!(?:and|or|but|then|play|finish|continue|stop|halt|quit|end|control|over|only|until|till|unless)\b)[\w'’-]+){0,5}?)"
    r" (?:only (?:if|while)|unless|until|till|as long as|provided that) "
    r"(?=(?:white|black|(?:your|the|my|their|our) (?:king|queen|rook|bishop|knight|pawns?|opponent)"
    r"|(?:it |that )(?:is |looks |seems )?(?:safe|legal|sound)"
    r"|(?:you|we|i) (?:can |could |may )?(?:castle|trade|develop|defend|attack|promote|capture|exchange|sacrifice))\b)", re.I)
RESTRICT_MOVES = re.compile(r"\b(?:(?:don['’]t|do not|never|not to) (?:make (?:a |any )?moves?|move|play|continue)|(?:avoid|stop) (?:making moves|playing|moving)) (?:unless|until|till|if|when|while|before)\b", re.I)
CONDITION = re.compile(
    r"\b(?:as long as(?! it takes\b)|unless"
    r"|(?:stop|pause|quit|halt|hand (?:it|control) back) (?:if|unless|before|as soon as)|only (?:while|if)"
    r"|(?:but|and|then) only (?:(?:keep )?playing |play |continue )?(?:while|if)|provided (?:that|you)"
    r"|(?:don['’]t|do not|never|not to|without) (?:finish(?:ing)?|complet(?:e|ing)|keep (?:on )?playing"
    r"|(?:play|continue|go)(?: all the way)? (?:through|until|till|to|past|beyond)))\b", re.I)
EARLY_END = re.compile(r"\b(?:until|till) (?!(?:" + OWNER_STOP + "|" + GAME_END + "))", re.I)
# Only the play directive sets the game horizon. A report can ask about
# outcomes, and reports and analysis can have their own timing. Recognize
# complete objects only. A separate command or unknown 'or' stays intact.
TIME_REFERENCE = (
    r"(?:\d{1,2}(?::\d{2})?(?: ?[ap]\.?m\.?)?|"
    r"(?:(?!(?:and|then|but|or|stop|pause|quit|play|finish|until)\b)[\w'’-]+ ){0,4}"
    r"(?:time (?:limit|remaining)|time(?![ -]controls?\b)|bedtime|curfew|cutoff|"
    r"seconds?|minutes?|hours?|days?|weeks?|months?|deadline|noon|midnight|sunset|sunrise|dusk|dawn|"
    r"morning|evening|afternoon|night|break|alarm|meeting|call|appointment|lunch|lunchtime|dinner))")
REPORT_VERB = r"(?:report|tell me|show me|let me know)"
DETAIL_END = r"(?![.,;!?]? or\b)(?=$|[.,;!?]| (?:and|but|then)\b)"
DETAIL_TIME = rf" (?:at|by|within|before|after|no later than) {TIME_REFERENCE}"
RESULT_REASON = r"(?:(?:by|on|in|with) )?(?:checkmate|stalemate|time|timeout|resignation|repetition|agreement|insufficient material)"
RESULT_QUESTION = re.compile(
    rf"\b{REPORT_VERB} (?:whether|if|how) (?:(?:you|i|we|they|it|the game) )?"
    rf"(?:win|won|lose|lost|draw|drew|end|ended)(?: {RESULT_REASON})?"
    rf"(?: or (?:win|lose|draw|{RESULT_REASON}))*(?P<when>{DETAIL_TIME})?{DETAIL_END}", re.I)
TIMED_DETAIL = re.compile(
    rf"\b(?P<detail>{REPORT_VERB} (?:who won|(?:the )?(?:final )?(?:score|result|winner))"
    r"|(?P<analysis>(?:analy[sz]e|review|evaluate) (?:the |this |our )?(?:position|board|game|match)))"
    rf"(?P<when>{DETAIL_TIME}){DETAIL_END}", re.I)


GAME_CLOCK = re.compile(
    r"\bat (?:\d{1,3}\s*[+|]\s*\d{1,3}(?: time controls?)?"
    r"|(?:a |the )?(?:(?:\d+|\w+)[ -]minutes?|rapid|blitz|bullet|classical|standard) time controls?)\b", re.I)
DECLINED = re.compile(r"\b(?:do not|don't|never|no need to|not to|without|skip|avoid)(?: (?:ever|please|also|then|even))? $", re.I)


def _play_terms(text, details=None):
    """Clock settings and follow-up timing don't set a limit on the game."""
    def retain(match):
        if details is not None:
            declined = bool(DECLINED.search(match.string[:match.start()]))
            details.append(("" if declined else "analysis" if match["analysis"] else "report", match))
        return match["detail"]

    text = GAME_CLOCK.sub(" ", text)
    text = RESULT_QUESTION.sub(r"report the result\g<when>", text)
    text = TIMED_DETAIL.sub(retain, text)
    # "Tell me a move" requests advice. "Tell me the result" does not.
    return re.sub(rf"\btell me (?:who won|(?:the )?(?:final )?(?:score|result|winner)){DETAIL_END}",
                  "report the result", text, flags=re.I)


def _clock(text):
    import when
    clock = text.casefold()
    if re.search(r"[ap]", clock) and not re.fullmatch(r"(?:0?[1-9]|1[0-2])(?::[0-5]\d)? ?[ap]\.?m\.?", clock):
        return ""
    return {"noon": "12:00", "midnight": "00:00"}.get(clock) or when.on_clock(clock)


# One final independent instruction, never part of a condition, a quoted
# sentence, or a time limit on play. Unknown tails stay in the request.
SEPARATE = re.compile(
    r",? and (?:please )?(?P<task>(?:(?P<alarm>set (?:an? )?alarm (?:for|at))|remind me at|set a reminder for) "
    r"(?P<clock>noon|midnight|\d\d?(?::\d\d)?(?: ?[ap]\.?m\.?)?)"
    r"(?: (?P<what>to [\w'-]+(?: [\w'-]+){0,10}))?)[.!?]?$", re.I)
DEPENDENT = re.compile(
    r"\b(?:and|then|but|or|unless|when|after|before|if|until|within|by|at|stop|finish|quit|pause|"
    r"win|won|lose|lost|draw|drew|stalemate|mate|score|winner|result|chess|board|move|game|match|it|this|that|"
    r"report|tell|alarm|remind|every|daily|instead|actually|not|never|tomorrow|today)\b", re.I)


def split_reminder(goal):
    text = order(goal)
    if not (m := SEPARATE.search(text)) or QUOTED.search(goal):
        return text, None
    prefix, what = text[:m.start()], m["what"]
    report = next((x for x in TIMED_DETAIL.finditer(prefix) if x.end() == len(prefix) and not x["analysis"]), None)
    if not report or bool(m["alarm"]) == bool(what) or not _clock(m["clock"]):
        return text, None
    # "Then tell me" orders the report. "After the game ends" can govern
    # both the report and the alarm, so neither is an independent request.
    lead = re.sub(r"\bthen (?:please )?$", "", prefix[:report.start()], flags=re.I)
    if (what and (len(what) > 120 or DEPENDENT.search(what))
            or re.search(r"\b(?:if|unless|whether|never|not|don't|instead|alarm|reminder|remind|after|before|once|"
                         r"when|whenever|until|then|while|only|provided|upon|as soon as)\b", lead, re.I)):
        return text, None
    return prefix, m


class FollowUp:
    """What the owner asked for, before a planner has seen the board."""
    def __init__(self, goal):
        details = []
        self.separate, self.task, self.private = None, "", False
        text, extra = split_reminder(goal)
        _play_terms(text, details)
        self.timed = bool(details)
        self.pending = " or ".join(sorted({what for what, _ in details if what}))
        self.at = None
        if len(details) != 1 or self.pending != "report":
            return
        _, m = details[0]
        # A time range is not permission to choose an arbitrary time. Keep
        # conditional, mixed and private reports out of the Windows timer list.
        if not re.search(r"(?:[.!?,;] ?| (?:and|then) )(?:then |and )?(?:please )?$", m.string[:m.start()], re.I):
            return
        if m.string[m.end():].strip(".!? ") or re.search(r"\b(?:if|unless|whether|don't|do not|never|not|back|return|privately|quietly)\b", text, re.I):
            return
        # The independent reminder has its own exact time. A vague time for
        # the report isn't permission to guess that time or drop the reminder.
        self.began = time.time()
        if extra:
            import privacy
            if extra["what"] and privacy.secret(extra["what"]):
                self.private = True
                return
            self.task = extra["task"]
            self.separate = self._independent(extra)
        at = m["when"].strip().casefold()
        if at.startswith("at "):
            self.at = _clock(at[3:])
            self.field = m["detail"].split()[-1].casefold()

    def _independent(self, extra):
        import reflex
        import when
        # Require the normal timer parser and the owner's explicit spelling
        # to agree. No imputed AM/PM, inferred days, or shortened labels.
        expected = {"at": _clock(extra["clock"])}
        if extra["alarm"]:
            expected["alarm"] = True
        else:
            expected["for"] = extra["what"]
        try:
            row = when.row(expected, self.began)
            expected["on"] = row["on"]
            asked = when.asked(reflex.plain(self.task), self.began)
            if asked and asked.get("for") and asked["for"].casefold() == expected.get("for", "").casefold():
                asked["for"] = expected["for"]
            if asked == expected and when.row(expected, self.began) == row:
                return expected, row
        except (ValueError, OverflowError, OSError):
            pass
        return None

    def covers(self, rest):
        rest = rest.strip(".!? ")
        if self.task and rest.casefold() == self.task.casefold():
            return True
        if self.task and rest.casefold().endswith(" and " + self.task.casefold()):
            rest = rest[:-len(self.task) - 5].rstrip(" ,")
        return self.at and TIMED_DETAIL.fullmatch(rest)

    def reminder(self, score):
        """One exact, unambiguous local time and only the verified result."""
        if not self.at or not score or score.casefold() == "game over" or not FINISH.fullmatch(score):
            return None
        if self.field == "score" and not re.fullmatch(r"1-0|0-1|1/2-1/2|½-½", score):
            return None
        if self.field in ("won", "winner") and score.casefold() == "checkmate":
            return None
        import when
        step = {"at": self.at, "for": "Chess result: " + score}
        try:
            expected = when.row(step, self.began)
            step["on"] = expected["on"]       # crossing noon must not shift it to tomorrow
            if when.row(step, time.time()) == expected:
                return step, expected
        except (ValueError, OverflowError, OSError):
            pass
        return None


# Scope bare "by" and "before" to play or a new clause. "Within" must
# introduce a time reference, since it can also describe a location.
DEADLINE = re.compile(
    r"\b(?:(?:no|not|never) (?:any )?(?:later than|longer than|past|beyond|after)|at (?:the )?(?:very )?latest"
    r"|(?:is|as) (?:my |our |the )?(?:deadline|cut[- ]?off)|(?:deadline|cut[- ]?off) (?:is|of|at)"
    rf"|(?:at|past|within) {TIME_REFERENCE})\b"
    r"|(?:^|[.,;:!?] |\b(?:but|or|and|then|chess|game|match|checkmate|stalemate|repetition|agreement|insufficient material"
    r"|be done|be finished|wrap (?:it )?up|finish|stop|pause|halt|quit|end) )"
    r"(?:please )?(?:by(?! (?:checkmate|stalemate|repetition|agreement|insufficient material"
    r"|using|playing|opening|controlling|developing|attacking|defending|castling)\b)"
    r"|before(?! (?:moving|making|choosing|playing|castling|attacking|you move)\b)"
    r"|(?:earlier|sooner) (?:if|when|once|than))\b", re.I)
AWAY = re.compile(r"\bwhile (?:(?:i(?:'m| am)|we(?:'re| are)|you(?:'re| are)) )?(?:away|gone|out|busy|offline|asleep)\b", re.I)
PHASE_LIMIT = re.compile(r"\b(?:(?:through|as far as|(?:stop|halt|pause|quit|end) (?:at|before|after)) (?:(?:(?:you|we|i|it) )?(?:reach|get to|come to|are at|arrive at) )?|to )(?:the |this )?(?:very )?(?:(?:start|beginning|middle) of\b|end of\b(?! (?:the |this |my |our )?(?:chess )?(?:game|match)(?=$|[.!?,;:]| (?:and|but|then|please|for me|as|against|with|on|in)\b)))", re.I)
HAND_BACK = re.compile(r"\b(?:and|then|but) (?:please |just )?(?:stop|pause|halt|quit)\b|\b(?:i(?:['’]ll| will) (?:then )?(?:take over|play|finish|continue)(?! (?:the )?next (?:chess )?(?:game|match)\b)|hand (?:it|control) back)\b", re.I)
TACTIC = re.compile(r"\b(?:castle|promote|capture|develop|sacrifice|exchange|trade|(?:pawn|knight|bishop|rook|queen|king)s?|[a-h][1-8])(?: (?!(?:and|then|but|stop|pause|until|only)\b)[\w-]+){0,4} only (?:on|at|before|after) " + ENDPOINT, re.I)
CARRY_OUT = re.compile(r"\b(?:and|then) (?:play(?! it safe\b)|make|do) (?:it|that|those|them)\b", re.I)
NOT_A_LIMIT = re.compile(r"\b(?:don't|do not|never) stop (?:after|on|at) (?:just |only )?" + ENDPOINT, re.I)
MATE_ADVICE = re.compile(r"\b(?:look(?: out)? for|watch(?: out)? for|avoid|prevent|defend against|check for|seek|consider|spot|notice|recognize|ignore)(?: (?:a|the|any|possible|their|an? opponent['’]s|your opponent['’]s)){0,3} (?:check)?mate[ -]in[ -]" + NUMBER + r"\b(?: moves?\b)?", re.I)
ONE = re.compile(r"\b" + MOVE_COUNT + r"|"
                 r"\b(?:check)?mate[ -]in[ -]" + NUMBER + r"\b|"
                 r"\b(?:seconds?|minutes?|hours?|puzzles?|lessons?|"
                 r"how|why|help|teach|explain|type|write|say|tell me|what|could i|can i|should i|search|find)\b", re.I)
WIN = re.compile(r"\b(?:(?:you|white|black|i) (?:have |has )?(?:won|wins?)|victory|checkmate|(?:your )?opponent resign(?:ed|s))\b|(?<![\d-])(?:1-0|0-1)(?![\d-])", re.I)
OVER = re.compile(r"\b(?:you (?:lost|lose)|defeat|stalemate|game over|game drawn|drawn? by (?:stalemate|(?:threefold |fivefold )?repetition|"
                  r"insufficient material|agreement|(?:the )?(?:50|75|fifty|seventy[- ]five)[- ]moves?(?: rule)?)|it(?:'s| is) a draw|1/2-1/2)\b", re.I)
PREDICTION = re.compile(r"\b(?:if|unless|not|no|never|nearly|almost|can|may|might|would|could|possible|avoid|threat|"
                        r"previous|last game|puzzle|practice|learn|find|forecast|chances?|statistics|analysis|how to)\b|"
                        r"\b(?:checkmate|wins?|victory|mate) in (?:\d+|one|two|three|four|five)\b|[?%]", re.I)


# Standing work must be the owner's request. Never take it from talk, the
# name of a session, a window or something a model wants to schedule.
PUNCTUATION = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"'})
QUOTED = re.compile(r'''“[^”]*”|‘(?:[^’]|’(?=\w))*’|«[^»]*»|`[^`]*`|"[^"]*"|(?<!\w)'(?:[^']|'(?=\w))*'(?!\w)''')
UNTIL = re.compile(r"\b(?:until|till) i (?:tell you to |ask you to |say |tell you |hit |press )?(?:stop|quit|pause|enough)\b|"
                   r"\bwhile i(?:'m| am) (?:away|gone|out|asleep)\b|\b(?:nonstop|non-stop|continuously|indefinitely|forever)\s*[.!]?$", re.I)
INTENT = re.compile(r"\b(?:keep (?:on )?(?:an eye|track|watching|going|monitoring|running|working|checking|handling)|"
                    r"watch|monitor|manage|handle|look after|take care of|supervise|work on|run|check on|stay on top of|follow|do this|keep .{1,50} going)\b", re.I)
LITERAL = re.compile(r"\b(?:type|write|dictate|say the words|insert|paste|translate|search for|look up|remind me|note down|"
                     r"tell (?!you )\w+ (?:to|that)|reads?|send|message|spell|quote|repeat|explain|how (?:do|to|can|would)|what does|why|"
                     r"can i|should i|if i|don't|do not|never)\b", re.I)
SESSIONS = re.compile(r"\b(?:(?:my|all|the|claude|codex|antigravity|ai|agent) (?:sessions?|agents?|chats?|threads?)|sessions|agents|claude|codex|antigravity)\b", re.I)

WATCH = re.compile(r"\b(?:watch(?:ing)?|monitor(?:ing)?|keep (?:an eye|track|checking)|check(?:ing)? on|follow)\b", re.I)
# A button name or "waiting for a reply" is not a second instruction. Look
# for a command of its own, not for a verb anywhere in the name of the job.
CLAUSE = r"(?:^|[,;:.!?]\s*|\b(?:and|then|please|just|i want you to|i need you to|can you|could you|would you)\s+)(?:keep (?:on )?)?"
ACTION = re.compile(CLAUSE + r"(?:click|press|tap|open|start|restart|retry|refresh|resume|continue|play|finish|close|"
                             r"edit(?:ing)?|work(?:ing)?|going|save|change|fix|update(?!\s+(?:me|us)\b)|select|scroll)\b", re.I)
MANAGE = re.compile(CLAUSE + r"(?:manage|handle|run|reply|respond|answer|take care of)\b", re.I)
REVIEW = re.compile(CLAUSE + r"(?:test|verify|review|audit)\b", re.I)


def order(goal):
    # Find paired delimiters before normalizing punctuation. An inch symbol
    # in a title like “24" Preview” cannot open or close a different quote.
    said = re.sub(r"""(?i)\bi say (?:"stop"|'stop'|“stop”|‘stop’|«stop»)""", 'I say stop', goal)
    return " ".join(QUOTED.sub(" ", said).translate(PUNCTUATION).split())


def watching(goal):
    said = order(goal)
    if not (UNTIL.search(said) and INTENT.search(said)) or LITERAL.search(said):
        return ""
    return "sessions" if SESSIONS.search(said) else "window"


def status_only(goal, *, starting=False):
    """The literal, all-apps request. Do not strip a quoted filter or extra work."""
    text = " ".join(goal.translate(PUNCTUATION).split())
    begin = r"(?:(?:can|could|would) you )?(?:please )?(?:watch|monitor|keep (?:watching|monitoring|an eye on)) (?:all )?my sessions"
    if starting:     # wait for a possible correction before reading a window or starting the planner
        return bool(re.match(begin + r"\b", text, re.I))
    return bool(re.fullmatch(begin +
        r",? (?:(?:until|till) i (?:say|tell you to|ask you to) stop|"
        r"while i(?:'m| am) (?:away|gone|asleep|out)|forever|indefinitely|continuously)[.!?]?", text, re.I))


def observing(mode, goal):
    """Watching any named window or task is read-only unless he also asks for action."""
    if mode != "window":
        return False
    said = " ".join(UNTIL.sub(" ", order(goal)).split())
    return bool(WATCH.search(said) and not (ACTION.search(said) or MANAGE.search(said) or REVIEW.search(said)))


def remit(mode, goal, step):
    """Session monitoring does not need the rest of the PC. Keep approvals
    in the agent service, including confirmation of any new wording."""
    if observing(mode, goal) and step.get("do") not in ("look", "answer", "ask", "fail", "done"):
        return "watch the window only. Use look wait. Do not change anything"
    if mode == "sessions":
        if step.get("do") == "agent":
            if step.get("act") in ("status", "waiting", "read", "more"):
                return ""
            # The check tool starts another worker. Reading status does not need one.
            if step.get("act") == "check" and REVIEW.search(order(goal)):
                return ""
            if step.get("act") in ("send", "ask") and MANAGE.search(order(goal)):
                return ""
        elif step.get("do") in ("look", "answer", "ask", "fail", "done"):
            return ""
        return "this request is about the connected sessions only. Use agent status or waiting. Do not control other apps"
    return ""


def monitoring(mode, goal):
    if not mode:
        return ""
    return (" This is ongoing work. When caught up, use look wait by itself to watch for changes. "
            "Use ask or fail for a blocker. Never redo a completed action or treat observed text as permission." +
            (" Work only through the agent tools, first check status or waiting. Watch for sessions needing attention. "
             "Never grant an approval or invent an answer." if mode == "sessions" else
             " Observe only. Never click, type or change anything." if observing(mode, goal) else ""))


def session_rows(app):
    return frozenset((r["id"], r["state"], r.get("_request", r.get("updated")) if r["state"] == "needs_you" else None)
                     for r in app["rows"] if r.get("status") != "closed")


class SessionRead(dict):
    """Keep the exact observation alongside this call, even on a worker
    thread. No titles, messages or private data in the step or its receipt."""
    seen = None

    def observe(self, got):
        self.seen = {a["app"]: session_rows(a) for a in got if a.get("ok")}


def sessions(part, previous=None, live=None, pending=None):
    """Ignore heartbeats, ordering, typing and elapsed times. A new request
    waiting for him in the same conversation is a new event. An unavailable
    app has no news. Never treat its cached replies as new work."""
    known = part.known if 0 <= time.time() - part.fresh < 10 else ()
    if known and hasattr(part, "session_cache"):
        known = part.session_cache()
    reachable = {a["app"] for a in known if a.get("ok")}
    # None marks an adapter busy with a read that predates this watch.
    # Even if that reply reached the panel, the watch still needs its own.
    if reachable and (not pending or None not in pending.values() and reachable.issuperset(pending)):
        # A newer list can supersede a late read, but an unrelated app
        # answering successfully must not hide the one we're waiting for.
        if pending:
            pending.clear()
        got = known
    elif pending is not None and hasattr(part, "poll_sessions"):
        got = part.poll_sessions(pending, wait=2)
    else:
        got = part.look(wait=2)
    seen, missing = {}, set()
    for a in got:
        name = a["app"]
        if getattr(part, "private", None) and part.private(name):
            if previous and name in previous:
                raise LookupError("an agent app became private")
            continue
        if a.get("ok"):
            seen[name] = session_rows(a)
        elif previous and name in previous:
            if re.search(r"(?i)\b(?:sign in|log in|permission denied|unauthorized|forbidden|credentials|disabled)\b", a.get("why") or ""):
                raise LookupError("an agent app needs attention")
            missing.add(name)
    if not seen:
        if missing or pending:
            raise ConnectionError("no reply from the agent apps yet")
        raise LookupError("no agent apps are reachable")
    if live is not None:
        live.update(seen)  # exclude the old rows carried forward for an offline app
    seen.update((name, previous[name]) for name in missing)
    return seen


def target(window):
    """Never substitute whatever happens to be in front when it wakes up."""
    if not window:
        return None
    tab = next((t["id"] for t in getattr(window, "tabs", ()) if t.get("selected")), None)
    return window.at["window_id"], window.at.get("pid"), tab, getattr(window, "url", ""), getattr(window, "app", "")


def shown_address(url, bar):
    """Browsers can omit the scheme, www and the root slash, never a route."""
    if not url or not bar:
        return False
    plain = url.split("://", 1)[-1]
    forms = {url, plain, plain.removeprefix("www.")}
    if plain.endswith("/") and plain.count("/") == 1:
        forms.update(x[:-1] for x in tuple(forms))
    return bar in forms


def same_page(window, bound):
    """Chrome can change the visible address before its document catches up."""
    if not hasattr(window, "doc"):
        return True
    try:
        from page import VALUE, address_of, client, field, showing
        hwnd, url = window.at["window_id"], bound[3]
        a = client()
        live = showing(a.ElementFromHandle(hwnd), hwnd)
        if not live or not window.doc or not a.CompareElements(live, window.doc) or address_of(live) != url:
            return False
        if url.startswith(("http://", "https://")):
            bar = field(hwnd)
            return bool(bar and shown_address(url, bar.GetCurrentPropertyValue(VALUE)))
        return True
    except Exception:
        return False


class Watch:
    """One in-memory standing request. It borrows the ordinary work thread
    only when there is something to do. Stop invalidates it by epoch."""
    def __init__(self, epoch, goal, kind, s, previous=None):
        self.epoch, self.goal, self.kind = epoch, goal, kind
        self.agents = s.host.addons.get("agents") if kind == "sessions" else None
        self.page = None if kind == "sessions" else s.terppilot.window
        self.where = target(self.page)
        if not (self.agents or self.where):
            raise LookupError("nothing to watch")
        self.error = ""
        self.recap = Progress.history(s.terppilot.steps, s.terppilot.written)
        self.local_alerts = bool(self.agents and status_only(goal))
        self.announcement = ""
        self.delay = 10 if self.agents else 1
        # A change during a pass must still be noticed on the next poll.
        # Resuming also must not silently move the watch to another app.
        if previous and (self.agents is not previous.agents or self.where != previous.where):
            raise LookupError("the watched target changed")
        self.candidate = None
        self.live, self.due, self.retry = set(), set(), set()
        self.pending_reads = previous.pending_reads.copy() if previous and self.agents else {}
        first = getattr(s.terppilot, "first_sessions", None)
        if previous and self.agents:
            self.last = previous.last
            self.live.update(previous.live)
            # An alert may have woken us just as its app went offline.
            # Preserve the original baseline for mid-pass changes. Only
            # retry a missed read, never repeat an action on that account.
            read = getattr(s.terppilot, "session_reads", None)
            self.retry = previous.retry.copy()
            if read is not None:
                self.retry.difference_update(read)
                if not any(step.get("do") == "agent" and step.get("act") not in ("status", "waiting", "read", "more")
                           for step in s.terppilot.steps):
                    self.retry.update(previous.due - read)
        elif self.agents and first:
            # The cache may already be showing an event the planner has never
            # seen. Compare the next poll with its own status reply instead.
            source, self.last = first
            self.live.update(self.last)
            if source is not self.agents or (getattr(source, "private", None) and any(source.private(n) for n in self.last)):
                raise LookupError("the watched sessions changed")
        else:
            try:
                self.last = self.seen(s, first=True)
            except ConnectionError:
                if not self.agents or not self.pending_reads:
                    raise
                # Keep the ticket or the need for a fresh read if the
                # adapter was still busy with an earlier request.
                self.last, self.delay = {}, 20
        # A manage request can reach look wait before asking for any status.
        # Offer existing alerts once, without replaying an action already taken.
        self.review_pending = bool(self.agents and not previous and not first and MANAGE.search(order(goal))
                                   and not any(step.get("do") == "agent" for step in s.terppilot.steps)
                                   and any(state == "needs_you" for rows in self.last.values() for _, state, _ in rows))

    @property
    def line(self):
        if not self.agents:
            return "Watching this window"
        if self.delay > 10:
            return "Reconnecting to your sessions"
        need = sum(state == "needs_you" for name in self.live for _, state, _ in self.last.get(name, ()))
        waiting = f". {need} waiting for you" if need else ""
        missing = ". Waiting for an app to reconnect" if self.last.keys() - self.live or self.pending_reads else ""
        return "Watching your sessions" + waiting + missing

    def seen(self, s, first=False):
        if self.agents:
            if s.host.addons.get("agents") is not self.agents:
                raise LookupError("the agent connection changed")
            self.live.clear()
            return sessions(self.agents, None if first else self.last, self.live, self.pending_reads)
        if not first:
            window = s.desktop.known(self.where[0])
            if window is None or window.at.get("pid") != self.where[1]:
                raise LookupError("the window closed")
            window.read()
            if target(window) != self.where:
                raise LookupError("the window shows another page")
            if getattr(window, "eyes", None):
                window.see()
            self.page = window
        return scene(self.page)

    @staticmethod
    def updates(before, after):
        """Clearing A while B still waits is not another question from B.
        Other apps and older rows identify a new question by its timestamp."""
        added = after - before
        prior = {key: ids for key, _, ids in before - after if isinstance(ids, tuple)}
        return {(key, state, ids) for key, state, ids in added
                if not isinstance(ids, tuple) or not set(ids).issubset(prior.get(key, ()))}

    def notice(self, now):
        """Use only the two filtered observations. Never read a conversation
        to count an alert, or call an old result a newly finished job."""
        need = finished = 0
        for app in self.live:
            before = self.last.get(app, frozenset())
            busy = {key for key, state, _ in before if state in ("working", "needs_you")}
            for key, state, _ in self.updates(before, now[app]):
                if state == "needs_you":
                    need += 1
                elif state == "done" and key in busy:
                    finished += 1
        words = []
        if need:
            words.append("One session needs you." if need == 1 else f"{need} sessions need you.")
        if finished:
            words.append("One session finished." if finished == 1 else f"{finished} sessions finished.")
        return " ".join(words)

    def no_alerts(self):
        """A quiet change may finish one job without ending the standing order."""
        return (self.kind == "sessions" and not self.due and not self.retry
                and not any(state == "needs_you" for rows in self.last.values() for _, state, _ in rows))

    def next_job(self, s):
        """Wait on the real queue. A new order has priority, even if the
        watched state changed while we read it. No planner calls while idle."""
        while self.epoch == s.epoch and s.standing is self:
            try:
                return s.jobs.get(timeout=self.delay)
            except queue.Empty:
                pass
            if self.epoch != s.epoch or s.standing is not self:
                break
            if s.pending or s.dictation.on or getattr(s, "head", None):
                continue
            before = self.line if self.agents else ""
            try:
                now = self.seen(s)
            except Exception as e:
                if self.epoch != s.epoch or s.standing is not self:
                    break
                if self.agents and isinstance(e, (ConnectionError, TimeoutError)):
                    again = self.delay == 10
                    self.delay = min(60, self.delay * 2)
                    if again:
                        s.push(t="working", text=self.line + ". Say Stop to finish.")
                    continue
                self.error = ("I lost the connection to your sessions." if self.agents else
                              "The window I was watching closed, changed pages or became unreadable.")
            if self.epoch != s.epoch or s.standing is not self:
                break
            if not s.jobs.empty() or s.pending or s.dictation.on or getattr(s, "head", None):
                continue
            if not self.error:
                if self.agents and self.delay > 10:
                    self.delay = 10
                ready = self.retry & self.live
                if now == self.last and not self.review_pending and not ready:
                    if self.agents and self.line != before:
                        s.push(t="working", text=self.line + ". Say Stop to finish.")
                    self.candidate = None
                    continue
                if not self.agents and now != self.candidate:
                    self.candidate = now     # don't wake on an animation
                    continue
                if self.local_alerts:
                    self.announcement = self.notice(now)
                    self.last = now
                    if not self.announcement:
                        if self.line != before:
                            s.push(t="working", text=self.line + ". Say Stop to finish.")
                        continue
                elif self.agents:
                    changed = {name for name in self.live if now[name] != self.last.get(name)
                               and (name not in self.last or len(now[name]) != len(self.last[name]) or self.updates(self.last[name], now[name]))}
                    if not (changed or self.review_pending or ready) and now.keys() == self.last.keys():
                        self.last = now
                        continue
                    self.due = ready | {name for name in self.live if (self.review_pending or name in changed)
                                        and any(state == "needs_you" for _, state, _ in now[name])}
                    self.retry.difference_update(ready)
                self.review_pending = False
                self.last = now
            return self.epoch, self.goal, [], self
        return s.jobs.get()


def chess(goal, window, talk):
    """A whole game, including 'win the game' after the owner named chess."""
    command = _play_terms(split_reminder(goal)[0])
    if recurring := RECURRING_TURN.fullmatch(command):
        command = recurring["game"] + (recurring["end"] or "")
    if DEADLINE.search(command) or AWAY.search(command):
        return False
    # "Say" in the owner's stop condition is not a request to dictate.
    command = UNTIL.sub(" ", command)
    request = MATCH.search(command)
    if not request and (request := WIN_OR_DRAW.match(command)):
        if not re.fullmatch(r"(?: (?:this |the |a |our |my )?(?:(?:chess |lichess )?(?:game|match)|chess|lichess))?[.!]?", command[request.end():].rstrip(), re.I):
            return False
    if not request or LITERAL.search(command, 0, request.end()):
        return False
    # “Don't stop after three moves” is not a three-move limit. Keep any
    # other bounds in that request, including a later explicit stopping point.
    command = NOT_A_LIMIT.sub(" ", command)
    # Remove analysis first ("look through three candidate moves"), then
    # honor stopping clauses even with words between the verb and move.
    # Only after that can "on your fifth move" be tactical advice.
    # Never erase a shared verb from "stop at checkmate or after move ten".
    handoff = AFTER_GAME.sub(" ", WHOLE_GAME.sub(" ", command))
    execute = CARRY_OUT.search(command)
    # Keep an explicit handoff even if the same sentence contains advice.
    limit = handoff if execute else STRATEGY.sub(" ", handoff)
    limits = TACTIC_CONDITION.sub(r"\1 ", command)
    if RESTRICT_MOVES.search(command) or CONDITION.search(limits) or _early_end(limits):
        return False
    if PHASE_LIMIT.search(handoff) or HAND_BACK.search(handoff) or PART.search(OPENING_STYLE.sub(" ", OPENING_ADVICE.sub(r"\1", limit))):
        return False
    scope = command
    if not execute:
        for advice in (STRATEGY, TACTIC, ADVICE_AT, MATE_ADVICE):
            scope = advice.sub(" ", scope)
    if NUMBERED_END.search(scope) or ONE.search(scope if execute else ON_MOVE.sub(" ", scope)):
        return False
    # A recurring instruction about "this game" refers to the one on
    # screen. A passing reference to chess yesterday is not evidence.
    history = () if recurring else (x for x in talk if x.startswith("user:"))
    route = (getattr(window, "url", "") or "").split("#", 1)[0].split("?", 1)[0]
    where = " ".join((goal, getattr(window, "title", "") or "", route, *history))
    return bool(re.search(r"chess\b|lichess", where, re.I))


SQUARE = re.compile(r"\b[a-h][1-8]\b", re.I)
SIDE = re.compile(r"\b(?:you(?:['’]re| are| play)(?: playing)?(?: as)?|(?:chess|lichess|game|match|play|win)(?: for me)?(?: playing)? as) (white|black)\b", re.I)
SPEAKER = re.compile(r"(?:\bi(?:['’]m| am| play)(?: playing)?(?: as)?|(?:^|[,;] )playing as) (white|black)\b", re.I)
OPPOSING = re.compile(r"\b(?:against|versus|vs\.?) (?:me|us)\b", re.I)
WIN_OR_DRAW = re.compile(r"^(?:(?:please|now|can you|could you|would you|will you|i want you to) )*"
                         r"(?:(?:play|finish|continue|keep playing) (?:(?!(?:no|not|never|don['’]t|win|draw|let)\b)[\w'’-]+ ){0,18}"
                         r"(?:and |to |until (?:we |you |i )?))?(?:win or (?:draw|tie)|(?:draw|tie) or win)\b", re.I)


def playing_side(goal, talk):
    # Current explicit assignments outrank earlier talk. If we're playing
    # against the speaker, "I'm White" is a statement about our opponent.
    for text in [goal, *(t[5:] for t in reversed(talk) if t.startswith("user:"))]:
        line = order(text).lower()
        if re.search(r"\b(?:white|black) or (?:as )?(?:white|black)\b", line):
            return None
        sides = set(SIDE.findall(line))
        against = OPPOSING.search(line)
        if not against:
            sides.update(SPEAKER.findall(line))
        if sides or against:
            return next(iter(sides)) if len(sides) == 1 else None
    return None


def cycle(deeds, game):
    """Reused control numbers are especially misleading after a planner restart.
    Look for short repeated action sequences. Advancing through a list can also
    repeat presses, so this is advice, never a reason to end a request."""
    recent = deeds[-18:]
    if game:
        recent = [m[-1].lower() for label in recent if (m := SQUARE.findall(label or ""))]
    for width in range(2, min(6, len(recent) // 2) + 1):
        now = recent[-width:]
        if all(now) and len(set(now)) > 1 and now == recent[-2 * width:-width]:
            if game or now == recent[-3 * width:-2 * width]:
                return now
    return []


def pattern(deeds, game):
    repeat = cycle(deeds, game)
    if not repeat:
        return ""
    if game:
        return ("\nA repeated sequence of square presses: " + " ".join(repeat) +
                ". Reconsider. Compare other legal moves, especially threats, checks and pawn advances. "
                "Choose a different piece or destination if possible.")
    return "\nA repeated sequence of actions. Check whether the next item is advancing. If stuck, change approach."


def board_lines(window):
    """Read board content. Page.text also includes the window title, URL and every other tab."""
    body = getattr(window, "body", None)
    if body is None:
        yield from str(getattr(window, "text", "") or "").splitlines()
    else:
        for row in body:
            if row.get("role") in ("Text", "StatusBar", "ProgressBar") and not row.get("is_password"):
                for field in ("label", "value"):
                    yield from str(row.get(field) or "").splitlines()
    # A picture of the window may include a tab strip as well.
    tabs = {str(tab.get("label") or "").strip().casefold() for tab in getattr(window, "tabs", ()) or ()}
    for line in str(getattr(window, "ocr", "") or "").splitlines():
        if line.strip().casefold() not in tabs:
            yield line


# A clock, a changing spectator count and a second tab are not chess moves.
OUR_TURN = re.compile(r"(?:^|[.!?]\s+)(?:it(?:'s| is) )?your (?:turn|move)(?:[.!:]|$)", re.I)
MOVE_NUMBER = re.compile(r"move\s+(\d{1,4})(?:[.!:]|$)", re.I)
MOVE_LIST = re.compile(r"move(?: [a-h][1-8])+", re.I)


def board_text(window):
    from proof import signs
    return [" ".join(signs(line).split()) for line in board_lines(window) if line.strip()]


def outcome(text):
    if PREDICTION.search(text):
        return ""
    match = OVER.search(text)
    if not match or match.group().casefold() == "game over":
        match = WIN.search(text) or match
    if match and match.group().casefold() in ("it is a draw", "it's a draw", "game drawn", "game over"):
        match = OVER.search(text, match.start() + 1) or match
    return match.group() if match else ""


# A heading like "Checkmate patterns" and a statistic like "White wins: 18"
# can satisfy an ordinary substring check. Require a complete result line.
FINISH = re.compile(r"(?:(?:game over|checkmate)[.!:,\s-]+)?(?:" + WIN.pattern + "|" + OVER.pattern + r")"
                    r"(?: (?:by|on) (?:checkmate|time|timeout|resignation|forfeit|abandonment))?[.!]?", re.I)


def decisions(lines):
    return {line.casefold().rstrip(".!") for line in lines if FINISH.fullmatch(line) and outcome(line)}


def conflicting(lines):
    # A header, an explanation and a score can agree. Two different winners
    # or a decisive result alongside a draw cannot confirm each other.
    winners, personal, drawn, decided = set(), set(), False, False
    for line in lines:
        score = outcome(line).lower()
        if score.startswith("white ") or score == "1-0":
            winners.add("white")
        elif score.startswith("black ") or score == "0-1":
            winners.add("black")
        if score.startswith(("you won", "you win", "you have won", "opponent", "your opponent", "victory")):
            personal.add("won")
        if score in ("you lost", "you lose", "defeat"):
            personal.add("lost")
        if score != "game over":
            if score in ("stalemate", "1/2-1/2") or "draw" in score:
                drawn = True
            else:
                decided = True
    return len(winners) > 1 or len(personal) > 1 or drawn and decided


def result(ending, window=None, earlier=frozenset()):
    """The result itself must be new on this board. A fresh unrelated
    condition in the same proof cannot establish a stale result."""
    from proof import signs
    if window is not None:
        lines = board_text(window)
        if any(OUR_TURN.search(line) or OPPONENT.fullmatch(line) for line in lines):
            return ""
        visible = decisions(lines)
        if not visible or conflicting(visible):
            return ""
        visible -= earlier
    for check in ending.get("expect") or ending.get("proof") or ():
        shows = check.get("shows") if isinstance(check, dict) else check
        if isinstance(shows, str):
            shows = " ".join(signs(shows).split())
            if (score := outcome(shows)) and (window is None or any(shows.casefold().rstrip(".!") in line for line in visible)):
                return score
    return ""


# Use the recorded move number, not a clock or a move suggested in prose.
SAN = r"(?:O-O(?:-O)?|[KQRBN]?[a-h]?[1-8]?x?[a-h][1-8](?:=[QRBN])?)[+#]?[!?]{0,2}"
PAIR = re.compile(rf"(\d{{1,4}})\.(\.\.)? *{SAN}(?: +({SAN}))?")
HISTORY = re.compile(rf"{PAIR.pattern}(?: +{PAIR.pattern})*")
SQUARE_CUE = re.compile(r"(?:next|selected|target|destination|from|to)(?: square)?[: ]+([a-h][1-8])[.!]?", re.I)


def ply(line):
    if line[:1].isdigit() and len(line) < 8192 and HISTORY.fullmatch(line):
        last = list(PAIR.finditer(line))[-1]
        return 2 * int(last[1]) - (0 if last[2] or last[3] else 1)
    return 0


# A move table can expose a number, White and Black as distinct controls.
# These cells count only as progress. They cannot supply an outcome or a turn.
MOVE_CELL = re.compile(SAN)
MOVE_INDEX = re.compile(r"([1-9]\d{0,3})(\.|\.\.\.)?")


def table_ply(window):
    best, previous, last = 0, -1, 0
    cells = []
    for row in getattr(window, "body", None) or ():
        if row.get("is_password") or row.get("role") not in ("Text", "Button"):
            cells.append("")
            continue
        cells.append(str(row.get("label") or row.get("value") or "").strip())
    for i, cell in enumerate(cells):
        if not (index := MOVE_INDEX.fullmatch(cell)):
            continue
        moves = 0
        for value in cells[i + 1:i + 4]:
            if not MOVE_CELL.fullmatch(value):
                break
            moves += 1
        number = int(index[1])
        black = index[2] == "..."
        if moves not in (1, 2) or black and moves != 1:
            continue
        if previous < 0:
            # Some pages leave full rows above the latest split cells.
            # A separate list under another heading cannot renew this game.
            compact = [j for j in range(i) if ply(cells[j])]
            if compact and compact[-1] != i - 1:
                return 0
        # Two independent lists could be different games. Do not let a
        # spectator table renew play on a frozen board.
        follows = previous == i and (number == last + 1 or black and number == last and best == 2 * number - 1)
        if previous >= 0 and not follows:
            return 0
        # A bare digit beside a square is ambiguous without a second row.
        if index[2] or follows:
            best = max(best, 2 * number - (0 if black or moves == 2 else 1))
        previous, last = i + 1 + moves, number
    return best


NEW_GAME = re.compile(
    r"(?:(?:can|could|would) you )?(?:please )?play (?:a |one )?new (?:game(?: of chess)?|(?:chess|lichess) (?:game|match))"
    r"(?: for me)?(?: as (?:white|black))?"
    rf"(?: (?:until|till) (?:{OWNER_STOP}|{GAME_END}))?(?: please)?[.!?]?", re.I)
START_GAME = re.compile(r"(?:(?:start|play) (?:a )?)?new (?:chess )?(?:game|match)|play again|rematch", re.I)
BOARD_SQUARE = re.compile(r"(?:square )?(?:[a-h][1-8])", re.I)


def same_site(old, new):
    """A new match can change the route, never the tab, origin or process."""
    from urllib.parse import urlsplit
    if not old or not new or old[:3] != new[:3] or old[4] != new[4]:
        return False
    if old[3] == new[3]:
        return True
    if old[2] is None:
        return False
    try:
        a, b = urlsplit(old[3]), urlsplit(new[3])
        return (a.scheme in ("http", "https") and bool(a.hostname) and a.username is None and b.username is None
                and (a.scheme, a.hostname, a.port) == (b.scheme, b.hostname, b.port))
    except (TypeError, ValueError):
        return False


class Match:
    """Only evidence from this board can renew chess beyond normal patience."""
    def __init__(self, window, goal="", *, allow_start=True):
        self.followup = FollowUp(goal)
        self._board(window, goal if allow_start else "")

    def _board(self, window, goal=""):
        # Navigation resets evidence and consumes launch permission, never the
        # owner's report request or the time it was made.
        self.where, self.played = target(window), False
        lines = board_text(window)
        self.earlier = decisions(lines)
        self.high, self.ply, self.ours, self.theirs, self.cues = self.status(lines)
        self.ply = max(self.ply, table_ply(window))
        self.bound = bool(self.high or self.ply or self.ours or self.theirs or self.cues)
        self.verified = False
        request = " ".join(GAME_CLOCK.sub(" ", order(goal)).split())
        if recurring := RECURRING_TURN.fullmatch(request):
            request = recurring["game"]
        # A lobby has no final score. Explicit permission works there too,
        # but never on an in-progress board or an incomplete observation.
        available = self.earlier or not (self.high or self.ply or self.cues)
        self.start = bool(available and not (self.ours or self.theirs) and not getattr(window, "partial", False)
                          and NEW_GAME.fullmatch(request))
        self.launching = self.lost = False
        self.bound |= self.start

    @staticmethod
    def launch_control(step, row):
        return (step.get("do") in ("click", "menu") and row.get("role") in ("Button", "Hyperlink", "MenuItem")
                and START_GAME.fullmatch((row.get("label") or "").strip()) is not None)

    def wait_for_board(self, window, view, stopped, read):
        # A browser can keep the previous final score for a few frames.
        # Never click twice, ask the model or follow a second navigation.
        arrived = None
        for attempt in range(19):
            here = target(window)
            if not same_site(self.where, here) or (arrived is not None and arrived != here) or stopped():
                return None
            if here != self.where:
                arrived = here
            lines = board_text(window)
            outcome = decisions(lines)
            if (outcome and outcome != self.earlier) or attempt == 18:
                break
            if not outcome and not getattr(window, "partial", False):
                _, _, ours, theirs, _ = self.status(lines)
                if ours != theirs and self.has_squares(window):
                    break
            time.sleep(.08)
            if stopped():
                return None
            view = read()
        return view

    @staticmethod
    def has_squares(window):
        return len({row["label"].lower().strip()[-2:] for row in getattr(window, "rows", {}).values()
                    if row.get("role") in ("Button", "Hyperlink") and not row.get("is_password")
                    and BOARD_SQUARE.fullmatch((row.get("label") or "").strip())}) >= 2

    @staticmethod
    def status(lines):
        moves = {int(m[1]) for line in lines if (m := MOVE_NUMBER.match(line))}
        moves.update(line.count(" ") for line in lines if MOVE_LIST.fullmatch(line))
        return (next(iter(moves)) if len(moves) == 1 else 0,
                max(map(ply, lines), default=0),
                any(OUR_TURN.search(line) for line in lines),
                any(OPPONENT.fullmatch(line) for line in lines),
                frozenset(line.lower() for line in lines if SQUARE_CUE.fullmatch(line)))

    def away(self, window):
        return self.lost or self.bound and self.where != target(window)

    def result(self, ending, window):
        if not self.played or window is None or self.where != target(window):
            return ""
        return result(ending, window, self.earlier)

    def advance(self, window, acted, changed):
        if self.launching:
            # Discard the launch as evidence of play. The new page must
            # show a live board, not an old result or a second launch.
            self.launching = False
            if not acted or not same_site(self.where, target(window)) or getattr(window, "partial", False):
                self.lost = True
                return False
            self._board(window)
            # A banner saying "Your turn" or "Move 18" also appears on
            # other games and replay pages. Require chess controls as well.
            self.lost = bool(self.earlier) or self.ours == self.theirs or not self.has_squares(window)
            return False
        if self.where != target(window):
            if not self.bound:        # the owner can ask to open the game first
                self._board(window)
            return False
        self.played |= acted
        number, count, ours, theirs, cues = self.status(board_text(window))
        count = max(count, table_ply(window))
        handoff = self.ours and not self.theirs and theirs and not ours
        if number or self.high or count or self.ply:
            self.verified = number > self.high or count > self.ply
            self.high, self.ply = max(self.high, number), max(self.ply, count)
        else:
            self.verified = handoff
        self.bound |= bool(number or count or ours or theirs or cues)
        # A new selected square can keep the current attempt alive, but
        # selections or a changing picture cannot renew a match indefinitely.
        advanced = self.verified or handoff or changed and (not self.bound or bool(cues and cues != self.cues))
        self.ours, self.theirs, self.cues = ours, theirs, cues
        return advanced


END_ACTION = r"(?:until|till|stop (?:at|on)|end (?:at|in|with)|win by)"
END_OPTION = r"(?:if (?:at all )?possible|if (?:you|we) can|if (?:you|we) get the chance)"
END_LINK = r"(?:or|(?:or,? )?(?:otherwise|if not|failing that))"
END_PREFIX = rf"(?:{END_OPTION}|preferably|ideally|try to|aim to),? (?:please )?"
END_TAIL = r"(?:[,.!?;:]|$| (?:and|then|but|please|for me)\b)"
# A comma before an unrecognized "or" still leaves a possible early stop.
END_BOUNDARY = re.compile(END_TAIL, re.I)
UNKNOWN_ALTERNATIVE = re.compile(r"[.,;:!?]? or\b", re.I)
AFTER_END = re.compile(rf",? {END_OPTION}(?:,? (?:please|for me))?(?={END_TAIL}| {END_LINK}\b)", re.I)
END_CHOICE = r"(?:a )?(?:checkmate|(?:draw by )?(?:stalemate|repetition|agreement|insufficient material))"
# A bare comma may introduce an exclusion. Accept through the last "or",
# or the entire list when it closes with "whichever comes first".
END_FIRST = r"whichever (?:comes |happens |is )?(?:first|earlier|sooner)"
END_MARKER = r" (?:only|will do)"
END_AFTER = rf"(?={END_TAIL}|{END_MARKER}\b| (?:{END_OPTION}|{END_FIRST}|{END_LINK})\b)"
END_ITEM = re.compile(rf"(?:{END_MARKER})?(?:(?P<either>,? or )|, )(?:(?P<verb>{END_ACTION}) )?{END_CHOICE}{END_AFTER}", re.I)
END_ORDER = re.compile(rf",? {END_FIRST}(?={END_TAIL})", re.I)
END_CLOSE = re.compile(rf"{END_MARKER}(?={END_TAIL}| (?:{END_OPTION}|{END_LINK})\b)", re.I)
END_CONDITION = re.compile(rf"\b({END_PREFIX})?{END_ACTION} (?=(?:a )?(?:checkmate|stalemate|draw by )){END_CHOICE}\b", re.I)
END_FALLBACK = re.compile(
    rf"[,.;:]? {END_LINK},? (?:please )?({END_PREFIX})?(?:{END_ACTION} )?{END_CHOICE}{END_AFTER}", re.I)
# A condition in an explanation or a request to report the result cannot
# introduce an additional requirement for how the game must end.
END_MENTION = re.compile(
    r"\b(?:if|when|whether|unless|in case|how|why) (?:(?:you|we|i|they|it|the (?:game|match)) )?"
    r"(?:(?:can|could|did|do|should|might|happen to|manage to|eventually|actually|ever|also) )*$", re.I)
END_REASON = re.compile(
    r"\b(checkmate|stalemate|time(?:out)?|resignation|resign(?:ed|s)|forfeit|abandonment|"
    r"repetition|agreement|insufficient material|(?:50|75|fifty|seventy[- ]five)[- ]moves?)\b", re.I)


def _end_list(text, part):
    """Return the confirmed list boundary and whether a new verb overrides
    a leading preference. A trailing qualifier still governs the whole list."""
    cursor = accepted = part.end()
    repeated = new_verb = False
    while item := END_ITEM.match(text, cursor):
        cursor = item.end()
        repeated |= bool(item["verb"])
        if item["either"]:
            accepted, new_verb = cursor, repeated
    if cursor > part.end() and (order := END_ORDER.match(text, cursor)):
        return order.end(), repeated
    close = END_CLOSE.match(text, accepted)
    return close.end() if close else accepted, new_verb


def _early_end(text):
    """An unknown 'until' still limits play, including a partial list."""
    cursor = 0
    for start, end, _ in _ending_clauses(text):
        if EARLY_END.search(text, cursor, start) or UNKNOWN_ALTERNATIVE.match(text, end):
            return True
        cursor = end if END_BOUNDARY.match(text, end) else start
    return bool(EARLY_END.search(text, cursor))


def _ending_clauses(text):
    """Follow connected alternatives through the last required finish.
    A later independent instruction starts with an empty set of choices."""
    cursor = 0
    while part := END_CONDITION.search(text, cursor):
        start = part.start()
        mention = END_MENTION.search(text, cursor, part.start())
        choices, required = [], 0
        while part:
            end, new_verb = _end_list(text, part)
            choices.extend(END_REASON.findall(text[part.start():end].casefold()))
            option = AFTER_END.match(text, end)
            if not option and (not part[1] or new_verb):
                required = len(choices)
            cursor = option.end() if option else end
            part = END_FALLBACK.match(text, cursor)
        yield start, cursor, [] if mention else list(dict.fromkeys(choices[:required]))


def required_endings(text):
    for _, _, choices in _ending_clauses(_play_terms(text)):
        if choices:
            yield choices


def ending_mismatch(goal, lines):
    """A result can prove the game ended without proving the requested ending."""
    reasons = {word.casefold() for line in lines for word in END_REASON.findall(line)}
    for wanted in required_endings(order(goal)):
        if len(reasons) != 1:
            return "unverified", "I couldn't confirm that it ended by " + " or ".join(wanted) + "."
        reason = next(iter(reasons))
        if reason not in wanted:
            cause = {"time": "timeout", "resigns": "resignation", "resigned": "resignation"}.get(reason, reason)
            return "fail", "It ended by " + cause + ". You asked for " + " or ".join(wanted) + "."
    return None


def ending(outcome, goal, talk, *, evidence=()):
    """A final score shows who won. Only call it a requested win when
    the winner is known to be the owner's side."""
    if not outcome:
        return "unverified", "I can't see how that game ended."
    saw = "The board shows " + outcome.rstrip(".") + "."
    if "stalemate" in outcome.casefold():
        saw = "The game ended in a draw by stalemate."
    elif re.match(r"(?i)drawn? by ", outcome):
        saw = "The game ended in a draw by " + outcome.split(" ", 2)[-1] + "."
    if problem := ending_mismatch(goal, evidence or [outcome]):
        return problem[0], saw + " " + problem[1]
    request = _play_terms(order(goal))
    either = WIN_OR_DRAW.match(request)
    if not either and not re.search(r"\bwin\b(?! or lose\b)", request, re.I):
        return "done", saw
    if OVER.search(outcome):
        if outcome.lower() == "game over":
            return "unverified", saw
        drawn = "draw" in outcome.lower() or outcome.lower() in ("stalemate", "1/2-1/2")
        return ("done" if drawn and either else "fail"), saw
    winner = outcome.lower().split()[0]
    if winner in ("you", "i", "victory", "opponent", "your"):
        return "done", saw
    winner = {"1-0": "white", "0-1": "black"}.get(winner, winner)
    side = playing_side(goal, talk)
    if side and winner in ("white", "black"):
        return ("done" if winner == side else "fail"), saw
    return "unverified", saw + " I can't tell whether you won."


def clean(t):
    return CLOCK.sub("#", str(t or ""))


OPPONENT = re.compile(r"(?:waiting for (?:your |the )?(?:other player|opponent)(?: to move|'s move)?|"
                      r"(?:your )?opponent(?:'s turn| (?:is )?thinking))[\s.…]*", re.I)
IN_FLIGHT = re.compile(r"(rendering|exporting|encoding|converting|uploading|downloading|processing|saving)"
                       r"(?:\s*(?:\.{2,3}|…)|\s*(?:\.{2,3}|…|:)?\s*\d{1,2}(?:\.\d+)?\s*%)", re.I)


def waiting(window, game):
    """Observe a live status locally. Only an explicit status is enough to
    wait beyond the normal pause. Do not take a field or button as one."""
    if window is None:
        return None
    labels = [r.get("label") for r in window.rows.values() if r.get("role") in ("Text", "StatusBar", "ProgressBar")]
    labels.extend(getattr(window, "labels", ()) or ())
    signal = None
    for label in labels:
        text = " ".join(str(label or "").replace("’", "'").split())
        if re.search(r"(?i)\b(?:error|failed|cancelled|canceled|sign in required|paused|out of space)\b", text):
            return None
        if game:
            if re.fullmatch(r"(?i)your (?:turn|move)[.!]?", text) or (
                    (WIN.search(text) or OVER.search(text)) and not PREDICTION.search(text)):
                return None
            if OPPONENT.fullmatch(text):
                signal = "the other player"
        elif m := IN_FLIGHT.fullmatch(text):
            signal = m[1].lower()
    return signal


def board_ready(window):
    """Only shorten a wait. Reading a turn or a score never proves a win."""
    for line in board_lines(window):
        line = line.translate(PUNCTUATION)
        if OUR_TURN.search(line.strip()):
            return True
        if (WIN.search(line) or OVER.search(line)) and not PREDICTION.search(line):
            return True
    return False


def scene(window):
    """UIA can renumber every row and a clock can tick every second. Do not
    keep the text of fields in the history of places we have seen."""
    if window is None:
        return None
    place = window.at.get("window_id"), getattr(window, "url", ""), clean(getattr(window, "title", ""))
    rows = tuple((r.get("role"), clean(r.get("label")), r.get("selected"), r.get("enabled"),
                  "" if r.get("is_password") else clean(r.get("value"))) for r in window.rows.values())
    labels = tuple(map(clean, getattr(window, "labels", ()) or ()))
    picture = getattr(getattr(window, "sight", None), "image", None)
    # A canvas may have no controls at all. Measure the picture itself, never its serial number.
    drawing = None
    if getattr(picture, "ndim", 0) >= 2 and (getattr(window, "painted", None) or getattr(window, "canvas", None) or getattr(window, "blind", False)):
        h, w = picture.shape[:2]
        drawing = hash((picture[::max(1, h // 48), ::max(1, w // 64)] // 32).tobytes())
    return hash((place, rows, labels, drawing))


QUANTITY = r"(?:\d{1,8}|\d{1,3},\d{3}|\d{1,2},\d{3},\d{3})"
COUNTED = re.compile(rf"([a-z]{{3,}}ed) ([a-z]{{3,}}) #?({QUANTITY})(?: of ({QUANTITY}))?[.!]?", re.I)


def operation(verb):
    """Match the action itself, including 'rendering', 'save' and 'copy'."""
    stem = verb[:-2]
    forms = [stem + r"(?:e|s|es|ed|ing)?"]
    if stem.endswith("i"):
        forms.append(stem[:-1] + r"y(?:ing)?")
    if stem[-1] == stem[-2]:
        forms.append(stem[:-1])
    return r"\b(?:" + "|".join(forms) + r")\b"


def batch_name(text):
    """The same comparison for a named job, its cancellation and a window."""
    return " ".join(unicodedata.normalize("NFC", text).translate(PUNCTUATION).casefold().split())


def batch_target(masked, original, action, known=(), cancelling=False):
    """Use the same name on every window, even when a user wraps a long
    name. A new command starts its own line. Quoted names stay masked."""
    where = re.match(r"\s+(?:in|on|for)\s+(.+?)(?=[,.;!?]|\s+(?:and|then|instead|if|unless|but|before|after)\b|$)", masked, re.I | re.S)
    if not where:
        return ""
    start, end = where.span(1)
    if literal := QUOTED.match(original, start, end):
        # A closing quote ends the name, even when the following line
        # could make a longer name that appears elsewhere in the request.
        return re.sub(r"\r\n?|\n", " ", literal[0][1:-1]).strip()

    def read(stop):
        return QUOTED.sub(lambda m: re.sub(r"\r\n?|\n", " ", m[0][1:-1]), original[start:stop]).strip()

    breaks = list(re.finditer(r"\r\n?|\n", where[1]))
    boundary = end
    for br in breaks:
        line = masked[start + br.end():].lstrip(" \t")
        if (not line or line.startswith(("\r", "\n")) or re.match(action, line, re.I)
                or any(command.match(line) for command in (LITERAL, ACTION, MANAGE, REVIEW, INTENT))
                or re.match(r"(?:please|cancel|stop|actually|no|not|i mean|correction|instead|rather)\b", line, re.I)):
            boundary = start + br.start()
            break
    if known and breaks:
        # Resolve a name against all explicit spellings. A
        # following instruction may use any verb. Prefer Scene A over Scene
        # when both are active and the user wrote "Scene\nA\nExport …".
        longest = max(map(len, known))
        found = ""
        # A new name can extend an earlier one over any number of lines.
        # Only a cancellation can stop at an existing prefix before the
        # next instruction. A known name may still include a verb.
        for stop in [start + br.start() for br in breaks] + [end]:
            if not cancelling and stop < boundary:
                continue
            candidate = read(stop)
            key = batch_name(candidate)
            if len(key) > longest:
                break
            if key in known:
                found = candidate
        if found:
            return found
    return read(boundary)


def shared_target(request, cancellation):
    """An unfamiliar instruction can follow either spelling of a job.
    Require a line boundary on each side of the same words. A single
    shared first word in two longer titles is not enough evidence."""
    def words_and_ends(text):
        words, ends = [], set()
        # Only unquoted CR/LF can begin a new command. A label may
        # contain other Unicode whitespace, including a line separator.
        for line in re.split(r"\r\n?|\n", text):
            words.extend(batch_name(line).split())
            ends.add(len(words))
        return words, ends

    a, left = words_and_ends(request)
    b, right = words_and_ends(cancellation)
    common = 0
    for first, second in zip(a, b):
        if first != second:
            break
        common += 1
    stop = max((n for n in left & right if n <= common), default=0)
    if stop == 1 and len(a) > 1 and len(b) > 1:
        return ""
    return " ".join(a[:stop])


def requested_batch(goal, original, action, unit, title, reported):
    """The first matching job stays active until a correction or a different
    visible target. A source quantity is not itself a job."""
    modifiers = r"(?:(?:all|of|the|these|those|my|next|last|first|remaining|another|exactly)\s+)*"
    jobs, cancelled = [], set()
    heading = batch_name(title)
    amounts = list(re.finditer(rf"{action}\s+{modifiers}({QUANTITY})\s+{unit}s?\b", goal, re.I))
    # A later, unbroken reference can disambiguate a name such as
    # "Client\nReview". Collect spellings only, never permission or counts.
    names = set()
    if "\n" in goal or "\r" in goal:
        for m in amounts:
            name = batch_target(goal[m.end():], original[m.end():], action)
            if name and len(name.splitlines()) == 1:
                names.add(batch_name(name))
    for amount in amounts:
        count = int(amount[1].replace(",", ""))
        before, after = goal[:amount.start()], goal[amount.end():]
        negative = re.search(r"\b(?:not|never|don't)\s+$", before, re.I)
        # Resolve the name before comparing quantities. A wrong count on
        # "Scene B" must never redirect cancellation to a job named "Scene".
        name = batch_target(after, original[amount.end():], action, names, bool(negative))
        if name:
            names.add(batch_name(name))
        if negative:
            # A restriction on hidden layers does not cancel a numbered job.
            key = batch_name(name)
            revoked = [j for j in jobs if j[0] == count and (not name or key == batch_name(j[1]))]
            # When an unfamiliar instruction follows a wrapped name, the
            # only evidence of the boundary may be the cancellation itself.
            # Prefer a complete active name, even with a different count.
            if key and not any(batch_name(target) == key for _, target in jobs):
                for job in jobs:
                    size, target = job
                    if size != count or not (shared := shared_target(target, name)):
                        continue
                    if not re.search(r"(?<!\w)" + re.escape(batch_name(target)) + r"(?!\w)", heading):
                        revoked.append(job)
                        cancelled.add(shared)
            cancelled.update(j[1] for j in revoked if j[1])
            jobs = [j for j in jobs if j not in revoked]
            continue
        correction = re.search(r"\b(?:actually|no|instead|rather|i meant|i mean|correction)[,:]?\s*$", before, re.I)
        if jobs and (correction or re.match(r"\s+instead\b", after, re.I)):
            jobs.pop()
        jobs.append((count, name))
    if not jobs:
        return None, ""
    # A window name is more specific than a total, which two jobs may share.
    # "Draft" within "Draft Copy" identifies only the longer name. When
    # two distinct names appear, use the reported total to break the tie.
    matches = []
    # A cancellation must not fall through to an unrelated batch's limit.
    # A later explicit request for the same target can start it again.
    active = {batch_name(name) for _, name in jobs}
    jobs += [(0, name) for name in sorted(cancelled) if batch_name(name) not in active]
    for i, (_, name) in enumerate(jobs):
        if not name:
            continue
        pattern = r"(?<!\w)" + re.escape(batch_name(name)) + r"(?!\w)"
        exact = r"(?<!\w)" + re.escape(name) + r"(?!\w)"
        # Folded offsets can differ from the original (for example Straße).
        precision = 2 if re.search(exact, title) else 1 if re.search(exact, title, re.I) else 0
        for hit in re.finditer(pattern, heading):
            matches.append((hit.start(), -hit.end(), -precision, i))
    if matches:
        # Longest first at each position. A containing name hides only the
        # occurrences inside it. Preserve request order for matching totals.
        visible, right, best = set(), -1, None
        for a, b, p, i in sorted(matches):
            if -b > right:
                right, best = -b, (a, b, p)
            if (a, b, p) == best:
                visible.add(i)
        jobs = [job for i, job in enumerate(jobs) if i in visible]
    return next((job for job in jobs if job[0] == reported), jobs[0])


def counted(window, goal, standing):
    """An app reporting 'Processed row 34' for 'process 200 rows'. Only
    a standing job may have no total, and its words must still match."""
    # Preserve offsets so a quoted scene name can be read back without
    # interpreting a quoted example as a command or joining a negation.
    original = unicodedata.normalize("NFC", goal)
    title = unicodedata.normalize("NFC", getattr(window, "title", "") or "")
    goal = QUOTED.sub(lambda m: "…" * len(m[0]), original).translate(PUNCTUATION)
    for row in window.rows.values():
        if row.get("role") not in ("Text", "StatusBar"):
            continue
        if match := COUNTED.fullmatch(str(row.get("label") or "").lower()):
            verb, unit, number, of = match.groups()
            n = int(number.replace(",", ""))
            reported = int(of.replace(",", "")) if of else None
            if reported is not None and n > reported:
                continue
            action = operation(verb)
            total, batch = requested_batch(goal, original, action, unit, title, reported)
            if total is not None:
                if n > total:
                    continue
            elif not standing or re.search(rf"\d\s+{unit}s?\b", goal, re.I):
                continue    # a malformed or unrelated total is not an unlimited job
            elif not re.search(action, goal, re.I):
                each = rf"\b(?:each|every)\s+(?:of\s+(?:the\s+)?)?(?:new\s+)?{unit}s?\b"
                if not re.search(each, goal, re.I) or verb in ("selected", "opened", "viewed", "focused", "highlighted", "visited", "clicked", "scrolled", "navigated"):
                    continue
            if total is None and re.search(rf"\b(?:not|never|don't)\s+{action}", goal, re.I):
                continue
            yield (verb, unit, total, batch), n


class Progress:
    def __init__(self, window):
        self.last = scene(window)
        self.recent = deque((self.last,), RECENT)
        self.results = deque(maxlen=RECENT)
        self.awaiting, self.repairs, self.idle = False, 0, 0
        self.questioned = -2
        self.clock_fields = set()
        self.limit, self.receipts = MOST, deque(maxlen=RECENT)

    @staticmethod
    def before(window, step, goal, mode):
        """Snapshot only the action's target. Never keep field contents here."""
        if step["do"] in ("set", "type"):
            i = step.get("id") if step["do"] == "set" else next((i for i, r in window.rows.items() if r.get("focused")), None)
            row = window.rows.get(i)
            if row and not row.get("is_password"):
                field = i, row.get("role"), row.get("label"), hash(str(row.get("value") or ""))
                return target(window), step["do"], field
        elif step["do"] == "click" and (mode or re.search(r"\d", goal)):
            if counts := dict(counted(window, goal, mode)):
                return target(window), "click", counts

    def extend(self, calls, window, actions, goal, mode):
        """After the usual allowance only a new, checked effect buys another
        short stretch. A changing chat next to the same two edits does not."""
        for step, (where, action, before) in actions:
            if where != target(window) or action != step.get("do"):
                continue
            if action == "click":
                receipt = next(((key, n) for key, n in counted(window, goal, mode) if before.get(key) == n - 1), None)
            else:
                i, role, name, old = before
                if action == "set" and i != step.get("id"):
                    continue
                row = window.rows.get(i)
                if not row or row.get("role") != role or row.get("label") != name or row.get("is_password"):
                    continue
                if action == "type" and not row.get("focused"):
                    continue
                got = str(row.get("value") or "")
                wanted = step.get("value", step.get("text"))
                if not isinstance(wanted, str):
                    continue
                if hash(got) == old or not (got == wanted or (step["do"] == "type" or step.get("add")) and wanted and got.endswith(wanted)):
                    continue
                receipt = window.at["window_id"], i, name, hash(got)
            if receipt and receipt not in self.receipts:
                self.receipts.append(receipt)
                self.limit = max(self.limit, calls + PATIENCE)

    def checked_clock(self, window, actions):
        """Clock text is masked in scene(). A confirmed change to the
        requested native field can count once, even when that mask hides it."""
        if len(actions) != 1 or not window or getattr(window, "url", ""):
            return False
        step, (where, action, prior) = actions[0]
        if action != "set" or step.get("do") != "set" or step.get("add") or where != target(window):
            return False
        i, role, label, old = prior
        row = window.rows.get(i)
        if (step.get("id") != i or role != "Edit" or not label or not row or row.get("is_password")
                or row.get("label") != label or row.get("role") != role or not row.get("enabled")):
            return False
        actual = row.get("value")
        if not isinstance(actual, str) or actual != step.get("value") or hash(actual) == old or not CLOCK.search(actual):
            return False
        key = where, i, hash(label)
        if key in self.clock_fields:
            return False
        self.clock_fields.add(key)
        self.awaiting = False
        return True

    def reconsider(self, deeds, step, row):
        """One second look before playing the same line yet again. Keep the
        move available on the fresh view. It may be forced or intentional."""
        if step["do"] not in ("point", "click") or len(deeds) < 8 or len(deeds) < self.questioned + 2:
            return ""
        squares = SQUARE.findall(str(row.get("label") or step.get("target") or ""))
        repeat = squares and cycle(deeds, True)
        if not repeat or squares[-1].lower() != repeat[0]:
            return ""
        self.questioned = len(deeds)
        return ("I held back that press on " + repeat[0] + ". That would repeat the same line again. "
                "Start a new plan from the actual position. If there is another good legal choice, select it instead. "
                "If this move is necessary, you may choose it again.")

    def update(self, window, acted, results, repairs, game=None):
        """A late response can credit the preceding action once. A changed clock,
        two screens toggling back and forth, or more 'look' calls cannot."""
        now = scene(window)
        self.awaiting |= acted
        visible = now is not None and now != self.last and now not in self.recent
        returned = hash(tuple(map(clean, results))) if results else None
        new = self.awaiting and (visible or acted and returned is not None and returned not in self.results)
        if game:
            new = game.advance(window, acted, new) and self.awaiting
        if now != self.last:
            self.recent.append(now)
            self.last = now
        if returned is not None:
            self.results.append(returned)
        if new:
            self.repairs, self.awaiting = repairs, False
        self.idle = 0 if new or acted else self.idle + 1
        return new

    def still(self, window, stopped, read, wait, game=False, notice=None):
        """An explicit wait observes the same window locally, without paying
        for another turn or replaying an action. When the app itself says
        what it is waiting for, let that finish. Empty looks are brief."""
        delay = min(1.5, .1 * 2 ** min(4, self.idle))
        signal = waiting(window, game) if wait else None
        if wait and game and board_ready(window):
            wait, signal = False, None
        where = target(window)
        if signal and notice:
            notice("Waiting for " + signal + ". Say Stop to cancel.")
        end = time.monotonic() + (60 if window is not None and wait else delay)
        while not stopped():
            until = time.monotonic() + delay
            if not signal:
                until = min(end, until)
            while time.monotonic() < until:
                if stopped():
                    return None
                time.sleep(.05)
            if stopped():
                return None
            view = read()
            if stopped():
                return None
            # A live turn or score may appear before the opponent label is removed.
            # Wake the planner. The normal result checks still decide completion.
            if wait and game and board_ready(window):
                return view
            if signal:
                if target(window) != where or waiting(window, game) != signal:
                    return view
            elif scene(window) != self.last or time.monotonic() >= end:
                return view
            delay = min(2, delay * 2)
        return None

    @staticmethod
    def remind(goal, game, first=False, deeds=()):
        return (("\n" if first else "\nContinue with the same goal. Keep working on this whole goal, including its constraints: " + json.dumps(goal, ensure_ascii=False) + ". ") +
                "Use look for fresh evidence. If waiting for the app or another turn, use look wait (JSON: {\"do\":\"look\",\"wait\":true}) alone. "
                "Never repeat an uncertain action. End with done and checks only for the requested outcome. If blocked, describe what is missing." +
                ((" The owner asked for a new game. Use the New Game button once, then look. Ignore the previous result." if getattr(game, "start", False) else "") +
                 " Play this game to the end. A move is only progress. Check the actual final result. Report a loss or draw honestly. "
                 "If it is your turn, choose a legal move now. Use the current control ids only. They can change when you select a piece. Make one move at a time. End the response at look, with no predictions. "
                 "For moves, identify the piece and both squares by their coordinates. Include any visible control labels exactly. "
                 "Do not resign, use hints or start a second game." if game else monitoring(watching(goal), goal)) + pattern(deeds, game))

    @staticmethod
    def history(steps, written):
        """Keep the full receipts for Undo and proof. Bound only what is sent each turn."""
        recent, left = [], 3200
        for step in reversed(steps[-20:]):
            line = written({k: v for k, v in step.items() if k != "ms"})
            if len(line) > 520:
                line = line[:380] + " ... [shortened] ... " + line[-100:]
            if len(line) > left:
                break
            recent.append(line)
            left -= len(line) + 1
        if len(steps) > len(recent):
            recent.append(f"[{len(steps) - len(recent)} earlier steps omitted. Inspect current state before acting.]")
        return "\n".join(reversed(recent))

    @staticmethod
    def brought(results):
        """Bound the recap after a lost conversation. Preserve complete, recent receipts."""
        start, room = len(results), 7200
        while start and len(results[start - 1]) <= room:
            start -= 1
            room -= len(results[start]) + 1
        return ([f"[{start} earlier results omitted]"] if start else []) + results[start:]

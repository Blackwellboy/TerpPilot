"""A local job may take as many turns as it needs. More time to plan never
confers permission to act or proves an outcome. All comparisons are in memory.
"""
from collections import Counter, deque
from typing import NamedTuple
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
GIVE_BACK = r"(?:(?:hand|give) (?:it|control) back|(?:hand|give|pass|turn) (?:it|the game|control)(?: back| over)? to me)"
STOP_PLAY = r"(?:stop|pause|halt|quit|" + GIVE_BACK + r")"
TAKE_OVER = r"(?:(?:i(?:'ll| will)|let me) take it from here|leave (?:the )?(?:rest|remainder|game|match|remaining moves?)(?: of (?:the |this )?(?:game|match))? (?:for|to) me)"
AFTER_GAME = re.compile(r"\b(?:" + STOP_PLAY + "|" + TAKE_OVER + r") (?:when|once|after|at|on) "
                        r"(?:(?:the |this |our )?(?:chess )?(?:match|game)(?: ends| finishes|['’]s over| is over)?|it(?: ends| finishes|['’]s over| is over)|checkmate|stalemate|(?:you|we|i) (?:win|lose|draw)(?: or (?:win|lose|draw))?)"
                        # "after checkmate, but sooner if ..." still has an earlier stopping point.
                        r"(?=[.!?]?$|,? (?:and|but|then)\b(?! [^.!?;]*\b(?:sooner|earlier|before|if|when|once|or)\b))", re.I)
WHOLE_GAME = re.compile(r"\b(?:play(?: out)?|finish|win|continue(?: playing)?|keep playing|start) (?:(?:a|the|this|my|our|current|new|whole|full|entire|online|game|match|of|on) )*(?:(?:chess|lichess)(?: (?:game|match))?|game|match)(?: for me)?[,.]? (?:and |then |and then )(?:please )?" + STOP_PLAY + r"(?: there)?[.!]?$", re.I)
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
    r"\b((?:castle|trade|capture|exchange|sacrifice|defend|protect"
    r"|(?:keep|move|take|use|choose) (?:(?:the|a|my|your|our|their) )?(?:white |black )?(?:king|queen|rook|bishop|knight|pawns?|[a-h][1-8])\b"
    r"|(?:use|choose|try|prefer|go with|opt for) (?:the )?(?:sicilian|london|french|spanish|italian|caro-kann|ruy lopez|(?:king|queen)'s (?:gambit|indian|pawn)|gambit)\b"
    r"|move (?:your |my |our |the )?(?:pieces|a piece) (?:towards?|to|into|away from|out of) (?:the )?(?:cent(?:er|re)|kingside|queenside|[a-h][1-8])\b)"
    r"(?: (?!(?:and|or|but|then|play|finish|continue|stop|halt|quit|end|control|over|only|until|till|unless)\b)[\w'’-]+){0,5}?)"
    r" (?:only (?:if|while)|unless|until|till|as long as|provided that) "
    r"(?=(?:white|black|(?:your|the|my|their|our) (?:king|queen|rook|bishop|knight|pawns?|opponent)"
    r"|(?:it |that )(?:is |looks |seems )?(?:safe|legal|sound)"
    r"|(?:you|we|i) (?:can |could |may )?(?:castle|trade|develop|defend|attack|promote|capture|exchange|sacrifice))\b)", re.I)
RESTRICT_MOVES = re.compile(r"\b(?:(?:don['’]t|do not|never|not to) (?:make (?:a |any )?moves?|move|play|continue)|(?:avoid|stop) (?:making moves|playing|moving)) (?:unless|until|till|if|when|while|before)\b", re.I)
CONDITION = re.compile(
    r"\b(?:as long as(?! it takes\b)|unless"
    r"|" + STOP_PLAY + r" (?:if|unless|before|as soon as)|only (?:while|if)"
    r"|(?:but|and|then) only (?:(?:keep )?playing |play |continue )?(?:while|if)|provided (?:that|you)"
    r"|(?:don['’]t|do not|never|not to|without) (?:finish(?:ing)?|complet(?:e|ing)|keep (?:on )?playing"
    r"|(?:play|continue|go)(?: all the way)? (?:through|until|till|to|past|beyond)))\b", re.I)
EARLY_END = re.compile(r"\b(?:until|till) (?!(?:" + OWNER_STOP + "|" + GAME_END + "))", re.I)
EARLIER = re.compile(r"\b(?:before then|(?:earlier|sooner) (?:if|when|once|than)|or (?:after|before|by|if|when|once|until|till|as soon as|whenever)|whichever (?:comes |happens |is )?(?:first|earlier|sooner))\b", re.I)
# Timing attached to a specific tactic does not shorten play. A second
# instruction to stop earlier must still be visible.
TACTIC_TIMING = re.compile(r"\b(?:castle|(?:develop|move|trade|exchange|sacrifice|advance|push|promote|capture) "
                           r"(?:(?:the|my|your|our|their|a) )?(?:white |black )?(?:pieces?|knights?|bishops?|pawns?|queens?|rooks?|king)) "
                           r"(?:earlier|sooner) (?:if|when|once)\b", re.I)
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
WHILE_AWAY = re.compile(r"\bwhile (?:(?:i(?:'m| am)|we(?:'re| are)|you(?:'re| are)) )?(?:away|gone|out|busy|offline|asleep)\b", re.I)
PHASE_LIMIT = re.compile(r"\b(?:(?:through|as far as|(?:stop|halt|pause|quit|end) (?:at|before|after)) (?:(?:(?:you|we|i|it) )?(?:reach|get to|come to|are at|arrive at) )?|to )(?:the |this )?(?:very )?(?:(?:start|beginning|middle) of\b|end of\b(?! (?:the |this |my |our )?(?:chess )?(?:game|match)(?=$|[.!?,;:]| (?:and|but|then|please|for me|as|against|with|on|in)\b)))", re.I)
HAND_BACK = re.compile(r"\b(?:and|then|but) (?:please |just )?(?:stop|pause|halt|quit)\b|\b(?:stop|pause|halt|quit) (?:when|once|after|at|on)\b|"
                       r"\b(?:opening only|" + TAKE_OVER + r")\b|"
                       r"\b(?:i(?:['’]ll| will) (?:then )?(?:take over|play|finish|continue)(?! (?:the )?next (?:chess )?(?:game|match)\b)|" + GIVE_BACK + r")\b", re.I)
TACTIC = re.compile(r"\b(?:castle|promote|capture|develop|sacrifice|exchange|trade|(?:pawn|knight|bishop|rook|queen|king)s?|[a-h][1-8])(?: (?!(?:and|then|but|stop|pause|until|only)\b)[\w-]+){0,4} only (?:on|at|before|after) " + ENDPOINT, re.I)
CARRY_OUT = re.compile(r"\b(?:and|then) (?:play(?! it safe\b)|make|do) (?:it|that|those|them)\b", re.I)
NOT_A_LIMIT = re.compile(r"\b(?:don't|do not|never) stop (?:after|on|at) (?:just |only )?" + ENDPOINT, re.I)
MATE_ADVICE = re.compile(r"\b(?:look(?: out)? for|watch(?: out)? for|avoid|prevent|defend against|check for|seek|consider|spot|notice|recognize|ignore)(?: (?:a|the|any|possible|their|an? opponent['’]s|your opponent['’]s)){0,3} (?:check)?mate[ -]in[ -]" + NUMBER + r"\b(?: moves?\b)?", re.I)
ONE = re.compile(r"\b" + MOVE_COUNT + r"|"
                 r"\b(?:check)?mate[ -]in[ -]" + NUMBER + r"\b|"
                 r"\b(?:seconds?|minutes?|hours?|puzzles?|lessons?|"
                 r"how|why|help|teach|explain|type|write|say|tell me|what|could i|can i|should i|search|find)\b", re.I)
WIN = re.compile(r"\b(?:(?:you|white|black|i) (?:have |has )?(?:won|wins?)|victory|checkmate|(?:your )?opponent resign(?:ed|s))\b|(?<![\d-])(?:1-0|0-1)(?![\d-])", re.I)
DRAW_REASON = (r"(?:stalemate|(?:threefold |fivefold )?repetition|insufficient material|agreement|"
               r"(?:the )?(?:50|75|fifty|seventy[- ]five)[- ]moves?(?: rule)?)")
LOST = re.compile(r"\b(?:(?:you|white|black) (?:have |has )?(?:lost|loses?|resigned|timed out)|(?:your )?opponent (?:has )?(?:won|wins)|defeat)\b", re.I)
DRAW_POINTS = ("1/2-1/2", "½-½")
POINTS = re.compile(r"(?:1-0|0-1|1/2-1/2|½-½)")
OVER = re.compile(r"\b(?:" + LOST.pattern + r"|stalemate|game over|game drawn|drawn? by " + DRAW_REASON +
                  r"|it(?:'s| is) a draw|1/2-1/2|½-½)\b", re.I)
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
T3_APP = r"(?:t ?3|(?:t|tee|tea) three)(?![ .-]?chat\b)(?: ?code)?"
PROJECT_APP = rf"codex|claude(?: code)?|hermes(?: agent)?|{T3_APP}"
SESSION_APP = rf"{PROJECT_APP}|omp|tern"
# A provider alone can refer to its sessions. An explicit window is a screen watch.
SESSIONS = re.compile(rf"\b(?:(?:my|all|the|{SESSION_APP}|antigravity|ai|agent) "
                      r"(?:sessions?|agents?(?! (?:windows?|tabs?|screens?)\b)|chats?|threads?)|"
                      rf"sessions|agents|(?:claude|codex|antigravity|hermes(?: agent)?|omp|tern|grok(?: bot)?|{T3_APP})"
                      r"(?!(?: agent| code| desktop| bot)? (?:windows?|tabs?|screens?)\b))\b", re.I)


def session_app(name):
    if not name:
        return None
    return "t3" if re.fullmatch(T3_APP, name, re.I) else name.lower().split()[0]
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


def back_for_game(goal):
    """A direct return, never part of quoted text or a message for somebody else."""
    said = " ".join(goal.translate(PUNCTUATION).lower().split()).rstrip(".!?")
    return said in {"i'm back", "i am back", "im back", "we're back", "we are back", "i've returned", "i have returned",
                    "what was the chess result", "what was the chess score", "tell me the chess result", "tell me the chess score"}


def watching(goal):
    said = order(goal)
    if not (UNTIL.search(said) and INTENT.search(said)):
        return ""
    if LITERAL.search(said) and not project_compound(goal, said):
        return ""
    return "sessions" if SESSIONS.search(said) or session_lead(said) else "window"


def project_compound(goal, said):
    """Read can modify a project noun. Require the whole passive order,
    not an instruction to read content. Longer ambiguous names need quotes."""
    if not re.search(r"\bproject\b", said, re.I):
        return False
    scope = project_scope(goal)
    if not scope or scope.manage or not (name := re.fullmatch(r"read ([^\W\d_]+)", scope.name, re.I)):
        return False
    noun = name[1].casefold()
    if any(rule.match(noun) for rule in (LITERAL, ACTION, MANAGE, REVIEW, INTENT, SESSIONS)):
        return False
    return not re.fullmatch(NUMBER + r"|a|an|the|my|your|our|their|his|her|me|us|you|it|them|this|that|these|those|"
                            r"any|all|each|every|both|some|everything|anything|more|latest|last|next|please|"
                            r"messages?|replies|chats?|threads?|sessions?|e?mails?|notes?|logs?|history|content|"
                            r"updates?|status|notifications?|transcripts?|stop|pause|quit|delete", noun)


class ProjectChanged(LookupError):
    """Only fixed messages here. A mismatch must not disclose the other project."""


# Allow speech fillers only in the command, never strip words from the project name.
SESSION_GAP = r"(?:,? (?:uh|um|uhm|erm),?)? "
SESSION_VERB = (r"(?:(?:hey )?terp ?pilot,? )?(?:(?:(?:can|could|would) you|i (?:want|need) you to) )?(?:please,? )?"
                r"(watch|monitor|manage|handle|run|take care of|keep (?:watching|monitoring|an eye on))" + SESSION_GAP)
SESSION_PREFIX = (SESSION_VERB + rf"(?:all{SESSION_GAP}(?:of{SESSION_GAP})?)?(?:(?:the|my){SESSION_GAP})?"
                  rf"(?:({SESSION_APP}){SESSION_GAP})?")
SESSION_NOUN = r"(?:sessions|threads|chats)\b"
SESSION_HEAD = SESSION_PREFIX + SESSION_NOUN
PROJECT_NAME = r"""("[^"]{1,80}"|'[^']{1,80}'|«[^»]{1,80}»|[\w][\w.-]*(?: [\w][\w.-]*){0,6})"""
NAMED_SESSIONS = SESSION_PREFIX + PROJECT_NAME + " " + SESSION_NOUN


def session_description(text, *, leading=False):
    # A provider without project metadata can lead "active OMP sessions",
    # but must not swallow the folder in "Codex sessions in OMP".
    apps = SESSION_APP if leading else PROJECT_APP
    return re.fullmatch(rf"(?:(?:active|open|running|working|waiting|idle|other|ai|agent)\b ?)*(?:{apps}|antigravity|chatgpt)?", text, re.I)


def session_lead(text):
    # "Handle all in project X" doesn't say what to handle. Ask before
    # treating the foreground window as the target of a standing order.
    if re.match(SESSION_HEAD, text, re.I) or re.match(SESSION_VERB + r"all in (?:the |my )?project\b", text, re.I):
        return True
    # "Watch Slack chats" can be about a window. Require an agent app
    # or the word sessions before claiming this shorthand.
    named = re.match(NAMED_SESSIONS, text, re.I)
    return bool(named and (named[2] or named[0].lower().endswith(" sessions")))


def project_scope(goal):
    """An explicit project qualifier must never turn into an all-sessions watch."""
    text = re.sub(r"""(?i)\bi say (?:"stop"|'stop'|«stop»)""", "I say stop", " ".join(goal.translate(PUNCTUATION).split()))
    # order() intentionally removes quoted text. Check the original here:
    # ‘for "Project Atlas"’ must not silently lose the whole qualifier.
    end = r",? (" + UNTIL.pattern + r")(?:,? please)?[.!?]?"
    prefix = SESSION_HEAD + r" (?:in|for|on) (?:the |my )?"
    if re.search(r"\b(?:projects?|workspaces?)\b", text, re.I) or re.match(prefix + r"""["'«]""", text, re.I):
        match = re.fullmatch(prefix + r"(?:project (?:named |called )?" + PROJECT_NAME + "|" + PROJECT_NAME + r" project)" + end, text, re.I)
    elif head := re.match(SESSION_HEAD, text, re.I):
        # "Watch for a reply" names an event. "Manage sessions for Atlas"
        # must never give the watch permission to handle every project.
        qualifier = r" (?:in|for|on) " if MANAGE.fullmatch(head[1]) else " in "
        if not re.match(SESSION_HEAD + qualifier, text, re.I):
            return None
        match = re.fullmatch(SESSION_HEAD + qualifier + PROJECT_NAME + end, text, re.I)
        if match and (session_description(match[3]) or match[3].lower() in ("progress", "the background")):
            return None
    else:
        # An unrecognized modifier must not disappear when a request is
        # ambiguous, malformed or followed by a second instruction.
        modified = re.match(SESSION_PREFIX + r"(.+?) " + SESSION_NOUN, text, re.I)
        if not modified or session_description(modified[3], leading=not modified[2]):
            return None
        match = re.fullmatch(NAMED_SESSIONS + end, text, re.I)
    if match:
        verb, app, *names, duration = match.groups()
        raw = next(n for n in names if n)
        quoted = raw[0] in ('"', "'", "«")
        # Do not interpret a second command or a list as part of the name.
        if (UNTIL.fullmatch(duration.rstrip(".!?")) and (quoted or not re.search(
                r"\b(?:and|or|also|except|but|then|only|until|while|for|unless|if)\b", raw, re.I))):
            name = raw[1:-1].strip() if quoted else raw
            scope = ProjectWatch(name, session_app(app), bool(MANAGE.fullmatch(verb)))
            if scope.path and (not quoted or name not in goal or scope.app not in ("codex", "claude", "hermes", "omp", "tern") or scope.manage):
                return ProjectWatch("", None, False)
            return scope
    return ProjectWatch("", None, False)


APP_NAMES = {"codex": "Codex", "claude": "Claude", "t3": "T3 Code", "agy": "Antigravity",
             "hermes": "Hermes Agent", "omp": "OMP", "tern": "Tern", "grok": "Grok Bot"}
WATCH_APP = rf"{SESSION_APP}|antigravity|grok(?: bot)?"
APP_VERB = (SESSION_VERB + rf"(?:all{SESSION_GAP}(?:of{SESSION_GAP})?)?(?:(?:the|my){SESSION_GAP})?"
            rf"(?:(?:active|open|running|working|waiting|idle|ai|agent){SESSION_GAP})*")
APP_ORDER = re.compile(APP_VERB + rf"(?:({WATCH_APP})(?:{SESSION_GAP}(?:{SESSION_NOUN}|agents?))?"
                       rf"|{SESSION_NOUN} (?:in|on) (?:the |my )?({WATCH_APP}))"
                       rf",? (?:{UNTIL.pattern})(?:,? please)?[.!?]?", re.I)


def session_scope(goal):
    """Bind a named app even if the owner didn't also name a project."""
    text = re.sub(r"""(?i)\bi say (?:"stop"|'stop'|«stop»)""", "I say stop", " ".join(goal.translate(PUNCTUATION).split()))
    if m := APP_ORDER.fullmatch(text):
        app = session_app(m[2] or m[3])
        app = "agy" if app == "antigravity" else app
        return AppWatch(APP_NAMES[app], app, bool(MANAGE.fullmatch(m[1])))
    # A second name can be a project ("my Codex sessions in OMP").
    project = project_scope(goal)
    if project:
        return project
    if re.search(rf"\b(?:{WATCH_APP})\b", text, re.I):
        # A qualified request we can't parse must never fan out to every app.
        return AppWatch("", None, False)
    return None


def connected_session(row):
    """Ignore saved chats without a live OMP session or Tern pane."""
    if row.get("status") in ("closed", "not connected"):
        return False
    if row["app"] not in ("omp", "tern"):
        return True
    binding, pid, link = row.get("_binding"), row.get("_pid"), row.get("_connection")
    if not pid or not link or not isinstance(binding, (list, tuple)):
        return False
    if row["app"] == "omp":
        return len(binding) == 4 and binding[0] == pid and binding[2] == link and bool(binding[3])
    return (len(binding) == 9 and str(binding[0]) == row["id"] and binding[0] == row.get("_pane")
            and binding[1] == pid and binding[7] == link and binding[3] == row.get("extra"))


class ProjectWatch:
    """Pin one exact declared project ID or absolute working directory in memory.
    Never infer a project from conversation words, common prefixes or assistant suggestions.
    """
    def __init__(self, name, app, manage):
        self.name, self.app, self.manage = name, app, manage
        self.path = self.folder(name) if app != "t3" else None
        self.home = None
        self.context = object()    # conversation boundary, never a name or directory
        self.listed = {}

    @staticmethod
    def folder(path):
        # Compare metadata only. Resolving a path could touch a network share.
        if not isinstance(path, str) or not path.isprintable():
            return None
        if re.match(r"^[a-zA-Z]:[\\/]", path):
            path = path.replace("\\", "/").lower()
        elif not path.startswith("/") or path.startswith("//") or "\\" in path:
            return None
        path = path.rstrip("/")
        if "/" not in path or any(p in ("", ".", "..") for p in path.split("/")[1:]):
            return None
        return path

    def identity(self, row):
        if row["app"] == "t3":
            key, title = row.get("_project"), row.get("place")
            if isinstance(key, str) and key.strip() and isinstance(title, str) and title.casefold() == self.name.casefold():
                return "t3", key
        elif (row["app"] in ("claude", "codex", "hermes") or
              self.app in ("omp", "tern") and row["app"] == self.app and connected_session(row)):
            path = self.folder(row.get("extra"))
            if path and (path == self.path if self.path else path.rsplit("/", 1)[-1].casefold() == self.name.casefold()):
                return "folder", path
        # A workspace label alone, or just the first of several workspaces,
        # is not proof of the project that owns a session.
        return None

    def read(self, part, **options):
        allowed = ("t3", "claude", "codex", "hermes", "omp", "tern") if self.app else ("t3", "claude", "codex", "hermes")
        apps = [a for a in part.hub.apps if a in allowed and (not self.app or self.app == a)]
        if not self.name or not apps:
            return self.select(part, [])
        return self.select(part, part.look(only=apps, exhaustive=True, **options))

    def select(self, part, apps):
        if not self.name:
            raise ProjectChanged("Name one project, for example ‘watch my sessions for project Atlas until I say stop’.")
        selected, homes, seen, repeated = [], set(), set(), set()
        for a in apps:
            if self.app and a["app"] != self.app:
                continue
            if not a.get("ok"):
                selected.append(dict(a, rows=[]))
                continue
            rows = []
            for row in a["rows"]:
                key = a["app"], row.get("id")
                if not isinstance(key[1], str) or not key[1].strip():
                    continue
                if key in seen:
                    repeated.add(key)
                seen.add(key)
                if row.get("status") == "closed" or row.get("app") != a["app"]:
                    continue
                home = self.identity(row)
                if not home:
                    continue
                if hasattr(part, "digest_private") and (part.digest_private(row) or part.private(a["app"], self.name)
                                                        or part.private(a["app"], row.get("extra") or "")):
                    continue
                homes.add(home)
                rows.append(row)
            selected.append(dict(a, rows=rows))
        if any((r["app"], r["id"]) in repeated for a in selected for r in a["rows"]):
            raise ProjectChanged("Two sessions had the same ID. Check the connected app and try again.")
        if len(homes) > 1 or self.home and homes and self.home not in homes:
            raise ProjectChanged("I can't tell which project you mean. Specify the app and one project.")
        if not self.home:
            if any(a.get("partial") for a in selected) and not self.path:
                raise ProjectChanged("I could only check some sessions. For a local watch, specify Codex, Claude or Hermes and the full project folder in quotes.")
            if not homes or part.missing_lists(selected):
                raise ProjectChanged("I couldn't verify one open project by that name. Check the name and connected apps.")
            self.home = next(iter(homes))
        return selected


class AppWatch(ProjectWatch):
    """An app may start with no sessions. Never widen an empty or failed list."""
    app_only = True

    def read(self, part, **options):
        if not self.name or self.app not in part.hub.apps or part.private(self.app):
            raise ProjectChanged("I couldn't reach that app. Check your connected apps and privacy settings.")
        got = part.look(only=[self.app], exhaustive=True, **options)
        if len(got) != 1 or got[0].get("app") != self.app or part.private(self.app):
            raise ProjectChanged("I couldn't verify the selected app. Check its connection.")
        app, seen, rows = got[0], set(), []
        for row in app["rows"] if app.get("ok") else ():
            key = row.get("id")
            if row.get("app") != self.app or not isinstance(key, str) or not key.strip() or key in seen:
                raise ProjectChanged("I couldn't tell these sessions apart. Check the connected app.")
            seen.add(key)
            if connected_session(row) and not part.digest_private(row):
                rows.append(row)
        return [dict(app, rows=rows)]


def status_only(goal, *, starting=False):
    """The literal, all-apps request. Do not strip a quoted filter or extra work."""
    text = " ".join(goal.translate(PUNCTUATION).split())
    begin = r"(?:(?:can|could|would) you )?(?:please )?(?:watch|monitor|keep (?:watching|monitoring|an eye on)) (?:all (?:of )?)?my sessions"
    if starting:     # wait for a possible correction before reading a window or starting the planner
        return session_lead(text)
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
            scope = session_scope(goal)
            if scope and (step.get("act") in ("more", "check", "ask") or any(step.get(k) for k in ("from", "pack", "folder"))):
                return "this watch is limited to one app or project. Use status and an exact session title"
            if step.get("act") in ("status", "waiting", "read", "more"):
                return ""
            # The check tool starts another worker. Reading status does not need one.
            if step.get("act") == "check" and REVIEW.search(order(goal)):
                return ""
            if step.get("act") in ("send", "ask") and (scope.manage if scope else MANAGE.search(order(goal))):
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
            (" Check project status first. Use only exact names in that list. Use send for one confirmed message at a time. Do not use ask for an agent."
              if mode == "sessions" and session_scope(goal) else "") +
            (" Work only through the agent tools, first check status or waiting. Watch for sessions needing attention. "
             "Never grant an approval or invent an answer." if mode == "sessions" else
             " Observe only. Never click, type or change anything." if observing(mode, goal) else ""))


def session_rows(app):
    return frozenset((r["id"], r["state"], r.get("_request", r.get("updated")) if r["state"] == "needs_you" else None)
                     for r in app["rows"] if r.get("status") != "closed")


def visible_issues(rows, previous=None):
    """A short list can prove a new question or clear a visible one. Missing
    rows keep their old state. Do not credit progress from an incomplete list."""
    visible, touched = rows
    if previous is None:
        return visible
    asking = {key for key, state, _ in previous if state == "needs_you"}
    changes = frozenset(r for r in visible if r[1] == "needs_you" or r[0] in asking)
    replaced = {r[0] for r in changes} | (asking & touched)
    return changes | frozenset(r for r in previous if r[0] not in replaced)


def portion(app):
    return session_rows(app), {r["id"] for r in app["rows"]}


class SessionRead(dict):
    """Keep the exact observation alongside this call, even on a worker
    thread. No titles, messages or private data in the step or its receipt."""
    seen = None
    incomplete = partial = frozenset()

    def __init__(self, *args, scope=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.scope = scope

    def observe(self, got):
        self.portions = {a["app"]: portion(a) for a in got if a.get("ok") and a.get("partial")}
        self.partial = frozenset(self.portions)
        self.incomplete = self.partial.union(a["app"] for a in got if not a.get("ok"))
        self.seen = {a["app"]: session_rows(a) for a in got if a.get("ok") and not a.get("partial")}


def sessions(part, previous=None, live=None, pending=None, *, incomplete=None, portions=None, force_poll=False, scope=None):
    """Ignore heartbeats, ordering, typing and elapsed times. A new request
    waiting for him in the same conversation is a new event. An unavailable
    app has no news. Never treat its cached replies as new work."""
    known = part.known if not scope and not force_poll and 0 <= time.time() - part.fresh < 10 else ()
    if known and hasattr(part, "session_cache"):
        known = part.session_cache()
    reachable = {a["app"] for a in known if a.get("ok")}
    # None marks an adapter busy with a read that predates this watch.
    # Even if that reply reached the panel, the watch still needs its own.
    if reachable and not any(a.get("partial") for a in known) and (not pending or None not in pending.values() and reachable.issuperset(pending)):
        # A newer list can supersede a late read, but an unrelated app
        # answering successfully must not hide the one we're waiting for.
        if pending:
            pending.clear()
        got = known
    elif scope:
        got = scope.read(part, pending=pending, wait=2)
    elif pending is not None and hasattr(part, "poll_sessions"):
        got = part.poll_sessions(pending, wait=2)
    else:
        got = part.look(wait=2)
    seen, missing, pieces, failed = {}, set(), {}, set()
    for a in got:
        name = a["app"]
        if getattr(part, "private", None) and part.private(name):
            if previous and name in previous:
                raise LookupError("an agent app became private")
            continue
        if a.get("ok"):
            if a.get("partial"):
                pieces[name] = portion(a)
            else:
                seen[name] = session_rows(a)
        else:
            if not hasattr(part, "missing_lists") or part.missing_lists([a]):
                failed.add(name)
            if previous and name in previous:
                if re.search(r"(?i)\b(?:sign in|log in|permission denied|unauthorized|forbidden|credentials|disabled)\b", a.get("why") or ""):
                    raise LookupError("an agent app needs attention")
                missing.add(name)
    if incomplete is not None:
        incomplete.clear()
        incomplete.update(failed | pieces.keys())
    if portions is not None:
        portions.clear()
        portions.update(pieces)
    if not seen and not pieces:
        if missing or pending:
            raise ConnectionError("no reply from the agent apps yet")
        raise LookupError("no agent apps are reachable")
    if live is not None:
        live.update(seen)  # only complete replies authorize a management retry
    seen.update((name, previous[name]) for name in missing)
    for name, rows in pieces.items():
        seen[name] = visible_issues(rows, (previous or {}).get(name))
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
        self.scope = session_scope(goal) if self.agents else None
        if previous and (bool(previous.scope) != bool(self.scope) or previous.goal != goal):
            raise ProjectChanged("The watch request changed. Please say which project to watch.")
        if self.scope:
            current = getattr(s.terppilot, "session_scope", None)
            source = previous.scope if previous else current
            if type(source) is type(self.scope) and (source.name, source.app, source.manage) == (self.scope.name, self.scope.app, self.scope.manage):
                self.scope = source
            if not self.scope.name:
                raise ProjectChanged("Which one project should I watch? Say its exact name.")
        self.local_alerts = bool(self.agents and (status_only(goal) or self.scope and not self.scope.manage))
        self.managing = bool(self.agents and not self.local_alerts and (self.scope.manage if self.scope else MANAGE.search(order(goal))))
        self.outage, self.resumed, self.alerts = None, False, set()
        self.unreviewed = set()  # questions seen before the whole project could be checked
        self.announcement = ""
        self.delay = 10 if self.agents else 1
        # A change during a pass must still be noticed on the next poll.
        # Resuming also must not silently move the watch to another app.
        if previous and (self.agents is not previous.agents or self.where != previous.where):
            raise LookupError("the watched target changed")
        self.candidate = None
        self.live, self.due, self.retry = set(), set(), set()
        self.portions = dict(getattr(s.terppilot, "session_portions", {})) if self.agents else {}
        self.partial = set(self.portions)
        self.partial_notice = False
        self.incomplete = set(getattr(s.terppilot, "session_incomplete", ())) if self.agents else set()
        self.pending_reads = previous.pending_reads.copy() if previous and self.agents else {}
        first = getattr(s.terppilot, "first_sessions", None)
        if not previous and not first:
            # A first status can itself be the spoken answer, without another planner turn.
            first = getattr(s.terppilot, "session_report", None)
        if isinstance(self.scope, AppWatch):
            # Only observations made for this watch are a safe baseline.
            if current is not self.scope:
                first, self.portions, self.incomplete = None, {}, set()
            else:
                if first and set(first[1]) - {self.scope.app}:
                    first = None
                self.portions = {k: v for k, v in self.portions.items() if k == self.scope.app}
                self.incomplete.intersection_update({self.scope.app})
            self.partial = set(self.portions)
            self.pending_reads = {k: v for k, v in self.pending_reads.items() if k == self.scope.app}
        if self.agents and first:
            source, observed = first
            if source is not self.agents or (getattr(source, "private", None) and any(source.private(n) for n in observed)):
                raise LookupError("the watched sessions changed")
        if previous and self.agents:
            # A second app can start work and finish again during this pass.
            # Compare with the last status the planner saw for each app. A
            # missing reply or an unrelated panel refresh cannot advance it.
            self.last = {**previous.last, **observed} if first else previous.last
            self.live.update(observed if first else previous.live)
            # An alert may have woken us just as its app went offline.
            # Only retry a missed read, never repeat an action on that account.
            read = getattr(s.terppilot, "session_reads", None)
            # A timed-out send has no step receipt but may have gone through.
            acted = getattr(s.terppilot, "session_action", False) or any(
                step.get("do") == "agent" and step.get("act") not in ("status", "waiting", "read", "more")
                for step in s.terppilot.steps)
            if not acted:
                if self.scope and self.managing and previous.epoch == epoch:
                    # A local pass did not show these questions to the planner.
                    # A complete status during another pass can already have done so.
                    self.unreviewed = {item for item in previous.unreviewed
                                       if not first or self.incomplete or item[0] not in observed}
                    if first and self.incomplete:
                        # Reading Codex does not make its question actionable
                        # if another app's index is missing. Carry the exact
                        # request until a complete scan confirms it still exists.
                        self.unreviewed.update(item for item in previous.alerts
                                               if item[0] in previous.due and item[0] in observed)
                        self.unreviewed.update((app, q) for app, rows in observed.items()
                                               for q in previous.new_questions(app, rows))
                self.retry = previous.retry.copy()
                if read is not None:
                    self.retry.update(previous.due)
                    self.retry.difference_update(read)
                self.alerts = {(name, alert) for name, alert in previous.alerts if name in self.retry}
                if previous.partial_notice and previous.outage:
                    # A local notice did not use the planner. Keep the original
                    # recovery schedule and any other unresolved questions.
                    self.alerts = previous.alerts.copy()
                    self.outage, self.reconnected = previous.outage, previous.reconnected
                    self.interval, self.probe_at = previous.interval, previous.probe_at
        elif self.agents and first:
            # The cache may already be showing an event the planner has never
            # seen. Compare the next poll with its own status reply instead.
            self.last = observed
            self.live.update(self.last)
        else:
            try:
                self.last = self.seen(s, first=True)
            except ConnectionError:
                if not self.agents or not self.pending_reads:
                    raise
                # Keep the ticket or the need for a fresh read if the
                # adapter was still busy with an earlier request.
                self.last, self.delay = {}, 20
        if self.agents and (previous or first) and (live := getattr(s.terppilot, "session_live", None)) is not None:
            self.live.intersection_update(live)  # an older observation is a baseline, not proof the app is still online
        if self.agents and (first or previous) and self.portions:
            self.last = {**self.last, **{name: visible_issues(rows, self.last.get(name))
                                        for name, rows in self.portions.items()}}
        # A manage request can reach look wait before asking for any status.
        # Offer existing alerts once, without replaying an action already taken.
        self.review_pending = bool(self.managing and not previous and not first
                                   and not any(step.get("do") == "agent" for step in s.terppilot.steps)
                                   and any(state == "needs_you" for rows in self.last.values() for _, state, _ in rows))
        self.poll_at = time.monotonic() + self.delay

    @property
    def line(self):
        if not self.agents:
            return "Watching this window"
        if self.delay > 10:
            return "Reconnecting to your sessions"
        if self.outage:
            return "Watching your sessions while I wait for the planner"
        need = sum(state == "needs_you" for name in self.live for _, state, _ in self.last.get(name, ()))
        need += sum(state == "needs_you" for rows, _ in self.portions.values() for _, state, _ in rows)
        waiting = f". {need} waiting for you" if need else ""
        missing = ". Waiting for an app to reconnect" if (self.last.keys() | self.incomplete) - self.live - self.partial or self.pending_reads else ""
        coverage = ". I could only check some sessions" if self.partial else ""
        subject = "Watching sessions in this project" if self.scope else "Watching your sessions"
        if isinstance(self.scope, AppWatch):
            subject = f"Watching your {self.scope.name} sessions"
        return subject + waiting + coverage + missing

    def seen(self, s, first=False, *, force_poll=False):
        if self.agents:
            if s.host.addons.get("agents") is not self.agents:
                raise LookupError("the agent connection changed")
            hub = self.agents.hub if self.scope else None
            self.live.clear()
            rows = sessions(self.agents, None if first else self.last, self.live, self.pending_reads,
                            incomplete=self.incomplete, portions=self.portions, force_poll=force_poll, scope=self.scope)
            if self.scope and (s.host.addons.get("agents") is not self.agents or self.agents.hub is not hub):
                raise LookupError("the project connection changed while checking sessions")
            self.partial = set(self.portions)
            return rows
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
        removed = before - after
        prior = {key: ids for key, _, ids in removed if isinstance(ids, tuple)}
        # rest_state() ages a finished session into idle after an hour. No
        # work arrived. Still wake for every other change in this same poll.
        return {(key, state, ids) for key, state, ids in added
                if not (state == "idle" and (key, "done", None) in removed)
                and (not isinstance(ids, tuple) or not set(ids).issubset(prior.get(key, ())))}

    def notice(self, now, *, only_partial=False):
        """Use only the two filtered observations. Never read a conversation
        to count an alert, or call an old result a newly finished job."""
        need = finished = 0
        for app in self.partial if only_partial else self.live | self.partial:
            before = self.last.get(app, frozenset())
            if app in self.partial:
                visible = self.portions[app][0]
                old = frozenset() if self.review_pending else before
                need += sum(state == "needs_you" for _, state, _ in self.updates(old, visible))
                continue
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
        if words and self.partial:
            words.append("I could only check some sessions.")
        return " ".join(words)

    def no_alerts(self):
        """A quiet change may finish one job without ending the standing order."""
        return (self.kind == "sessions" and not self.due and not self.retry
                and not any(state == "needs_you" for rows in self.last.values() for _, state, _ in rows))

    def defer(self, error):
        """After a read-only pass, keep observing even if one session
        just finished. Only a pending question needs a fresh planner call."""
        if not self.managing or self.resumed:
            return False
        # An unchanged approval still blocks an all-clear, but pending_alerts
        # already excluded it from the work owed by this particular pass.
        if not self.alerts and (self.due or self.retry or self.review_pending):
            return False
        self.reconnected = False
        self.outage = error.host, error.port
        self.interval, self.probe_at = 10, time.monotonic() + 10
        return True

    def reachable(self):
        if time.monotonic() < self.probe_at:
            return None  # no new evidence while waiting for the next probe
        import line
        self.interval = min(60, 2 * self.interval)
        self.probe_at = time.monotonic() + self.interval
        return line.reaches(*self.outage, wait=.5)

    @staticmethod
    def questions(rows):
        # A T3 thread can have several pending requests. Removing A from
        # (A, B) does not create B, even while the planner is unreachable.
        return {(key, stamp) for key, state, ids in rows if state == "needs_you"
                for stamp in (ids if isinstance(ids, tuple) else (ids,))}

    def new_questions(self, app, rows):
        prior = set() if self.review_pending else self.questions(self.last.get(app, ()))
        return self.questions(rows) - prior

    def pending_alerts(self, now):
        current = {(app, q) for app, rows in now.items() for q in self.questions(rows)}
        new = {(app, q) for app in self.live for q in self.new_questions(app, now[app])}
        if self.scope:
            # A partial list can identify a question for a local notice, but
            # only a complete project scan can offer it for management. Match
            # the request itself, not just the app or the session title.
            self.unreviewed.intersection_update(current)
            self.unreviewed.update((app, q) for app in self.partial
                                   for q in self.new_questions(app, self.portions[app][0]))
            if not self.incomplete:
                verified = {item for item in self.unreviewed if item[0] in self.live}
                new.update(verified)
                self.retry.update(app for app, _ in verified)
                self.unreviewed.difference_update(verified)
        # The rows of offline apps survive until their next successful read.
        return (self.alerts & current) | new

    def next_job(self, s):
        """Wait on the real queue. A new order has priority, even if the
        watched state changed while we read it. No planner calls while idle."""
        while self.epoch == s.epoch and s.standing is self:
            # Only a check starts another interval. A steady trickle of
            # short jobs must not postpone it forever. Even when overdue,
            # take any queued order first. Never spin while he is talking.
            left = max(0., self.poll_at - time.monotonic())
            if not left and (s.pending or s.dictation.on or getattr(s, "head", None)):
                left = .25
            try:
                return s.jobs.get(timeout=left)
            except queue.Empty:
                pass
            if self.epoch != s.epoch or s.standing is not self:
                break
            if s.pending or s.dictation.on or getattr(s, "head", None):
                continue
            before = self.line if self.agents else ""
            was_partial = self.partial
            try:
                # A connection probe may outlast an alert, a permission
                # change or a Stop. Always take the observation afterwards.
                back = self.outage and self.reachable()
                if back is False:
                    # An earlier success may have been waiting for an app
                    # to reply. Don't spend the one retry while offline.
                    self.reconnected = False
                elif back and not self.reconnected:
                    # Never take a pre-probe ticket as proof. Keep the new
                    # tickets across polls, including for slow adapters.
                    self.pending_reads.clear()
                    self.reconnected = True
                now = self.seen(s, force_poll=bool(self.outage))
            except Exception as e:
                if self.epoch != s.epoch or s.standing is not self:
                    break
                if self.agents and isinstance(e, (ConnectionError, TimeoutError)):
                    again = self.delay == 10
                    self.delay = min(60, self.delay * 2)
                    self.poll_at = time.monotonic() + self.delay
                    if again:
                        s.push(t="working", text=self.line + ". Say Stop to finish.")
                    continue
                self.error = (str(e) if isinstance(e, ProjectChanged) else "I lost the connection to your sessions." if self.agents else
                              "The window I was watching closed, changed pages or became unreadable.")
            if self.epoch != s.epoch or s.standing is not self:
                break
            if not s.jobs.empty() or s.pending or s.dictation.on or getattr(s, "head", None):
                continue
            if not self.error:
                if self.agents and self.delay > 10:
                    self.delay = 10
                self.poll_at = time.monotonic() + self.delay
                local = {(app, key) for app, (key, _) in self.unreviewed}
                if self.managing:
                    self.alerts = self.pending_alerts(now)
                    self.retry.intersection_update({name for name, _ in self.alerts})
                ready = self.retry & self.live
                partial = {app for app in self.partial if self.new_questions(app, self.portions[app][0])}
                if self.outage:
                    # A newly visible request must be announced before we
                    # advance the baseline, even if the planner is still away.
                    if partial:
                        self.partial_notice = True
                        self.announcement = self.notice(now, only_partial=True)
                        self.last, self.due = now, partial
                        if self.reconnected and not self.alerts:
                            self.outage = None
                        return self.epoch, self.goal, [], self
                    self.last = now
                    # A quiet local poll cannot establish planner connectivity.
                    # Keep collecting new questions while probes back off.
                    if self.reconnected and not self.alerts:
                        self.outage = None
                        s.push(t="working", text=self.line + ". Say Stop to finish.")
                    elif self.reconnected and (live := {name for name, _ in self.alerts} & self.live):
                        self.due = live
                        self.retry = {name for name, _ in self.alerts} - live
                        self.outage, self.resumed = None, True
                        return self.epoch, self.goal, [], self
                    continue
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
                    # Removing unrelated rows as coverage changes does not
                    # make a question we already announced new again. A local
                    # question that has already cleared needs no planner pass.
                    changed = {name for name in self.live if now[name] != self.last.get(name)
                               and (name not in self.last or name not in was_partial and len(now[name]) != len(self.last[name])
                                    or any(state == "needs_you" or (name, key) not in local
                                           for key, state, _ in self.updates(self.last[name], now[name])))}
                    # A new question is useful even if not every thread could be
                    # listed. Give a local alert without trying to pick a target.
                    self.partial_notice = bool(partial and not (changed or ready or self.review_pending and self.live))
                    if self.partial_notice:
                        self.announcement = self.notice(now, only_partial=True)
                    if not (changed or self.review_pending or ready or partial):
                        self.last = now
                        if self.line != before:
                            s.push(t="working", text=self.line + ". Say Stop to finish.")
                        continue
                    self.due = ready | partial | {name for name in self.live if self.new_questions(name, now[name])}
                    self.retry.difference_update(ready)
                self.review_pending = False
                self.last = now
            return self.epoch, self.goal, [], self
        return s.jobs.get()


# An opponent can be the object of the command instead of "a game".
# Match the owner's whole instruction, never a fragment from a longer question.
BOT_GAME = re.compile(
    r"(?:(?:all right|alright|ok(?:ay)?|now|please|without cheating|fair and square)[,.!]* )*"
    r"(?:(?:can|could|will|would) you |i (?:want|need) you to )?(?:please )?"
    r"(?:play(?: (?:against|versus|vs\.?))?|win against|beat|defeat|take on|crush|destroy|wipe the floor with|shit on) "
    r"(?:(?:this|that|the|my) )?(?:chess )?(?:bot|computer|ai opponent)\b", re.I)
BOT_END = re.compile(r"(?:[,.!]* (?:at chess|in chess|for me|please|without cheating|fair and square|no hints|no engine))*[.!?]*", re.I)


def bot_game(goal, window):
    """Only the current chess window supplies context. A previous request never does."""
    line = " ".join(goal.split())
    request = BOT_GAME.match(line)
    return bool(request and BOT_END.fullmatch(line, request.end()) and chess_window(window))


def chess(goal, window, talk):
    """A whole game, including 'win the game' after the owner named chess."""
    if requires_approval(goal, window, talk):
        return False
    command = _play_terms(game_request(split_reminder(goal)[0]))
    if GAME_LIMIT.search(command):
        return False
    if recurring := RECURRING_TURN.fullmatch(command):
        command = recurring["game"] + (recurring["end"] or "")
    if DEADLINE.search(TACTIC_TIMING.sub(" ", command)) or WHILE_AWAY.search(command):
        return False
    # "Say" in the owner's stop condition is not a request to dictate.
    command = UNTIL.sub(" ", command)
    if bot_game(goal, window):
        return True
    request = MATCH.search(command) or WIN_OR_DRAW.fullmatch(command)
    if not request or LITERAL.search(command, 0, request.end()) or COACHING.search(command) or NO_GAME.search(command):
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
    if RESTRICT_MOVES.search(command) or _other_stop(command) or CONDITION.search(limits) or _early_end(limits):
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
DRAW_CHOICE = r"(?:win or (?:draw|tie)(?: (?:only )?by (?P<reason>" + DRAW_REASON + r"))?|(?:draw|tie) or win)"
SIDE = re.compile(r"\b(?:you(?:['’]re| are| play)(?: playing)?(?: as)?|(?:chess|lichess|game|match|play|win|" +
                  DRAW_CHOICE + r")(?: for me)?(?: playing)? as) (?P<side>white|black)\b", re.I)
SPEAKER = re.compile(r"(?:\bi(?:['’]m| am| play)(?: playing)?(?: as)?|(?:^|[,;] )playing as) (white|black)\b", re.I)
OPPOSING = re.compile(r"\b(?:against|versus|vs\.?|(?:play|playing|chess|lichess|game|match|as white|as black) with) (?:me|us)\b", re.I)
ASSIGNED = re.compile(r"\bi(?:'m| am) (white|black),? (?:and )?you(?:'re| are) (?!\1\b)(?:white|black)\b", re.I)
WIN_OR_DRAW = re.compile(r"^(?:(?:please|now|can you|could you|would you|will you|i want you to) )*"
                         r"(?:(?:play|finish|continue|keep playing) (?:(?!(?:no|not|never|don['’]t|win|draw|let)\b)[\w'’-]+,? ){0,18}"
                         r"(?:and |to |(?:until|till) (?:we |you |i )?|(?:chess|game|match)[.;] ))?(?:either )?" + DRAW_CHOICE +
                         r"(?: (?:this |the |a |our |my )?(?:(?:chess |lichess )?(?:game|match)|chess|lichess))?"
                         r"(?: (?:playing )?as (?:white|black))?[.!?]?", re.I)
# An opponent can qualify the requested outcome. Keep this separate from
# WIN_OR_DRAW so it cannot grant permission to play a whole game.
DRAW_OPPONENT = re.compile(r" (?:against|versus|vs\.?) (?:me|us|(?:the |a )?(?:computer|bot)|(?:the |an )?ai)"
                           r"(?=(?: (?:playing )?as (?:white|black))?[.!?]?$)", re.I)


def playing_side(goal, talk):
    # Current explicit assignments outrank earlier talk. If we're playing
    # against the speaker, "I'm White" is a statement about our opponent.
    for text in [goal, *(t[5:] for t in reversed(talk) if t.startswith("user:"))]:
        line = order(text).lower()
        if re.search(r"\b(?:white|black) or (?:as )?(?:white|black)\b", line):
            return None
        sides = {match["side"] for match in SIDE.finditer(line)}
        against = OPPOSING.search(line) or ASSIGNED.search(line)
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
COLOR_TURN = re.compile(r"(white|black)(?: to (?:move|play)|'s (?:turn|move))[.!:]?", re.I)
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
    if match and match.group().casefold() == "checkmate" and FINISH.fullmatch(text):
        match = WIN.search(text, match.end()) or match         # "Checkmate. Black won" names the winner too.
    if match and match.group().casefold() in ("it is a draw", "it's a draw", "game drawn", "game over"):
        match = OVER.search(text, match.start() + 1) or match
    return match.group() if match else ""


# A heading like "Checkmate patterns" and a statistic like "White wins: 18"
# can satisfy an ordinary substring check. Require a complete result line.
FINISH = re.compile(r"(?:(?:game over|checkmate)[.!:,\s-]+)?(?:" + WIN.pattern + "|" + OVER.pattern + r"|(?:final )?score: ?" + POINTS.pattern + r")"
                    r"(?: (?:by|on) (?:checkmate|time|timeout|resignation|forfeit|abandonment))?[.!]?", re.I)
SCORE_LABEL = re.compile(r"(?:game over[.!:,\s-]+)?(?:(?:final )?score: ?)?" + POINTS.pattern, re.I)


def decisions(lines):
    return {line.casefold().rstrip(".!") for line in lines if FINISH.fullmatch(line) and outcome(line)}


def point_value(line):
    # "Score: ½-½" and "1/2-1/2" are the same result, even across reads.
    score = outcome(line)
    return "1/2-1/2" if score in DRAW_POINTS else score if POINTS.fullmatch(score) else None


def draw_reason(line):
    # Only a complete result can explain the score, not a prediction or hint.
    if FINISH.fullmatch(line):
        score = outcome(line).casefold()
        if score == "stalemate" or score.startswith(("draw by ", "drawn by ")):
            return score.split(" by ")[-1]


def fresh_decisions(visible, earlier):
    def key(line):
        return point_value(line) or draw_reason(line) or line
    stale = {key(line) for line in earlier}
    return {line for line in visible if key(line) not in stale}


def conflicting(lines, side=None):
    # A header, an explanation and a score can agree. Two different winners
    # or a decisive result alongside a draw cannot confirm each other.
    if len({reason for line in lines if (reason := draw_reason(line))}) > 1:
        return True
    winners, personal, drawn, decided = set(), set(), False, False
    mate, other = False, False
    for line in lines:
        score = outcome(line).lower()
        mate |= "checkmate" in line
        other |= bool(re.search(r"\b(?:timeout|time|timed out|resign\w*|forfeit|abandonment)\b", line))
        if score.startswith(("white ", "black ")):
            colour = score.split()[0]
            winners.add(opposite(colour) if LOST.fullmatch(score) else colour)
        elif score in ("1-0", "0-1"):
            winners.add("white" if score == "1-0" else "black")
        elif LOST.fullmatch(score):
            personal.add("lost")
        elif score.startswith(("you ", "i ", "opponent", "your opponent", "victory")):
            personal.add("won")
        if score != "game over":
            if score == "stalemate" or score in DRAW_POINTS or "draw" in score:
                drawn = True
            else:
                decided = True
    if personal and winners and (not side or ("won" in personal) != (side in winners)):
        return True
    return len(winners) > 1 or len(personal) > 1 or drawn and decided or mate and (other or drawn)


def opposite(side):
    return "black" if side == "white" else "white"


def result(ending, window=None, earlier=frozenset(), side=None, positions=()):
    """The result itself must be new on this board. A fresh unrelated
    condition in the same proof cannot establish a stale result."""
    from proof import signs
    if window is not None:
        lines, ambiguous = board_evidence(window, positions)
        if ambiguous or any(current_turn(line) for line in lines):
            return ""
        visible = decisions(lines)
        if not visible or conflicting(visible, side):
            return ""
        visible = fresh_decisions(visible, earlier)
    for check in ending.get("expect") or ending.get("proof") or ():
        shows = check.get("shows") if isinstance(check, dict) else check
        if isinstance(shows, str):
            shows = " ".join(signs(shows).split())
            if (score := outcome(shows)) and (window is None or any(shows.casefold().rstrip(".!") in line for line in visible)):
                return score
    return ""


# Use the recorded move number, not a clock or a move suggested in prose.
SAN = r"(?:O-O(?:-O)?|[KQRBN]?[a-h]?[1-8]?x?[a-h][1-8](?:=[QRBN])?)[+#]?[!?]{0,2}"
# Only separate clauses can be taken out of play instructions. Never
# shorten the goal sent to the planner or strip a limit attached to advice.
FOLLOW_UP = r"(?:[.!?;,] (?:and then |then |and )?| (?:and then |then |and ))"
SUGGEST = r"(?:recommend|suggest) (?:the |a |your |our )?(?:best|winning|next) (?:chess )?moves?"
COACHING = re.compile(r"\b(?:as (?:my |our |a |the )?(?:chess )?(?:coach|teacher|tutor|mentor)|(?:coach|tutor|mentor) (?:me|us)"
                      r"|show me (?:the |a |your |our )?best (?:chess )?moves?|" + SUGGEST + r")\b", re.I)
# A later refusal still counts. "Don't play the game too aggressively"
# modifies style, whereas "don't play the game" cancels the request.
NO_GAME = re.compile(r"\b(?:don't|do not|never|not to)(?: want you to)? (?:play|keep playing|continue(?: playing)?|finish)"
                     r"(?: (?:it|(?:(?:this|the|a|my|our) )?(?:(?:whole|full|entire) )?(?:chess|(?:chess )?(?:game|match)(?: of chess)?)))?"
                     r"(?=$|[.,;!?]| (?:anymore|at all|instead|again|and|or|then|but|now|for me)\b)", re.I)
NO_COACHING = re.compile(r"(?:^|[.!?;,]? )(?:(?:and|but|then) )?(?:please )?(?:don't|do not|never) (?:coach|tutor|mentor) (?:me|us)"
                         r"(?=$|[.!?;,]| (?:and|but|then)\b)", re.I)
REMATCH = r"(?:(?:start|play) (?:(?:a )?rematch|(?:another|a second) (?:chess )?(?:game|match))|play again)"
NO_REMATCH = re.compile(r"(?:[.!?;,] (?:(?:and|then|but) )?| (?:and|then|but) )(?:please )?(?:don't|do not|never) "
                        + REMATCH + r"(?=$|[.!?;,]| (?:and|but|then)\b)", re.I)
CAREFUL = re.compile(FOLLOW_UP + r"(?:please )?be careful[.!]?$", re.I)
AWAY = r"(?:i'm|i am|we're|we are)"
BACK = r"(?:(?:i|we) (?:get back|come back|return)|" + AWAY + r" back)"
RETURN = r"(?:(?:when|once|after|as soon as) " + BACK + r"|(?:upon|on) (?:my|our) return)"
GAME_LIMIT = re.compile(r"\b(?:" + RETURN + r"|(?:by the time|or|before|if) " + BACK + r"|(?:by|before) (?:my|our) return"
                        r"|while (?:" + AWAY + r" )?(?:away|gone|out|asleep|absent|not (?:here|around|back))"
                        r"|" + REMATCH + r")\b", re.I)
RECAP = r"(?:explain|show me|describe) (?:the |your |our )?(?:best|winning|last|final) (?:chess )?moves?"
# "Just play it" carries out the advice. "Just play it safe" describes a style.
PLAY_ADVICE = re.compile(FOLLOW_UP + r"(?:please )?(?:just |only )?(?:play|make|do|execute) (?:just |only )?"
                         r"(?:it(?! safe\b)|them|(?:that|this|the|your|those|these) (?:best |winning )?(?:moves?|ones?))\b", re.I)
# Neither opting out of advice nor repeating it every turn asks for a
# single move or a postgame report. Keep any limit after the clause.
MOVE_ADVICE = r"(?:" + SUGGEST + "|" + RECAP + ")"
NO_ADVICE = re.compile(FOLLOW_UP + r"(?:please )?(?:don't|do not|never) " + MOVE_ADVICE + r"(?=$|[.!?;,]| but\b)", re.I)
EACH_TURN = re.compile(FOLLOW_UP + r"(?:please )?" + MOVE_ADVICE + PLAY_ADVICE.pattern + r" (?:on )?(?:every|each) turn\b", re.I)
REPORT_ITEM = r"(?:who (?:has )?won|(?:the )?(?:final )?(?:result|winner|score))"
# Leave the following separator in place. It can introduce a deadline,
# a different report with its own timing, or a preference about play.
REPORT = re.compile(r"(?:^|" + FOLLOW_UP + r")(?:please )?(?:(?:(?:tell|show) me|let me know|report) "
                    + REPORT_ITEM + r"(?:,? and " + REPORT_ITEM + r")?|who (?:has )?won|(?P<recap>" + RECAP + r"))"
                    r"(?: now|,? (?P<later>" + RETURN + r"))?(?:[.!?]?$|(?=[.!?;,] | (?:and|then|but) ))", re.I)
REPORT_READY = "Chess report ready. Say “I’m back”."
# Only two terminal outcomes may share this suffix. Never absorb another
# deadline, handoff or a request to start a second game.
PAIRED_END = re.compile(r"\b((?:until|till) (i|we|you) (?:win|lose|draw)),? or (?:(?:until|till) )?\2 (win|lose|draw)\b", re.I)
RESULT_ORDER = re.compile(r"\b((?:until|till|when|once|after) (?:i|we|you) (?:win|lose|draw) or (?:win|lose|draw)),? "
                          r"whichever (?:comes |happens |is )?(?:first|earlier|sooner)(?=[.!?]?$)", re.I)
OPEN_WITH = re.compile(FOLLOW_UP + rf"(?:please )?(?:open|start|begin)(?: the game)? with (?:{SAN}|[a-h][1-8][- ]?[a-h][1-8])[.!?]?$", re.I)


CHESS = re.compile(r"\b(?:li)?chess\b", re.I)
PERMISSION = r"(?:permission|approval|confirmation|consent|go[- ]ahead|okay|ok)"
APPROVAL = re.compile(
    r"\b(?:ask(?:ing)? (?:me|first|before|(?:on )?(?:each|every) (?:turn|move))|(?:check|confirm|clear it) with me|wait for me"
    r"|(?:let me|have me|allow me to|i (?:want|need) to) (?:approve|confirm) (?:or reject )?"
    r"(?:(?:each|every|any)(?: single)?|(?:each|all) of (?:the|your)|(?:all )?(?:the|your)|all|this|that) "
    r"(?:(?:next|proposed|suggested|chess) )?(?:moves?|turns?)"
    rf"|(?:ask(?:ing)? for|wait for|without|my) {PERMISSION}|without asking|(?:once|until|when|after|if|unless) i "
    r"(?:approve|confirm|agree|give (?:you )?(?:permission|the go[- ]ahead)|say (?:so|yes|go|ok|okay)))\b", re.I)
SUGGEST_NOW = re.compile(r"(?:^|" + FOLLOW_UP + r"| but )(?:(?:can|could|would) you )?(?:please )?(?:(?:show|tell|give) me|"
                         r"(?:suggest|recommend|propose)(?: to me)?|what(?:'s| is)) (?:(?:a|the|your|our|my) )?"
                         r"(?:(?:best|next|proposed) )?(?:chess )?move(?=$|[.!?,;]| (?:but|and|now|before|first)\b)", re.I)
BEFORE_PLAY = re.compile(r",? before (?:you )?(?:play(?:ing)?|mak(?:e|ing)|mov(?:e|ing))"
                         r"(?: it| (?:the|that|your|a) move)?(?=$|[.!?,;]| (?:but|and|please)\b)", re.I)
WAIVER = re.compile(r"(?: of chess| game)?(?: for me)?[.,;]? "
                    rf"(?:(?:without asking|(?:don't|do not) ask)(?: me)?(?: for (?:my )?{PERMISSION})?|without (?:my )?{PERMISSION})"
                    r"(?: first| before (?:each|every) move)?[.!?]*")
ADVICE_REPLY = re.compile(
    r"(?:(?:yes|yeah|ok|okay|sure|please|now|go ahead(?: and)?|(?:can|could|would) you) )*"
    r"(?:yes|yeah|ok|okay|sure|go ahead|go for it|please do|i approve|play|"
    r"(?:play|make|do|execute) (?:it|that|this|(?:the|that|this|your) (?:suggested |chess )?move))"
    r"(?: (?:please|now|right now|for me|again|thanks))*"
    r"(?: (?:and |and then |then )?(?:explain|tell me|show me|let me know|say|describe)\b.*)?")


def chess_window(window):
    """Only the active window, never another tab or text in the search query."""
    route = (getattr(window, "url", "") or "").split("?", 1)[0].split("#", 1)[0]
    return bool(CHESS.search(" ".join((getattr(window, "title", "") or "", route, getattr(window, "app", "") or ""))))


def requires_approval(goal, window=None, talk=()):
    """Check the owner's pause before stripping per-turn advice or choosing a shorter job."""
    line = order(re.sub(r'''(?i)\bi say ["'“‘](yes|go|ok|okay)["'”’]''', r"I say \1", goal)).casefold()
    advice = SUGGEST_NOW.search(line)
    if not APPROVAL.search(line) and not (advice and (
            BEFORE_PLAY.match(line, advice.end()) or not MATCH.search(line)
            or re.search(r"\b(?:do not|don't|never|without) (?:play(?:ing)?|mov(?:e|ing)|mak(?:e|ing) (?:the|a) move)\b", line))):
        return False
    board = chess_window(window)
    if board and BOT_GAME.match(line):
        return True
    if re.fullmatch(rf"(?:please )?(?:ask(?: me)? first|wait for (?:my )?{PERMISSION})[.!?]*", line):
        return bool(board)
    if not re.search(r"\b(?:play(?:ing)?|moves?|moving|(?:each|every) turn|continue|finish|win|start(?:ing)?|(?:click|press) square)\b", line):
        return False
    # Only a direct affirmative command waives this pause. Keep prohibitions
    # and later conditions such as "but ask before moving".
    play = MATCH.match(re.sub(r"^(?:(?:can|would|could) you )?(?:please )?", "", line))
    if play and WAIVER.fullmatch(play.string, play.end()):
        return False
    # A foreground chess window is also possible while moving a file or
    # playing a song. Bare 'move' is different from 'move the folder'.
    if not re.search(r"\b(?:moves|pieces?|turns?|board|game|match|square [a-h][1-8]|"
                     r"(?:move|moving|play(?:ing)?(?: (?:it|that))?|(?:li)?chess)(?=$|[.!?,;](?!\w)| "
                     r"(?:[a-h][1-8](?:[a-h][1-8])?|before|with|without|only|when|once|after|if|unless|until|"
                     r"and|but|as|for|on|against|now|please)\b))\b", line):
        return False
    return bool(CHESS.search(line) or board or any(CHESS.search(x) for x in talk if x.startswith("user:")))


def wants_suggestion(goal):
    """A direct request for a candidate now, distinct from a later recap."""
    return bool(SUGGEST_NOW.search(order(goal)))


def advice_reply(goal):
    """Only after giving advice. An ambiguous reply cannot authorize a move."""
    return bool(ADVICE_REPLY.fullmatch(re.sub(r"[^\w']+", " ", goal.casefold()).strip()))


def advice_position(window, goal, talk):
    """Only a visible, ongoing owner's turn with a full score from move one.
    No picture, page title or unrelated text belongs in an advice prompt."""
    from chess_history import history
    if not window or getattr(window, "partial", False) or getattr(window, "blind", False):
        return None
    lines = []
    for row in getattr(window, "body", None) or ():
        if row.get("is_password") or row.get("role") not in ("Text", "StatusBar", "Button", "ProgressBar"):
            continue
        lines.extend(str(row.get("label") or row.get("value") or "").splitlines())
    if not lines or any(OPPONENT.fullmatch(t.strip()) for t in lines):
        return None
    turns = {m[1].casefold() for t in lines if (m := COLOR_TURN.fullmatch(t.strip()))}
    if len(turns) > 1 or not turns and not any(OUR_TURN.fullmatch(t.strip()) for t in lines):
        return None
    moves = history(lines)
    if not moves or moves.endswith("#"):
        return None
    side = "white" if " " in moves[moves.rfind("."):] else "black"
    owner = playing_side(goal, talk)
    if owner and owner != side or turns and side not in turns:
        return None
    if not any(OUR_TURN.fullmatch(t.strip()) for t in lines) and owner != side:
        return None
    return moves, side


def game_line(goal):
    # Separate asides can hide a result request. Keep limits attached to them.
    line = NO_REMATCH.sub("", NO_COACHING.sub("", order(goal)))
    line = EACH_TURN.sub("", NO_ADVICE.sub("", line))
    return CAREFUL.sub("", line).strip().lstrip(".!?;, ")


def after_game(line):
    """Separate the instructions for play from each requested report."""
    now, later = set(), set()

    def take(clause):
        parts = later if clause["later"] else now
        if clause["recap"]:
            parts.add("recap")
        else:
            what = clause[0].lower()
            if "who" in what or "winner" in what:
                parts.add("winner")
            if "score" in what:
                parts.add("score")
            if "result" in what:
                parts.add("result")
        return ""

    command = REPORT.sub(take, line)
    if "recap" in now | later and (CARRY_OUT.search(line) or PLAY_ADVICE.search(line)):
        # "Show me the best move, then play it" asks for that one move.
        return "", frozenset(), frozenset()
    return CAREFUL.sub("", command).strip(), frozenset(now), frozenset(later)


def game_reports(goal):
    """Fields to deliver immediately and on return, respectively."""
    _, now, later = after_game(game_line(goal))
    return now, later


class AfterReport:
    """A separate instruction awaiting verified completion of this game."""
    def __init__(self, game, request):
        self.game, self.request = game, request
        self.board = None


def after_report(goal, window, talk):
    """Only an explicit new command after a report, in the owner's own words."""
    if not goal or len(goal) > 1200 or not CHESS.search(goal):
        return None
    last = next(reversed(list(REPORT.finditer(goal))), None)
    if not last or last["later"] or QUOTED.search(goal[:last.end()]):
        return None
    from words import THEN
    tail = goal[last.end():].lstrip()
    if tail.startswith((".", ";", "!", "?")):
        tail = tail[1:].lstrip()
    if not (action := THEN.match(tail)):
        return None
    match, rest = goal[:last.end()], tail[action.start(1):].strip()
    if (requires_approval(goal, window, talk) or not chess(match, window, talk)
            or game_reports(match)[1] or FollowUp(match).timed
            or re.match(r"(?i)(?:tell|show|give|report|play|move|click|press|start|resume)\b", rest)
            or re.search(r"(?i)\b(?:chess|game|move|rematch|alarm|remind|timer|schedule)\b", rest)):
        return None
    # Don't turn "if I win, then open ..." into unconditional permission.
    if (re.search(r"(?i)\b(?:if|unless|only|when|once|before|whether|except|otherwise|depending|provided|"
                  r"never|not|don['’]t|wait|should|instead)\b", goal)
            or re.search(r"(?i)\b(?:until|after|back|return|later|tomorrow|tonight|at \d|in \d)\b", rest)):
        return AfterReport(match, "")
    return AfterReport(match, rest)


def game_request(goal):
    line = PAIRED_END.sub(r"\1 or \3", game_line(goal))
    # "The next one" could be a move unless this is explicitly a full game.
    if re.search(r"\b(?:full|whole|entire) (?:chess )?(?:game|match)\b", line, re.I) and not re.search(r"\b(?:moves?|turns?)\b", line, re.I):
        line = re.sub(r"\bi(?:'ll| will) play the next one\b", "I will play the next game", line, flags=re.I)
    request, _, _ = after_game(line)
    if not request:
        return ""
    # "Show me the best move" can ask for coaching right now. Only treat
    # it as a recap when the owner also named a whole game or its outcome.
    if COACHING.search(line) and not re.search(r"\b(?:full|whole|entire|finish|win|draw|checkmate|stalemate|ends|over|(?:until|till|to) the end)\b", request, re.I):
        return line
    return RESULT_ORDER.sub(r"\1", OPEN_WITH.sub("", request))


PAIR = re.compile(rf"(\d{{1,4}})\.(\.\.)? *{SAN}(?: +({SAN}))?")
HISTORY = re.compile(rf"{PAIR.pattern}(?: +{PAIR.pattern})*")
SQUARE_CUE = re.compile(r"(?:next|selected|target|destination|from|to)(?: square)?[: ]+([a-h][1-8])[.!]?", re.I)


def ply(line):
    if line[:1].isdigit() and len(line) < 8192 and HISTORY.fullmatch(line):
        last = list(PAIR.finditer(line))[-1]
        return 2 * int(last[1]) - (0 if last[2] or last[3] else 1)
    return 0


def numbered_moves(line):
    for pair in PAIR.finditer(line):
        first = 2 * int(pair[1]) - (0 if pair[2] else 1)
        for offset, move in enumerate(pair[0].rsplit(".", 1)[1].split()):
            yield first + offset, move.rstrip("+#!?")


def move_marks(lines):
    """Compare the same moves across a whole list, a pair or a single half move."""
    marks = set()
    for line in lines:
        if line[:1].isdigit() and len(line) < 8192 and HISTORY.fullmatch(line):
            marks.update(numbered_moves(line))
        elif MOVE_NUMBER.match(line) or MOVE_LIST.fullmatch(line):
            marks.add((0, line.lower()))
    return marks


# A move table can expose a number, White and Black as distinct controls.
# These cells count only as progress. They cannot supply an outcome or a turn.
MOVE_CELL = re.compile(SAN)
MOVE_INDEX = re.compile(r"([1-9]\d{0,3})(\.|\.\.\.)?")


def table_ply(window, positions=()):
    best, previous, last = 0, -1, 0
    cells = []
    for row in getattr(window, "body", None) or ():
        if row.get("is_password") or row.get("role") not in ("Text", "Button"):
            cells.append("")
            continue
        cell = str(row.get("label") or row.get("value") or "").strip()
        # Anchor the row number, not the two SAN cells beside it. Keep a
        # separator so unrelated controls can never be joined into a row.
        if positions and (MOVE_INDEX.fullmatch(cell) or ply(cell)):
            at = row.get("at")
            if not at or at[2] <= at[0] or not all(same_column(at, pos) for pos in positions):
                cell = ""
        cells.append(cell)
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


SQUARE_BUTTON = re.compile(r"square ([a-h][1-8])", re.I)
OTHER_BOARD = re.compile(r"(?:(?:other|spectator|another|archived|recent) (?:game|match)s?|analysis|replay|scoreboard)[:.]?", re.I)


def play_state(window, positions):
    """What can invalidate an intended move while its square is highlighted.
    Leave clocks and spectator counts out of it."""
    lines, ambiguous = board_evidence(window, positions)
    lines = [" ".join(CLOCK.sub("", t).split()) for t in lines]
    turn = tuple(t.casefold() for t in lines if current_turn(t))
    return ambiguous, decisions(lines), move_marks(lines), table_ply(window, positions), turn


def square_button(row):
    if row.get("role") == "Button" and not row.get("is_password"):
        if square := SQUARE_BUTTON.fullmatch((row.get("label") or "").strip()):
            return square[1].lower()
    return ""


def grid_bounds(window, positions):
    if not positions or getattr(window, "partial", False):
        return None
    rows = getattr(window, "body", None) or ()
    squares = [(square, r.get("at")) for r in rows if (square := square_button(r))]
    if len(squares) != 64 or len(dict(squares)) != 64 or any(not at for _, at in squares):
        return None
    # A second set of square controls, or a list of suggestions, is not a grid.
    xs = {at[0] for _, at in squares}
    ys = {at[1] for _, at in squares}
    if len(xs) != 8 or len(ys) != 8 or len({tuple(at[:2]) for _, at in squares}) != 64:
        return None
    left, top = min(xs), min(ys)
    right, bottom = max(at[2] for _, at in squares), max(at[3] for _, at in squares)
    gap = (right - left) / 4
    if not all(pos[0] < right and pos[2] > left and top - gap <= pos[1] <= bottom + gap for pos in positions):
        return None
    return left, top, right, bottom, gap


def side_moves(window, positions):
    """One split move list just beside a complete board. Never a result or a turn."""
    if not (bounds := grid_bounds(window, positions)):
        return None
    left, top, right, bottom, gap = bounds
    if any(PREVIOUS_GAME.fullmatch(s) or OTHER_BOARD.fullmatch(s) or ply(s) for s in board_text(window)):
        return None
    # Require a single list from move one, with no omitted or unrelated rows.
    rows = window.body
    values = [str(r.get("label") or r.get("value") or "").strip()
              if r.get("role") in ("Text", "Button") and not r.get("is_password") else "" for r in rows]
    numbers = [i for i, v in enumerate(values) if MOVE_INDEX.fullmatch(v) and i + 1 < len(rows) and MOVE_CELL.fullmatch(values[i + 1])]
    if not numbers:
        return ()
    moves, start = [], numbers[0]
    first = rows[start].get("at")
    if not first or not (right <= first[0] <= right + gap or left - gap <= first[2] <= left) or not top - gap <= first[1] <= bottom:
        return None
    for i in numbers:
        at = rows[i].get("at")
        if not at or not same_column(first, at) or i != start + len(moves) // 2 * 3 or values[i] != f"{len(moves) // 2 + 1}.":
            return None
        for j in range(i + 1, min(i + 3, len(rows))):
            if not MOVE_CELL.fullmatch(values[j]):
                break
            spot = rows[j].get("at")
            if not spot or spot[0] < at[2] or spot[1] >= at[3] or spot[3] <= at[1]:
                return None
            moves.append(values[j].rstrip("+#?!"))
    return tuple(moves) if table_ply(window) == len(moves) else None


def confirms_press(move, source, destination):
    if move in ("O-O", "O-O-O"):
        return source in ("e1", "e8") and destination == ("g" if move == "O-O" else "c") + source[1]
    return source != destination and move.split("=")[0].endswith(destination)


NEW_GAME = re.compile(
    r"(?:(?:can|could|would) you )?(?:please )?play (?:a |one )?new (?:game(?: of chess)?|(?:chess|lichess) (?:game|match))"
    r"(?: for me)?(?: as (?:white|black))?"
    rf"(?: (?:until|till) (?:{OWNER_STOP}|{GAME_END}))?(?: please)?[.!?]?", re.I)
START_GAME = re.compile(r"(?:(?:start|play) (?:a )?)?new (?:chess )?(?:game|match)|play again|rematch", re.I)
BOARD_SQUARE = re.compile(r"(?:square )?[a-h][1-8](?:(?:, | )(?:white|black) (?:king|queen|rook|knight|bishop|pawn))?", re.I)


def square_target(row):
    """Guard every clickable square without treating loose labels as a verified grid."""
    role, label = row.get("role"), (row.get("label") or "").strip()
    if role in ("Button", "Hyperlink") and not row.get("is_password") and BOARD_SQUARE.fullmatch(label):
        return role, label.casefold(), row.get("url")


class DragBoard(NamedTuple):
    """Keep the board and square rectangles from the planner's own read."""
    where: tuple
    state: tuple
    squares: dict

    @classmethod
    def read(cls, window, positions):
        if not window or not current_rows(window):
            return None
        squares = {}
        for index, row in window.rows.items():
            square = square_target(row)
            if not square or row.get("enabled") is False:
                continue
            box = _drag_box(row)
            if box:
                squares[index] = square, box, repr((row.get("runtime_id"), row.get("automation_id")))
        return cls(target(window), play_state(window, positions), squares)

    def endpoint(self, window, intended, point):
        """The actual point must still land on exactly the intended square."""
        x, y = point
        found = None
        for index, row in window.rows.items():
            box = _drag_box(row)
            if not box or not (box[0] <= x < box[2] and box[1] <= y < box[3]):
                continue
            if index not in self.squares:
                if row.get("role") in ("Button", "Hyperlink", "Edit", "MenuItem", "CheckBox"):
                    return None
                continue
            if found is not None or type(intended) is int and intended != index:
                return None
            if isinstance(intended, str) and intended.casefold() not in self.squares[index][0][1]:
                return None
            found = index
        return found


def _drag_box(row):
    if (at := row.get("at")) and len(at) == 4:
        return tuple(at)
    if (frame := row.get("frame")) and all(k in frame for k in ("x", "y", "w", "h")):
        return frame["x"], frame["y"], frame["x"] + frame["w"], frame["y"] + frame["h"]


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


def match(goal, window, talk, *, launch=True):
    if chess(goal, window, talk):
        now, later = game_reports(goal)
        # Stop on the board result before an already queued rematch click.
        return Match(window, bool(now or later or NO_REMATCH.search(order(goal))), playing_side(goal, talk), goal=goal, allow_start=launch)
    return None


def positioned_lines(window):
    """Only visible text controls can tie a line to the live board."""
    from proof import signs
    for row in getattr(window, "body", None) or ():
        if row.get("is_password") or row.get("role") not in ("Text", "StatusBar", "ProgressBar") or not row.get("at"):
            continue
        left, top, right, bottom = row["at"]
        if right <= left or bottom <= top:
            continue
        for field in ("label", "value"):
            for text in str(row.get(field) or "").splitlines():
                yield " ".join(signs(text).split()), (left, top, right, bottom)


def current_turn(line):
    return OUR_TURN.search(line) or OPPONENT.fullmatch(line) or COLOR_TURN.fullmatch(line)


def same_column(a, b):
    # Adjacent panels can be closer than two words in a wide status bar.
    overlap = min(a[2], b[2]) - max(a[0], b[0])
    return 2 * overlap >= min(a[2] - a[0], b[2] - b[0])


def nearby(a, b):
    return (same_column(a, b) and abs(a[0] + a[2] - b[0] - b[2]) <= 300
            and abs(a[1] + a[3] - b[1] - b[3]) <= 150)


def board_positions(window):
    lines = list(positioned_lines(window))
    turns = {at for line, at in lines if current_turn(line)}
    counts = {at for line, at in lines if MOVE_NUMBER.match(line) or MOVE_LIST.fullmatch(line)}
    return turns or counts or {at for line, at in lines if ply(line)}


PREVIOUS_GAME = re.compile(r"(?:previous|prior|last|past|completed|finished) (?:game|match)s?[:.]?|(?:game|match) history[:.]?", re.I)


def board_evidence(window, positions, outside=None, *, previous=None):
    """Bind freshness, progress and proof to one panel. A previous game's
    score cannot make an identical score on this board look old. A result
    seen elsewhere without its own move list remains ambiguous."""
    if not positions:
        return board_text(window), False
    local, other, history = [], [], []
    for line, at in positioned_lines(window):
        if all(same_column(at, pos) for pos in positions):
            if not FINISH.fullmatch(line) or any(nearby(at, pos) for pos in positions):
                local.append(line)
                continue
        elif ply(line) or MOVE_NUMBER.match(line) or MOVE_LIST.fullmatch(line):
            history.append(at)
            if outside is not None:
                outside.add(line)
        if FINISH.fullmatch(line) and outcome(line):
            other.append((line, at))
    if previous is not None:
        previous.extend(line for line, at in other if any(same_column(at, pos) for pos in history)
                        and not any(same_column(at, pos) for pos in positions))
    ambiguous = any(line not in local and not any(same_column(at, pos) for pos in history) for line, at in other)
    return local, ambiguous


def anchored_turn(window, positions):
    if getattr(window, "partial", False):
        return ""
    turns = [(line.casefold(), at) for line, at in positioned_lines(window) if current_turn(line)]
    if len(positions) == len(turns) == 1 and turns[0][1] in positions:
        return turns[0][0]
    return ""


def square_frame(window, positions, selected=""):
    """A complete, readable board with exactly one live 'Your turn'.

    Compare the frame before selection to the two reads after it. Only an
    explicit selection of the pressed source may be new. Include the move
    buttons beside the grid too, since a fast opponent can move between reads.
    """
    turn = anchored_turn(window, positions)
    if (not OUR_TURN.fullmatch(turn) or not grid_bounds(window, positions)
            or getattr(window, "ocr", "") or getattr(window, "blind", False)):
        return None
    visible = list(positioned_lines(window))
    if [line for line, _ in visible] != board_text(window):
        return None
    if any(r.get("seen") or r.get("selected") for r in window.rows.values() if square_button(r)):
        return None
    lines, picked = [], []
    for line, at in visible:
        if line.lower().startswith("selected") and (cue := SQUARE_CUE.fullmatch(line)):
            if not nearby(at, next(iter(positions))):
                return None
            picked.append(cue[1].lower())
        elif SQUARE_CUE.fullmatch(line) or OTHER_BOARD.fullmatch(line) or PREVIOUS_GAME.fullmatch(line):
            return None
        else:
            lines.append((line, at))
    if picked != ([selected] if selected else []) or decisions([line for line, _ in lines]):
        return None
    controls = tuple((i, r.get("role"), r.get("label"), r.get("value"), tuple(r.get("at") or ()),
                      r.get("enabled"), r.get("selected"))
                     for i, r in window.rows.items() if r.get("role") not in ("Text", "StatusBar", "ProgressBar"))
    return target(window), lines, controls


def compact_moves(lines):
    """One uninterrupted printed record, starting at move one."""
    lists = [line for line in lines if ply(line)]
    if len(lists) != 1:
        return ()
    moves = []
    for number, move in numbered_moves(lists[0]):
        if number != len(moves) + 1:
            return ()
        moves.append(move)
    return tuple(moves) if len(moves) == ply(lists[0]) else ()


def sole_record(window, lines, turn):
    # Changing layouts needs stronger evidence than a normal progress read.
    # Reject a second (even unpositioned) record, split list or other game.
    if getattr(window, "partial", False):
        return False
    texts = board_text(window)
    texts.extend(str(r.get(field) or "").strip() for r in window.body
                 if r.get("role") == "Button" and not r.get("is_password") for field in ("label", "value"))
    if any(PREVIOUS_GAME.fullmatch(s) or OTHER_BOARD.fullmatch(s) or MOVE_INDEX.fullmatch(s)
           or MOVE_CELL.fullmatch(s) or MOVE_NUMBER.match(s) or MOVE_LIST.fullmatch(s) for s in texts):
        return False
    return ([s for s in texts if ply(s)] == [s for s in lines if ply(s)]
            and [s.casefold() for s in texts if current_turn(s)] == ([turn] if turn else [])
            and decisions(texts) == decisions(lines))


class Match:
    """Only evidence from this board can renew chess beyond normal patience."""
    def __init__(self, window, recap=False, side=None, *, goal="", allow_start=True):
        self.recap, self.side = recap, side
        self.followup = FollowUp(goal)
        self._board(window, game_request(split_reminder(goal)[0]) if allow_start else "")

    def _board(self, window, goal=""):
        # Navigation resets evidence and consumes launch permission, never the
        # owner's report request or the time it was made.
        self.where, self.played = target(window), False
        self.mate = ""
        self.draw_read = self.confirmed_draw = None
        self.positions = board_positions(window)
        self.history = set()
        self.live_pair = {}
        self.printed, self.joined = (), 0
        self.turn = ""
        self.unclear = self.side_bound = False
        lines, _, _ = self._panel(window)
        self.earlier = decisions(lines)
        self.beside, self.taps = side_moves(window, self.positions), ()
        self.high, self.ply, self.ours, self.theirs, self.cues = self.status(lines)
        self.ply = max(self.ply, table_ply(window, self.positions))
        self.bound = bool(self.high or self.ply or self.ours or self.theirs or self.cues or any(map(current_turn, lines)))
        self.verified = False
        request = " ".join(GAME_CLOCK.sub(" ", order(goal)).split())
        if recurring := RECURRING_TURN.fullmatch(request):
            request = recurring["game"]
        # A lobby has no final score. Explicit permission works there too,
        # but never on an in-progress board or an incomplete observation.
        available = self.earlier or not (self.high or self.ply or self.cues)
        self.start = bool(available and not any(map(current_turn, lines)) and not getattr(window, "partial", False)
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
        return len({target[1][-2:] for row in getattr(window, "rows", {}).values()
                    if (target := square_target(row))}) >= 2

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

    def _continuous(self, window, lines, printed, turn, joining):
        """Keep checking the entire record before subsequent inputs too."""
        known = self.beside if joining else self.printed
        if not known or printed[:len(known)] != known:
            return False
        if self.side_bound and not grid_bounds(window, self.positions):
            return False
        # A layout change cannot supply a new move. Only the presses
        # corroborated by adjacent() can establish the initial record.
        if joining and (printed != known or len(known) != self.ply):
            return False
        if not sole_record(window, lines, turn):
            return False
        if decisions(lines):
            # The very line shared with a closed history panel is still
            # ambiguous as a source of its score. Wait for another move.
            return self.joined > 0 and not turn and (self.side_bound or len(printed) > self.joined)
        return bool(turn and (turn == self.turn or self.joined and len(printed) > len(known)))

    def _panel(self, window):
        """A history panel can slide into the live column while a board redraws.
        Remember only the other panel's move rows, never its result strings."""
        outside = set()
        lines, ambiguous = board_evidence(window, self.positions, outside)
        if not self.positions:
            return lines, ambiguous, False
        # Two boards can occupy the same tab. Compare overlapping plies,
        # keeping both halves of our most recent pair across partial reads.
        moves, elsewhere = move_marks(lines), move_marks(outside)
        number = max((n for n, _ in moves), default=0)
        latest = {m for m in moves if number and (m[0] + 1) // 2 == (number + 1) // 2}
        prior = max(self.live_pair.items(), default=None)
        replaced = bool(prior and number and (number < prior[0] or any(
            n in self.live_pair and self.live_pair[n] != move for n, move in moves)))
        # Do not break play over stale OCR in an older row. A contradiction
        # in the current pair does matter. The result and recap have separate
        # checks, so conflicting mating notation cannot invent a final move.
        conflict = len(dict(latest)) != len(latest) and (any(map(current_turn, lines)) or not decisions(lines))
        shifted = moves & (self.history - elsewhere)
        printed = compact_moves(lines) if number else ()
        turn = anchored_turn(window, self.positions) if printed else ""
        # A whole new pair can coincide with a disappearing history panel.
        # Require our actual press and reply on the very same live line.
        pair = bool(shifted and prior and prior[0] == len(self.printed) and prior[0] % 2 == 0
                    and number == len(printed) == prior[0] + 2 and all(n > prior[0] for n, _ in shifted)
                    and self.side != "black" and (OUR_TURN.search(turn) or turn.startswith("white"))
                    and len(self.taps) == 2 and confirms_press(printed[-2], *self.taps))
        joining = self.side_bound and number > 0 and not self.joined
        changed = bool(self.joined or pair or joining) and not self._continuous(window, lines, printed, turn, joining)
        if pair and not changed:
            shifted.clear()
        if shifted and prior and len(shifted) == 1 and number == prior[0] + 1 and next(iter(shifted))[0] == number:
            # A common opening can repeat the last move in the old game.
            # It must actually extend our own move on the same printed line.
            if any(prior in (row := move_marks([line])) and shifted <= row for line in lines):
                shifted.clear()
        displaced = (changed or replaced or conflict or bool(shifted)
                     or self.tracking and any(PREVIOUS_GAME.fullmatch(s) for s in lines)
                     or bool(self.history and not outside and not moves and decisions(lines)
                             and not table_ply(window, self.positions)))
        # Once an adjacent list has corroborated our own move, never
        # keep clicking on a replacement position in the same tab.
        if self.side_bound and not (joining or self.joined):
            latest_side = side_moves(window, self.positions)
            if latest_side or not decisions(lines):
                displaced |= latest_side is None or latest_side[:len(self.beside)] != self.beside
        elif self.unclear and not moves:
            # A blank animation between two layouts is not recovery.
            displaced = True
        self.unclear = displaced
        if not displaced:
            if latest and not decisions(lines):
                if pair or joining:
                    self.joined = number
                if not prior or number > prior[0]:
                    self.taps = ()
                self.printed, self.turn = printed, turn
                self.live_pair.update(latest)
                self.live_pair = {n: san for n, san in self.live_pair.items() if (n + 1) // 2 == (number + 1) // 2}
                self.history.difference_update(moves)
            if elsewhere:
                self.history = set(sorted(elsewhere - moves)[-16:])
        return lines, ambiguous, displaced

    @property
    def tracking(self):
        return self.unclear or self.side_bound or bool(self.live_pair or self.history)

    def displaced(self, window):
        return self._panel(window)[2]

    def result(self, ending, window):
        if not self.played or window is None or self.where != target(window) or self.displaced(window):
            return ""
        return result(ending, window, self.earlier, self.side, self.positions)

    def _fresh_results(self, window):
        lines, ambiguous, displaced = self._panel(window)
        return set() if ambiguous or displaced else fresh_decisions(decisions(lines), self.earlier)

    def evidence(self, window):
        fresh = self._fresh_results(window)
        if any(point_value(line) in DRAW_POINTS for line in fresh):
            return {line for line in fresh if not (reason := draw_reason(line)) or reason == self.confirmed_draw}
        return fresh

    @property
    def local_finish(self):
        # A scheduled report has its own proof and approval path. Leave
        # those steps in place when all he wants now is to play the game.
        return self.recap or self.bound and not self.followup.timed

    def terminal(self, window, acted, *, reread=None):
        """Stop locally at a new full result line. None means
        still playing. An ambiguous result stops play without a claim."""
        previous, self.draw_read, self.confirmed_draw = self.draw_read, None, None
        if not window or self.where != target(window):
            return None
        self.played |= acted
        lines, ambiguous, displaced = self._panel(window)
        if displaced:
            return ""
        visible = decisions(lines)
        fresh = fresh_decisions(visible, self.earlier)
        turn = any(current_turn(line) for line in lines)
        if self.played and turn and fresh and reread:
            # The score can arrive one paint before the old turn disappears.
            # Don't mark it stale, spend another turn or play through it.
            if ambiguous or not self.bound or getattr(window, "partial", False):
                return ""
            reread()
            if self.where != target(window) or getattr(window, "partial", False) or self._fresh_results(window) != fresh:
                return ""
            # A lingering turn, a conflict or a lost result is inconclusive.
            # A clear result still needs the usual independent confirmation.
            return self.terminal(window, False) or ""
        if not self.played or turn:
            self.earlier.update(visible)
            return None
        if ambiguous:
            return ""
        if not fresh:
            return None
        if len(fresh) > 1:
            fresh.discard("game over")
        if len(fresh) > 1:
            # A new "Game over: Checkmate" heading doesn't compete with
            # the named winner below it. Still check all lines for conflict.
            fresh = {line for line in fresh if outcome(line).casefold() != "checkmate"}
        if not self.bound or conflicting(visible, self.side):
            return ""
        # A matching numeric score is more specific than "White won".
        # It must independently pass the same freshness and position checks.
        points = {line: value for line in fresh if (value := point_value(line))}
        if points:
            # Group only plain score labels, never competing explanations
            # of how it ended. Keep a real, stable witness across row reordering.
            if len(points) > 1 and (len(set(points.values())) != 1 or not all(map(SCORE_LABEL.fullmatch, points))):
                return ""
            witness = min(points, key=lambda line: (len(line), line))
            if points[witness] in DRAW_POINTS:
                # Pilot confirms the numeric line separately. Its explanation
                # must survive that same reread, even when the number stays put.
                reason = next(filter(None, map(draw_reason, fresh)), None)
                if reason and getattr(window, "partial", False):
                    return ""
                self.draw_read = witness, reason
                if previous is not None:
                    if previous != self.draw_read:
                        return ""
                    self.confirmed_draw = reason
            fresh = {witness}
        if len(fresh) != 1:
            return ""
        return next(line for line in lines if line.casefold().rstrip(".!") in fresh)

    def mating_move(self, window, score):
        """Only quote a new, adjacent, numbered checkmate on the same board.
        A second move list, a picture or an old sidebar cannot supply it."""
        if not self.ply or getattr(window, "partial", False):
            return None
        n = self.ply + 1
        color, points = ("white", "1-0") if n % 2 else ("black", "0-1")
        if not re.fullmatch(rf"(?:checkmate|{points}|{color} (?:has )?(?:won|wins?)(?: by checkmate)?)[.!]?", score, re.I):
            return None
        lines, ambiguous, displaced = self._panel(window)
        if ambiguous or displaced or sum(ply(line) >= n for line in lines) != 1 or table_ply(window, self.positions) >= n:
            return None
        marks, moves = [], []
        for text, at in positioned_lines(window):
            if self.positions and not all(same_column(at, pos) for pos in self.positions):
                continue
            if text == score:
                marks.append(at)
            if text.endswith("#") and text.count("#") == 1 and ply(text) == n:
                pair = PAIR.fullmatch(text)
                if pair and not (pair[2] and pair[3]):
                    moves.append((text.rsplit(".", 1)[-1].split()[-1], at))
        if len(marks) == len(moves) == 1:
            move, at = moves[0]
            if nearby(marks[0], at):
                return f"{(n + 1) // 2}{'.' if n % 2 else '...'}{move}", at
        return None

    def square(self, square):
        """Use only the controls actually pressed, never a planner's target text."""
        self.taps = (*self.taps[-1:], square) if square else ()

    def adjacent(self, window):
        # An instant reply can leave “Your turn” unchanged. The first new
        # move must match our own destination, with at most one reply.
        before = self.beside
        if before is None:
            return 0
        now = side_moves(window, self.positions)
        if now is None or now[:len(before)] != before:
            if not self.side_bound:
                self.beside = None
            self.taps = ()
            return 0
        if now == before:
            return 0
        taps, self.taps = self.taps, ()
        self.beside = now
        if len(taps) == 2 and len(now) <= len(before) + 2 and confirms_press(now[len(before)], *taps):
            self.side_bound = True
            self.turn = anchored_turn(window, self.positions)
            return len(now)
        return 0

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
        if not self.positions:
            self.positions = board_positions(window)
        lines, _, displaced = self._panel(window)
        if displaced:
            self.verified = False
            return False
        number, count, ours, theirs, cues = self.status(lines)
        count = max(count, table_ply(window, self.positions))
        if not (number or count or self.history) and self.beside is not None:
            count = self.adjacent(window)
        handoff = self.ours and not self.theirs and theirs and not ours
        if number or self.high or count or self.ply:
            self.verified = number > self.high or count > self.ply
            self.high, self.ply = max(self.high, number), max(self.ply, count)
        else:
            self.verified = handoff
        self.bound |= bool(number or count or ours or theirs or cues or any(map(current_turn, lines)))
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


def _other_stop(command):
    # "Whichever comes first" is only a finish when it closes a list
    # made exclusively of board outcomes. Keep unrelated deadlines.
    text = TACTIC_TIMING.sub(" ", command)
    for limit in EARLIER.finditer(text):
        if not re.fullmatch(END_FIRST, limit[0], re.I) or not any(
                _end_list(text, part)[0] == limit.end() for part in END_CONDITION.finditer(text, 0, limit.start())):
            return True
    return False


def recap_text(mate):
    if mate:
        return f"The board marks {mate} as checkmate. The king was in check with no legal escape. I can't rank my moves from that alone."
    return "I couldn't verify the final move or rank my moves from the result alone."


def ending(outcome, goal, talk, mate="", *, evidence=()):
    """The complete report, for callers that don't split delivery."""
    status, saw = score_result(outcome, goal, talk, evidence=evidence)
    if status == "done" and any("recap" in parts for parts in game_reports(goal)):
        if not mate and "stalemate" in outcome.casefold():
            saw += " The player to move had no legal move and wasn't in check."
        saw += " " + recap_text(mate)
    return status, saw


def report_match(outcome, goal, talk, mate="", *, evidence=()):
    """Status, what can be said now, and what must stay private until return."""
    outcome = outcome or ""
    status, complete = ending(outcome, goal, talk, mate, evidence=evidence)
    now, later = game_reports(goal)
    if not later:
        return status, complete, ""
    if not now:
        return status, REPORT_READY, complete

    # Render each part directly from the verified result. Never try to
    # redact the other part out of prose that already includes both.
    def describe(parts):
        lines = []
        if "winner" in parts or "result" in parts:
            if outcome in ("1-0", "0-1"):
                lines.append("White won." if outcome == "1-0" else "Black won.")
            elif outcome in DRAW_POINTS:
                lines.append("The game ended in a draw.")
            elif outcome:
                lines.append("The board shows " + outcome.rstrip(".") + ".")
            else:
                lines.append("I can't see how that game ended.")
            if outcome.casefold() in ("game over", "checkmate") or not outcome and "winner" in parts:
                lines.append("I can't tell who won.")
        if "score" in parts:
            lines.append(f"The final score is {outcome}." if POINTS.fullmatch(outcome) else "I can't confirm the final score.")
        if "recap" in parts:
            lines.append(recap_text(mate if outcome else ""))
        return " ".join(lines)
    return status, describe(now), describe(later)


def score_result(outcome, goal, talk, *, evidence=()):
    """A final score shows who won. Only call it a requested win when
    the winner is known to be the owner's side."""
    now, later = game_reports(goal)
    report = now | later
    if not outcome:
        return "unverified", "I can't see how that game ended." + (" I can't confirm the final score." if "score" in report else "")
    saw = "The board shows " + outcome.rstrip(".") + "."
    if report & {"winner", "score", "result"}:
        if "score" in report and not POINTS.fullmatch(outcome):
            if "winner" in report and outcome.casefold() in ("game over", "checkmate"):
                saw += " I can't tell who won."
            return "unverified", saw + " I can't confirm the final score."
        if outcome.casefold() in ("game over", "checkmate"):
            return "unverified", saw + " I can't tell who won."
        if outcome in ("1-0", "0-1"):
            saw = ("White" if outcome == "1-0" else "Black") + " won " + outcome + "."
    if "stalemate" in outcome.casefold():
        saw = "The game ended in a draw by stalemate."
    elif re.match(r"(?i)drawn? by ", outcome):
        saw = "The game ended in a draw by " + outcome.split(" ", 2)[-1] + "."
    if problem := ending_mismatch(goal, evidence or [outcome]):
        return problem[0], saw + " " + problem[1]
    request = _play_terms(game_request(goal))
    either = WIN_OR_DRAW.fullmatch(DRAW_OPPONENT.sub("", request))
    if not either and not re.search(r"(?<!lose or )\bwin\b(?! or lose\b)", request, re.I):
        return "done", saw
    winner = outcome.lower().split()[0]
    if winner in ("white", "black") and LOST.fullmatch(outcome):
        winner = opposite(winner)
    elif OVER.search(outcome):
        if outcome.lower() == "game over":
            return "unverified", saw + " I can't tell who won."
        drawn = "draw" in outcome.lower() or outcome.lower() == "stalemate" or outcome in DRAW_POINTS
        if drawn and either and either["reason"]:
            reasons = {reason for line in (evidence if outcome in DRAW_POINTS else [outcome])
                       if (reason := draw_reason(line))}
            drawn = reasons == {either["reason"].casefold()}
        return ("done" if drawn and either else "fail"), saw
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


def wait_evidence(window, game):
    """Read the live turn and previous scores together. A result can be ignored only if every sighting is
    beside a separate move list. Count the page itself, not its duplicate
    labels. A second copy on our board, in OCR or without a position wakes us."""
    if not getattr(game, "positions", None) or game.where != target(window):
        return set(), None
    previous = []
    local, _ = board_evidence(window, game.positions, previous=previous)
    turn = None
    if game.side in ("white", "black") and not getattr(window, "partial", False):
        colors = {m[1].casefold() for line in local if (m := COLOR_TURN.fullmatch(line.translate(PUNCTUATION)))}
        # Even if an old status lingers, our color wakes the planner. This
        # is not proof of a move or result. Only the opposite color can wait.
        if colors:
            turn = "wake" if game.side in colors else "wait"
    if not previous or not (turn == "wait" or any(map(OPPONENT.fullmatch, local))):
        return set(), turn
    seen = Counter(board_text(window))
    return {text for text, count in Counter(previous).items() if seen[text] == count}, turn


def waiting(window, game, *, evidence=None):
    """Observe a live status locally. Only an explicit status is enough to
    wait beyond the normal pause. Do not take a field or button as one."""
    if window is None:
        return None
    previous, turn = evidence or wait_evidence(window, game)
    if turn == "wake":
        return None
    labels = [r.get("label") for r in window.rows.values() if r.get("role") in ("Text", "StatusBar", "ProgressBar")]
    labels.extend(getattr(window, "labels", ()) or ())
    signal = "the other player" if turn == "wait" else None
    for label in labels:
        text = " ".join(str(label or "").replace("’", "'").split())
        if re.search(r"(?i)\b(?:error|failed|cancelled|canceled|sign in required|paused|out of space)\b", text):
            return None
        if game:
            if re.fullmatch(r"(?i)your (?:turn|move)[.!]?", text) or (
                    (WIN.search(text) or OVER.search(text)) and not PREDICTION.search(text) and text not in previous):
                return None
            if OPPONENT.fullmatch(text):
                signal = "the other player"
        elif m := IN_FLIGHT.fullmatch(text):
            signal = m[1].lower()
    return signal


def board_ready(window, game=None, *, evidence=None):
    """Only shorten a wait. Reading a turn or a score never proves a win."""
    previous, turn = evidence or wait_evidence(window, game)
    if turn == "wake":
        return True
    for line in board_text(window):
        if line in previous:
            continue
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
        import cv2
        h, w = picture.shape[:2]
        # Integrate every pixel. A fixed stride missed thin guides moving
        # between sample points and mistook real edits for an idle loop.
        if h and w:
            small = cv2.resize(picture, (min(w, 192), min(h, 144)), interpolation=cv2.INTER_AREA)
            drawing = hash((h, w, (small // 16).tobytes()))
    return hash((place, rows, labels, drawing))


QUANTITY = r"(?:\d{1,8}|\d{1,3},\d{3}|\d{1,2},\d{3},\d{3})"
COUNTED = re.compile(rf"([a-z]{{3,}}ed) ([a-z]{{3,}}?)s? #?({QUANTITY})(?:(?: of | */ *)({QUANTITY}))?[.!]?", re.I)
AMOUNT_FIRST = re.compile(rf"([a-z]{{3,}}ed) ({QUANTITY})(?: of | */ *)({QUANTITY}) ([a-z]{{3,}}?)s?[.!]?", re.I)
BATCH_START = r"^(?:please )?(?:(?:can|could|will|would) you (?:please )?)?(?:(?:finish|continue|keep) )?"
BATCH_AMOUNT = rf"(?:(?:all|of|the|these|those|my|next|last|first|remaining|another|exactly)\s+)*({QUANTITY})\s+"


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
    jobs, cancelled = [], set()
    heading = batch_name(title)
    amounts = list(re.finditer(rf"{action}\s+{BATCH_AMOUNT}{unit}s?\b", goal, re.I))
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


def current_rows(window):
    # Native reads clear old. Browser pages refresh their rows separately.
    return (window is not None and not getattr(window, "partial", False)
            and getattr(window, "read_out", True)
            and (bool(getattr(window, "url", "")) or not getattr(window, "old", False)))


def counted(window, goal, standing, additional=None, source=None):
    if additional and not additional.matches(window):
        return
    reports = {}
    for key, n, reported, origin in batch_reports(window, additional.request if additional else goal, standing):
        reports.setdefault(key, set()).add((n, reported, origin))
    for key, values in reports.items():
        if len(values) != 1:
            continue
        (n, reported, origin), = values
        if source is not None and source != origin:
            continue
        if additional:
            if not additional.accepts(n, reported):
                continue
        elif reported is not None and key[2] is not None and reported != key[2]:
            continue
        yield key, n


def batch_reports(window, goal, standing, *, include_conflicts=False):
    """An app reporting 'Processed row 34' for 'process 200 rows'. Only
    a standing job may have no total, and its words must still match."""
    # A partial read can disprove completion. It must never earn credit.
    if not current_rows(window) and not (include_conflicts and getattr(window, "partial", False)):
        return
    # Preserve offsets so a quoted scene name can be read back without
    # interpreting a quoted example as a command or joining a negation.
    original = unicodedata.normalize("NFC", goal)
    title = unicodedata.normalize("NFC", getattr(window, "title", "") or "")
    goal = QUOTED.sub(lambda m: "…" * len(m[0]), original).translate(PUNCTUATION)
    for index, row in window.rows.items():
        if row.get("role") not in ("Text", "StatusBar"):
            continue
        label = " ".join(str(row.get("label") or "").lower().split())
        if match := COUNTED.fullmatch(label) or AMOUNT_FIRST.fullmatch(label):
            if match.re == COUNTED:
                verb, unit, number, of = match.groups()
            else:
                verb, number, of, unit = match.groups()
            n = int(number.replace(",", ""))
            reported = int(of.replace(",", "")) if of else None
            if not include_conflicts and reported is not None and n > reported:
                continue
            action = operation(verb)
            total, batch = requested_batch(goal, original, action, unit, title, reported)
            if total is not None:
                if not include_conflicts and n > total:
                    continue
            elif not standing or re.search(rf"\d\s+{unit}s?\b", goal, re.I):
                continue    # a malformed or unrelated total is not an unlimited job
            elif not re.search(action, goal, re.I):
                each = rf"\b(?:each|every)\s+(?:of\s+(?:the\s+)?)?(?:new\s+)?{unit}s?\b"
                if not re.search(each, goal, re.I) or verb in ("selected", "opened", "viewed", "focused", "highlighted", "visited", "clicked", "scrolled", "navigated"):
                    continue
            if total is None and re.search(rf"\b(?:not|never|don't)\s+{action}", goal, re.I):
                continue
            # An item ID ("layer #12") is no evidence of twelve finished
            # items. Keep that distinction even when no other count appears.
            if "#" in label:
                if not include_conflicts:
                    continue
                n = -1
            yield (verb, unit, total, batch), n, reported, counter_origin(index, row)


def counter_origin(index, row):
    # Status controls often share an automation ID. Without a runtime
    # identity require the same row, parent and anchor. Width can grow.
    box = row.get("at") or row.get("frame")
    if isinstance(box, dict):
        anchor = box.get("x"), box.get("y")
    else:
        anchor = tuple(box[:2]) if isinstance(box, (list, tuple)) else ()
    locator = row.get("runtime_id") or (row.get("parent_index"), index, anchor)
    return row.get("role"), row.get("automation_id"), repr(locator)


def pending_counter(window):
    """Bind a unique status placeholder before a number appears. A second
    text field cannot report the result while that control is redrawing."""
    candidates = []
    for i, r in window.rows.items():
        if r.get("role") not in ("Text", "StatusBar") or r.get("is_password"):
            continue
        label = " ".join(str(r.get("label") or "").casefold().split()).rstrip(".…")
        if r["role"] == "StatusBar" or label in ("ready", "not started", "starting", "preparing", "rendering",
                                                "scanning", "reviewing", "processing", "in progress"):
            candidates.append(counter_origin(i, r))
    if len(candidates) == 1:
        return candidates[0]


TIMECODE = r"[0-9]{1,2}:[0-5][0-9]:[0-5][0-9](?:[.,][0-9]{1,3})?"
# The owner names both controls and the same item in each, e.g.
# "Use Previous marker until Marker time reads 00:01:12".
TIMED_CLICK = re.compile(
    r"(?:please )?(?:(?:advance|move|step|go|navigate) (?:[\w-]+ ){0,6}using |(?:keep )?(?:click(?:ing)?|press(?:ing)?|tap(?:ping)?|use) )"
    r"(?:the )?((next|previous) ([\w-]+(?: [\w-]+){0,3})) until (?:the )?(\3(?: [\w-]+){0,3}) "
    rf"(?:reads|shows|reaches|is) ({TIMECODE})[.!?]?")


def milliseconds(text):
    whole, _, fraction = text.replace(",", ".").partition(".")
    hours, minutes, seconds = map(int, whole.split(":"))
    return ((hours * 60 + minutes) * 60 + seconds) * 1000 + int(fraction.ljust(3, "0"))


def timed_position(window, button, field):
    """Only one visible pair, checked again after the click."""
    if not current_rows(window):
        return None
    controls = {}
    for i, row in window.rows.items():
        name = batch_name(str(row.get("label") or ""))
        if name not in (button, field):
            continue
        if row.get("id", i) != i or row.get("is_password"):
            return None
        # UIA can expose both the static caption and the Edit it names.
        if name == field and row.get("role") == "Text" and row.get("value") in (None, ""):
            continue
        if name in controls or not row.get("enabled"):
            return None
        if row.get("role") != ("Button" if name == button else "Edit"):
            return None
        controls[name] = i
    if len(controls) == 2:
        value = window.rows[controls[field]].get("value")
        if isinstance(value, str) and re.fullmatch(TIMECODE, value):
            return controls[button], controls[field], milliseconds(value)


def append_text(old, text):
    """Keep supplied spacing. Add a single separator only between words."""
    if old and text and not old[-1].isspace() and not text[0].isspace() and text[0] not in ",.;:!?":
        return old + " " + text
    return old + text


class EditTarget(NamedTuple):
    index: int
    role: str
    name: str
    old: int
    control: tuple
    unique: bool
    separator: str
    needs_separator: bool
    named: bool
    field_alias: bool

    @staticmethod
    def identity(i, row):
        # A UIA index belongs to one enumeration. Inserting a status line
        # can change it; scrolling a different edit into view can reuse it.
        if "element_index" not in row:
            return "row", i, row.get("label")
        code = row.get("automation_id")
        if isinstance(code, str) and code.strip():
            return "uia", code
        return "label", row.get("label")

    @staticmethod
    def siblings(window, peers):
        """UIA can number two identically named edits but has no durable
        index for either one. Require a one-to-one visible Win32 mapping.
        Remember the entire mapping so a rebuilt or renumbered form cannot
        make an old edit look new."""
        if len(peers) < 2 or getattr(window, "partial", False) or getattr(window, "old", False):
            return None
        import native
        boxes = {}
        for handle, kind, box in native.parts(window.at["window_id"]):
            if "EDIT" in kind:
                boxes.setdefault(box, []).append(handle)
        matched = []
        for j, row in peers:
            box = row.get("frame")
            if not box or box["w"] <= 0 or box["h"] <= 0 or row.get("is_password"):
                return None
            rect = box["x"], box["y"], box["x"] + box["w"], box["y"] + box["h"]
            handles = boxes.get(rect, ())
            if len(handles) != 1:
                return None
            matched.append((j, row["element_index"], handles[0]))
        if len({h for _, _, h in matched}) == len(peers):
            return tuple(sorted(matched))

    @classmethod
    def read(cls, window, i, row):
        role, control = row.get("role"), cls.identity(i, row)
        name = row.get("label")
        peers = [(j, r) for j, r in window.rows.items()
                 if r.get("role") == role and cls.identity(j, r) == control]
        unique = control[0] == "row" or len(peers) == 1
        if control[0] == "label" and role == "Edit" and not unique:
            group = cls.siblings(window, peers)
            if group:
                control, unique = ("siblings", group, i), True
        old = str(row.get("value") or "")
        # A retry has the same identity even if the first write filled an
        # empty field. Only the actual readback depends on the old ending.
        multiline = control[0] == "row" and role == "Edit" and hasattr(window, "lines") and window.lines(row)
        labels = Counter(batch_name(r["label"]) for r in window.rows.values()
                         if r.get("role") == role and r.get("label"))
        label = batch_name(name or "")
        return cls(i, role, name, hash(old), control, unique, "\n" if multiline else " ",
                   bool(old and not old[-1].isspace()), labels[label] == 1, label + " field" not in labels)

    def requested_name(self, limits):
        """'The Summary field' may describe Summary. A literal label wins."""
        if self.named:
            label = batch_name(self.name)
            if label in limits:
                return label
            if self.field_alias and label + " field" in limits:
                return label + " field"

    def content(self, text):
        """Fold just the separator this control would supply on append."""
        gap = "\r\n" if self.separator == "\n" and text.startswith("\r\n") else self.separator
        rest = text[len(gap):]
        if gap and text.startswith(gap) and rest and not rest[0].isspace() and rest[0] not in ",.;:!?":
            return rest
        return text

    def appended(self, got, text, typed):
        """Verify the original prefix as well as the new text. Appending can
        supply a separator on its own. Typing sends the exact characters."""
        if not text or not isinstance(got, str) or hash(got) == self.old or not got.endswith(text):
            return False
        prefix = got[:-len(text)]
        if hash(prefix) == self.old:
            return True
        if typed or text[0].isspace() or text[0] in ",.;:!?":
            return False
        gaps = (" ", "\r\n", "\n", "\r")          # what stands on lines goes on with a line of its own, see joint in pilot.py
        for gap in gaps:
            if prefix.endswith(gap):
                old = prefix[:-len(gap)]
                if old and not old[-1].isspace() and hash(old) == self.old:
                    return True
        return False

    def verified_row(self, window):
        if not self.unique:
            return None
        if self.control[0] == "row":
            row = window.rows.get(self.index)
            if not row or self.identity(self.index, row) != self.control:
                return None
        elif self.control[0] == "siblings":
            row = window.rows.get(self.index)
            if not row or self.read(window, self.index, row).control != self.control:
                return None
        else:
            matches = [r for j, r in window.rows.items()
                       if r.get("role") == self.role and self.identity(j, r) == self.control]
            if len(matches) != 1:
                return None
            row = matches[0]
        if not row.get("is_password") and row.get("role") == self.role and row.get("label") == self.name:
            return row


def batch_view(window, goal):
    """Keep the evidence shown to the planner, even if the app replaces it mid-reply."""
    if not window or not re.search(r"\d", goal) or not re.match(rf"{BATCH_START}[a-z]+ {BATCH_AMOUNT}", order(goal), re.I):
        return None
    here = batch_name(getattr(window, "title", "") or "")
    observed = set()
    for key, n, reported, origin in batch_reports(window, goal, False, include_conflicts=True):
        verb, unit, total, name = key
        # Finding, typing or explaining an instruction is not the instruction.
        if not re.match(rf"{BATCH_START}{operation(verb)}\s+", order(goal), re.I):
            continue
        if name and not re.search(r"(?<!\w)" + re.escape(batch_name(name)) + r"(?!\w)", here):
            continue
        observed.add((key, n, reported, origin))
    if any(n >= 0 for _, n, _, _ in observed):
        observed = {report for report in observed if report[1] >= 0}
    if observed or re.fullmatch(rf"{BATCH_START}(?:render(?:ing)?|review(?:ing)?|scan(?:ning)?|check(?:ing)?) "
                                rf"{BATCH_AMOUNT}[a-z]+[.!?]?", order(goal), re.I):
        return target(window), frozenset(observed)


class Additional(NamedTuple):
    """One fixed origin for 'another 3', even if the app redraws or loses the count."""
    request: str
    start: int
    capacity: int | None
    title: str = ""

    def matches(self, window):
        return not self.title or self.title == batch_name(getattr(window, "title", "") or "")

    @classmethod
    def read(cls, window, goal):
        match = re.fullmatch(rf"{BATCH_START}(render(?:ing)?|review(?:ing)?|scan(?:ning)?|check(?:ing)?) "
                             rf"(another |(?:the )?next )?({QUANTITY}) (more )?"
                             r"(layers?|frames?|pages?|rows?|files?|documents?)(?: in (.+?))?[.!?]?", batch_name(goal), re.I)
        if not match or not (match[2] or match[4]):
            return None
        action, _, number, _, units, name = match.groups()
        if name and QUOTED.fullmatch(name):
            name = name[1:-1].strip()
        amount = int(number.replace(",", ""))
        request = f"{action} {number} {units}"
        view = batch_view(window, request)
        if (not amount or not view or len(view[1]) != 1 or not current_rows(window)
                or name is not None and (not name or name != batch_name(getattr(window, "title", "") or ""))):
            return cls(request, -1, None, name or "")
        (_, start, capacity, _), = view[1]
        total = start + amount
        if start < 0 or total > 99999999 or capacity is not None and total > capacity:
            return cls(request, -1, capacity)
        return cls(f"{action} {total} {units}", start, capacity, name or "")

    def accepts(self, n, reported):
        return 0 <= self.start <= n and self.capacity == reported


def batch_blocked(view, additional=None, *, pressing=True):
    """A contradictory count or reached target never permits a queued press."""
    _, observed = view
    if additional and (additional.start < 0 or not observed):
        return "I couldn't verify the starting count and enough remaining items for that request."
    if len(observed) > 1:
        return "The window shows different counts. I couldn't verify the requested total."
    for (_, unit, total, _), n, reported, _ in observed:
        if n < 0:
            if not pressing or additional:
                return "The window shows an item number. I couldn't verify how many were finished."
            continue
        if additional:
            if not additional.accepts(n, reported):
                return "The starting count or the available total changed. I couldn't verify the extra items."
        elif reported is not None and reported != total:
            return f"The window reports a total of {reported}. I couldn't verify the requested {total}."
        if n > total or pressing and n == total:
            return f"The window shows {unit} {n} of {total}. I stopped before pressing again."


class Progress:
    def __init__(self, window, goal=""):
        self.last = scene(window)
        self.recent = deque((self.last,), RECENT)
        self.results = deque(maxlen=RECENT)
        self.awaiting, self.repairs, self.idle = False, 0, 0
        self.questioned = -2
        self.clock_fields = set()
        self.insertions, self.attempts = set(), Counter()
        self.native_labels, self.tab_identity = {}, {}
        self.requested_edits, self.field_edits = self.named_appends(goal), {}
        self.timecodes = {}
        self.limit, self.receipts = MOST, deque(maxlen=RECENT)
        self.counts, self.edits = {}, set()
        self.batch_target, self.initial_counts, self.last_credit = None, {}, None
        self.request, self.additional, self.bound_goal = None, None, None
        self.batch_reached, self.asked_on_click = False, False
        self.counter, self.launch_target = None, None
        self.shown_total = ""

    @staticmethod
    def before(window, step, goal, mode, additional=None, source=None):
        """Snapshot only the action's target. Never keep field contents here."""
        if step["do"] in ("set", "type"):
            i = step.get("id") if step["do"] == "set" else next((i for i, r in window.rows.items() if r.get("focused")), None)
            row = window.rows.get(i)
            if row and not row.get("is_password"):
                return target(window), step["do"], EditTarget.read(window, i, row)
        elif step["do"] == "click" and (mode or re.search(r"\d", goal)):
            if not mode and ":" in goal and (m := TIMED_CLICK.fullmatch(batch_name(goal))):
                button, direction, _, field, end = m.groups()
                before = timed_position(window, button, field)
                if before and before[0] == step.get("id"):
                    # This may renew patience, never the overall batch limit.
                    return target(window), "timecode", (button, field, milliseconds(end), direction, before)
            counts = dict(counted(window, goal, mode, additional, source))
            if counts or not mode and re.match(rf"{BATCH_START}[a-z]+ {BATCH_AMOUNT}", order(goal), re.I):
                return target(window), "click", counts

    def snapshot(self, window, step, goal, mode):
        if mode:
            return self.before(window, step, goal, mode)
        return self.before(window, step, goal, mode, self.additional, self.counter)

    def view(self, window, goal):
        """Pin the first count for this request before asking the planner."""
        if self.request != goal:
            self.request = goal
            self.additional = Additional.read(window, goal) if window and re.search(r"\d", goal) else None
            self.bound_goal, self.batch_target, self.initial_counts, self.last_credit = None, None, {}, None
            self.counter, self.batch_reached, self.asked_on_click = None, False, False
            self.launch_target = None
        if self.launch_target and target(window) != self.launch_target:
            return target(window), frozenset()
        if self.additional and not self.additional.matches(window):
            return target(window), frozenset()
        view = batch_view(window, self.additional.request if self.additional else goal)
        if view and not view[1] and self.batch_target is None and self.counter is None and current_rows(window):
            self.counter = pending_counter(window)
        if view and view[1] and self.bound_goal != goal:
            self.bound_goal, self.batch_target = goal, view[0]
            self.initial_counts = {key: n for key, n, _, _ in view[1]}
            if len(view[1]) == 1 and self.counter is None:
                self.counter = next(iter(view[1]))[3]
        if view and len(view[1]) == 1 and not self.blocked(view, pressing=False):
            (_, _, total, _), n, _, _ = next(iter(view[1]))
            self.batch_reached |= n == total
        if not view and (self.additional or self.bound_goal == goal):
            return target(window), frozenset()
        return view

    def can_open(self, window, app, prior, current):
        """Only a fresh, count-free launcher can hand a job to an app."""
        if (self.batch_target or self.launch_target or not current_rows(window)
                or not current or prior != current or prior[1]):
            return False
        if not self.additional:
            return True
        # A missing relative baseline cannot be reset in the same window.
        # Check for a count even if the title did not match the request.
        extra = self.additional
        visible = batch_view(window, extra.request)
        return bool(extra.title and not extra.matches(window) and batch_name(app) == extra.title
                    and visible and not visible[1])

    def opened(self, window, goal):
        # Bind the actual destination and discard any Ready label from
        # the launcher. An opening alone proves nothing about the count.
        self.launch_target, self.counter = target(window), None
        if not current_rows(window) or not self.launch_target:
            return False
        if self.additional:
            self.additional = Additional.read(window, goal)
            if not self.additional or self.additional.start < 0:
                return False
        return self.view(window, goal) is not None

    def blocked(self, view, *, pressing=True):
        if self.launch_target and view[0] != self.launch_target:
            return "I couldn't confirm the window that opened for this job."
        if self.initial_counts and (not view[1] or view[0] != self.batch_target):
            return "I couldn't check the latest count in the original window."
        if self.counter is not None and any(origin != self.counter for _, _, _, origin in view[1]):
            return "I couldn't verify the count in the original control."
        if pressing and self.batch_reached:
            return "The counter already reached the requested total. I stopped before pressing again."
        return batch_blocked(view, self.additional, pressing=pressing)

    def clicked(self, prior, approved=False):
        # A new click needs its own evidence before a retry. The counter
        # may appear for the first time on the next read.
        if not self.initial_counts:
            self.batch_target, _, self.initial_counts = prior
        self.last_credit = None
        self.asked_on_click = approved

    def incomplete_batch(self, window, goal, *, cold=False):
        """A short count can disprove completion. Only a verified advance
        on the last click can also invite the planner to continue."""
        self.shown_total = ""
        if self.launch_target and target(window) != self.launch_target:
            return False, "I couldn't verify the count in the window that opened for this job."
        if not self.batch_target and not cold:
            return None
        where = target(window)
        if self.batch_target and (where != self.batch_target or not current_rows(window)):
            if self.initial_counts or any(place == self.batch_target for place, _ in self.counts):
                return False, "I couldn't check the latest count in the original window."
            return None
        view = batch_view(window, self.additional.request if self.additional else goal)
        if self.additional and (not view or not self.additional.matches(window)):
            return False, "I couldn't verify the extra items."
        if view and not current_rows(window):
            return False, "I couldn't check the latest count in the original window."
        if not view or not view[1]:
            if self.launch_target or self.additional or self.initial_counts and (view or self.bound_goal == goal):
                return False, "I couldn't check the latest count in the original window."
            return None
        if reason := self.blocked(view, pressing=False):
            return False, reason
        (key, n, reported, _), = view[1]
        verb, unit, total, _ = key
        if n == total:
            self.shown_total = f"The window shows {unit} {n} of {total}."
            return None
        safe = not self.asked_on_click and self.last_credit == (key, n) and verb in ("rendered", "reviewed", "checked", "scanned")
        return safe, f"The window shows {unit} {n} of {total}. I couldn't verify the rest."

    def repeated_count(self, window, actions, goal):
        """An old number may have fallen out of recent scenes. A redraw
        within a checked batch must not restart the short patience clock."""
        if len(actions) != 1 or not self.counts:
            return False
        step, (where, action, before) = actions[0]
        if action != "click" or step.get("do") != action or where != target(window):
            return False
        repeated = False
        for key, n in counted(window, goal, False, self.additional, self.counter):
            if key not in before or n == before[key]:
                continue
            if n > self.counts.get((where, key), -1):
                return False
            repeated = True
        return repeated

    def extend(self, calls, window, actions, goal, mode):
        """After the usual allowance only a new, checked effect buys another
        short stretch. A changing chat next to the same two edits does not."""
        earned = False
        for step, (where, action, before) in actions:
            if where != target(window) or action != step.get("do"):
                continue
            if action == "click":
                # A finite counter earns time only beyond its verified high
                # point, even after a cycle longer than the scene history.
                receipt = None
                for key, n in counted(window, goal, mode, self.additional if not mode else None, self.counter if not mode else None):
                    high = max(self.counts.get((where, key), -1), before.get(key, -1))
                    # The initial value and a jump set a floor, even when no turn
                    # was earned. Recovering from a redraw is not new progress.
                    if not mode:
                        self.counts[where, key] = max(high, n)
                    if before.get(key) != n - 1 or not mode and n <= high or receipt is not None:
                        continue
                    if not mode:
                        self.last_credit = key, n
                    receipt = where, key, n
            else:
                if action == "set" and before.index != step.get("id"):
                    continue
                row = before.verified_row(window)
                if not row:
                    continue
                if action == "type" and not row.get("focused"):
                    continue
                got = str(row.get("value") or "")
                wanted = step.get("value", step.get("text"))
                if not isinstance(wanted, str) or hash(got) == before.old:
                    continue
                if action == "type" or step.get("add"):
                    # Ordinary typing may replace a selection in full. An
                    # append must also preserve what was there before.
                    if not before.appended(got, wanted, action == "type") and not (
                            action == "type" and got == wanted and self.insertion_policy(goal, step, (where, action, before))[0] is None):
                        continue
                    receipt = self.insertion(step, (where, action, before))
                elif got == wanted:
                    receipt = hash((where, before.role, before.control)), hash(wanted)
                else:
                    continue
            if not receipt:
                continue
            if mode:
                # Ongoing watches can legitimately repeat a completed batch.
                if receipt in self.receipts:
                    continue
            elif action != "click":
                # Retain one fingerprint per distinct effect for this run,
                # never the text, window contents, or a list of past scenes.
                effect = hash((where, receipt))
                if effect in self.edits:
                    continue
                self.edits.add(effect)
            self.receipts.append(receipt)
            self.limit = max(self.limit, calls + PATIENCE)
            earned = True
        return earned

    @staticmethod
    def insertion(step, prior):
        """Identify the edit, not the entire document that grows with it.
        Typing and appending the same text to the same field are one edit."""
        where, action, field = prior
        if action != step.get("do") or not (action == "type" or action == "set" and step.get("add")):
            return None
        text = step.get("text" if action == "type" else "value")
        if isinstance(text, str) and text and (action == "type" or step.get("id") == field.index):
            return hash((where, field.role, field.control)), hash(field.content(text))

    @staticmethod
    def destinations(request, text):
        """Explicit counts for one literal, before or after each named field."""
        verb = re.match(r"(?:please )?(?:append|add|insert|type|write|paste) ", request)
        if not verb or not text:
            return {}
        body = request[verb.end():]
        if quoted := QUOTED.match(body):
            if quoted[0][1:-1] != text:
                return {}
            body = body[quoted.end():]
        elif body.startswith(text + " "):
            body = body[len(text):]
        else:
            return {}
        limits = {}
        for phrase in re.split(r"(?:,? (?:and|then) |, )(?=(?:(?:once|twice) )?(?:to|into|in|on|at) )", body.strip()):
            part = re.fullmatch(r"(?:(once|twice) )?(?:to|into|in|on|at) (?:the )?(.+?)(?: (once|twice))?", phrase)
            if not part:
                return {}
            before, label, after = part.groups()
            if bool(before) == bool(after) or label in limits or re.match(r"(?:each|both|all|every|my|this|that) ", label):
                return {}
            limits[label] = 2 if (before or after) == "twice" else 1
        return limits

    @classmethod
    def named_appends(cls, goal):
        """An answer with no actions still owes the explicitly counted fields."""
        if not goal or "append" not in goal.casefold():
            return {}
        request = re.sub(r",? please$", "", batch_name(goal).rstrip(".!?"))
        verb = re.match(r"(?:please )?append ", request)
        if not verb:
            return {}
        body = request[verb.end():]
        if quoted := QUOTED.match(body):
            literal = quoted[0][1:-1]
        elif match := re.match(r"(.+?) (?:(?:once|twice) )?(?:to|into|in|on|at) ", body):
            literal = match[1]
        else:
            return {}
        return cls.destinations(request, literal)

    @classmethod
    def insertion_policy(cls, goal, step, prior):
        """None means no count. Zero means the specified field isn't this one."""
        request = re.sub(r",? please$", "", batch_name(goal).rstrip(".!?"))
        literal = prior[2].content(step["text" if prior[1] == "type" else "value"])
        if literal == " ".join(literal.split()) and (limits := cls.destinations(request, batch_name(literal))):
            limit = limits.get(prior[2].requested_name(limits), 0)
            return limit, limits if re.match(r"(?:please )?append ", request) else {}
        counts = QUOTED.sub("text", request)
        verb = re.search(r"\b(?:append|add|insert|type|write|paste)\b", counts)
        if re.search(r"\bonce$", counts) or (
                verb and re.search(r"(?<=\S )once (?:to|into|in|on|at)\b", counts[verb.end():])):
            return 1, {}
        return None, {}

    def verified_edits(self, window, earlier=None):
        """A planner can prove one field while skipping another. Match the
        full history of additions against each field's original prefix. Only
        the hashes and lengths of the additions survive dispatch."""
        checked = {target(window): window}
        if (len(self.field_edits) != len(self.requested_edits)
                or {name for name, _ in self.field_edits} != self.requested_edits.keys()):
            return False
        for (name, where), (field, writes) in self.field_edits.items():
            if len(writes) != self.requested_edits[name]:
                return False
            if where not in checked:
                if not earlier or not (page := earlier(where)):
                    return False
                checked[where] = page
            page = checked[where]
            if target(page) != where or getattr(page, "partial", False) or not (row := field.verified_row(page)):
                return False
            current = row.get("value")
            if not isinstance(current, str):
                return False
            for length, digest, separator in reversed(writes):
                if len(current) < length or hash(current[-length:]) != digest:
                    return False
                current = current[:-length]
                if separator and hash(current) != field.old and (line := re.search(r"(?:\r\n|\n|\r)\Z", current)):       # a line of its own, see joint in pilot.py
                    current = current[:line.start()]
                elif separator and current.endswith(separator):
                    current = current[:-len(separator)]
            if hash(current) != field.old:
                return False
        return True

    @staticmethod
    def field_labels(rows):
        # Only remember labels from screens this task already read, never values.
        return {hash((r.get("role"), batch_name(r["label"]))) for r in rows.values() if r.get("label")}

    def already_inserted(self, goal, step, prior, pending, observed=()):
        key = self.insertion(step, prior)
        if key is None or not re.search(r"\b(?:once|twice)\b", goal, re.I):
            return False
        limit, expected = self.insertion_policy(goal, step, prior)
        if limit is None:
            return False
        if limit == 0:
            return True
        field = prior[2]
        if expected:
            name = field.requested_name(expected)
            # One named destination has one budget, even across windows and tabs.
            # An exact label already seen elsewhere wins over a shorter alias.
            if name != batch_name(field.name) and hash((field.role, name)) in observed:
                return True
            if any(label == name and where != prior[0] for label, where in self.field_edits):
                return True
        # Reserve before dispatch. A selection, an intervening edit or a
        # missed readback must not grant a retry or earn progress.
        hwnd, pid, tab, url, app = prior[0]
        if url:
            # A temporarily unreadable tab strip cannot identify another
            # document. A non-specific request can still distinguish two tabs.
            location = hash((hwnd, pid, app, url, field.role, field.name, key[-1]))
            if self.tab_identity.setdefault(location, tab is not None) != (tab is not None):
                return True
        if field.control[0] != "row":
            # A provider can drop or gain AutomationId on refresh. A switch
            # to or from a label alone cannot identify a new destination.
            label = hash((prior[0], field.role, field.name, key[-1]))
            identity = field.control[:2] if field.control[0] == "siblings" else field.control[0]
            if self.native_labels.setdefault(label, identity) != identity:
                return True
        count = max(self.attempts[key], int(key in self.insertions),
                    sum(self.insertion(action, at) == key for action, at in pending))
        if count >= limit:
            return True
        if expected:
            self.requested_edits = expected
            original, writes = self.field_edits.setdefault((name, prior[0]), (field, []))
            if original.control != field.control or len(writes) >= limit:
                return True
            text = step["text" if prior[1] == "type" else "value"]
            gap = field.separator if field.needs_separator and prior[1] == "set" and not text[0].isspace() and text[0] not in ",.;:!?" else ""
            writes.append((len(text), hash(text), gap))
        self.attempts[key] = count + 1
        return False

    def repeated_insertions(self, window, actions):
        """Only verified edits enter this job's history. Keep hashes, not field text."""
        repeats = 0
        for step, prior in actions:
            key = self.insertion(step, prior)
            if key is None or prior[0] != target(window):
                continue
            row = prior[2].verified_row(window)
            if not row or prior[1] == "type" and not row.get("focused"):
                continue
            got = row.get("value")
            text = step["text" if prior[1] == "type" else "value"]
            if not prior[2].appended(got, text, prior[1] == "type"):
                continue
            if key in self.insertions:
                repeats += 1
            self.insertions.add(key)
        return repeats == len(actions)

    def checked_clock(self, window, actions):
        """Clock text is masked in scene(). Credit a verified navigation
        toward a named timecode or a single direct edit per native field."""
        if len(actions) != 1 or not window:
            return False
        step, (where, action, prior) = actions[0]
        if where != target(window):
            return False
        if action == "timecode":
            button, field, end, direction, before = prior
            after = timed_position(window, button, field)
            if step.get("do") != "click" or step.get("id") != before[0] or not after or after[:2] != before[:2]:
                return False
            sign = 1 if direction == "next" else -1
            gap = (end - after[2]) * sign
            key = where, button, field, end
            if not 0 <= gap < (end - before[2]) * sign or gap >= self.timecodes.get(key, float("inf")):
                return False
            self.timecodes[key] = gap
            self.awaiting = False
            return True
        if getattr(window, "url", "") or action != "set" or step.get("do") != "set" or step.get("add"):
            return False
        row = prior.verified_row(window)
        if (step.get("id") != prior.index or prior.role != "Edit" or not prior.name
                or not row or not row.get("enabled")):
            return False
        actual = row.get("value")
        if not isinstance(actual, str) or actual != step.get("value") or hash(actual) == prior.old or not CLOCK.search(actual):
            return False
        key = where, hash(prior.control)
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

    def update(self, window, acted, results, repairs, game=None, departed=None):
        """A late response can credit the preceding action once. A changed clock,
        two screens toggling back and forth, or more 'look' calls cannot."""
        now = scene(window)
        self.awaiting |= acted
        visible = now is not None and now != self.last and now not in self.recent
        returned = hash(tuple(map(clean, results))) if results else None
        new = self.awaiting and (visible or acted and returned is not None and returned not in self.results)
        if game:
            new = game.advance(window, acted, new) and self.awaiting
        elif departed is not None:
            # A moving source is not a receipt for an ignored edit elsewhere.
            new, self.awaiting = departed, False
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
        evidence = wait_evidence(window, game) if wait else None
        signal = waiting(window, game, evidence=evidence) if wait else None
        if wait and game and board_ready(window, game, evidence=evidence):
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
            if wait and game:
                evidence = wait_evidence(window, game)
                if board_ready(window, game, evidence=evidence):
                    return view
            if signal:
                if target(window) != where or waiting(window, game, evidence=evidence) != signal:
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
                 "When both squares are numbered buttons, give the source click and destination click together, then look. "
                 "For point, name only the square being pressed in each target, not the whole move. Include visible control labels exactly. "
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

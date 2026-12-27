"""Local evidence for one explicitly requested chess game. No input, storage or model calls."""
from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit

from .core import Rect, Row, Screen, flat

PLAY = re.compile(r"^(?:(?:please|can you|would you|could you|i want you to) )*(?:play(?: out)?|finish|win(?: or (?:draw|tie|resign))?|continue(?: playing)?|keep playing) "
                  r"(?:(?:a|the|this|my|our|current|full|whole|entire|new|game|match|of|on) )*(?:chess|lichess)\b")
MOVE = r"(?:move|turn) (?:number )?#?[\w-]+|(?:the |your |my )?(?:[\w-]+ ){1,3}moves?"
KEEP = re.compile(r"\b(?:don't|do not|never) stop (?:after|on|at) (?:" + MOVE + r")\b")
PLAN = re.compile(r"\b(?:think|look|plan|compare|consider|evaluate)(?: (?!(?:play|make|do|stop|only|until|then|after|and|but)\b)[\w-]+){0,6}? moves?\b(?: (?:each|every) turn)?")
ADVICE = re.compile(r"\b(?:castle|develop|promote|capture|move|trade|sacrifice|exchange) (?:[\w-]+ ){0,3}only on (?:" + MOVE + r")\b"
                    r"|\b(?:and |but |then |, )on (?:" + MOVE + r"),? (?=(?:castle|develop|promote|capture|move|trade|sacrifice|exchange|check)\b)")
GIVE_BACK = r"(?:leave (?:the )?(?:rest|remainder|game|match|remaining moves?)(?: of (?:the |this )?(?:game|match))? (?:for|to) me|(?:hand|give|pass|turn) (?:it|the game|control)(?: back| over)? to me|give (?:it|control) back|(?:i(?:['’]ll| will)|let me) take it from here)"
AFTER = re.compile(r"\b(?:chess|game|match|lichess)(?: for me)?[,.]? (?:and |then |and then )(?:please )?(?:stop|pause|hand control back)[.!]?$"
                   r"|\b(?:stop|pause|halt|quit|hand (?:it|control) back|" + GIVE_BACK + r") (?:when|once|after|at|on) (?:(?:the )?(?:match|game)(?: ends| is over|'s over)?|it(?: ends| is over|'s over)|checkmate|stalemate|we win or lose)(?=$|[.!?](?! (?:or|sooner|earlier|instead|if|unless|before|except|otherwise|but)\b)|,? (?:and|but|then)\b(?! [^.!?;]*\b(?:or|sooner|earlier|instead|if|unless|before|except|otherwise|when|once)\b))")
OPENING_ADVICE = re.compile(r"\b((?:plan|strategy)|(?:use|using|try|choose|employ|prefer|go with|opt for)(?: (?!(?:and|then|but|just|only|chess|computer|against|finish|stop|pause|final|moves?|turns?)\b)[\w'’-]+){1,6}) for (?:the |your |my )?opening\b")
# A mate-in-N challenge can omit the word "moves". Check it before
# removing a request to continue until checkmate.
MATE_COUNT = r"(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred)\b"
MATE_IN = re.compile(r"\b(?:check)?mate[ -]in[ -]" + MATE_COUNT)
MATE_ADVICE = re.compile(r"\b(?:look(?: out)? for|watch(?: out)? for|avoid|prevent|defend against|check for|seek|consider|spot|notice|recognize|ignore)(?: (?:a|the|any|possible|their|an? opponent['’]s|your opponent['’]s)){0,3} (?:check)?mate[ -]in[ -]" + MATE_COUNT + r"(?: moves?\b)?(?: (?:each|every) turn)?")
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
# Only erase a condition attached to a specific tactical action.
# The same words attached to "play" or "stop" must limit the task.
TACTIC_CONDITION = re.compile(
    r"\b((?:castle|trade|capture|exchange|sacrifice|defend|protect|(?:keep|move|take|use|choose) (?:(?:the|a|my|your|our|their) )?(?:(?:white|black) )?(?:king|queen|rook|bishop|knight|pawns?|[a-h][1-8])\b|(?:use|choose|try|prefer|go with|opt for) (?:the )?(?:sicilian|london|french|spanish|italian|caro-kann|ruy lopez|(?:king|queen)['’]s (?:gambit|indian|pawn)|gambit)\b|move (?:your |my |our |the )?(?:pieces|a piece) (?:towards?|to|into|away from|out of) (?:the )?(?:cent(?:er|re)|kingside|queenside|[a-h][1-8])\b)"
    r"(?: (?!(?:and|or|but|then|play|finish|continue|stop|halt|quit|end|control|over|only|until|till|unless)\b)[\w'’-]+){0,5}?)"
    r" (?:only (?:if|while)|unless|until|till|as long as|provided that) "
    r"(?=(?:white|black|(?:your|the|my|their|our) (?:king|queen|rook|bishop|knight|pawns?|opponent)"
    r"|(?:it |that )(?:is |looks |seems )?(?:safe|legal|sound)"
    r"|(?:you|we|i) (?:can |could |may )?(?:castle|trade|develop|defend|attack|promote|capture|exchange|sacrifice))\b)", re.I)
CONDITION = re.compile(
    r"\b(?:as long as(?! it takes\b)|unless"
    r"|while (?:(?:i(?:'m| am)|we(?:'re| are)|you(?:'re| are)) )?(?:away|gone|out|busy|offline)"
    r"|(?:stop|pause|quit|halt|hand (?:it|control) back) (?:if|unless|before|as soon as)|only (?:while|if)"
    r"|(?:but|and|then) only (?:(?:keep )?playing |play |continue )?(?:while|if)|provided (?:that|you)"
    r"|(?:don['’]t|do not|never|not to|without) (?:finish(?:ing)?|complet(?:e|ing)|keep (?:on )?playing"
    r"|(?:play|continue|go)(?: all the way)? (?:through|until|till|to|past|beyond)))\b", re.I)
WHOLE = re.compile(r"\b(?:(?:to|until|till|through) " + GAME_END + r"|(?:until|till) " + OWNER_STOP + ")")
EXECUTE = re.compile(r"\b(?:and|then) (?:play|make|do) (?:it|that|those|them)\b(?! safe\b)")
OPENING_GOAL = re.compile(r"\b(?:try|aim) to (?:get to|reach) the end of (?:the |this )?opening\b")
REPLAY = r"(?:play|start) (?:again|a rematch|another (?:chess )?(?:game|match))"
NO_REPLAY = re.compile(r"(?:don't|do not|never) " + REPLAY)
# "A turn" is per reply only in a direct game order with a recurring
# trigger. Keep the whole request intact if another condition is attached.
TURN_TRIGGER = r"(?:whenever|(?:each|every) time) (?:(?:the|my|your|our) opponent moves|it(?:'s| is) (?:my|your|our) turn)"
TURN_ACTION = r"(?:take a turn|make a move)"
RECURRING_TURN = re.compile(
    rf"(?P<game>{PLAY.pattern}(?: game| match)?(?: for me| as white| as black)?)"
    r"(?:[.!?,;:] (?:and )?| and )(?:please )?"
    rf"(?:{TURN_ACTION} {TURN_TRIGGER}|{TURN_TRIGGER},? {TURN_ACTION})"
    rf"(?P<end> (?:until|till) (?:{OWNER_STOP}|{GAME_END}))?")
LIMIT = re.compile(r"\b(?:stop|pause|quit|halt|end|until|till|through|up to|moves?|turns?|seconds?|minutes?|hours?|puzzles?|lessons?|"
                   r"explain|teach|" + REPLAY + r"|hand (?:control|it) back|i(?:'ll| will) (?:then )?(?:play|finish|continue|take over)(?! (?:the )?next (?:chess )?(?:game|match)\b)|opening only)\b"
                   r"|\b(?:only|just) (?:once|twice|the first " + MATE_COUNT + r")\b"
                   r"|\bwait(?=$|[.,;!?])|\bto (?:the )?(?:start|middle|beginning) of\b")
STYLE = r"(?:aggressively|defensively|carefully|solidly|quickly|slowly|safely|conservatively|boldly|passively|recklessly)"
OPENING_STYLE = re.compile(r"\b(?:and|but) play (?:the |your )?opening " + STYLE + r"\b(?! (?:just|only)\b)")
PART = re.compile(r"\b" + GIVE_BACK + r"\b|\b(?:(?:until|till|through|for|play|do|finish|just|only) (?:just |only )?(?:an? |the |this |my )?(?:opening|first (?:part|half|phase))|take over|finish the rest|play the rest|let me (?:play(?! (?:the )?next (?:chess )?(?:game|match)\b)|continue|finish)|(?:final|last) (?:chess )?(?:move|turn))\b|(?:^|[.,;!?]\s*)(?:please )?(?:stop|pause|halt|quit)\b")


RESTRICT_MOVES = re.compile(r"\b(?:(?:don['’]t|do not|never|not to) (?:make (?:a |any )?moves?|move|play|continue)|(?:avoid|stop) (?:making moves|playing|moving)) (?:unless|until|till|if|when|while|before)\b")
WANTS_WIN = re.compile(r"(?:^(?:(?:please|(?:can|could|would|will) you|i want you to) )*win\b(?! or lose\b)|\b(?:until|till) (?:you |i |we )?(?:win|(?:have )?won)\b(?! or )|\b(?:and|then) (?:play to )?(?:either )?win\b(?! or lose\b)|\b(?:win or (?:draw|tie)|(?:draw|tie) or win)\b)", re.I)
SIDE = re.compile(r"(?:^playing as (?=(?:white|black),? (?:please )?(?:play|finish|continue|win)\b)|\b(?:you(?:['’]re| are| play)(?: playing)?(?: as)?|(?:chess|lichess|game|match|play|win|resign|tie|draw(?: by (?:stalemate|repetition|agreement|insufficient material))?)(?: for me)?(?: playing)? as) )(white|black)\b", re.I)
SPEAKER = re.compile(r"(?:\bi(?:['’]m| am| play)(?: playing)?(?: as)?|(?:^|[,;] )playing as) (white|black)\b", re.I)
# Only an affirmative choice about this game can relax a requested win.
# Limit the lead-in to the game, side and opponent. A description of
# what the opponent was trained to do is not our objective.
OPPONENT = (r"(?:against|versus|vs\.?)(?: (?!(?:to|and|but|then|for|until|till|as|if|or|unless|only|no|"
            r"by|through|via|instead|except|before|after|rather|avoid|stop|"
            r"don['’]t|not|never|without|who|that|trained|programmed|trying|wants?)\b)[\w'’-]+){1,5}")
OPPONENT_AIM = re.compile(rf"\b{OPPONENT} (?:(?:who|that) )?(?:(?:is|was) )?(?:trained|programmed|trying|wants?) "
                          r"to (?:play to )?(?:win or (?:draw|tie)|(?:draw|tie) or win)\b")
OUTCOME_LEAD = (
    r"^(?:(?:please|now|can you|could you|would you|will you|i want you to) )*"
    r"(?:(?:play(?: out)?|finish|continue(?: playing)?|keep playing) "
    r"(?:(?:a|the|my|this|our|whole|full|entire|online|current|new|game|match|of|on|chess|lichess) ){0,9}"
    r"(?:(?:for me|with me|(?:playing )?as (?:white|black)) ){0,2}"
    rf"(?:{OPPONENT} )?"
    r"(?:(?:for me|with me|(?:playing )?as (?:white|black)) ){0,2}"
    r"(?:(?:and (?:then )?|then )(?:play to )?|(?:until|till) (?:we |you |i )?|to ))?(?:either )?"
)
JOIN = r"(?:[.!?;,] (?:(?:and then|then|and|but) )?| (?:and then|then|and|but) )"
RECAP = r"(?:explain|show me|describe) (?:the |your |our )?(?:best|winning|last|final) moves?"
OPEN_WITH = re.compile(r"(?:open|start|begin)(?: the game)? with (?:[kqrbn]?[a-h][1-8]|[a-h][1-8][- ]?[a-h][1-8])")
COACHING = re.compile(r"\b(?:as (?:a |my |our )?(?:chess )?(?:coach|teacher|tutor)|coach (?:me|us))\b")
NO_COACHING = re.compile(r"(?:don't|do not|never) coach (?:me|us)")
CHESS = re.compile(r"\b(?:li)?chess\b", re.I)
SUGGEST = re.compile(rf"(?:^|{JOIN})(?:please )?(?:(?:show|tell|give) me|(?:suggest|recommend|propose)(?: to me)?|what(?:'s| is)) "
                     r"(?:(?:the|your|our) )?best (?:chess )?move(?=$|[.!?,;]| (?:but|and|now|before|first)\b)")
PERMISSION = r"(?:permission|approval|confirmation|consent|go[- ]ahead|okay|ok)"
APPROVAL = re.compile(
    r"\b(?:ask(?:ing)? (?:me|first|before|(?:on )?(?:each|every) (?:turn|move))|(?:check|confirm|clear it) with me|wait for me"
    r"|(?:let me|allow me to|i(?:'d like to| (?:must|want to|need to|have to|would like to))) "
    r"(?:approve|confirm|authori[sz]e|sign off on) (?:before )?(?:(?:a|each|every|all|any) (?:of )?)?"
    r"(?:(?:your|our|the|this) )?(?:(?:next|first|proposed) )?(?:chess )?(?:moves?|turns?)"
    r"|(?:moves?|moving|play(?:ing)?) (?:only )?(?:when|once|after|if|unless|until) i say so"
    rf"|(?:ask(?:ing)? for|wait for|without|my) {PERMISSION}|without asking|without me (?:approving|confirming|authori[sz]ing|signing off)"
    r"|(?:once|until|when|before|after|if|unless) i(?:'ve| have)? "
    r"(?:approved?|confirm(?:ed)?|authori[sz]ed?|sign(?:ed)? off|agree|give (?:you )?(?:permission|the go[- ]ahead)|say [\"'“‘]?(?:yes|go|ok|okay)))\b")
# After a suggestion, even a short “play it now” can trigger the media controls.
# Match the whole reply so a named song or a specified chess move stays a new request.
ADVICE_REPLY = re.compile(
    r"(?:(?:yes|yeah|ok|okay|sure|please|now|go ahead(?: and)?|(?:can|could|would) you) )*"
    r"(?:ok|okay|i approve|play|(?:play|make|do) (?:it|that|this|(?:the|that|this|your) (?:chess )?move))"
    r"(?: (?:please|now|right now|for me|again|thanks))*")
NO_PLAY = re.compile(r"\b(?:don't|do not|never|not to) (?:(?:want|need) you to )?(?:play|start|finish|continue|keep playing)"
                     r"(?=$|[.,;!?]| (?:(?:a|the|this|my|our|full|whole|entire|game|match|of|chess) )*(?:chess|lichess|game|match|playing|it|that|yet|now)\b)")
PLAY_STYLE = re.compile(r"(?:don't|do not|never|try not to) play (?:(?:the|this|our|your) )?(?:(?:game|match|chess) )?(?:too |so |very |that )?" + STYLE)
# Reduce only two terminal outcomes with the same subject. "While I'm away
# or until we win" and "until we win or until I return" retain their limits.
PAIRED_END = re.compile(r"\b((?:until|till) (i|we|you) (?:win|lose|draw)),? or (?:until|till) \2 (win|lose|draw)\b")
# Only a tie-break between two terminal outcomes is redundant. A second
# instruction to hand back the game earlier must remain a stopping condition.
RESULT_ORDER = re.compile(r"\b((?:until|till|when|once|after) (?:i|we|you) (?:win|lose|draw) or (?:win|lose|draw)),? whichever (?:comes |happens |is )?(?:first|earlier|sooner)$")
ON_RETURN = (r"(?:(?:when|once|as soon as) (?:(?:i|we) (?:return|(?:get|come) back)|(?:i'm|i am|we're|we are) back)"
             r"|(?:on|upon) (?:my|our) return)")
DETAIL = r"(?:who (?:has )?won|(?:the )?(?:final )?(?:result|winner|score))"
# Take a compound object (“who won and the score”) with its own timing.
# A second verb begins another clause, as does any condition on play.
REPORT = rf"(?:(?:tell me|show me|let me know|report) {DETAIL}(?:,? and {DETAIL})?|who (?:has )?won)"
# These instructions recur during play. Match the entire clause, including
# internal commas and "and", before splitting out any post-game recap.
EACH = r"(?:on )?(?:each|every) turn"
SHOW_AND_PLAY = r"show me (?:the|your) best move and play it"
PLAY_HINT = (rf"(?:{EACH},? {SHOW_AND_PLAY}|{SHOW_AND_PLAY} {EACH}"
             r"|(?:don't|do not) (?:only|just) (?:recommend (?:the|your) best move|make moves)"
             r"|make your moves once you(?:'ve| have) checked for threats)")
CLAUSE = re.compile(rf"(?P<join>^|{JOIN})(?:(?:please )?(?P<hint>{PLAY_HINT})|(?:please )?(?:(?P<report>{REPORT})|(?P<recap>{RECAP}))"
                    rf"(?: now|,? (?P<later>{ON_RETURN}))?|(?P<other>.*?))(?=$|{JOIN})")
TACTIC_TIMING = re.compile(r"\b(castle|(?:develop|move|trade|exchange|sacrifice|advance|push|promote|capture) (?:(?:the|my|your|our|their|a) )?(?:white |black )?(?:pieces?|knights?|bishops?|pawns?|queens?|rooks?|king)) (?:earlier|sooner) (?:if|when|once)\b")
EARLIER = re.compile(r"\b(?:before then|(?:earlier|sooner) (?:if|when|once|than)|or (?:after|before|by|if|when|once|as soon as|whenever|until|till)"
                     r"|(?:when|once|before|by the time|as soon as|if|or) (?:(?:i|we) (?:return|(?:get|come) back)|(?:i(?:'m| am)|we(?:'re| are)) back)"
                     r"|(?:by|on|upon|before) (?:my|our) return)\b")
# Only the play directive sets the game horizon. A report can ask about
# outcomes, and reports and analysis can have their own timing. Recognize
# complete objects only. A separate command or unknown 'or' stays intact.
TIME_REFERENCE = (
    r"(?:\d{1,2}(?::\d{2})?(?: ?[ap]\.?m\.?)?|"
    r"(?:(?!(?:and|then|but|or|stop|pause|quit|halt|play|finish|moves?|turns?|until|till|through|unless|while|if|"
    r"at|by|past|within|before|after|no|not|never)\b)[\w'’-]+ ){0,4}"
    r"(?:(?:allotted|remaining|available|agreed|appointed|specified|closing|opening|quitting) time|time (?:limit|remaining)|"
    r"seconds?|minutes?|hours?|days?|weeks?|months?|deadline|cut[- ]?off|bedtime|curfew|noon|midnight|sunset|sunrise|dusk|dawn|"
    r"morning|evening|afternoon|night|break|alarm|meeting|call|appointment|lunch|lunchtime|dinner))")
REPORT_VERB = r"(?:report|tell me|show me|let me know)"
DETAIL_END = r"(?![.,;!?]? or\b)(?=$|[.,;!?]| (?:and|but|then)\b)"
DETAIL_TIME = rf" (?:at|by|within|before|after|no later than) {TIME_REFERENCE}"
# Only a clock attached to the play order is a setting. Never discard a
# separate "finish at ...", an incomplete increment or a second condition.
PLAY_CLOCK = re.compile(
    rf"(?P<game>{PLAY.pattern}(?: game| match)?(?: for me| as white| as black)?) at "
    r"(?:\d{1,3}\s*[+|]\s*\d{1,3}(?: time controls?)?|"
    rf"(?:a |the )?{MATE_COUNT}[ -]minutes? time controls?)"
    rf"(?={DETAIL_END}| (?:until|till|as|against|on|with|for)\b)")
RESULT_REASON = r"(?:(?:by|on|in|with) )?(?:checkmate|stalemate|time|timeout|resignation|repetition|agreement|insufficient material)"
RESULT_QUESTION = re.compile(
    rf"\b{REPORT_VERB} (?:whether|if|how) (?:(?:you|i|we|they|it|the game) )?"
    rf"(?:win|won|lose|lost|draw|drew|end|ended)(?: {RESULT_REASON})?"
    rf"(?: or (?:win|lose|draw|{RESULT_REASON}))*(?P<when>{DETAIL_TIME})?{DETAIL_END}", re.I)
FOLLOWUP = re.compile(
    rf"(?P<join>^|{JOIN})(?:please )?(?P<declined>(?:do not|don't|never) )?"
    rf"(?:(?P<report>{REPORT})"
    r"|(?P<analysis>(?:analy[sz]e|review|evaluate) (?:the |this |our )?(?:position|board|game|match)))"
    rf"(?:(?P<when>{DETAIL_TIME})| now|,? {ON_RETURN})?{DETAIL_END}", re.I)


def _play_terms(text: str) -> tuple[str, frozenset[str]]:
    """Separate timing from play without claiming a scheduled follow-up.
    The supported on-return clauses stay intact for the report parser."""
    unscheduled = set()

    def keep_detail(m: re.Match) -> str:
        if m["declined"]:
            return ""
        if not m["when"]:
            return m[0]
        unscheduled.add("report" if m["report"] else "analysis")
        return m["join"] + (m["report"] or m["analysis"])

    text = PLAY_CLOCK.sub(r"\g<game>", text)
    text = RESULT_QUESTION.sub(r"report the result\g<when>", text)
    return FOLLOWUP.sub(keep_detail, text), frozenset(unscheduled)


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
RESULT_SIDE = r"(?: (?:for me|with me|(?:playing )?as (?:white|black))){0,2}"
RESULT_TAIL = r"(?: (?:a |this |the |my |our )?(?:(?:chess |lichess )?(?:game|match)|chess|lichess))?" + RESULT_SIDE
WIN_GOAL = re.compile(OUTCOME_LEAD + r"win\b(?! or lose\b)", re.I)
DRAW_REASON = r"(?:stalemate|repetition|agreement|insufficient material)"
DRAW_LIMIT = rf"(?: (?:only )?(?:by|through|via) ({DRAW_REASON}))?"
WIN_OR_DRAW = re.compile(OUTCOME_LEAD + rf"(?:win or (?:(?:accept|take|settle for) )?(?:a )?(?:draw|tie){DRAW_LIMIT}|(?:draw|tie) or win)"
                         + RESULT_TAIL + rf"(?: {OPPONENT}{RESULT_SIDE}{DRAW_LIMIT})?$", re.I)
RESIGN_ALLOWED = re.compile(OUTCOME_LEAD + r"win or resign" + RESULT_TAIL + "$", re.I)
DRAW_ALLOWED = re.compile(r"(?:^|[.!?;] )(?:either )?(?:a )?(?:win or (?:a )?(?:draw|tie)|(?:draw|tie) or (?:a )?win) (?:is|are) (?:fine|okay|ok|acceptable)(?: (?:with|for) (?:me|us))?[.!]?$", re.I)
DRAW = re.compile(r"^(?:stalemate|game drawn|draw by .+|½[-–]½|1/2[-–]1/2)$")
OPPOSING = re.compile(r"\b(?:against|versus|vs\.?|(?:play|playing|chess|lichess|game|match|as white|as black) with) (?:me|us)\b", re.I)
WON = re.compile(r"^(?:you (?:have )?(?:won|win)|(?:your )?opponent (?:has )?(?:lost|loses|resigned|resigns|timed out))\b")

# Only bind preferences and alternatives that belong to the finish itself.
# "Then recap if possible" cannot turn a required checkmate into a preference.
END_OPTION = r"if (?:(?:at all )?possible|(?:you|we) (?:can|get the chance))"
END_PREFIX = rf"(?:{END_OPTION}|try to|aim to|preferably|ideally),? (?:please )?"
END_ACTION = r"(?:until|till|stop (?:at|on)|end (?:at|in|with)|win by)"
END_CHOICE = rf"(?:a )?(?:checkmate|(?:draw by )?{DRAW_REASON})"
END_LINK = r"(?:or|(?:or,? )?(?:otherwise|if not|failing that))"
END_TAIL = r"(?:$|[.,;:!?]| (?:and|then|but|please|for me|as|against|with|on|in)\b)"
# A comma before an unrecognized "or" still leaves a possible early stop.
END_BOUNDARY = re.compile(END_TAIL)
UNKNOWN_ALTERNATIVE = re.compile(r"[.,;:!?]? or\b")
# A bare comma may introduce an exclusion. Accept through the last "or",
# or the entire list when it closes with "whichever comes first".
END_FIRST = r"whichever (?:comes |happens |is )?(?:first|earlier|sooner)"
END_MARKER = r" (?:only|will do)"
END_AFTER = rf"(?={END_TAIL}|{END_MARKER}\b| (?:{END_OPTION}|{END_FIRST}|{END_LINK})\b)"
END_ITEM = re.compile(rf"(?:{END_MARKER})?(?:(?P<either>,? or )|, )(?:(?P<verb>{END_ACTION}) )?{END_CHOICE}{END_AFTER}")
END_ORDER = re.compile(rf",? {END_FIRST}(?={END_TAIL})")
END_CLOSE = re.compile(rf"{END_MARKER}(?={END_TAIL}| (?:{END_OPTION}|{END_LINK})\b)")
UNMATCHED_ORDER = re.compile(rf"\b{END_FIRST}\b")
END_CLAUSE = re.compile(rf"\b(?P<before>{END_PREFIX})?(?P<action>{END_ACTION}) "
                        rf"(?=(?:a )?(?:checkmate|stalemate|draw by )){END_CHOICE}\b")
END_SUFFIX = re.compile(rf",? {END_OPTION}(?:,? (?:please|for me))?(?={END_TAIL}| {END_LINK}\b)")
END_FALLBACK = re.compile(rf"[,.;:]? {END_LINK},? (?:please )?(?P<before>{END_PREFIX})?(?:{END_ACTION} )?"
                          rf"{END_CHOICE}{END_AFTER}")
END_MENTION = re.compile(
    r"\b(?:if|when|whether|unless|in case|how|why) (?:(?:you|we|i|they|it|the (?:game|match)) )?"
    r"(?:(?:can|could|did|do|should|might|happen to|manage to|eventually|actually|ever|also) )*$")


def _end_list(text: str, part: re.Match) -> tuple[int, bool]:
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


def _endings(line: str) -> tuple[str, list[tuple[str, ...]], bool]:
    """Remove only complete finish clauses. Each independent requirement
    accepts its connected alternatives through the last mandatory choice."""
    remaining, groups = [], []
    unknown = False
    cursor = 0
    while clause := END_CLAUSE.search(line, cursor):
        remaining.append(line[cursor:clause.start()])
        # A report about a possible finish doesn't narrow the permitted results.
        mention = clause["action"].startswith(("end ", "win ")) and END_MENTION.search(remaining[-1])
        choices, required = [], 0
        part = clause
        while part:
            end, new_verb = _end_list(line, part)
            choices.extend(re.findall(rf"checkmate|{DRAW_REASON}", line[part.start():end]))
            option = END_SUFFIX.match(line, end)
            if not option and (not part["before"] or new_verb):
                required = len(choices)
            cursor = option.end() if option else end
            part = END_FALLBACK.match(line, cursor)
        if UNKNOWN_ALTERNATIVE.match(line, cursor):
            unknown = True
        if not END_BOUNDARY.match(line, cursor):
            remaining.append(line[clause.start():cursor])  # unknown limit
        elif required and not mention and (clause["action"] != "win by" or WIN_GOAL.match(line) or WANTS_WIN.search(line)):
            groups.append(tuple(dict.fromkeys(choices[:required])))
    remaining.append(line[cursor:])
    return " ".join(remaining), groups, unknown


@dataclass(frozen=True)
class Request:
    play: str
    now: frozenset[str]
    later: frozenset[str]
    unscheduled: frozenset[str]

    def wants(self, detail: str) -> bool:
        return detail in self.now or detail in self.later

    def required_end(self) -> list[tuple[str, ...]]:
        # Preserve other stopping points such as "hand control back after
        # stalemate", without turning "try to checkmate" into a requirement.
        remaining, groups, _ = _endings(self.play)
        for rule in (WHOLE, AFTER):
            for clause in rule.finditer(remaining):
                last = clause[0].rsplit(" ", 1)[-1]
                if last in ("checkmate", "stalemate") and not remaining[:clause.start()].endswith(("try ", "aim ")):
                    groups.append((last,))
        return groups

    def missing(self, result: str) -> bool:
        return (self.wants("score") and result not in SCORES
                or (self.wants("winner") or self.wants("result")) and not _shows_outcome(result))


def analyze(goal: str) -> Request:
    """Keep the command and every possible limit intact. Only complete, independent
    modifiers may be set aside, in any order. Never split an 'or' alternative."""
    line, unscheduled = _play_terms(flat(goal).casefold().replace("’", "'").rstrip(".!?;"))
    keep = []
    recap = []
    now, later = set(), set()
    for m in CLAUSE.finditer(line):
        if m["hint"] and m["join"]:
            continue
        if m["report"]:
            parts = later if m["later"] else now
            parts.update("winner" if word == "won" else word for word in re.findall(r"\b(?:won|winner|result|score)\b", m["report"]))
        elif m["recap"]:
            recap.append(m)
        elif not m["join"]:
            keep.append(m[0])
        else:
            clause = m["other"].removeprefix("please ")
            if (NO_COACHING.fullmatch(clause) or PLAY_STYLE.fullmatch(clause) or NO_REPLAY.fullmatch(clause)
                    or clause in ("be careful", "keep the king safe", "keep your king safe")):
                continue
            # A new opening preference stands alone. “Then start with e4”
            # puts the requested explanation before play.
            if OPEN_WITH.fullmatch(clause) and not (recap and m["join"].endswith("then ")):
                continue
            # A recap belongs at the end. If an action follows ("then play it"),
            # keep the move in the command so it still limits the request.
            keep.extend(move[0] for move in recap)
            recap.clear()
            if not DRAW_ALLOWED.fullmatch(clause) and (WIN_GOAL.match(clause) or WIN_OR_DRAW.fullmatch(clause)):
                # "Play chess. Win or draw." has the same objective as "play chess and win or draw".
                keep.extend((" and ", clause))
            else:
                keep.append(m[0])
    for move in recap:
        (later if move["later"] else now).add("recap")
    play = PAIRED_END.sub(r"\1 or \3", "".join(keep))
    return Request(RESULT_ORDER.sub(r"\1", play), frozenset(now), frozenset(later), unscheduled)


def win_shown(goal: str, result: str) -> bool:
    request = analyze(goal)
    if (ending := request.required_end()) and not _shows_end(result, ending):
        return False
    return not request.missing(result) and _objective_met(request.play, result)


def _objective_met(goal: str, result: str, *, side: str | None = None) -> bool:
    """A fresh result can prove the match ended without proving we won."""
    choice = flat(goal.replace(",", " "))
    draw = WIN_OR_DRAW.match(choice)
    may_resign = RESIGN_ALLOWED.match(choice)
    if may_resign and result in ("you resigned", "you have resigned", "you resign"):
        return True
    if WON.match(result):
        return True
    if draw or DRAW_ALLOWED.search(goal):
        if DRAW.fullmatch(result):
            # A reason may precede or follow the opponent. Neither can be dropped.
            return not draw or all(not reason or result == "draw by " + reason or result == reason == "stalemate"
                                   for reason in draw.groups())
    elif not may_resign and not WIN_GOAL.match(choice) and not WANTS_WIN.search(OPPONENT_AIM.sub("", goal)):
        return True
    side = _side(goal) or side
    if not side:
        return False
    if may_resign and re.match(side + r" (?:has )?resign(?:ed|s)\b", result):
        return True
    other = "white" if side == "black" else "black"
    return (result == ("1-0" if side == "white" else "0-1")
            or bool(re.match(side + r" (?:has )?(?:won|wins?)\b", result))
            or bool(re.match(other + r" (?:has )?(?:lost|loses|resigned|resigns|timed out)\b", result)))


def _side(goal: str) -> str | None:
    """Use the same explicit side assignment for turns and the final score."""
    goal = re.sub(r"\b(?:when (?:the |this )?(?:chess )?(?:game|match) (?:starts|begins) again|next time|(?:in |for |on |during |when )?(?:the |a |our )?(?:rematch|next (?:chess )?(?:game|match)))\b[^.!?;]*", " ", goal)
    opponent = OPPOSING.search(goal)
    # Discard a choice of sides without erasing a separate assignment.
    goal = re.sub(r"\b(?:if|whether|unless|when(?! (?:the |this )?(?:chess )?(?:game|match) (?:starts|begins)\b)|whenever|suppose|assuming|in case) [^,.;!?]*", " ", goal)
    goal = re.sub(r"\b(?:white|black) or (?:as )?(?:white|black)\b", " ", goal)
    sides = set(SIDE.findall(goal))
    if not opponent:
        sides.update(SPEAKER.findall(goal))
    return sides.pop() if len(sides) == 1 else None


def best_move_requested(goal: str) -> bool:
    return analyze(goal).wants("recap")


def requires_approval(goal: str, screen: Screen | None = None) -> bool:
    """A request to ask first applies even outside whole-game mode."""
    line = flat(goal).casefold().replace("’", "'")
    if not APPROVAL.search(line) or not re.search(r"\b(?:play(?:ing)?|moves?|moving|(?:each|every) turn|continue|finish|win|start(?:ing)?)\b", line):
        return False
    # Only the direct affirmative request can waive a chess-specific pause.
    # Never strip "without asking" from a prohibition or a later limit.
    play = PLAY.match(line)
    if play and re.fullmatch(r"(?: for me)?,? without asking(?: me)?(?: first)?[.!?]*", line[play.end():]):
        return False
    if CHESS.search(line):
        return True
    # The app can be frontmost during an unrelated request such as playing music.
    return bool(screen and re.search(r"\b(?:moves?|pieces?|turns?|board|game|match|play (?:it|that)|play(?:ing)?(?=$|[.!?,;]))\b", line)
                and CHESS.search(f"{screen.title} {screen.host} {screen.app}"))


def wants_suggestion(goal: str) -> bool:
    """The owner explicitly wants a candidate now, not a post-game recap."""
    return bool(SUGGEST.search(flat(goal).casefold().replace("’", "'")))


def proposed_move(reply: str) -> str:
    """Read the whole reply, rejecting extra steps, duplicate fields and prose."""
    if not isinstance(reply, str) or len(reply) > 256:
        return ""
    try:
        fields = json.loads(reply, object_pairs_hook=tuple)
    except ValueError:
        return ""
    if not isinstance(fields, tuple) or len(fields) != 2:
        return ""
    answer = dict(fields)
    move = answer.get("say")
    if answer.get("do") != "answer" or not isinstance(move, str) or not re.fullmatch(r"[a-h][1-8][a-h][1-8]", move):
        return ""
    return move if move[:2] != move[2:] else ""


REPORT_OPEN = re.compile(rf"(?P<game>.+?{JOIN}(?:please )?{REPORT}(?: now)?)[.!?;,]? "
                         r"(?:and )?then (?:please )?(?:open|launch) (?P<app>.+?)\.?", re.I)
CURRENT = re.compile(rf"^(?:(?:please|can you|could you|would you|i want you to) )*finish this (?:game|match)"
                     rf"(?={JOIN}(?:please )?{REPORT}\b)", re.I)


def current_report(goal: str) -> str | None:
    """A candidate only. The caller must independently verify a live chess position."""
    line = flat(goal)
    if len(line) <= 1200 and (lead := CURRENT.match(line)) and REPORT_OPEN.fullmatch(line):
        return line[:lead.end()] + " of chess" + line[lead.end():]


def after_report(goal: str) -> tuple[str, str] | None:
    """Only an independent, immediate request to open one named app."""
    if len(goal) > 1200 or not (m := REPORT_OPEN.fullmatch(flat(goal))):
        return None
    game, app = m["game"], m["app"]
    if not requested(game) or re.search(r"""["“”‘’\x60]""", goal):
        return None
    request = analyze(game)
    if not request.now or request.later or request.unscheduled:
        return None
    if (not re.fullmatch(r"[^\W\d_][\w-]*(?: [\w-]+){0,4}", app) or len(app) > 64
            or re.search(r"\b(?:if|unless|only|when|before|otherwise|except|never|not|instead|provided)\b", goal, re.I)
            or re.search(r"\b(?:or|but|and|then|after|later|in|at|until|with|wait|once|tomorrow|tonight|it|that|"
                         r"chess|game|rematch|move|play|click|send|delete|close|start|open|launch)\b", app, re.I)):
        return game, ""
    return game, app


def requested(goal: str) -> bool:
    if requires_approval(goal):
        return False
    line = analyze(goal).play
    if recurring := RECURRING_TURN.fullmatch(line):
        line = recurring["game"] + (recurring["end"] or "")
    if COACHING.search(line) or NO_PLAY.search(line):
        return False
    line = TACTIC_TIMING.sub(r"\1", line)
    if not PLAY.search(line) or RESTRICT_MOVES.search(line) or EARLIER.search(line):
        return False
    # "Move your knight only if safe" uses move as a verb. Preserve any
    # separate count or handoff that follows it.
    line = TACTIC_CONDITION.sub(lambda m: m[1].removeprefix("move ") + " ", line)
    if CONDITION.search(line) or DEADLINE.search(line):
        return False
    execute = EXECUTE.search(line)
    if not execute:
        line = MATE_ADVICE.sub(" ", line)
    if MATE_IN.search(line):
        return False
    # "The next one" may be a move. Only call it another game when the
    # owner explicitly asked for this whole game, with no intervening move.
    if re.search(r"\b(?:full|whole|entire) (?:chess )?(?:game|match)\b", line) and not re.search(r"\b(?:moves?|turns?)\b", line):
        line = re.sub(r"\bi(?:'ll| will) play the next one\b", "i will play the next game", line)
    line, _, unknown = _endings(line)
    if unknown or UNMATCHED_ORDER.search(line):
        return False
    line = WHOLE.sub(" ", AFTER.sub(" ", KEEP.sub(" ", line)))
    line = OPENING_GOAL.sub(" ", line)
    # An instruction to execute the moves or stop there overrides tactical advice.
    if not execute:
        line = ADVICE.sub(" ", PLAN.sub(" ", line))
    if PART.search(OPENING_STYLE.sub(" ", OPENING_ADVICE.sub(r"\1", line))):
        return False
    return not LIMIT.search(line)


OURS = re.compile(r"(?:(?:it(?:'s| is) )?your (?:turn|move)|you (?:are )?to move)")
COLOR_TURN = re.compile(r"(white|black) to move")
THEIRS = re.compile(r"(?:opponent(?:'s)? (?:turn|move)|(?:your )?opponent is thinking|waiting for (?:your |the )?opponent(?:'s move)?)")
PREVIOUS = re.compile(r"(?:previous|last|earlier|past|recent|other) (?:games?|match(?:es)?):?")
RESULT = re.compile(r"(?:(?:white|black|you|your opponent|opponent) (?:has |have )?(?:(?:won|wins?|lost|loses) on time|"
                    r"(?:won|wins?|lost|loses|resigned|resigns|timed out)(?: by (?:checkmate|resignation|timeout|time|abandonment|forfeit))?)"
                    rf"|checkmate|stalemate|game over|game drawn|draw by {DRAW_REASON}|1-0|0-1|½-½|1/2-1/2)")
SCORES = {"1-0", "0-1", "½-½", "1/2-1/2"}
MATE_RESULT = re.compile(r"(?:(?:white|black|you|your opponent|opponent) (?:has |have )?(?:won|wins?|lost|loses)(?: by checkmate)?|1-0|0-1)")


def _shows_outcome(line: str) -> bool:
    """A terminal header proves play ended, but doesn't say who won or drew."""
    return line not in ("game over", "checkmate") and bool(RESULT.fullmatch(line))


def _shows_end(line: str, groups: list[tuple[str, ...]]) -> bool:
    if line == "checkmate" or line.endswith(" by checkmate") and MATE_RESULT.fullmatch(line):
        reason = "checkmate"
    elif line == "stalemate" or re.fullmatch(rf"draw by {DRAW_REASON}", line):
        reason = line.removeprefix("draw by ")
    else:
        return False
    return all(reason in choices for choices in groups)


def agrees_with_score(line: str, score: str) -> bool:
    """Only corroborate a printed score. Never turn a winner into a score."""
    if score in ("½-½", "1/2-1/2"):
        return line not in SCORES and bool(DRAW.fullmatch(line))
    winner, loser = ("white", "black") if score == "1-0" else ("black", "white")
    return bool(re.match(winner + r" (?:has )?(?:won|wins?)\b", line)
                or re.match(loser + r" (?:has )?(?:lost|loses|resigned|resigns|timed out)\b", line))


NUMBER = re.compile(r"move ([1-9]\d{0,3})(?:[.:] (.+))?")
SAN = r"(?:[KQRBN][a-h]?[1-8]?x?[a-h][1-8]|(?:[a-h]x)?[a-h](?:[2-7]|[18]=[QRBN])|O-O(?:-O)?)[+#]?"
PAIR = re.compile(r"([1-9][0-9]{0,3})\.(\.\.)? ?(" + SAN + r")(?: (" + SAN + r"))?(?= |$)")


Move = tuple[int, str]
HISTORY_LIMIT = 16


@dataclass(frozen=True)
class History:
    """One continuous reading, never stitched from nearby labels."""
    pair: tuple[Move, ...]
    preceding: tuple[Move, ...] = ()
    earlier: tuple[Move, ...] = ()

    @property
    def ply(self) -> int:
        return self.pair[-1][0]

    @property
    def recent(self) -> tuple[Move, ...]:
        """Two complete pairs plus White's move while awaiting a reply."""
        return (self.earlier[-2:] if self.ply % 2 else ()) + self.preceding + self.pair

    @property
    def moves(self) -> tuple[Move, ...]:
        return self.earlier + self.preceding + self.pair

    def retains(self, previous: dict[int, str]) -> bool:
        if not previous:
            return False
        last = max(previous)
        # A reply alone can still be the newest move. To link the next
        # numbered pair, require every known move in the preceding pair.
        return (last, previous[last]) in self.pair or previous.items() <= set(self.preceding)


def history(text: str) -> History | None:
    """Validate the entire numbered SAN line. Only the tail proves continuity."""
    if not text or not text[0].isdigit() or len(text) > 8192 or "#" in text[:-1]:
        return None
    start = ply = 0
    current = preceding = ()
    earlier = []
    while start < len(text):
        pair = PAIR.match(text, start)
        if not pair or (pair[2] and pair[4]):
            return None
        first = 2 * int(pair[1]) - int(not pair[2])
        if ply and first != ply + 1:
            return None
        if first % 2:
            earlier.extend(preceding)
            preceding, current = current, ()
        current += ((first, pair[3]),)
        if pair[4]:
            current += ((first + 1, pair[4]),)
        ply = first + int(bool(pair[4]))
        start = pair.end() + 1
    return History(current, preceding, tuple(earlier))


def history_ply(text: str) -> int:
    return line.ply if (line := history(text)) else 0


MOVE_INDEX = re.compile(r"([1-9]\d{0,3})(\.|\.\.\.)?")
MOVE_CELL = re.compile(SAN)


def table_history(rows: list[Row]) -> list[tuple[History, Row]]:
    """A move can occupy three adjacent controls. A second table is ambiguous."""
    cells = [flat(r.label or r.value) if r.kind in ("text", "button") and not r.secret else "" for r in rows]
    found, previous, last = [], -1, 0
    for i, cell in enumerate(cells):
        if not (index := MOVE_INDEX.fullmatch(cell)):
            continue
        moves = 0
        for value in cells[i + 1:i + 4]:
            if not MOVE_CELL.fullmatch(value):
                break
            moves += 1
        n, black = int(index[1]), index[2] == "..."
        if moves not in (1, 2) or black and moves != 1:
            continue
        if previous < 0:
            # Two histories separated by another control are not one score.
            compact = [j for j in range(i) if rows[j].kind == "text" and history_ply(cells[j])]
            if compact and compact[-1] != i - 1:
                return []
        line = history(str(n) + ("..." if black else ".") + " ".join(cells[i + 1:i + 1 + moves]))
        if not line or (previous >= 0 and (previous != i or line.pair[0][0] != last + 1 or cells[i - 1].endswith("#"))):
            return []
        found.append((line, rows[i]))
        previous, last = i + 1 + moves, line.ply
    # A bare digit needs a second row. Once confirmed, the first row is
    # part of that same table when deciding which panel contains it.
    if len(found) == 1 and not flat(found[0][1].label or found[0][1].value).endswith("."):
        return []
    return found


@dataclass(frozen=True)
class Spot:
    row: int | None
    at: Rect | None

    def near(self, other: Spot) -> bool:
        a, b = self.at, other.at
        if a and b:
            return abs(a.x + a.w / 2 - b.x - b.w / 2) <= 150 and abs(a.y + a.h / 2 - b.y - b.h / 2) <= 75
        return self.row is not None and self.row == other.row

    def aligned(self, other: Spot) -> bool:
        """The same line can grow to the left or right when its caption changes."""
        a, b = self.at, other.at
        if not a or not b or min(a.w, a.h, b.w, b.h) <= 0 or abs(a.middle[1] - b.middle[1]) > 6:
            return False
        return abs(a.x - b.x) <= 8 or abs(a.x + a.w - b.x - b.w) <= 8

    def same_status(self, other: Spot) -> bool:
        return self.near(other) or self.aligned(other)

    def same_line(self, other: Spot) -> bool:
        """An accessible row and its OCR reading. The status area can span several lines."""
        a, b = self.at, other.at
        if self.row is None or other.row is not None or not a or not b or min(a.w, a.h, b.w, b.h) <= 0:
            return False
        return self.aligned(other) or abs(a.middle[0] - b.middle[0]) <= 8 and abs(a.middle[1] - b.middle[1]) <= 6


class Board:
    """Only full status lines and numbered chess notation. Ignore buttons, clocks and free-form predictions."""
    def __init__(self, screen: Screen, picture: Any):
        self.ours, self.theirs, self.results, self.counters, self.history = [], [], [], [], []
        self.colors: list[tuple[str, Spot]] = []
        self.previous: list[Spot] = []
        self.lines: list[tuple[History, Spot]] = []
        self.partial = screen.partial
        self.mates: list[tuple[int, str, Spot]] = []
        def spot(row, rect):
            # Anchor to the window, which may have moved between two readings.
            if rect and screen.frame:
                rect = Rect(rect.x - screen.frame.x, rect.y - screen.frame.y, rect.w, rect.h)
            return Spot(row, rect)
        # Button labels may contribute progress, never a result or the
        # position used to authenticate a win.
        table = table_history(screen.rows)
        self.cells = [(line, spot(r.id, r.frame)) for line, r in table]
        self.table = [(line.ply, at) for line, at in self.cells]
        self.trailing = []
        if table:
            last = screen.rows.index(table[-1][1])
            self.trailing = [spot(r.id, r.frame) for r in screen.rows[last + 1:] if r.kind == "text"
                             and not r.secret and history_ply(flat(r.label or r.value))]
        for r in screen.rows:
            if r.kind == "text" and not r.secret:
                self.line(r.label or r.value, spot(r.id, r.frame))
        # Only a single native mate can be corroborated by a picture. The
        # independent AT-SPI reader numbers the same accessible differently.
        self.mate_source = None
        if len(self.mates) == 1:
            row = self.mates[0][2].row
            self.mate_source = screen.row_identity(row) if hasattr(screen, "row_identity") else row
        if picture:
            for item in picture.lines:
                self.line(item[0], spot(None, item[1]))
        self.turns = self.ours + self.theirs + [at for _, at in self.colors]

    def line(self, text: str, spot: Spot) -> None:
        text = flat(text)
        if line := history(text):
            self.history.append((line.ply, spot))
            self.lines.append((line, spot))
            # Keep the whole line for agreement between readings, not just the last move.
            if text.endswith("#"):
                self.mates.append((line.ply, text.replace(". ", "."), spot))
            return
        t = text.replace("’", "'").replace("–", "-").replace("−", "-").rstrip(".!…").casefold()
        if m := NUMBER.fullmatch(t):
            self.counters.append((int(m[1]), spot))
            t = m[2] or ""
        if OURS.fullmatch(t):
            self.ours.append(spot)
        elif THEIRS.fullmatch(t):
            self.theirs.append(spot)
        elif m := COLOR_TURN.fullmatch(t):
            self.colors.append((m[1], spot))
        elif PREVIOUS.fullmatch(t):
            self.previous.append(spot)
        else:
            result = re.sub(r"^game over[.!:, -]+", "", t)
            if (m := re.fullmatch(r"checkmate[.!:, -]+(.+)", result)) and RESULT.fullmatch(m[1]):
                self.results.append(("checkmate", spot))
                result = m[1]
            if RESULT.fullmatch(result):
                self.results.append((result, spot))


SQUARE_LABEL = re.compile(r"(?:square )?(?:(?:white|black) (?:pawn|knight|bishop|rook|queen|king) (?:on )?)?[a-h][1-8]", re.I | re.ASCII)


def position(s: Screen) -> str:
    """Only chess notation can leave this window. No chat, names, URL or picture."""
    if (s.partial or s.dialog is not None or s.is_browser and not s.url
            or not CHESS.search(f"{s.title} {s.host} {s.app}")):
        return ""
    board = Board(s, None)
    if not board.ours or board.theirs or board.results:
        return ""
    counters = {n for n, _ in board.counters}
    if len(counters) > 1:
        return ""
    local_history = {spot.row for _, spot in board.history if any(spot.near(turn) for turn in board.ours)}
    notation = []
    for row in s.rows:
        if row.secret or row.kind not in ("text", "button"):
            continue
        cell = flat(row.label or row.value)
        if (row.id in local_history and history_ply(cell)) or SQUARE_LABEL.fullmatch(cell):
            notation.append(cell)
    if not notation or len(notation) > 512 or sum(map(len, notation)) > 16384:
        return ""
    return (f"Move {next(iter(counters))}. " if counters else "") + "Your turn. " + "; ".join(notation)


class Match:
    """The planner can ask for another reading. It cannot grant itself a result or another game."""
    def __init__(self, goal: str = "", *, side: str | None = None):
        self.goal = flat(goal)
        self.target = None
        self.tab = None
        self.setup = False
        self.anchors: list[Spot] = []
        self.turns: list[Spot] = []
        self.initial: set[str] = set()
        self._initial_unlocated: Counter[str] | None = None
        self._locating: Counter[str] = Counter()
        self.moved = self.pending = self.opponent = False
        self.tries = self.number = self.ply = 0
        self.candidate = None
        self.doubt = 0
        self.request = analyze(goal)
        self.side = _side(self.request.play) or side
        self.ending = self.request.required_end()
        self._mate_allowed = bool(self.ending) and _shows_end("checkmate", self.ending)
        self._track_mate = self.request.wants("recap") or self._mate_allowed
        self.wants_score = self.request.wants("score")
        self.result_verified = False
        self.on_return = ""
        self.aloud = True
        self._prior_ply = 0
        self._live_pair: dict[int, str] = {}
        self._printed: tuple[Move, ...] = ()
        self._printed_turn = ""
        self._native_history: tuple[Move, ...] = ()
        self._away_moves: set[tuple[int, str]] = set()
        self._away_pairs: dict[tuple[Move, Move], set[tuple[Move, ...]]] = {}
        self._shared_record: tuple[Move, ...] = ()
        self._table_ply = 0
        self._saw_previous = self._rechecking = False
        self._mate: tuple[int, str, Rect | None, object] | None = None

    def pin(self, s: Screen) -> None:
        if self.target is None:
            self.target = s.key, s.url
            self.tab = self.selected(s)

    @staticmethod
    def selected(s: Screen) -> object | None:
        if not s.is_browser:
            return None
        if identity := getattr(s, "tab_identity", None):
            return identity()
        return next((r.id for r in s.rows if r.kind == "tab" and r.selected), None)

    @staticmethod
    def start(row: Any) -> bool:
        return bool(row and row.enabled and row.kind in ("button", "link")
                    and re.fullmatch(r"(?:(?:play|start)(?: a)?(?: new)?(?: chess)?(?: game)?(?: now)?|new game|"
                                     r"play (?:with|against|vs[.]?) (?:the )?computer)", flat(row.label), re.I))

    def launch(self, s: Screen, row: Any) -> bool:
        """Only a named Start control before the first board permits a lobby transition."""
        return bool((self.target is None or self.setup) and not self.anchors and not self.moved
                    and s.is_browser and self.start(row))

    def options(self, s: Screen) -> bool:
        # Permit one intermediate game setup. A bare Play button left on
        # screen while the board loads should never prompt a second click.
        return (not self.setup and not s.partial and any(self.start(r) for r in s.rows)
                and any(r.kind in ("radio", "popup", "slider", "checkbox", "button") and r.enabled
                        and re.search(r"\b(?:difficulty|level|play as|choose (?:a )?colou?r|time control)\b", r.label, re.I)
                        for r in s.rows))

    def same_site(self, s: Screen) -> bool:
        if not s.is_browser or not self.target or self.target[0] != s.key or self.tab != self.selected(s):
            return False
        if self.target[1] == s.url:
            return True
        # Never transfer to a new URL without positive tab identity.
        if self.tab is None:
            return False
        try:
            before, now = urlsplit(self.target[1]), urlsplit(s.url)
            return bool(before.scheme in ("http", "https") and before.scheme == now.scheme
                        and before.hostname and before.netloc == now.netloc and now.username is None)
        except ValueError:
            return False

    def local(self, spot: Spot) -> bool:
        return not self.anchors or any(spot.near(at) for at in self.anchors)

    def local_result(self, spot: Spot) -> bool:
        return not self.anchors or any(spot.same_status(at) for at in self.anchors)

    def _counter(self, board: Board) -> int:
        # A stale picture must not hide a reset in the live accessible text.
        local = [(n, at) for n, at in board.counters if self.local(at)]
        native = [n for n, at in local if at.row is not None]
        return max(native or [n for n, _ in local], default=0)

    def _locate_results(self, board: Board) -> tuple[str, str] | None:
        """A new status without a rectangle may be our result or a sidebar.
        Wait one reading for its location, never use it as proof by itself."""
        if not self.anchors:
            return None
        missing = Counter(line for line, spot in board.results if spot.at is None and not self.local_result(spot))
        if self._initial_unlocated is None:
            self._initial_unlocated = missing
        fresh = missing - self._initial_unlocated
        if self._locating:
            # Count copies so an old identical score cannot cover a disappearing one.
            if (fresh or self._locating - Counter(line for line, _ in board.results)
                    or not self.moved and any(line in self._locating and self.local_result(at) for line, at in board.results)):
                return "unproven", "I couldn't tell whether the result belongs to this game."
            self._locating = Counter()
        elif fresh:
            self._locating = Counter(line for line, _ in board.results if line in fresh)
            return "wait", ""
        return None

    def retry_displacement(self) -> bool:
        """Allow one fresh read, never a retry of a queued move or final proof."""
        if self._rechecking or self.candidate:
            return False
        self._rechecking = True
        return True

    def _continues_table(self, board: Board, moves: tuple[Move, ...]) -> bool:
        """A resize can expose the printed pairs as separate cells, plus
        our move and an immediate reply. Never use this to prove a result."""
        if not self._printed or board.partial or board.results or board.previous:
            return False
        turns = [at for at in board.turns if at.row is not None and self.local(at)]
        turn = self._turn(board)
        last = self._printed[-1][0]
        added = moves[-1][0] - last
        if (not turns or turn not in ("ours", "theirs") or added not in (0, 1, 2)
                or (turn != self._printed_turn) != (added == 1)):
            return False
        # table_history already requires consecutive plies. Older rows may
        # scroll past the status area, but the join and all new rows must
        # still be visible by the live turn, not just its former location.
        record = set(moves)
        if not record.issuperset(self._printed):
            return False
        # The table may have scrolled past the start of a caption. It
        # cannot end before a caption or borrow another panel's score.
        for line, at in board.lines:
            if not self.local(at) or line.ply < moves[0][0] or line.ply > moves[-1][0]:
                return False
            if at in board.trailing and not any(n % 2 and moves[0][0] <= n < line.ply for n, _ in line.moves):
                return False
        if not any(self._printed[0][0] <= line.ply <= last and self.local(at) for line, at in board.cells):
            return False
        if any(not self.local(at) or not any(at.near(turn_at) for turn_at in turns)
               for line, at in board.cells if line.ply > last):
            return False
        return True

    def _distinct_history(self, board: Board, pair: tuple[Move, ...],
                          records: list[tuple[Move, ...]]) -> tuple[Move, ...]:
        """A repeated pair needs one native continuation that distinguishes
        the live game from every earlier game showing that same pair."""
        histories = self._away_pairs.get(pair)
        if (not histories or not self._printed or not self._native_history or self._native_history[-1] not in pair
                or board.partial or board.previous):
            return ()
        if board.results:
            # A timeout can replace the turn without adding a move. It
            # cannot establish the shared pair or stand in for a lost list.
            if (board.turns or self._shared_record not in records or self._shared_record[-2:] != pair
                    or len({label for label, _ in board.results}) != 1):
                return ()
            status = board.results[0][1]  # accessible rows precede OCR
            if (status.row is None or not self.local_result(status)
                    or not any(turn.row is not None and turn.aligned(status) for turn in self.turns)
                    or any(not status.same_line(at) for _, at in board.results[1:])):
                return ()
            return self._shared_record
        if (not any(spot.row is not None and spot.at and self.local(spot) for spot in board.turns)
                or self._turn(board) not in ("ours", "theirs")):
            return ()
        known = dict(self._native_history)
        for record in sorted(records, key=len, reverse=True):
            # Active lists may scroll. This reading must still show the
            # continuity window and a difference from each competing game.
            if record[-2:] != pair or not set(record).issuperset(self._printed):
                continue
            confirmed = dict(record)
            if all(any(n in known and known[n] == confirmed.get(n) and known[n] != move for n, move in old)
                   for old in histories):
                # Keep the fullest verified reading for the terminal check.
                return max(record, self._shared_record, key=len)
        return ()

    def displaced(self, board: Board, *, remember: bool = False) -> bool:
        """A responsive layout can slide a completed game into the old turn's place."""
        if remember:
            self._table_ply = 0
        if not self.anchors:
            return False
        if any(self.local(at) for at in board.previous):
            return True
        # A rematch or replay can reuse the tab and turn caption without
        # showing notation. A result may legitimately replace the counter.
        if 0 < self._counter(board) < self.number:
            return True
        lines = [line for line, at in board.lines if self.local(at)]
        here = {move for line in lines for move in line.pair}
        outside = [(line, at) for line, at in board.lines if not self.local(at)]
        away = {move for line, _ in outside for move in line.pair}
        earlier = {move for line, _ in outside for move in line.earlier + line.preceding}
        last = max(self._live_pair, default=0)
        # table_history parsed one continuous list. Its first and last rows
        # cannot simultaneously prove live progress and a separate old game.
        table = tuple(move for line, _ in board.cells for move in line.pair)
        local_table = any(self.local(at) for _, at in board.cells)
        continues = local_table and self._continues_table(board, table)
        if not local_table:
            away.update(table)
        elif not continues and not all(self.local(at) for _, at in board.cells):
            return True
        # Check the entire native overlap before using the shorter window
        # for OCR. A distant cell in the same table is still native evidence.
        native_lines = [(line, at) for line, at in board.lines if at.row is not None and self.local(at)]
        records = [line.moves for line, spot in native_lines if spot.at]
        if local_table:
            records.append(table)
        known = dict(self._native_history)
        known.update(self._shared_record)
        if any(n in known and known[n] != move for record in records for n, move in record):
            return True
        # A newer table can continue the text above it. Keep the complete
        # native text when both show the same move number. Stale OCR cannot
        # conceal a restart in the native cells.
        use_table = local_table and (continues or not any(self.local(at) for at in board.trailing))
        if use_table:
            printed = max((line.ply for line, at in board.lines if at.row is not None and self.local(at)), default=0)
            cells = [line for line, _ in board.cells if line.ply > printed]
            if cells and cells[-1].ply < last:
                return True
            here.update(move for line in cells for move in line.pair)
        if self._printed and board.turns and here and max(here)[0] > last:
            # A picture may corroborate a reply, never supply the only
            # reading of a new move after a native record was established.
            latest = max(here)[0]
            if not (use_table and any(line.ply == latest and self.local(at) for line, at in board.cells)
                    or any(line.ply == latest and at.row is not None and self.local(at) for line, at in board.lines)):
                return True
        # A full pair and its abbreviated reply agree on the same ply.
        # Don't let lexical ordering pick a winner between conflicting moves.
        has_result = any(self.local_result(at) for _, at in board.results)
        number = (max(here)[0] + 1) // 2 if here else 0
        # Earlier OCR noise makes a full reconstruction unreliable, but
        # cannot erase agreement on the live pair and the preceding move.
        current = {move for move in here if (move[0] + 1) // 2 == number}
        if (board.turns or not has_result) and len(dict(current)) != len(current):
            return True
        overlap = here | {move for line in lines for move in line.preceding}
        if local_table and self._printed:
            # Recheck even after the first successful layout change. Neither
            # a duplicate caption nor stale OCR may hide a different cell.
            known = dict(self._printed)
            if any(n in known and known[n] != move for n, move in overlap.union(table)):
                return True
            native = dict(table)
            local = {n for line, at in board.cells if self.local(at) for n, _ in line.pair}
            for line, at in board.lines:
                if not self.local(at):
                    continue
                # Ignore old picture noise only above the live area of an
                # independently verified native continuation. Compare every
                # overlapping native ply and every local or recent OCR ply.
                first = min(self._printed[0][0], line.recent[0][0])
                if any(n in native and native[n] != move and (
                        at.row is not None or not continues or n in local or n >= first) for n, move in line.moves):
                    return True
        if here and (max(here)[0] < last or any(n in self._live_pair and self._live_pair[n] != move for n, move in overlap)):
            return True  # a restart or a replay can keep the same tab and turn label
        shifted = (here & self._away_moves) - away - earlier
        # Keep the distinguishing evidence through the pre-input reread.
        # Seeing just the common pair on that read is still inconclusive.
        shared = self._shared_record[-2:] if not here or max(here)[0] == last else ()
        if self._shared_record and has_result and not shared:
            return True  # a result and a different list cannot confirm that position
        if continues:
            shifted.difference_update(self._printed)
        if shifted:
            # A reply may be shared. The entire old pair (and its caption)
            # can travel with the sidebar, so it cannot distinguish the games.
            if not last or len(shifted) != 1:
                return True
            reply, = shifted
            pair = (last, self._live_pair[last]), reply
            if reply[0] != last + 1:
                return True
            if pair in self._away_pairs:
                shared = pair
            # A table crossing the panel boundary needs a native copy of
            # the pair, never a stale picture of the reply.
            if not any(self.local(at) and (not continues or at.row is not None and last % 2 == 1)
                       and line.retains(self._live_pair) and reply in line.pair for line, at in board.lines):
                return True
        proof = ()
        if shared:
            if board.cells and (not continues or not all(spot.at for _, spot in board.cells)):
                return True
            proof = self._distinct_history(board, shared, records)
            if not proof:
                return True
        # If both panels collapsed to a lone score, two readings of it
        # cannot establish whose score it was. The same score is fine when
        # our moves remain or the other panel is still separately visible.
        # A lone move list beside a turn can be the live game's own list.
        separate = bool(board.previous)
        if away:
            separate |= any(not self.local_result(at) for _, at in board.results)
            separate |= bool(here and max(away)[0] > max(here)[0])
        if has_result and (self._saw_previous or self._rechecking) and not separate:
            # The board may have appended the mating move to a longer score.
            # A stale row elsewhere in the panel cannot supply the missing link.
            latest = max((n for n, _ in here), default=0)
            if (board.partial or len(dict(current)) != len(current)
                    or not any(line.ply == latest and line.retains(self._live_pair) for line in lines)):
                return True
        if remember and use_table:
            self._table_ply = max(n for n, at in board.table if self.local(at))
        if remember and board.turns:
            self._shared_record = proof
            if here:
                # Keep only the most recent numbered pair, including the
                # first move if a later reading shows only Black's reply.
                self._live_pair.update(current)
                self._live_pair = {n: move for n, move in self._live_pair.items() if (n + 1) // 2 == number}
                previous = self._printed
                source = ()
                if continues:
                    # Carry the two complete pairs through later reads.
                    # Keep a new White move too until Black replies.
                    self._printed = table[-(4 + table[-1][0] % 2):]
                    if all(spot.at for _, spot in board.cells):
                        source = table
                    self._printed_turn = self._turn(board)
                elif self._printed and self._printed[-1][0] != max(self._live_pair):
                    self._printed = ()
                if not board.partial and not has_result and any(turn.row is not None for turn in board.turns):
                    latest = max(self._live_pair)
                    width = 4 + latest % 2
                    copies = {move for line, _ in native_lines for move in line.recent if move[0] > latest - width}
                    if local_table:
                        copies.update(move for move in table if latest - width < move[0] <= latest)
                    for line, spot in native_lines:
                        if line.ply == latest and len(line.recent) == len(copies) == width:
                            self._printed = line.recent
                            if spot.at and len(line.moves) > len(source):
                                source = line.moves
                            self._printed_turn = self._turn(board)
                if source:
                    # Scrolling cannot undo earlier, verified native moves.
                    # Retain context only across the complete continuity
                    # window. A shared pair still needs one whole live record.
                    if previous and set(source).issuperset(previous):
                        source = tuple(move for move in self._native_history if move[0] < source[0][0]) + source
                    known = dict(source[-HISTORY_LIMIT:])
                    if any(n in known and known[n] != move for record in records for n, move in record):
                        source = ()
                    self._native_history = source[-HISTORY_LIMIT:]
                elif not self._printed or self._printed != previous:
                    self._native_history = ()
                self._away_moves.difference_update(here)
            if separate and away:
                self._away_moves = set(sorted(away - here)[-HISTORY_LIMIT:])
                # A long previous game may collapse to just its opening.
                # Remember the next possible move and reply even when they
                # precede the tail, without retaining the whole old game.
                latest = max(self._live_pair, default=0)
                self._away_moves.update(move for move in earlier if latest < move[0] <= latest + 2)
                # Preserve the first move of each remembered reply even
                # when it was also visible on the live board. Only pair
                # moves that were read together in one continuous record.
                # A picture of the very same caption is not another game.
                # A mismatch there makes its earlier moves inconclusive.
                captions = [(line, at) for line, at in outside if at.row is not None]
                pictures = [(line, at) for line, at in outside if at.row is None]
                old_records = []
                for line, spot in captions:
                    clashes = any(spot.same_line(pic) and other != line for other, pic in pictures)
                    old_records.append((line.moves, spot.at is not None and not clashes))
                old_records.extend((line.moves, False) for line, pic in pictures
                                   if not any(at.same_line(pic) and other == line for other, at in captions))
                if not local_table:
                    old_records.append((table, all(spot.at is not None for _, spot in board.cells)))
                # Clipping the old panel to just the reply cannot erase
                # the pair while that reply could still be the next move.
                self._away_pairs = {pair: old for pair, old in self._away_pairs.items()
                                    if latest < pair[1][0] <= latest + 2}
                self._away_moves.update(b for _, b in self._away_pairs)
                for record, native in old_records:
                    for i, (a, b) in enumerate(zip(record, record[1:])):
                        if a[0] % 2 and b in self._away_moves:
                            histories = self._away_pairs.setdefault((a, b), set())
                            # An unlocated, clipped or excess copy cannot
                            # be ruled out by an earlier move.
                            earlier_record = record[max(0, i - HISTORY_LIMIT):i] if native else ()
                            histories.add(earlier_record)
                            if len(histories) > HISTORY_LIMIT:
                                self._away_pairs[a, b] = {()}
            self._saw_previous |= separate
        return False

    def _turn(self, board: Board) -> str:
        """A color locates the live panel. It does not assign us that side."""
        if not board.turns:
            return ""
        first = board.turns[0]
        if not self.local(first) or any(not first.near(at) or not self.local(at) for at in board.turns[1:]):
            return "unknown"
        colors = {color for color, _ in board.colors}
        if len(colors) > 1:
            return "unknown"
        ours, theirs = bool(board.ours), bool(board.theirs)
        if colors and self.side:
            ours |= self.side in colors
            theirs |= self.side not in colors
        return "unknown" if ours == theirs else "ours" if ours else "theirs"

    def blocked(self, board: Board) -> bool:
        """The board can update its turn or result while the planner is working."""
        if self._locate_results(board):
            return True
        if not board.turns and any(at.row is not None for at in self.turns):
            return True  # a previously readable turn disappeared before dispatch
        return self._turn(board) in ("theirs", "unknown") or any(
            self.local_result(at) and line not in self.initial for line, at in board.results)

    def _finish_move(self, board: Board, result: str) -> tuple[int, str, Rect | None, object] | None:
        """The board can identify a mating move. It can't rank our moves or say who pressed a square."""
        mates = board.mates
        if board.partial or board.mate_source is None or len(mates) not in (1, 2):
            return None
        ply, line, spot = mates[0]                 # native rows are read first. Never quote OCR alone.
        if spot.row is None or not self.local(spot) or ply <= self._prior_ply or (ply + 1) // 2 < self.number:
            return None
        if len(mates) == 2:
            n, other, at = mates[1]
            if n != ply or not spot.same_line(at) or not self.local(at):
                return None
            # Accept a reading of just "2...Qh4#" alongside "2.g4 Qh4#".
            # Two full lines still have to agree on every printed move.
            if other != line and (ply % 2 or not any(short == f"{ply // 2}...{full.split()[-1]}"
                                                     for short, full in ((line, other), (other, line)))):
                return None
        if sum(n >= ply and self.local(at) for n, at in board.history + board.table) != len(mates):
            return None
        color, score = ("white", "1-0") if ply % 2 else ("black", "0-1")
        if result in ("checkmate", score) or re.fullmatch(color + r" (?:has )?(?:won|wins?)(?: by checkmate)?", result):
            return ply, line, spot.at, board.mate_source
        return None

    def _recap(self) -> str:
        if not self._mate:
            return "I couldn't verify which of my moves was best from this board."
        ply, line, _, _ = self._mate
        move = line.rsplit(".", 1)[-1].split()[-1]
        notation = f"{(ply + 1) // 2}{'.' if ply % 2 else '...'}{move}"
        return (f"The score marks {notation} as checkmate. The king was in check with no legal escape."
                " I can't rank my moves from that alone.")

    def _report(self, line: str, confirmed: bool) -> tuple[str, str]:
        """Only reached after two matching readings. A score can prove a winner
        without permission to say the number now. Never infer a missing score."""
        self.result_verified = True
        now, later = self.request.now, self.request.later
        split = bool(now and later)
        scored = line in SCORES
        generic = not _shows_outcome(line)
        achieved = _objective_met(self.request.play, line, side=self.side)

        def describe(parts: frozenset[str]) -> str:
            out = []
            if not split or not scored and ("result" in parts or "winner" in parts and not generic):
                out.append("The board shows " + line.capitalize() + ".")
            if scored and ("winner" in parts or split and "result" in parts):
                out.append({"1-0": "White won.", "0-1": "Black won."}.get(line, "The game was drawn."))
            if "score" in parts:
                if not scored:
                    out.append("I couldn't verify the final score.")
                elif split:
                    out.append(f"The final score is {line}.")
            if generic and "result" in parts and "winner" not in parts and achieved:
                out.append("I couldn't verify the result.")
            if generic and ("winner" in parts or not achieved):
                out.append("I couldn't verify who won.")
            elif not achieved:
                out.append("I couldn't verify a win for you. I stopped after this game.")
            elif "recap" in parts:
                out.append(self._recap())
            if not confirmed:
                wanted = " and ".join(" or ".join(choices) for choices in self.ending)
                out.append(f"I couldn't verify {wanted} on this board.")
            return " ".join(out)

        if later:
            self.on_return = describe(later)
            self.aloud = split
        message = describe(now) if self.aloud else "Chess report ready. Say “I'm back”."
        if self.request.unscheduled:
            task = " or ".join(sorted(self.request.unscheduled))
            notice = f" I couldn't schedule the requested {task}."
            if not self.aloud:
                self.on_return += notice
            return "unproven", message + notice
        return ("done" if confirmed and achieved and not self.request.missing(line) else "unproven"), message

    def _more_specific(self, before: str, after: str) -> bool:
        if before == "game over":
            return after != before
        if before == "checkmate":
            return bool(MATE_RESULT.fullmatch(after))
        return self.wants_score and after in SCORES and agrees_with_score(before, after)

    def read(self, board: Board) -> tuple[str, str]:
        """Return play, wait, done or unproven. Only new board evidence can renew the allowance."""
        local = self.local
        turn = self._turn(board)
        if turn == "unknown":
            return "unproven", "I couldn't verify whose turn it is on this board."
        ours, theirs = turn == "ours", turn == "theirs"
        if not self.anchors:
            # Without a turn, two detached scores cannot identify the live game.
            anchors = board.turns or [s for _, s in board.counters or board.history]
            if not turn and any(not a.near(b) for a, b in zip(anchors, anchors[1:])):
                return "unproven", "I couldn't identify one live chessboard."
            self.anchors = anchors
        if pending := self._locate_results(board):
            return pending
        if self.displaced(board, remember=True):
            if not self.retry_displacement():
                return "unproven", "I couldn't distinguish this game from a previous game."
            return "wait", ""
        self._rechecking = False
        results = [(line, at) for line, at in board.results if self.local_result(at)]
        if results and (not self.anchors or not self.moved and not (ours or theirs)):
            return "unproven", "I couldn't verify a live game in this window."
        if not self.moved:
            self.initial.update(line for line, _ in results)
        # A generic header may accompany a specific result. Never promote an
        # old winner just because a new "Game over" appeared next to it.
        labels = {line for line, _ in results}
        for header in ("game over", "checkmate"):
            other = labels - {header}
            if header in labels and other - self.initial and all(self._more_specific(header, line) for line in other):
                labels.remove(header)
        # A fresh caption and its matching score describe one outcome.
        # Confirm the caption itself unless the number was requested.
        if len(labels) == 2 and not labels & self.initial and len(labels & SCORES) == 1:
            score, = labels & SCORES
            caption, = labels - SCORES
            if agrees_with_score(caption, score):
                labels = {score if self.wants_score else caption}
        fresh = [(line, at) for line, at in results if line in labels and line not in self.initial]
        if not fresh and not (ours or theirs) and "game over" in labels:
            return "unproven", "I couldn't verify a new result on this board."
        if self.moved and (fresh or self.candidate):
            if not fresh or len(labels) != 1:
                return "unproven", "I couldn't confirm a single result on this board."
            line, spot = fresh[0]
            if line == "game over" and (board.partial or not any(at.same_status(spot) for at in self.turns)):
                return "unproven", "I couldn't verify that this game ended."
            if self.candidate and self._more_specific(self.candidate[0], line) and self.candidate[1].same_status(spot):
                self.candidate = None                # the more specific result needs two readings of its own
            if self.candidate and (self.candidate[0] != line or not self.candidate[1].same_status(spot)):
                return "unproven", "The result changed before I could confirm it."
            # A score can replace its caption above. Verify the requested
            # ending against both original readings, separately from who won.
            proof = None
            if self.ending and not board.partial:
                proof = next(((t, at) for t, at in results if t not in self.initial and _shows_end(t, self.ending)), None)
            if self._track_mate:
                allows_mate = all(t in ("checkmate", "game over") or MATE_RESULT.fullmatch(t) for t, _ in results)
                mate = self._finish_move(board, line) if allows_mate else None
                self._mate = mate if not self.candidate or self._mate == mate else None
            if self.candidate and not (ours or theirs):
                previous = self.candidate[2]
                confirmed = (not self.ending or self._mate_allowed and self._mate is not None
                             or bool(proof and previous and proof[0] == previous[0] and proof[1].same_status(previous[1])))
                return self._report(line, confirmed)
            self.candidate = line, spot, proof
            self.doubt += 1
            if self.doubt > 2:
                return "unproven", "The board still shows an active turn."
            return "wait", ""
        if not turn and self.turns:
            return "unproven", "I lost sight of the turn before I could verify a result."
        if turn:
            self.turns = board.turns
        if self._track_mate:
            self._prior_ply = max(self._prior_ply, max((n for n, at in board.history + board.table if local(at)), default=0))
        number = self._counter(board)
        if theirs:
            self.number = max(self.number, number)
            self.opponent = True
            return "wait", ""
        if self.opponent and not ours:
            return "wait", ""
        ply = max(self._table_ply, max((n for n, at in board.history if local(at)), default=0))
        advanced = self.opponent or self.number < number or self.ply < ply
        self.opponent = False
        self.number, self.ply = max(number, self.number), max(ply, self.ply)  # no credit for replaying an earlier position
        if self.pending and advanced:
            self.tries, self.pending = 0, False
        if self.tries >= 8:
            return "unproven", "I couldn't confirm another move or a result on this board."
        return "play", ""

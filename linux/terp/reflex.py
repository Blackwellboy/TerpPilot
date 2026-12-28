"""Short commands, done at once and without a model.

"Go home" on X means the Home button in front of the user, not a new tab. The words are matched against the controls that are visible right now.
Anything longer, unclear or risky gives None here, and a model takes it instead: a wrong reflex is far worse than none.

    match(text, screen, desktop, context)    the steps, or None
    parts(text)                              one request after the other

What the steps mean is in linux/docs/REFLEX.md.
"""
from __future__ import annotations

import datetime as dt
import re
from urllib.parse import quote_plus, urlsplit

from . import when, words
from .core import Row, Step
from .when import JOINED, SPANS, lasting, number
from .words import best_row, clean, rows_named

# "do" words that no brain can do better. If one of these fails, the user is told, and no brain tries it again.
OWN = frozenset("scroll arrange seek onward watch unwatch numbers pick aloud how pc timer film undo roll pace remember routine private".split()) | {"halt roll", "chrome tab"}

# plain() strips "in Chrome" and even a leading "no". Only the complete request can name the browser.
CHROME_TAB = re.compile(r"(?:(?:hey|terp ?pilot|terp|please|can you|could you|would you),? )*(?:open (?:up )?(?:a )?)?new "
                        r"(?:(?:google )?chrome tab|tab (?:in|on) (?:google )?chrome)(?:,? please)?[.!?]?", re.I)

# ---- the command itself ----

_START = re.compile(r"^(?:(?:hey|hi|okay|ok|alright|all right|cool|perfect|nice|great|now|and|then|so|yo|please|terp ?pilot|terp|just|also|here|man|bro|dude|actually|uh|um|uhm|er|hmm|oh|well|quickly|thanks|thank you|gotcha|got it|sorry|my bad|"
                    r"like(?= (?:can|could|just|uh|um|go|open|close|click|play|search|scroll|refresh|reload|pause|start|keep|turn|show)\b)|"
                    r"(?:how about|i (?:want|need) you)(?= (?:open|launch|play|scroll) )|"
                    r"no|yeah|yep|yes|can you|could you|would you|will you|can i get you to|i want you to|i need you to|i'd like you to|i would like you to|i want to|i'd like to|let's|lets|go ahead and|try to|try and) )+")
_POLITE = r"please|too|as well|for me|now|right now|real quick|real fast|quickly|thanks|thank you|thanks (?:so much|a lot)|thank you (?:so much|very much)|bro|man|dude|mate|buddy|terp ?pilot|terp|if you (?:can|could|don't mind|would)|if possible|(?:can|could|will|would) you"
_END = re.compile(rf"(?: (?:{_POLITE}|on (?:the|this|that) (?:page|screen|site|website)|(?:in|on) (?:the|my|that) (?:\w+ )?tab|(?:in|on|from|using|with) (?:google )?(?:chrome|chromium|firefox|brave)|"
                  r"(?:in|on|from|using) (?:the|my) browser|on here|right there|over there|there|up there))+$")
_THANKS = re.compile(rf"(?: (?:{_POLITE}))+$")
_VERB = r"(?:open|go|close|click|play|search|scroll|switch|turn|pause|show|move|drag|put|bring|refresh|reload|set)"
_AGAIN = re.compile(rf"({_VERB})\b(?: (?!and\b|then\b|but\b)[\w']+){{0,3}}? (?=\1\b(?! (?:box|bar|field)\b))")          # "go to the, um, go to the YouTube tab": started over
_MISHEARD = re.compile(r"\bvolume (?:but|too|two) (?=\w)")
_THINGS = re.compile(r"^(?:i (?:need|want|have|got) (?:you to do )?)?(?:two|three|a few|a couple(?: of)?|\d) things(?: for you)?(?: (?:one|first|number one|first of all))? (?=\w)")
_UNFINISHED = frozenset("the a an my to on of in for at with this that new um uh like".split())


def _told(text: str) -> str:
    """Without the politeness in front of it."""
    t = _START.sub("", _MISHEARD.sub("volume to ", clean(text)) + " ").strip()
    told = _THINGS.sub("", t)                       # "Two things. One, go mute the radio": how it is counted is no part of it
    if told != t:
        t = _START.sub("", told + " ").strip()
    while m := _AGAIN.match(t):
        t = t[m.end():]
    return t


def plain(text: str) -> str:
    """The command without the politeness around it, and without a false start."""
    t = _END.sub("", _told(text)).strip()
    easy = _casual(_END.sub("", _START.sub("", _EASY.sub("", re.sub(r" or (?:something|whatever)$", "", t)) + " ").strip()).strip())
    return easy if easy != t and (_fixed(easy) or easy in ("scroll up", "scroll down")) else t


def _civil(text: str) -> str:
    """Without the politeness, but still with where: "on this page" is no politeness."""
    return _THANKS.sub("", _told(text)).strip()


# "You can scroll down now", "maybe pause it or something". Only for what is as harmless as that: "you should follow" is talk as often as an order.
_EASY = re.compile(r"^(?:(?:you can|you could|you should|we can|can we|could we|feel free to|(?:i'd|i would) (?:like|love) (?:for )?you to|why don't you|do me a (?:favou?r|solid)(?: and)?|if you (?:can|could)|"
                   r"do you(?= mind \w+ing\b)|mind(?= \w+ing\b)|maybe|quickly|real quick) )+")
_LOOSE_SCROLL = frozenset("scroll the this that for page screen website site thing it me a one just little tiny tad bit wee some more further farther again once time slightly kinda kind sort of like please back here to very all way down up lower higher top bottom end start beginning".split())
_DOING = dict(scrolling="scroll", pausing="pause", refreshing="refresh", reloading="reload", going="go", moving="move", closing="close", opening="open", taking="take", getting="get", turning="turn", muting="mute", minimizing="minimize", maximizing="maximize")
_AMOUNT = r"(?: (?:(?:just )?(?:a |one )?(?:little|tiny|tad|bit|page|notch|(?:little|tiny) bit)(?: (?:more|further|farther))?|some(?: more)?|more|further|farther|again|once more|one more time))*"
_LOOSE = [(re.compile(p), says) for p, says in (
    (r"(?:go|scroll|take me|bring me|get me|head|jump)(?: right| straight)?(?: back)? all the way(?: back)? down|(?:go|scroll|take me|head|jump)(?: (?:right|straight|all the way))?(?: back)?(?: down)? to the (?:very )?bottom(?: of (?:the|this) page)?", "scroll to the bottom"),
    (r"(?:go|scroll|take me|bring me|get me|head|jump)(?: right| straight)?(?: back)? all the way(?: back)? up|(?:go|scroll|take me|head|jump)(?: (?:right|straight|all the way))?(?: back)?(?: up)? to the (?:very )?top(?: of (?:the|this) page)?", "scroll to the top"),
    (rf"(?:go|slide|move (?:the |this )?(?:page|screen))(?: (?:a (?:little|bit|little bit) )?(?:further|farther))? (?:down|lower){_AMOUNT}|(?:a (?:little|bit|little bit) )?(?:further|farther|lower) down", "scroll down"),
    (rf"(?:go|slide|move (?:the |this )?(?:page|screen))(?: back)? (?:up|higher){_AMOUNT}|(?:a (?:little|bit|little bit) )?(?:further|farther|higher) up", "scroll up"),
    (r"(?:give|do|hit)(?: (?:it|this|that|the page))?(?: a)?(?: quick)?(?: page)? (?:refresh|reload)", "refresh"),
    (r"(?:hit|press) pause|put (?:it|this|that|the (?:music|song|video|movie)) on pause|pause (?:it|this|that|the (?:music|song|video|movie))(?: (?:for|just) (?:(?:a|one) (?:sec|second|moment|bit)|a (?:minute|min))| just one (?:minute|min))|"
     r"stop playing(?: (?:it|this|that|the (?:music|song|video)))?|(?:stop|kill|cut) (?:the|this|that|my) (?:music|song|track|podcast)", "pause"),
    (r"(?:keep|continue|carry on|go on) playing(?: (?:it|this|that|the (?:music|song|video)))?|continue (?:the|this|that|my) (?:music|song|track|podcast|video|movie|episode)", "resume"))]


def _casual(said: str) -> str:
    """"Scroll it down for me just a tiny bit" is "scroll down". Anything that is not all understood stays as it was said, and so does half a sentence."""
    first, _, rest = said.partition(" ")
    said = f"{_DOING[first]} {rest}".strip() if first in _DOING else said           # "would you mind pausing that"
    w = said.split()
    if not w or w[-1] in _UNFINISHED - {"this", "that"} | {"just", "kind", "kinda", "sort", "slightly", "very"}:
        return said
    has = set(w)
    if w[0] == "scroll" and len(w) > 1 and has <= _LOOSE_SCROLL:
        down, up, top, end = has & {"down", "lower"}, has & {"up", "higher"}, has & {"top", "start", "beginning"}, has & {"bottom", "end"}
        if top or end:
            return said if top and end or "to" not in has else "scroll to the top" if top else "scroll to the bottom"
        if "way" in has:
            return said if "all" not in has or bool(down) == bool(up) else "scroll to the bottom" if down else "scroll to the top"
        return said if down and up or "back" in has and not (down or up) or has & {"to", "all"} else "scroll up" if up else "scroll down"
    return said if _fixed(said) else next((says for rule, says in _LOOSE if rule.fullmatch(said)), said)


# ---- fixed phrases ----

_SONG = r"(?: (?:it|this|that|the (?:music|song|video|track|stream|podcast|movie|show|audio|playback)|my music|music|(?:this|that) (?:song|video|stream|track)))?"
_IT = r"(?: (?:it|this|that|the window|this window|the current window|this app))?"
_BIT = r"(?: (?:(?:just )?(?:a (?:little|bit)(?: more)?|a little bit(?: more)?|a tad|a notch)|some more|more|again|further))?"
_LOUDNESS = r"(?:it|that|this|(?:the |my )?(?:(?:pc|computer|system|laptop) )?(?:volume|music|sound|video|audio))"
_PC = r"(?:pc|computer|laptop|machine|system)"
_WS = r"(?:workspace|virtual desktop|desktop|work space)"


def _pc(act: str, **more) -> dict:
    return dict(do="pc", act=act, **more)


_FIXED: list[tuple[re.Pattern, dict]] = [(re.compile(p), step) for p, step in (
    (r"(?:go |take me |navigate )?back(?: (?:a|one) page| to the (?:last|previous) page)?|previous page", _pc("back")),
    (r"(?:go |take me |navigate )?forward(?: (?:a|one) page)?", _pc("forward")),
    (r"(?:refresh|reload)(?: (?:it|this|that|(?:the|this) (?:whole )?page|the tab|this tab|the site|the website))?(?: again)?", _pc("reload")),
    (rf"(?:scroll|keep scrolling|page|go)(?: down| further down){_BIT}|scroll", dict(do="scroll", way="down")),
    (rf"(?:scroll|page|go)(?: back)? up{_BIT}", dict(do="scroll", way="up")),
    (r"(?:scroll |go )?(?:all the way |back )?(?:up )?to the (?:very )?top(?: of (?:the|this) page)?|(?:scroll |go )all the way (?:back )?up", dict(do="scroll", way="top")),
    (r"(?:scroll |go )?(?:all the way )?(?:down )?to the (?:very )?bottom(?: of (?:the|this) page)?|(?:scroll |go )all the way down", dict(do="scroll", way="bottom")),
    (r"(?:next|skip)(?: (?:to the )?(?:next )?(?:song|track))|skip(?: this| this one| that| it)?|(?:play )?(?:the )?next (?:song|track)", _pc("next")),
    (r"(?:(?:play |go (?:back )?to )?(?:the )?)?(?:previous|last) (?:song|track)|go back a (?:song|track)", _pc("previous")),
    ("pause" + _SONG, _pc("pause")), ("(?:resume|unpause)" + _SONG + "|play(?: (?:it|music|the music|my music|the video|the song|a song))", _pc("play")),
    (rf"mute(?: (?:it|this|that|(?:the |my )?(?:sound|volume|{_PC}|video|stream|music|audio|speakers?)))?|turn (?:the )?(?:sound|audio) off|turn off (?:the )?(?:sound|audio)|sound off", _pc("mute")),
    (rf"unmute(?: (?:it|this|that|(?:the |my )?(?:sound|volume|{_PC}|video|stream|music|audio|speakers?)))?|turn (?:the )?(?:sound|audio) (?:back )?on|turn on (?:the )?(?:sound|audio)|sound on", _pc("unmute")),
    (r"mute (?:my |the )?(?:mic|microphone)|turn (?:off (?:my |the )(?:mic|microphone)|(?:my |the )(?:mic|microphone) off)", _pc("mute microphone")),
    (r"unmute (?:my |the )?(?:mic|microphone)|turn (?:on (?:my |the )(?:mic|microphone)|(?:my |the )(?:mic|microphone) (?:back )?on)", _pc("unmute microphone")),
    (rf"(?:turn {_LOUDNESS} up|turn up(?: (?:the|my) (?:volume|music|sound|audio))|volume up|louder|make it louder|(?:raise|increase|crank up) the volume){_BIT}", _pc("louder")),
    (rf"(?:turn {_LOUDNESS} down|turn down(?: (?:the|my) (?:volume|music|sound|audio))|volume down|quieter|softer|make it (?:quieter|softer)|(?:lower|decrease|reduce) the volume){_BIT}", _pc("quieter")),
    (rf"(?:turn )?(?:the )?(?:screen )?brightness up{_BIT}|turn up the (?:screen )?brightness{_BIT}|(?:make )?(?:the )?(?:screen )?brighter|make it brighter|(?:brighten|increase|raise) (?:the |my )?(?:screen|display|brightness)", _pc("brighter")),
    (rf"(?:turn )?(?:the )?(?:screen )?brightness down{_BIT}|turn down the (?:screen )?brightness{_BIT}|(?:make )?(?:the )?(?:screen )?(?:darker|dimmer)|make it (?:darker|dimmer)|(?:dim|decrease|lower|reduce) (?:the |my )?(?:screen|display|brightness)", _pc("darker")),
    (r"minimi[sz]e(?: (?:it|this|that|the window|this window|the current window))?|hide (?:the|this) window", _pc("minimize")),
    (rf"(?:maximi[sz]e|full ?size){_IT}", _pc("maximize")),
    (r"(?:unmaximi[sz]e|un maximi[sz]e|restore)(?: (?:it|this|that|the window|this window))?|make (?:the|this) window (?:normal|smaller)(?: again)?", _pc("restore")),
    (r"(?:(?:make |put |get )(?:it |this |that |the video |the window |this window ))?(?:in |on |into |to |go )?(?:in |into |to )?full ?screen(?: (?:it|this|that|mode|the video))?", _pc("full screen")),
    (r"(?:exit|leave|get out of|end|close|quit)(?: the)? full ?screen(?: mode)?|un ?full ?screen(?: (?:it|this|that))?", _pc("leave full screen")),
    (r"close (?:this|that|the|the current) tab|close tab", _pc("close tab")), (rf"close (?:it|this|that|the window|this window|that window|the current window|this app)", _pc("close")),
    (r"(?:reopen|bring back|restore|undo close)(?: (?:the|that|my))?(?: (?:last|closed|last closed))? tab|reopen (?:the )?closed tab", dict(do="key", keys="ctrl+shift+t")),
    (r"(?:(?:go to|switch to|open) (?:the )?|the )?next tab", _pc("next tab")), (r"(?:go to (?:the )?|go back to (?:the )?|switch to (?:the )?|the )?(?:previous|last) tab", _pc("previous tab")),
    (r"(?:open (?:up )?(?:a )?|a )?new tab", _pc("new tab")),
    (r"zoom in(?: a (?:little|bit|little bit)| more)?|make (?:the )?(?:text|page|letters) (?:bigger|larger)", dict(do="key", keys="ctrl+plus")), (r"zoom out(?: a (?:little|bit|little bit)| more)?|make (?:the )?(?:text|page|letters) smaller", dict(do="key", keys="ctrl+minus")),
    (r"(?:reset (?:the )?zoom|zoom (?:reset|to (?:a )?hundred percent|to 100 percent)|normal zoom|actual size)", dict(do="key", keys="ctrl+0")),
    (rf"(?:(?:turn on|switch to|enable|go to|go|use|put (?:my |the )?{_PC} in) )?dark (?:mode|theme)(?: on)?|turn dark mode on|turn off light mode", _pc("dark mode")),
    (rf"(?:(?:turn on|switch to|enable|go to|go|use|put (?:my |the )?{_PC} in) )?light (?:mode|theme)(?: on)?|turn (?:off dark mode|dark mode off)", _pc("light mode")),
    (r"(?:turn on |enable )?night (?:light|mode|color)(?: on)?|turn night light on", _pc("night light on")), (r"(?:turn off|disable) night (?:light|mode|color)|night light off|turn night light off", _pc("night light off")),
    (r"(?:turn on |enable |go )?do not disturb(?: on)?|turn do not disturb on|(?:mute|silence|turn off) (?:my |the |all )?notifications", _pc("do not disturb on")),
    (r"(?:turn off|disable) do not disturb|do not disturb off|turn do not disturb off|(?:unmute|turn on) (?:my |the |all )?notifications", _pc("do not disturb off")),
    (r"(?:turn (?:the |my )?wi ?fi (?:back )?on|(?:turn|switch) on (?:the |my )?wi ?fi|wi ?fi on|enable (?:the |my )?wi ?fi)", _pc("wifi on")), (r"(?:turn (?:the |my )?wi ?fi off|(?:turn|switch) off (?:the |my )?wi ?fi|wi ?fi off|disable (?:the |my )?wi ?fi)", _pc("wifi off")),
    (r"(?:turn (?:the |my )?bluetooth (?:back )?on|(?:turn|switch) on (?:the |my )?bluetooth|bluetooth on|enable (?:the |my )?bluetooth)", _pc("bluetooth on")),
    (r"(?:turn (?:the |my )?bluetooth off|(?:turn|switch) off (?:the |my )?bluetooth|bluetooth off|disable (?:the |my )?bluetooth)", _pc("bluetooth off")),
    (r"(?:(?:take|grab|get|capture|make) (?:a |another )?)?(?:screen ?shot|screen ?grab|print ?screen)(?: of)?(?: (?:the|my) (?:whole |entire )?(?:screen|desktop))?", _pc("screenshot")),
    (r"(?:(?:take|grab|get|capture|make) (?:a )?)?screen ?shot(?: of)? (?:this|it|that|this window|the window|this app|the current window|just this window)", _pc("screenshot", of="window")),
    (rf"lock (?:the |my |this )?(?:screen|{_PC}|session)|lock (?:it|everything) up|lock up", _pc("lock")), (rf"put (?:my |the |this )?{_PC} to sleep|suspend(?: (?:the |my |this )?{_PC})?|send (?:the |my |this )?{_PC} to sleep", _pc("sleep")),
    (r"turn (?:off (?:my |the )?(?:screens?|monitors?|displays?)|(?:my |the )?(?:screens?|monitors?|displays?) off)", _pc("screen off")),
    (rf"(?:restart|reboot) (?:my |the |this )?{_PC}", _pc("restart")), (rf"(?:shut ?down|turn off|power off|switch off) (?:my |the |this ){_PC}|(?:shut|turn) (?:my |the |this ){_PC} (?:down|off)", _pc("shut down")),
    (rf"log (?:me )?out of (?:my |the |this )?{_PC}|log me out", _pc("log out")), (r"empty (?:the |my )?(?:trash(?: can)?|recycle bin|rubbish(?: bin)?|wastebasket)", _pc("empty trash")),
    (r"(?:turn (?:on )?|enable |switch on )?airplane mode(?: on)?|turn airplane mode on", _pc("airplane mode on")), (r"(?:turn off|disable|switch off) airplane mode|(?:turn )?airplane mode off", _pc("airplane mode off")),
    (r"how much battery (?:do i have|is there|is|have i got)(?: left)?|how(?:'s| is) (?:the|my) battery(?: doing)?|what(?:'s| is) (?:the|my) battery(?: at| level)?|battery(?: level| status)?", _pc("battery")),
    (r"how much (?:(?:disk |free )?space|storage)(?: (?:do i have|is|have i got|is there))? (?:left|free)(?: on (?:my|the|this) (?:disk|drive|pc|computer|laptop))?", _pc("disk space")),
    (r"what(?:'s| is) playing|what (?:song|track) is (?:this|playing|that)|what(?:'s| is) this (?:song|track)", _pc("what is playing")),
    (r"(?:show|show me|go to|see) (?:the |my )?desktop|(?:minimi[sz]e|hide) (?:everything|all(?: (?:of )?(?:the |my )?(?:windows|apps))?)", _pc("show desktop")),
    (r"(?:show |show me |open )?(?:the )?(?:activities|overview|task view)|show (?:me )?(?:all|all my|all the|all of my) windows", _pc("overview")),
    (rf"(?:go to |switch to |move to )?(?:the )?next {_WS}|switch {_WS}s?|{_WS} (?:right|down)", _pc("next workspace")), (rf"(?:go to |go back to |switch to |move to )?(?:the )?(?:previous|last) {_WS}|{_WS} (?:left|up)", _pc("previous workspace")),
    (rf"(?:move|send|put|take) (?:it|this|that|the window|this window) (?:over )?(?:to|on) (?:the )?next {_WS}", _pc("move to workspace", to="next")), (rf"(?:move|send|put|take) (?:it|this|that|the window|this window) (?:over |back )?(?:to|on) (?:the )?(?:previous|last) {_WS}", _pc("move to workspace", to="previous")),
    (r"(?:move|send|put|throw|bring|drag) (?:it|this|that|the window|this window) (?:over )?(?:to|on|onto) (?:the |my )?(?:other|second|next) (?:screen|monitor|display)", _pc("other screen")),
    (r"(?:erase|clear|delete|remove|scratch|undo)(?: all)?(?: of)? (?:the text|that text|what (?:you|i)(?: just)? (?:wrote|typed|said))|(?:erase|scratch) (?:that|it)", dict(do="erase")),
    (r"undo(?: (?:it|that|this))?(?: again)?|take (?:it|that) back|put (?:it|them|that|everything) back(?: (?:the way|how) (?:it was|they were))?|undo (?:the last|my last|your last) (?:thing|change|step|one|action)", dict(do="undo")),
    (r"undo (?:everything|all of (?:it|that|them)|it all|all)", {"do": "undo", "all": True}),
    (r"(?:clear|remove|erase|get rid of|hide) (?:the )?(?:marks?|circles?|drawings?|arrows?|numbers|hints|labels)|clear (?:it|that|the screen)", dict(do="unmark")),
)]
_IN_BROWSER = frozenset(("back", "forward", "reload", "ctrl+shift+t", "ctrl+plus", "ctrl+minus", "ctrl+0"))
_ON_WINDOW = frozenset(("minimize", "maximize", "restore", "full screen", "leave full screen", "close", "close tab", "new tab", "next tab", "previous tab", "other screen", "move to workspace"))


def _fixed(said: str) -> dict | None:
    return next((step for rule, step in _FIXED if rule.fullmatch(said)), None)


_LEVEL = re.compile(rf"(?:(?:set|turn|put|bring) )?(?:the |my )?(?:(?:whole |entire )?{_PC}(?:'s|s)? )?(?:volume|sound) (?:up |down |back )?(?:(?:to|at) )?([a-z0-9 ]+?)(?: percent)?|"
                    r"turn (?:it|that|this|the (?:volume|sound|music|video|song|stream)) (?:up |down |back )?(?:to |at )([a-z0-9 ]+?)(?: percent)?|(max|full|maximum|half) volume")
_BRIGHT = re.compile(r"(?:(?:set|turn|put|bring) )?(?:the |my )?(?:(?:screen|display|monitor)(?:'s)? )?brightness (?:up |down |back )?(?:(?:to|at) )?([a-z0-9 ]+?)(?: percent)?|(max|full|maximum|half) brightness")
# "Volume up ten" is ten more than now, and "volume up to ten" is ten
_BY = re.compile(rf"(?:(?:set|turn|put|bring) )?(?:the |my )?(?:(?:whole |entire )?{_PC}(?:'s|s)? |(?:screen|display|monitor)(?:'s)? (?=brightness ))?(volume|sound|brightness) (up|down) (by )?([a-z0-9 ]+?)(?: percent| points?)?")
_OUTPUT = re.compile(r"(?:switch|change|set|move|put|send) (?:the |my )?(?:sound|audio|output)(?: output)? (?:over )?(?:to|through) (?:the |my )?(.+)|(?:use|switch to) (?:the |my )?((?:\w+ )?(?:headphones|headset|speakers|earbuds|airpods))")
_WORKSPACE = re.compile(rf"(?:(?:go|switch|jump|change|take me)(?: back| over)? to )?(?:the )?(?:{_WS}(?: number)? ([a-z0-9]+)|(first|second|third|fourth|fifth|sixth) {_WS})")
_SEND = re.compile(rf"(?:move|send|put|take) (?:it|this|that|the window|this window) (?:over )?(?:to|on) (?:the )?(?:{_WS}(?: number)? ([a-z0-9]+)|(first|second|third|fourth|fifth|sixth) {_WS})")
_TIMES = {"twice": 2, "two times": 2, "three times": 3, "four times": 4, "five times": 5, "a lot": 3, "two pages": 2, "three pages": 3, "four pages": 4, "five pages": 5, "a couple of times": 2, "a couple times": 2, "a few times": 3, "a page": 1, "one page": 1}
_MANY = re.compile(rf"(.+?) ({'|'.join(_TIMES)})")
_UNDO_N = re.compile(r"undo (?:the |my )?last (\w+)(?: (?:things|changes|steps|actions|requests|ones))?")

# ---- numbers to choose by ----

_ORDINALS = ["first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth"]
_CHOSEN = re.compile(r"^(?:(?:click|press|tap|hit|open|choose|take|select|pick|do|use|it's|it is|that's|i mean|i want) )*(?:on )?(?:the )?(?:number |option )?")
_SOUNDS = {"to": 2, "too": 2, "for": 4, "won": 1, "ate": 8}


def pick(text: str, n: int, sure: bool = False) -> int | None:
    """"Three", "number three", "the last one": which of so many, counted from 0. Only asked while numbers are on the screen. sure: not a word that only sounds like a number."""
    said = words.words(text)
    if n < 1 or not said or said[0] in words.AGAINST or "?" in text or words.mentioned(text):
        return None

    def which(t: str) -> int | None:
        if t in _ORDINALS:
            return _ORDINALS.index(t) + 1
        return n if t in ("last", "bottom", "lowest") else 1 if t in ("top", "upper") else None if t in ("half", "halfway", "max", "maximum", "full") else number(t)
    bare = plain(text) or (said[0] if len(said) == 1 else "")
    t = _CHOSEN.sub("", bare)
    i = None if sure else _SOUNDS.get(re.sub(r"^(?:number|option) ", "", bare))         # "to" alone, not "I want to"
    if i and i <= n:
        return i - 1
    i = which(t)
    if i is None:
        i = which(re.sub(r" (?:one|please|there)$", "", t))                             # "the second one", but "twenty one"
    return i - 1 if i is not None and 1 <= i <= n else None


def may_pick(text: str) -> bool:
    """The beginning of an answer to that question, which may still go on: "click number ...", "twenty ..."."""
    t = _CHOSEN.sub("", plain(text) + " ").strip()
    return t in ("", "number", "option") or pick(text, 100) is not None


_NUMBERING = re.compile(r"(?:show|give|put)(?: me)?(?: the| some)? (?:numbers|hints|labels)(?: (?:on|for|over) (?:everything|the screen|the buttons|it))?|number (?:everything|the buttons)|what can i (?:click|press)")


def in_order(rows: list[Row]) -> list[Row]:
    """The way one reads: rows from the top, each from the left."""
    out: list[list[Row]] = []
    for r in sorted((r for r in rows if r.frame), key=lambda r: r.frame.middle[1]):
        if out and abs(out[-1][-1].frame.middle[1] - r.frame.middle[1]) < 12:
            out[-1].append(r)
        else:
            out.append([r])
    return [r for line in out for r in sorted(line, key=lambda r: r.frame.x)] + [r for r in rows if not r.frame]


# ---- looking for something down the page ----

_UNTIL = re.compile(r"(?:please )?(?:scroll|go|keep (?:going|scrolling)|page)(?: (down|up))?(?: the page)? (?:until|till|to where) (?:you|we|i) (?:can )?(?:see|find|get to|reach|hit|come to) (?:the |a |an |my |something about |anything about )?(.+)")
_ON_PAGE = re.compile(r"(?:find|look for|search for|scroll to|jump to|where does it say) (?:the (?:word|words|part|section|bit) (?:about |on |with )?|where it says |the |a |an |any )?(.+?)(?: (?:on|in) (?:this|the) (?:page|window|document|file|text|list|article))")
_SCROLL_TO = re.compile(r"scroll (?:down |up )?to (?:the (?:part|section|bit) (?:about |on |with )?|where it says |the )?(.+)")
_ONWARD = re.compile(r"(?:the )?next (?:one|match|hit|place|result)|next|find (?:the )?next(?: one)?|again|keep looking|not (?:that|this)(?: one)?")
_EDGE = re.compile(r"(?:very )?(?:top|bottom|end|start|beginning)(?: of (?:(?:the|this|that|my) )?(?:page|document|file|window|text|list|article|screen|site|website))?")
_AT_EDGE = re.compile(r"^(?:very )?(?:top|bottom|end|start|beginning)(?: of\b.*)?$|^(?:very )?(?:top|bottom) (?:and|then)\b")
# These are not written there. Somebody has to read the text and think.
_IDEA = re.compile(r"^(?:typos?|mistakes?|errors|bugs|problems|issues|all|every\w*|some\w*|any\w*|how|what|who|why|when|which|whether|if|most|least|best|worst|(?:big|large|high|low|small|long|short|cheap|new|old|late)(?:g|r)?est|latest|"
                   r"(?:first|second|third|fourth|fifth|last|next|\d+(?:st|nd|rd|th)) (?:paragraph|section|part|heading|image|picture|chapter|row|table))\b")


def _on_page(text: str) -> str | None:
    m = _ON_PAGE.fullmatch(clean(text)) or _ON_PAGE.fullmatch(_civil(text))
    return m and m[1]


def _seek(text: str) -> tuple[str, bool] | None:
    """The words to look for, and whether upwards."""
    bare = plain(text)
    if (m := _UNTIL.fullmatch(bare) or _UNTIL.fullmatch(clean(text))) and not _AT_EDGE.search(m[2]) and not _joined_order(m[2]) and not _open_ended(m[2]):
        return m[2], m[1] == "up"
    if (w := _on_page(text)) and not _AT_EDGE.search(w) and not _IDEA.search(w) and not _joined_order(w) and not w.startswith(("my ", "me ")) and len(w.split()) < 9:
        return w, False
    if (m := _SCROLL_TO.fullmatch(bare)) and not _AT_EDGE.search(m[1]) and not _IDEA.search(m[1]) and m[1] not in _ITSELF and not re.match(r"(?:left|right|side|next|previous)\b", m[1]) and not _joined_order(m[1]) and not _open_ended(m[1]):
        return re.sub(r" (?:button|link|checkbox)$", "", m[1]), "scroll up" in bare           # the button does not say that it is one
    return None


def _open_ended(w: str) -> bool:
    return w.split()[-1] in _UNFINISHED


def _joined_order(t: str) -> bool:
    return bool(re.search(r"\b(?:and|then)\b(?: then)? (?:" + _VERBS + r"|drop|attach|use|email|download|upload|install|move|remove|change|replace)\b", t))


def _to_edge(text: str) -> str | None:
    """"Until you reach the end" needs no search."""
    m = _UNTIL.fullmatch(plain(text)) or _UNTIL.fullmatch(clean(text))
    return ("top" if re.search("top|start|beginning", m[2]) else "bottom") if m and _EDGE.fullmatch(m[2]) else None


def says(r: Row, want: str) -> bool:
    """Do these words stand in this row?"""
    t = f" {clean(r.label + ' ' + ('' if r.kind == 'field' else r.value))} "
    w = set(want.split())
    return " " + want in t or 1 < len(w) < 7 and w <= set(t.split())


# ---- windows side by side ----

_SIDE = r"(?:(?:to|on|in|at) )?(?:the )?(left|right)(?:(?: |-)(?:hand )?(?:side|(half)))?(?: (?:of (?:the|my) screen))?(?: (third|two thirds))?(?: of (?:the|my) screen)?"
_TWO = re.compile(rf"(?:(?:put|move|place|snap|tile|show|have|i want) )?(.+?) {_SIDE}(?: and)?(?: then)?(?: (?:put|move|place|snap))? (.+?) {_SIDE}")
_SINGLE = re.compile(rf"(?:put|move|place|snap|tile|dock) (.+?) {_SIDE}")
_BESIDE = re.compile(r"(?:(?:put|show|place|tile|open|have) )?(.+?) (?:and|next to|beside) (.+?)(?: (?:side by side|next to each other|beside each other))|split (?:the |my )?screen (?:between|with) (.+?) and (.+)")
_CORNER = re.compile(r"(?:put|move|place|snap|tile|dock) (.+?) (?:(?:to|on|in|at) )?(?:the )?((?:top|bottom|upper|lower) (?:left|right)|(?:top|bottom) half|middle third|cent(?:er|re)|middle)(?: corner)?(?: of (?:the|my) screen)?")
_CENTER = re.compile(r"cent(?:er|re) (.+)")
_OTHER = re.compile(r"(?:move|send|put|throw|bring|drag) (.+?) (?:over )?(?:to|on|onto) (?:the |my )?(?:other|second|next) (?:screen|monitor|display)")
_BIG = re.compile(r"(maximi[sz]e|minimi[sz]e|un ?maximi[sz]e|full ?screen) (.+)")
_SNAP = re.compile(r"(?:snap|tile|dock)(?: (?:it|this|that|the window|this window))?(?: to)?(?: the)? (left|right)|(left|right) half")
_ITSELF = frozenset(("it", "this", "that", "this window", "that window", "window", "the window", "this one", "that one", "everything", "all", "current window", "this app"))


def _name(s: str) -> str:
    if s in ("the current app", "my current app"):
        return "this app"                             # bare "Current" and "Current app" can still name the app
    s = re.sub(r"^(?:the|my) ", "", s)
    return s if s in _ITSELF else re.sub(r" (?:window|app)$", "", s)        # "the current window" is no app called Current


def _arrange(said: str) -> list[dict] | None:
    def spot(name: str, side: str, size: str | None, half: str | None = None, other: str | None = None) -> dict:
        name = _name(name)
        rest = {"third": "half" if half else "two thirds", "two thirds": "third"}.get(other or "", "half")        # what the other one leaves. A half that was said stays one, if there is room
        return dict(name="" if name in _ITSELF else name, way=f"{side} {size or rest}")
    if len(said) > 100:
        return None
    if m := _BESIDE.fullmatch(said):
        return [spot(m[1] or m[3], "left", None), spot(m[2] or m[4], "right", None)]
    if (m := _TWO.fullmatch(said)) and m[2] != m[6]:
        return [spot(m[1], m[2], m[4], m[3], m[8]), spot(m[5], m[6], m[8], m[7], m[4])]
    # "Move it to the right" may be about a shape in a drawing.
    aim = lambda a: a not in _ITSELF and not a.startswith("the ") or "window" in a or a.endswith(" app")
    if (m := _SINGLE.fullmatch(said)) and (aim(m[1]) or re.search(r"\b(?:half|thirds?|side|screen)\b", said)):
        return [spot(m[1], m[2], m[4])]
    if (m := _CORNER.fullmatch(said)) and aim(m[1]) or m and "screen" in said:
        way = {"center": "center", "centre": "center", "middle": "center"}.get(m[2], m[2].replace("upper", "top").replace("lower", "bottom"))
        return [dict(name="" if _name(m[1]) in _ITSELF else _name(m[1]), way=way)]
    if (m := _CENTER.fullmatch(said)) and "window" in m[1]:
        return [dict(name="" if _name(m[1]) in _ITSELF else _name(m[1]), way="center")]
    if m := _OTHER.fullmatch(said):
        return [dict(name="" if _name(m[1]) in _ITSELF else _name(m[1]), way="other screen")]
    if m := _BIG.fullmatch(said):
        name = _name(m[2])
        if name in ("current window", "this app"):
            name = ""
        elif name in _ITSELF:
            return None
        return [dict(name=name, way="maximize" if m[1].startswith("max") else "minimize" if m[1].startswith("min") else "restore" if m[1].startswith("un") else "full screen")]
    return None


# ---- waiting for something ----

_TELL = r"(?:tell me|let me know|ping me|say something|notify me|give me a shout|warn me|alert me) (?:when|once|as soon as) "
_FINISHED = re.compile(_TELL + r"(?:it|this|that|(?:the|my|this|that) (?:\w+ )?(?:download|upload|export|import|build|install|installation|installer|update|render|rendering|copy|copying|copies|transfer|backup|sync|conversion|scan|compile|test|tests|page|file|files|video|job|progress|progress bar))"
                       r"(?:'s| is| are| has| have| gets)?(?: (?:all|completely))? ?(?:done|finished|finishes|ready|complete|completed|completes|through|over|loaded|loads|ends)")
_APPEARS = re.compile(_TELL + r"(?:it|this|that|the (?:page|window|screen)) (?:says|shows|reads) (?:the word |the words )?(.+)")
_UNWATCH = re.compile(r"(?:stop|quit|you can stop|don't) (?:watching|waiting)(?: (?:it|this|that|for it|for that))?|never mind (?:watching|waiting)")
_LATER = re.compile("^(?:please )?(?:and )?" + _TELL)


def is_later(text: str) -> bool:
    return bool(_LATER.match(clean(text)) or _LATER.match(plain(text)))


# ---- where a command is ----

_HOW = re.compile(r"(?:show me |tell me |explain )?how (?:do i|do you|to|can i|would i|could i|does one) (.+?)(?: (?:here|in here|in this app|with this))?|where (?:do|can) i (?:find )?(.+?)|where(?:'s| is) (?:the )?(.+?)(?: (?:command|menu|option|setting|menu item))")
_LITTLE = frozenset("a an the this that it to my of in on for with me some do and is file window document find something thing turn make".split())


def menu_command(want: str, commands: list[list[str]]) -> list[str] | None:
    """The one menu command these words are about. Every word that matters has to be in its path."""
    def fits(a: str, b: str) -> bool:
        return a == b or min(len(a), len(b)) > 3 and (a.startswith(b) or b.startswith(a))

    def best(w: list[str]) -> list[str] | None:
        hits = []
        for p in commands if w else ():
            if len(p) < 2:
                continue
            all_, last = clean(" ".join(p)).split(), clean(p[-1]).split()
            if all(any(fits(x, y) for y in all_) for x in w) and any(fits(x, y) for x in w for y in last):
                hits.append((10 * sum(not any(fits(x, y) for y in last) for x in w) + sum(y not in _LITTLE and not any(fits(x, y) for x in w) for y in last), p))
        hits.sort(key=lambda h: h[0])
        return hits[0][1] if hits and (len(hits) == 1 or hits[1][0] > hits[0][0]) else None
    all_ = clean(want).split()
    return best([x for x in all_ if x not in _LITTLE - {"file", "window", "document", "find"}]) or best([x for x in all_ if x not in _LITTLE])


_ALOUD = re.compile(r"read (?:this|it|that|the (?:selection|selected text|marked text)|what i(?:'ve| have)? (?:selected|marked))(?: (?:to me|out loud|aloud|out|for me))*")

# ---- a YouTube video ----

_CLIP = r"(?: (?:the|this|that) (?:video|song|clip|movie)| it| this| that)?"
_WAY = r"(ahead|forwards?|back|backwards?)"
_MUCH = re.compile(rf"(skip|go|jump|move|seek|fast forward|forward|rewind)(?: me)?{_CLIP}(?: {_WAY})?(?: (?:by|about|another))* {SPANS}(?: {_WAY})?")
_SOME = re.compile(rf"(skip|jump|fast forward|rewind){_CLIP}(?: {_WAY})?(?: a (?:little|bit|little bit))?")
_MOMENT = re.compile(rf"(?:skip|go|jump|take me|move|seek|fast forward|rewind){_CLIP}(?: (?:ahead|forward|back))? to (?:(\d{{1,2}}(?: \d\d){{1,2}})|(?:the )?(.+?)(?: mark)?)")
_OVER = re.compile(rf"(?:start|play){_CLIP} (?:over|again from the (?:start|beginning)|from the (?:very )?(?:start|beginning))|restart(?: (?:the|this|that) (?:video|song|clip)| it| this| that)|(?:go |take me |skip |jump |rewind )?{_CLIP}(?: )?(?:back )?to the (?:start|beginning)(?: of (?:the|this) (?:video|song|clip))?")
_AD = re.compile(r"skip (?:(?:the|this|that|these|those) )?(?:ads?|adverts?|advertisements?|commercials?)")
_ON = re.compile(r"skip(?: (?:it|this|that|this one|that one))?")
_TUBE = re.compile(r"^(?:https?://)?(?:www\.|m\.)?youtube\.com/(?:watch\?|live/)")
_SKIP = re.compile(r"(?i)skip(?: ads?)?")


def film(said: str) -> dict | None:
    """What these words ask of a video, if one is open."""
    if _AD.fullmatch(said):
        return dict(do="film", skip="ad")
    if _ON.fullmatch(said):
        return dict(do="film", skip="any")
    if _OVER.fullmatch(said):
        return dict(do="film", to=0)
    if (m := _MUCH.fullmatch(said)) and (n := when.seconds(m[3])) is not None:
        way = m[2] or m[m.lastindex] if m.lastindex != 3 else m[2]
        if not way and m[1] in ("go", "move", "jump", "seek"):
            return None                             # "go 30 seconds": which way?
        return dict(do="film", by=round(n) * (-1 if m[1] == "rewind" or (way or "").startswith("back") else 1))
    if (m := _SOME.fullmatch(said)) and (m[2] or m[1] in ("fast forward", "rewind")):
        return dict(do="film", by=-10 if m[1] == "rewind" or (m[2] or "").startswith("back") else 10)
    if m := _MOMENT.fullmatch(said):
        if m[1]:
            n = 0
            for x in m[1].split():
                n = n * 60 + int(x)
            return dict(do="film", to=n)
        n = when.seconds(m[2])
        return dict(do="film", to=round(n)) if n is not None else None
    return None


# ---- naming a thing ----

_AIM = re.compile(r"(?:(click|press|tap|hit|push)(?: on)?|(?:go|take me|bring me|get me|get)(?: back)?(?: over)? (?:to|on)|(?:go)|open(?: up)?|show(?: me)?|switch(?: back| over)? to|check|pull up|bring up|launch|start|start up|run|select|choose) (?:(?:the|my|that|this|a) )?(.+)")
_POINT = re.compile(r"(?:circle|highlight|mark|point (?:at|to)|underline|show me where|where(?:'s| is)|find me)(?: (?:the|my|that|this))? (.+?)(?: is)?")
_CLOSE = re.compile(r"(?:quit|exit|close)(?: out of)? (?:the |my |this |that )?(.+?)(?: (?:app|window|program))?")
_KIND_WORD = re.compile(r" (?:button|link|icon|page|section|option|menu|feed|timeline|screen|tab|field|box|checkbox|channel|chat|conversation|entry)$")
_FILES = frozenset("file folder document picture photo image video screenshot recording pdf folders website site page window app application program".split())
_NO_APP = _FILES | frozenset("timer alarm reminder music song call recording over again it game work dictation dictating listening talking dinner lunch party".split())
_FOLDERS = {"downloads": "Downloads", "documents": "Documents", "pictures": "Pictures", "music folder": "Music", "videos folder": "Videos", "home folder": "Home", "downloads folder": "Downloads", "download folder": "Downloads", "documents folder": "Documents",
            "pictures folder": "Pictures", "trash": "Trash", "desktop folder": "Desktop"}

ENGINES = {"youtube": "https://www.youtube.com/results?search_query=", "twitter": "https://x.com/search?q=", "x": "https://x.com/search?q=", "google": "https://www.google.com/search?q=", "reddit": "https://www.reddit.com/search/?q=",
           "github": "https://github.com/search?q=", "twitch": "https://www.twitch.tv/search?term=", "amazon": "https://www.amazon.com/s?k=", "wikipedia": "https://en.wikipedia.org/w/index.php?search=", "duckduckgo": "https://duckduckgo.com/?q=",
           "flathub": "https://flathub.org/apps/search?q=", "stack overflow": "https://stackoverflow.com/search?q="}
HOMES = {name: "https://" + at for name, at in {
    "twitter": "x.com/home", "x": "x.com/home", "youtube": "www.youtube.com", "gmail": "mail.google.com", "reddit": "www.reddit.com", "github": "github.com", "gitlab": "gitlab.com", "hacker news": "news.ycombinator.com", "chatgpt": "chatgpt.com",
    "claude": "claude.ai", "twitch": "www.twitch.tv", "netflix": "www.netflix.com", "google": "www.google.com", "duckduckgo": "duckduckgo.com", "tiktok": "www.tiktok.com", "instagram": "www.instagram.com", "excalidraw": "excalidraw.com",
    "tldraw": "www.tldraw.com", "figma": "www.figma.com", "canva": "www.canva.com", "notion": "www.notion.so", "linear": "linear.app", "vercel": "vercel.com/dashboard", "stack overflow": "stackoverflow.com", "wikipedia": "en.wikipedia.org",
    "amazon": "www.amazon.com", "ebay": "www.ebay.com", "facebook": "www.facebook.com", "linkedin": "www.linkedin.com", "pinterest": "www.pinterest.com", "whatsapp": "web.whatsapp.com", "telegram": "web.telegram.org",
    "discord": "discord.com/channels/@me", "spotify": "open.spotify.com", "soundcloud": "soundcloud.com", "google docs": "docs.google.com/document/", "google sheets": "docs.google.com/spreadsheets/", "google slides": "docs.google.com/presentation/",
    "google drive": "drive.google.com", "google maps": "www.google.com/maps", "openstreetmap": "www.openstreetmap.org", "google calendar": "calendar.google.com", "google translate": "translate.google.com", "google photos": "photos.google.com",
    "youtube music": "music.youtube.com", "youtube studio": "studio.youtube.com", "gemini": "gemini.google.com", "perplexity": "www.perplexity.ai", "hugging face": "huggingface.co", "openai": "openai.com", "anthropic": "www.anthropic.com",
    "product hunt": "www.producthunt.com", "photopea": "www.photopea.com", "flathub": "flathub.org", "arch wiki": "wiki.archlinux.org", "mastodon": "mastodon.social", "bluesky": "bsky.app", "outlook": "outlook.live.com", "proton mail": "mail.proton.me"}.items()}
# How a site calls itself in the title of a tab, where that is not its name
_TITLES = {"twitter": r" x$", "x": r" x$", "gmail": r"\bgmail$", "hacker news": r"hacker news$"}

_WHERE = "|".join(sorted(ENGINES, key=len, reverse=True))
_IN_BOX = r"(?: (?:in|on|with|using) (?:the |this |that )?search (?:box|bar|field))?"
_BOXED = re.compile(r"\bsearch (?:box|bar|field)\b")
_TRAILS = re.compile(r"(?i)(?:\.\.+|…)\W*$|\b(?:for|some|a|an|the|to|and|or|like|uh|um|uhm|in|on|at|from|of|with|by|about|my)\W*$")
_HUNT = re.compile(rf"(?:search|look)(?: up)?(?: (?:(?:on|in) )?({_WHERE}))?{_IN_BOX} for (.+?){_IN_BOX}(?: on ({_WHERE}))?|search(?: up)? (?!for\b)(.+?){_IN_BOX}(?: on ({_WHERE}))?|look up (.+?) on ({_WHERE})|(google) (.+)")
_ODD = re.compile(r"[+#@$%&/\\*=<>]")                       # "C++" does not survive being cut to plain words
_QUESTION = re.compile(r"^(?:what|what's|who|who's|how|why|where|where's|when|which|is|are|do|does|did|can|could|will|would|should|tell|read)\b")
_SPELLED = re.compile(r"(?i)^\W*(?:(?:hey|terp|can you|could you|please|just|now|ok|okay)[ ,]+)*(?:open|go to|take me to|bring up|pull up)(?: up)? ((?:https?://)?(?:[a-z0-9-]+(?:\.| dot ))+(?:com|org|net|io|ai|gg|dev|app|fun|tv|xyz|co|so|us|uk|edu|gov|de|fr|es|it|pt|br|eu|ch|at|nl|info|me))(?: (?:for me|please))*\W*$")
_NO_SEARCH = re.compile(r"(?:(?:on|in|up|the|for) )*(?:it|this|that|these|those|him|her|them|one|something|anything|stuff|things?|up|on|here|bar|box|field|web|internet|(?:this|that|these|those) \w+)?(?: (?:up|on|here|else))*")
_HUMS = re.compile(r"(?<![\w'’])(?:[Uu]m+|[Uu]h+m*|[Ee]rm+|[Hh]mm+)(?![\w'’])\s*")
_QUOTED = re.compile(r"[\"“”]([^\"“”]+)[\"“”]")
_CLIPPED = re.compile(r"(?i)['‘](?:\d\ds?|n|til|cause|em|twas|tis|round|bout)\b")         # an apostrophe, no quotation mark: '80s music, the class of '84, rock 'n roll
_STAND = "quotedwords"
_ENTERED = re.compile(r" and (?:hit|press) (?:enter|return)$")


def spelled(text: str) -> str | None:
    """"Go to tradingview dot com": the address itself, or nothing."""
    m = _SPELLED.match(text.strip())
    return "https://" + re.sub(r"(?i) dot ", ".", re.sub(r"(?i)^https?://", "", m[1])).lower() + "/" if m else None


_ITEM = r"(first|second|third|fourth|fifth|1st|2nd|3rd|top)"
_NTH = re.compile(rf"(?:play|open(?: up)?|click(?: on)?|watch|select|pick|choose|put on|start|show me|go to) (?:the |that )?{_ITEM}(?: (?:one|video|result|post|tweet|link|stream|song|track|thread|clip|short))?")
_FIRSTS = {"first": 0, "1st": 0, "top": 0, "second": 1, "2nd": 1, "third": 2, "3rd": 2, "fourth": 3, "fifth": 4}
# On these sites a result is a link of this form. Anywhere else, which one is "the first" is for the model to say.
_ITEMS = [(re.compile(r"//(?:www\.|m\.)?youtube\.com"), re.compile(r"youtube\.com/(?:watch\?v=|shorts/)([\w-]{6,})")), (re.compile(r"//(?:x|twitter)\.com"), re.compile(r"/status/(\d+)$")), (re.compile(r"//(?:www\.)?reddit\.com"), re.compile(r"/comments/(\w+)"))]
_PAID = re.compile(r"googleadservices\.com/|doubleclick\.net/|/aclk\?")


def _nth(n: int, rows: list[Row], url: str) -> Row | None:
    """The nth result on the page, by the form its links have on this site, without the adverts."""
    rule = next((item for site, item in _ITEMS if site.search(url or "")), None)
    if not rule or any(clean(r.label) in ("sponsored", "ad", "promoted", "my ad center") or _PAID.search(r.url) for r in rows):
        return None                                 # what is beside an advert can belong to it
    here, found = rule.search(url), {}
    for r in rows:
        m = rule.search(r.url) if r.kind == "link" and r.enabled else None
        if m and not (here and m[1] == here[1]):    # a video's own page links to itself
            if m[1] not in found or len(r.label) > len(found[m[1]].label):
                found[m[1]] = r                     # its title rather than its picture
    return list(found.values())[n] if n < len(found) else None


# ---- more than one thing in a sentence ----

_VERBS = (r"(?:hit|press) (?:play|pause|enter|return)|rewind|untick|uncheck|tick|fast forward|unmute|unpause|tell|open|go|click|play|search|scroll|refresh|reload|pause|read|write|close|quit|show|find|type|press|turn|what|give|like|check|look|summarize|explain|mute|skip|drag|move|switch|"
          r"let me know|see|describe|full ?screen|maximi[sz]e|minimi[sz]e|put|make|set|start|post|send|reply|delete|buy|follow|launch|lock|take|undo|remind|wake|snap|tile|copy|paste|save|rename|zoom")
# One of what was found: "pick a song", "choose the second one". But "compare and choose a laptop" is all one search.
_RESULT = r"(?:(?:the|a|an|any|some|me|one of) )*(?:\w+ )?(?:ones?|songs?|videos?|results?|links?|tracks?|playlists?|albums?|mix|something|whatever|first|second|third|last)\b"
_THEN = re.compile(rf"(?i)[\s,.;]*\b(?:and then|and|then)\b,?\s+(?=(?:(?:can|could) you |please |also |just |go ahead and |maybe )*((?:pick|choose|select)(?= {_RESULT})|(?:{_VERBS})\b))")
_NEXT_ORDER = r"(?:(?:can|could) you |please |also |just |then |now )*(open|go to|click|play|pause|search|scroll|close|switch|mute|refresh|reload|tell me|read|show me|press|maximi[sz]e|minimi[sz]e|turn|set)\b"
_SENTENCE = re.compile(rf"(?i)[.!;]+\s+(?={_NEXT_ORDER})")
_FIRM = re.compile(r"^(?:open|launch|go to|go back|click|play|pause|search|scroll|close|switch to|mute|unmute|refresh|reload|turn|set|maximi[sz]e|minimi[sz]e)\b")
_AFTER_SEARCH = frozenset(("tell", "open", "click", "play", "read", "scroll", "what", "summarize", "explain", "give", "pick", "choose", "select", "hit play", "press play"))
# Words to be written, a note, and something for a list run to the end of what is said. None of these is taken apart.
_WHOLE = re.compile(r"(?i)^\W*(?:(?:hey|ok|okay|terp|can you|could you|please|also|and|now|so|um|uh|just)\W+)*(?:(?:type|dictate)\b|write\b(?=\W*[\"“:])|(?:(?:take|make|leave)(?: me)? (?:a|another)(?: quick| new)? note\b|jot (?:this |that )?down\b|write (?:this|that) down\b|note to (?:self|myself)\b)\W*\w|"
                    r"(?:add|put(?! on\b))\b(?:(?!\b(?:check)?lists?\b).)*\b(?:to|on) (?:my|our|the)(?: [\w'-]+){0,3} (?:check)?list\W*$)", re.S)
_TYPE_THEN = re.compile(r"(?i)[\s,.;]*\b(?:and then|and|then)\b,?\s+(?=(?:hit|press) (?:enter|return|tab)\W*$)")


def parts(text: str) -> list[str]:
    """"Open Hacker News and tell me the top story" is two requests, "search for salt and pepper" is one."""
    said = plain(text)
    if re.match(r"remind me |(?:in .+ )?remind me ", said) or len(_arrange(said) or ()) == 2 or _KEEPS.match(text.strip()):
        return [text]                               # "remind me in ten minutes to check the page and tell Ada": all of it is for then. "Put Firefox left and move Notes right": both or none
    if _WHOLE.match(text):
        m = _TYPE_THEN.search(text)
        return [text[:m.start()], text[m.end():]] if m else [text]
    if (other := _foreign_parts(text)):
        return other
    out, at, hunting = [], 0, bool(_HUNT.match(said))
    quoted = [m.span() for m in _QUOTED.finditer(text)]
    # In "'80s music and open the kids' page" those are two apostrophes.
    # A title like "'80s and play the next song'" ends at a query boundary.
    sought = []
    for literal in _SEARCH_LITERAL.finditer(text):
        if _CLIPPED.match(literal[0]):
            tail = text[literal.end():]
            if not (re.fullmatch(r"[.!?,;\s]*", tail) or _THEN.match(tail) or _SENTENCE.match(tail)
                    or re.match(rf"(?i)\s+on (?:{_WHERE})\b", tail)):
                continue
        sought.append(literal.span())
    # "Open Discord. Click general." The first has to be a command: "my sister moves on Monday. Write her a card" is one request.
    ends = list(_SENTENCE.finditer(text)) if _FIRM.match(said) else []
    for m in sorted([*_THEN.finditer(text), *ends], key=lambda m: m.start()):
        if m.start() <= at or any(a < m.start() < b for a, b in (sought if hunting else quoted)):
            continue
        # "Search for give and take examples": a bare "and" can belong to what is looked for, "and also mute it" not. In the first search "then" can, too, unless that ended with a quotation mark
        bare, ended = re.fullmatch(r"(?i)[\s,]*and\s+", m[0]) and m.end() == m.start(1), any(m.start() == b for _, b in sought)
        if hunting and m[1].lower() not in _AFTER_SEARCH and (bare and not ended if out else bare or not ended):
            continue
        out.append(text[at:m.start()])
        at = m.end()
        hunting = bool(_HUNT.match(plain(text[at:])))
    return [p for p in out + [text[at:]] if plain(p)] or [text]


def _foreign_parts(text: str) -> list[str] | None:
    """"Abre Firefox y maximiza la ventana". Only when every one of them is a command."""
    if len(text) > 160 or not re.search(r"(?i)[\s,](?:und|dann|y|luego|et|puis|e|depois|poi)\s", text):
        return None
    got = [p.strip(" ,") for p in re.split(r"(?i)[\s,]+(?:und dann|und|dann|y luego|y|luego|et puis|et|puis|e depois|depois|e poi|poi|e)\s+", text)]
    return got if len(got) > 1 and all(words.english(p) for p in got) else None


# ---- by itself, until told ----

_ROLL = re.compile(r"^(?=(?:scroll|keep|continue|start|begin|auto ?scroll|slowly|automatically|continuously|go)\b)(?=.*\b(?:auto ?)?scroll(?:ing)?\b)(?=.*(?:\b(?:keep|continue|start|begin|auto|autoscroll|automatically|continuous|continuously|constantly|slowly|smoothly|non ?stop|forever)\b|"
                   r"\buntil (?:i|you hear)\b|\b(?:by itself|on (?:its|your) own)\b)).+$")
_ROLL_NOT = re.compile(r"\b(?:and|then|but|find|see|look|tell|don't|why|how|what)\b")
_PACE = re.compile(r"(?:(?:go|scroll|make it(?: go)?|keep going) )?(?:a (?:little|bit|little bit) |much |way |even )?(faster|slower|quicker)(?: (?:a (?:little|bit)|a little bit))?|(speed|slow)(?: (?:it|this|that))? (?:up|down)|slow it down")


def rolls(text: str) -> bool:
    said = plain(text)
    w = said.split()
    return bool(_ROLL.match(said)) and len(w) <= 18 and w[-1] not in _UNFINISHED and not _ROLL_NOT.search(said)


# ---- things to keep ----

_POL = r"(?:(?:please|hey|ok|okay|and|also|terp),? )*"
_TAIL = r"(?:,? (?:again|any ?more|ever|please|from now on|thanks|thank you))*[.!]*"
_KEEPS = re.compile(rf"(?i)^{_POL}(?:remember|keep in mind|don['’]t forget|make a note|(?:when|whenever|every time|if) i say)\b")
_NOTE = re.compile(rf"(?i){_POL}(?:remember|keep in mind|don['’]t forget|make a note|note)(?: that|:|,)? (?!to\b|me\b|when\b|how\b|what\b|where\b|who\b|why\b|this\b|it\b|the time\b)(.+?)[.!]*")
_JOT = re.compile(rf"(?i){_POL}(?:take a note|make a note|note to self|note)(?: that[,:]? |:|,) *(.+?)[.!]*")
_AS_IT_IS = re.compile(r"[a-zµμ]+[A-Z]|[cdkmnµμ][mgl]\b")      # pH, kW, iPhone, mm: a capital in front would make another word or unit of it
# "Forget it" ends something, "forget the milk" is anything, and an alarm is no note. Which note is meant, services/notes.py finds, and says if there is none.
_DROP = re.compile(rf"(?i){_POL}(?:forget|stop remembering|don['’]t remember) (?:that(?= (?:i|i['’]\w+|my|we|our|he|she|they|his|her|their|it|the|there)\b| \w+ (?:is|are|was|has|likes|lives|works|wants)\b)|the (?:note|fact) (?:that|about)|what (?:i|you) (?:said|told you|know) about) (?!(?:one|bit|part|last|thing|timer|alarm|reminder)\b)(.+?)(?: any ?more)?[.!]*")
_PHRASE = re.compile(rf"(?i){_POL}(?:when|whenever|every time|if) i say [\"“'‘]?([^,\"”“:]{{2,40}}?)[\"”'’]?[,:][\"”]? *(?:then |please |you should |i want you to |do this:? )*(.+?)[.!]*")
_ORDERS = r"(?:open|go|close|click|press|play|pause|search|scroll|switch|set|turn|mute|unmute|show|start|stop|quit|tell|read|write|type|find|take|lock|make|put|check|bring|minimi[sz]e|maximi[sz]e|enable|disable|launch|resume|refresh|give|remind)"
_BETWEEN = re.compile(rf"(?i)[,;]? (?:and then|then|and) (?={_ORDERS}\b)|[,;] *(?={_ORDERS}\b)")
# What it stays out of. "Never" is meant for good; "don't look at the price" may only be about now, so that counts for an app or a site.
_SHUT = re.compile(rf"(?i){_POL}(?:(never(?: ever)?|(?:don['’]?t|do not) ever) look (?:at|into|inside)|(?:don['’]?t|do not|stop) look(?:ing)? (?:at|into|inside)|(?:stay|keep) out of) (.+?)({_TAIL})")
_PRIVATE = re.compile(rf"(?i){_POL}(?:(this (?:window|app|site|website|page|tab)) is private|keep (this (?:window|app|site|website|page|tab)) private){_TAIL}")
_REOPEN = re.compile(rf"(?i){_POL}(?:you (?:can|may)|you['’]re allowed to|you are allowed to|it['’]?s (?:ok|okay|fine) to) look (?:at|into|inside) (.+?),? again[.!]*|{_POL}(.+?) (?:is not|isn['’]?t) private(?: any ?more)?[.!]*")
_SHUT_LIST = re.compile(r"what(?:'s| is| do you keep) private|what (?:do you stay out of|don't you look at|do you not look at|are you not looking at|are you not allowed to look at)")
_NO_NAME = frozenset("me him her them us you screen display everything anything all way up down trouble touch sight reach mind window app site page".split())


def _private_name(t: str) -> str | None:
    n = re.sub(r"(?i)^(?:the |my |our )|(?: (?:app|website|site|web site|page|window|windows))$", "", t.strip(" \"“”")).strip()
    n = re.sub(r"(?i) dot (?=[a-z]{2,}$)", ".", n)
    w = clean(n).split()
    if w and w[0] in ("this", "that", "it", "here"):
        return None if len(w) > 2 else "this app" if "app" in clean(t).split() else "this"
    return None if not w or len(w) > 5 or len("".join(w)) < 3 or len(w) == 1 and w[0] in _NO_NAME else n


def _privacy(t: str) -> dict | None:
    if _SHUT_LIST.fullmatch(clean(t)):
        return dict(do="private", list=True)
    if "?" in t:
        return None
    if (m := _PRIVATE.fullmatch(t)) and (n := _private_name(m[1] or m[2])):
        return dict(do="private", name=n, sure=True)
    if (m := _REOPEN.fullmatch(t)) and (n := _private_name(m[1] or m[2])):       # "my account is not private" is only a remark, unless that name is on the list
        return {"do": "private", "name": n, "off": True, "sure": bool(m[1]) and not n.startswith("this")}
    if (m := _SHUT.fullmatch(t)) and (n := _private_name(m[2])):
        sure = bool(m[1]) or n.startswith("this") or bool(re.search(r"\w\.[a-z]{2,}$", n)) or bool(re.search(r"(?i)\b(?:again|any ?more|ever|from now on)\b", m[3] or "") or re.search(r"(?i) (?:app|website|site)$", m[2]))
        return dict(do="private", name=n, sure=sure)
    return None


def _capital(note: str) -> str:
    return note if _AS_IT_IS.match(note) else note[0].upper() + note[1:]


def kept(text: str) -> Step | None:
    """"Remember that ..." and "when I say ..., do ...": these have a fixed shape, so they need no model. Only for finished sentences."""
    t = text.strip()
    if len(t) > 1000:
        return None
    if p := _privacy(t):
        return Step(p)
    if m := _PHRASE.fullmatch(t):
        name = clean(m[1])
        if not name or len(name.split()) > 5 or words.is_stop(name) or words.verdict(name):
            return None
        goals = [g for g in (x.strip() for x in _BETWEEN.split(m[2])) if g]
        return Step(do="routine", name=name, goals=goals) if goals else None
    if "?" not in t and len(_pieces(t)) == 1 and (m := _DROP.fullmatch(t)) and not _TRAILS.search(t) and len(clean(m[1])) > 2 and not re.match(r"(?:(?:i|we) (?:just |ever )?(?:said|asked|told|mentioned|wrote|did|talked)|(?:it|this) (?:ever )?happened)\b", clean(m[1])):
        return Step(do="forget", note=_capital(m[1]))
    if "?" not in t and len(_pieces(t)) == 1 and (m := _JOT.fullmatch(t) or _NOTE.fullmatch(t)) and not _TRAILS.search(t) and len(clean(m[1])) > 2 and clean(m[1]) not in ("this", "that", "that's", "that'll", "that'd", "these", "those", "him", "her", "them", "forget"):
        return Step(do="remember", note=_capital(m[1]))
    return None


def _pieces(t: str) -> list[str]:
    return _THEN.split(t)[::2]


# ---- words to be written, and keys ----

_TYPE = re.compile(r"(?is)^\W*(?:(?:hey|ok|okay|terp|can you|could you|please|also|and|now|then|just)\W+)*(type|write)(?: (?:down|out|the words?))?\s*(:|,)?\s+(.+?)\s*$")
_INTO = re.compile(r"(?i)^(.+?) (?:in|into|to) (?:the |my )?([\w' ]{2,30}?) (?:field|box|bar|input)[.!]*$")
_OPENERS = re.compile(r"(?i)^(?:hi|hello|hey|dear|thanks|thank you|yes|no|okay|ok|sure|sorry|good (?:morning|afternoon|evening|night)|see you|on my way|best regards|kind regards|cheers|congratulations|i|i'm|i’m|i'll|we|we're)\b")
_ABOUT = re.compile(r"(?i)^(?:a|an|the|my|your|his|her|their|our|me|him|them|to|about|some|something|that|this|it|what|whatever|everything|how|why|in|into|on|here|faster|slower|more|less|with|for|up|two|three|four|five|\d+ (?:words|lines|sentences|paragraphs)|code|python|sql)\b")
_KEYS = {"enter": "enter", "return": "enter", "escape": "escape", "esc": "escape", "tab": "tab", "space": "space", "space bar": "space", "spacebar": "space", "backspace": "backspace", "page down": "pagedown", "page up": "pageup", "home key": "home", "end key": "end",
         "up arrow": "up", "down arrow": "down", "left arrow": "left", "right arrow": "right", "arrow up": "up", "arrow down": "down", "arrow left": "left", "arrow right": "right", "shift tab": "shift+tab"}
_KEYS |= {f"f{n}": f"f{n}" for n in range(1, 13)}
_KEY = re.compile(r"(?:press|hit|tap|push) (?:the )?(.+?)(?: key)?(?: (twice|two times|three times|four times|five times))?")
_COMBO = re.compile(r"((?:control|ctrl|alt|shift|super)(?: (?:control|ctrl|alt|shift|super))*) (?:plus )?([a-z0-9]|" + "|".join(sorted(_KEYS, key=len, reverse=True)) + ")")
_COPY = [(re.compile(p), keys) for p, keys in (
    (r"copy (?:it|this|that|the selection|(?:the |my )?selected text|what i(?:'ve| have)? (?:selected|highlighted|marked)|the highlighted text)|copy", "ctrl+c"), (r"cut (?:it|this|that|the selection|the selected text)", "ctrl+x"),
    (r"paste(?: (?:it|this|that|what i copied))?(?: (?:here|in here|in there))?", "ctrl+v"), (r"select (?:all|everything|all of it|all the text)(?: (?:here|in here))?", "ctrl+a"))]
_SHELLS = re.compile(r"(?i)terminal|konsole|kitty|alacritty|foot|xterm|wezterm|ghostty|tilix|ptyxis|gnome-console|kgx")


def _typed(text: str, screen, rows) -> dict | None:
    """"Type hello": the words as they were said. "Write a poem" is something to think about, and so is anything without a text box under the cursor."""
    m = _TYPE.match(text)
    if not m or screen is None:
        return None
    return _type_words(m[3], screen, rows, m[1].lower() == "write", bool(m[2]))


def _writing_to_file(text: str) -> bool:
    for m in re.finditer(r"(?i)\b((?:to|in|into)(?: (?:a|the|my|this))?) (\S+)", text):
        word = m[2].rstrip(".,;!?")
        # A bare recipient can be a dotted handle. "Into" or a determiner
        # still points at a destination, even when its name begins with @.
        if m[1].casefold() == "to" and re.fullmatch(r"@[\w.-]+", word):
            continue
        # Match the whole token: a decimal or handle is text, but 12.50.csv
        # and @team/notes.txt still name destinations.
        if re.fullmatch(r"(?i)(?:[^@/\\]+@[^@/\\]+|https?://\S+|(?:[a-z]\.)+[a-z]|\d{1,2}/\d{1,2}(?:/\d{2,4})?"
                        r"|[+\-−]?[$£€¥]?\d+(?:,\d{3})*\.\d+(?:[ap]\.?m)?)", word):
            continue
        if word.casefold() in ("file", "document") or "/" in word or "\\" in word or re.fullmatch(r"\S+\.\w+", word):
            return True
    return False


def _typing_clauses(text: str) -> list[str]:
    # Only for classification. Keep a title with its name and preserve the
    # original text for typing, including punctuation and abbreviations.
    text = re.sub(r"(?i)\b(dr|mr|mrs|ms|prof|rev)\.(?=\s+\w)", r"\1", text)
    return [clean(c) for c in re.split(r"[.!?;]+\s+", text)]


def _schedule(at: str) -> bool:
    """A day, optionally followed by its calendar date and a time."""
    at = re.sub(r"(?<=\d)(?=[ap]m\b)", " ", at)
    day = when.DAY.match(at.removeprefix("next "))
    if at.startswith("next ") and not (day and day["week"]):
        return False
    if day:
        at = day.string[day.end():].strip()
        if day["week"] and (date := when.DAY.match(at)) and (date["mon"] or date["mon2"]):
            at = at[date.end():].strip()
    return not at or bool(when.TIME.fullmatch(at))


def _statement(said: str, *, note: bool = False) -> bool:
    """Look for a predicate after a short subject. Notes also permit shorthand."""
    rest = re.sub(r"^(?:the|this|that|my|our) ", "", said)
    if _ABOUT.match(rest) or _QUESTION.match(rest):
        return False
    for i in range(3):
        word, _, rest = rest.partition(" ")
        if not rest or word in _UNFINISHED or word == "about":
            return False  # don't borrow a predicate from the topic of a request
        if i and (word in ("i", "we", "you", "he", "she", "it", "they") or _QUESTION.match(word)):
            return False  # a new subject, as in "the steps I have to follow"
        if re.match(r"(?:is|are|was|were|has|have|had|will) \w", rest):
            return True
        if not note:
            continue  # “Click Save changes at noon” is still an instruction
        # A request for content needs a clear predicate (“steps are complete”).
        # A participle alone can just qualify that content (“steps required”).
        if word in ("steps", "instructions", "directions", "details", "requirements", "materials"):
            return False
        if re.fullmatch(r"[a-z]{3,}ed", rest):
            return True
        # Accept a shorthand schedule only with a day or time, not an infinitive.
        if m := re.fullmatch(r"(?:[a-z]{3,}(?:ed|s) (?:to|at|on|in|for|from|by)|at) (.+)", rest):
            return _schedule(m[1])
    return False


_REQUEST = re.compile(r"\b(?:please|(?:can|could|will|would) you) (?:(?:also|just|now|please) )*")
_REPORTED = re.compile(r"(?:(?:the|my|our|your) )?\w+ (?:said|says|asked|wrote|replied|(?:hear|heard) (?:\w+ ){1,3}(?:say|ask)(?:ing)?) "
                       rf"(?={_REQUEST.pattern})")


def _another_instruction(text: str, clauses: list[str], screen) -> bool:
    if _THEN.search(text):
        return True
    for i, clause in enumerate(clauses):
        # Speech recognition can omit punctuation. Exempt only a request
        # immediately attributed to a speaker within this same sentence.
        speaker = _REPORTED.match(clause)
        for m in _REQUEST.finditer(clause):
            if not (i or m.start()) or speaker and speaker.end() == m.start():
                continue
            tail = clause[m.end():]
            if re.match(rf"{_ORDERS}\b", tail) or _keys(tail):
                return True
        # A lone key command can be dictated. A second one needs clarification,
        # regardless of which verb the keyboard shortcut recognizes.
        for j, part in enumerate(re.split(r" (?:and|then) ", clause)):
            if (i or j) and _keys(plain(part)):
                return True
        if not i or not (m := re.match(_NEXT_ORDER, clause)):
            continue
        tail = clause[m.start(1):]
        if (_FIRM.match(plain(clauses[0]))
                or re.fullmatch(r"(?:open|close|switch to|click) (?:the )?[\w.-]+(?: app| window| tab)?", tail)
                or (tail.startswith("click ") and not _statement(tail)) or match(tail, screen=screen)):
            return True
    return False


def paused_type(prefix: str, rest: str, screen) -> Step | None:
    """Only the requested literal. An ambiguous continuation is never run."""
    verb = words.typing_start(prefix)
    if not verb or not clean(prefix).endswith(verb) or not rest.strip() or len(rest) > 1000:
        return None
    # The modifier itself can follow the pause. Keep “out of stock” and
    # quoted modifiers literal, just as we keep a quoted command literal.
    what = rest.strip()
    modifier = re.match(r"(?i)(the words?|down)[:,]?\s+(.+)", what)
    if modifier and (verb == "write" or modifier[1].lower() != "down"):
        what = modifier[2]
    clauses = _typing_clauses(what)
    if not _QUOTED.fullmatch(what.strip(" .!")) and (_writing_to_file(what) or _another_instruction(what, clauses, screen)):
        return None
    # “Write” ... “Close the window” is a literal. A style or composition
    # request such as “like a pirate” still needs clarification.
    # “Down” is part of the verb, not proof that what follows is literal.
    # A lone key command is a valid example to dictate, never a key to send.
    exact = modifier and modifier[1].casefold() != "down"
    said = clean(what)
    write = verb == "write" and not exact and not (_FIRM.match(said) or _keys(said))
    note = write and modifier is not None and _statement(clauses[0], note=True)
    # “My friend said please ...” is reported speech even with a topic opener.
    reported = verb in ("type", "type in") and bool(_REPORTED.match(clauses[0]))
    step = _type_words(what, screen, lambda: screen.rows, write, note or reported or prefix.rstrip().endswith(":"))
    return Step(step) if step and step["do"] == "type" else None


def _type_words(what: str, screen, rows, write: bool, colon: bool) -> dict | None:
    q = _QUOTED.fullmatch(what.strip(" .!"))
    if q:
        what = q[1]
    elif _QUOTED.search(what) or not colon and (_ABOUT.match(what) or write and not _OPENERS.match(what)) or _TRAILS.search(what) or "?" in what and write:
        return None
    if not q and (_joined_order(clean(what)) or re.search(r"(?i)\b(?:and|then|but) (?:send|post|save|submit|don't|do not|not)\b", what)):
        return None
    if not q and (at := _INTO.match(what)):
        row = next((r for r in [_one_field(at[2], rows())] if r), None)
        return dict(do="set", id=row.id, value=at[1]) if row else None
    if not q and (at := re.match(r"(?i)(.+) in(?:to)? ([\w ]+)\W*$", what)) and (row := _one_field(at[2], rows())):         # "type milk in notes", and Notes is a box here
        return dict(do="set", id=row.id, value=at[1])
    if not q and re.search(r"(?i)\b(?:in|into) (?:the|this|that|my)\b[^.,]*$", what):
        return None
    try:
        box = screen.focused()
    except Exception:
        return None
    if box is None or not box.holds_text or box.secret or not box.enabled:
        return None
    if not q and re.fullmatch(r"[^.!?]+\.", what) and len(what.split()) < 4:
        what = what[:-1]                            # the ears put a full stop behind everything
    return dict(do="type", text=what)


def _one_field(name: str, rows: list[Row]) -> Row | None:
    want = clean(name)
    hits = [r for r in rows if r.holds_text and r.enabled and not r.secret and (clean(r.label) == want or clean(r.hint) == want or words.lead(r.label) == want)]
    if want == "search" and not hits:
        return _search_box(rows)
    return hits[0] if len(hits) == 1 else None


def _keys(said: str) -> list[dict] | None:
    m = _KEY.fullmatch(said)
    if not m:
        return None
    if c := _COMBO.fullmatch(m[1]):
        mods = sorted({"control": "ctrl"}.get(x, x) for x in c[1].split())
        keys = "+".join([*mods, _KEYS.get(c[2], c[2])])
    else:
        keys = _KEYS.get(m[1])
    return [dict(do="key", keys=keys)] * _TIMES.get(m[2] or "", 1) if keys else None


# ---- timers ----

_CANCEL = re.compile(r"(?:cancel|stop|delete|remove|clear|kill|turn off|end|drop|forget)(?: (?:the|my|that|this))?(?: (.+?))? (timer|alarm|reminder)(?: (?:for|to|about) (?:the |my )?(.+))?|(?:cancel|stop|delete|remove|clear|turn off) (?:all|all of|every one of)(?: (?:the|my))? (timers|alarms|reminders)")
_BY_DAY = re.compile(rf"(?:(?:this|the|next|first|second|third|other|early|late|earlier|later|daily|weekday|weekend|{'|'.join(when.PARTS)}|today|tonight|tomorrow|{'|'.join(when.DAYS)})(?:'?s)?(?: |$))+")
_SNOOZE = re.compile(rf"snooze(?: (?:it|that|this|the (?:alarm|timer|reminder)))?(?: for {SPANS})?")
_LEFT = re.compile(r"how (?:long|much time|much)(?: longer)?(?: is| do i have| have i got|'s)?(?: left| remaining)?(?: (?:on|for|in) (?:the |my )?(?:\w+ )?timers?)|(?:what|which) (?:timers?|alarms?|reminders?) (?:do i have|are (?:there|running|set|on))|(?:show|list|read)(?: me)? (?:the |my |all )*(?:timers|alarms|reminders)|(?:when does|when will) (?:the|my) timer (?:go off|end|ring)|"
                   r"how (?:long|much time|much longer) (?:is|do i have|have i got|(?:is )?there) left|how much time (?:left|remains|is remaining|is there left)|how many minutes (?:are|do i have|have i got) left|time left")


def _timer(said: str, text: str, now: dt.datetime, full: bool) -> dict | None:
    # plain() turns both ".5 minutes" and "-5 minutes" into "5 minutes".
    if re.search(rf"(?<!\w)(?:[-−–—]\s*|[.,])\d+[- ]+{when.UNIT}\b", text, re.I):
        return None
    spell = lambda what: ("to " + words.original(what[3:], text)) if what.startswith("to ") else words.original(what, text)
    if m := _SNOOZE.fullmatch(said):
        n = when.seconds(m[1]) if m[1] else 600
        return dict(do="timer", snooze=n / 60 if n % 60 else round(n / 60)) if n and n >= 60 else None
    if _LEFT.fullmatch(said):
        return dict(do="timer", list=True)
    if (m := _CANCEL.fullmatch(said)) and not JOINED.search(said):
        if m[4]:
            return dict(do="timer", cancel="all " + m[4])
        name = " ".join(x for x in (m[1], m[3]) if x)
        if name in ("all", "every", "all of the", "all the", "all my") or re.match(r"(?:all|every|both)\b", name):
            return None
        if m[1] and m[3]:
            return None
        if _BY_DAY.fullmatch(name) and name not in when.PARTS:
            return None                         # "tomorrow's alarm": nobody calls one that, and the brain sees which it is
        # A reminder and an alarm can have the same name, just as they can share a time.
        return dict(do="timer", cancel=f"{spell(name)} {m[2]}" if name and name != "last" else m[2])
    if got := when.clock(said):
        return dict(do="timer", seconds=got[0], **({"for": spell(got[1])} if got[1] else {}))
    if got := when.asked(said, now, full):
        step = dict(do="timer", **got)
        if step.get("for"):
            step["for"] = spell(step["for"])
        if step.get("on") and step.get("at"):
            step["seconds"] = round((dt.datetime.fromisoformat(f"{step['on']}T{step['at']}:00") - now.replace(tzinfo=None)).total_seconds())
            if step["seconds"] < 1:
                return None
        return step
    return None


# ---- taking back what was just said ----

_ONES, _TENS_ = "|".join(when.SMALL), "|".join(when.TENS)
_NUM = rf"(?:\d{{1,3}}|(?:{_TENS_})(?: (?:one|two|three|four|five|six|seven|eight|nine))?|{_ONES}|half an?|an?)(?![\w'])"
_REAL = rf"(?:\d{{1,3}}|(?:{_TENS_})(?: (?:one|two|three|four|five|six|seven|eight|nine))?|{_ONES})(?![\w'])"
_WAIT = r"(?:(?:uh|um|oh|no|nope|wait|actually|sorry|i mean|i meant|or rather|hang on|hold on|not that|scratch that|well|rather) )"
_FIX = re.compile(rf"(.*?\b)({_REAL})( {when.UNIT}| percent)? {_WAIT}+(?:(?:make|change) (?:it|that) (?:to )?)?({_REAL})( {when.UNIT}| percent)?( (?:for|to|about) .+| percent)?")
_FIX_NAME = re.compile(rf"((?:open|launch|start|close|quit|switch to|go to) )(?:the |my )?(.+?) (?:(?:uh|um|oh) )?(?:no wait|wait no|no|no actually|actually|sorry|i mean|i meant|or rather|no sorry|no i mean|no i meant|wait) (?:the |my )?(.+)")
_ANEW = re.compile(rf".+? (?:(?:uh|um|oh) )?(?:no wait|wait no|no actually|actually no|actually|no sorry|sorry|no i mean|i mean|or rather|no) ((?:{_ORDERS})\b.+|pause|mute|scroll .+|(?:maximi|minimi)[sz]e)")
_MAKE_IT = re.compile(rf"{_WAIT}*(?:make|change|set|turn) (?:it|that) (?:to |at |for )?({_REAL})( {when.UNIT}| percent)?(?: instead)?|{_WAIT}+(?:to |for |at )?({_REAL})( {when.UNIT}| percent)?(?: instead)?")
_MEANT = re.compile(rf"{_WAIT}*(?:i meant|i mean|i said|not that) (?:the |my )?(.+?)(?: instead)?|{_WAIT}+(?:the |my )?(.+?) instead")
_LEVEL_TO = re.compile(rf"{_WAIT}*(?:(?:make|change|set|turn) (?:it|that|this) (?:up |down |back )?)?to ([a-z0-9 ]+?)(?: percent)?(?: instead)?")


def _relative_level(said: str) -> re.Match | None:
    if (m := _BY.fullmatch(said)) and m[4] not in ("half", "halfway") and number(m[4]) is not None:
        return m
    return None


def _level_to(said: str, change: re.Match) -> str | None:
    """'Brightness up five, no, turn it to twenty' names an endpoint on the same control."""
    if (m := _LEVEL_TO.fullmatch(plain(said))) and number(m[1]) is not None:
        return f"{change[1]} to {m[1]}"
    return None


def _mended(said: str) -> str | None:
    """"Set a timer for five no wait ten minutes": the request as it was meant, or nothing if nothing was taken back."""
    if not re.search(r"\b(?:no|wait|actually|sorry|mean|meant|rather)\b", said):
        return None
    pieces = re.split(rf" {_WAIT}", said, maxsplit=1)
    if len(pieces) == 2 and (change := _relative_level(pieces[0])):
        if fixed := _level_to(pieces[1], change):
            return fixed
    if m := _FIX.fullmatch(said):
        unit = m[5] or m[3] or ""
        return f"{m[1]}{m[4]}{unit}{m[6] or ''}"
    if m := _ANEW.fullmatch(said):
        return m[1]
    if m := _FIX_NAME.fullmatch(said):
        return m[1] + m[3]
    return None


def corrected(text: str, last: str) -> tuple[str, dict] | None:
    """"No wait, make that four", said after "set a timer for three minutes": the earlier request with the new number, and its step from before if that has to go first."""
    said, was = clean(text), plain(last)
    if not said or not was or len(said) > 80 or "?" in text:
        return None
    if change := _relative_level(was):
        # The earlier delta may already have run. Only an explicit endpoint is safe here.
        return (fixed, {}) if (fixed := _level_to(said, change)) else None
    if m := _MAKE_IT.fullmatch(said):
        n, unit = m[1] or m[3], m[2] or m[4]
        if re.search(r"\b(?:past|quarter|half|to \w+ (?:am|pm))\b", was):
            return None
        found = [x for x in re.finditer(rf"({_NUM})( {when.UNIT}| percent)?", was) if x[2] or not re.fullmatch("an?", x[1])]
        if len(found) != 1 or found[0][1].startswith("half"):
            return None
        x = found[0]
        if unit and not x[2] and "percent" not in unit:
            return None                             # it was no length of time
        return was[:x.start()] + n + (unit or x[2] or "") + was[x.end():], {}
    if (m := _MEANT.fullmatch(said)) and (x := re.fullmatch(r"(open|launch|start|switch to|go to) (?:the |my )?(.+)", was)) and not re.search(_REAL, was):
        return f"{x[1]} {m[1] or m[2]}", {}
    return None


# ---- finding the one thing to do ----

class _Look:
    """The window, read at most once and only when the words are about something in it."""

    def __init__(self, screen, desktop, ctx: dict, moved: bool = False):
        self.screen, self.desktop, self.ctx = (None if moved else screen), desktop, ctx
        self.there = screen is not None or moved
        self.moved, self.went = moved, moved == "go"        # went: a page has just been opened, so a browser is in front
        self._rows: list[Row] | None = None
        self._menu: list[list[str]] | None = None

    @property
    def browser(self) -> bool:
        return self.went or bool(self.screen is not None and self.screen.is_browser)

    def rows(self) -> list[Row]:
        if self._rows is None:
            try:
                if look := self.ctx.get("look"):
                    self._rows = list(look()) if self.screen is not None else []
                elif self.screen is not None:
                    self.screen.read()
                    self._rows = self.screen.rows
                else:
                    self._rows = []
            except Exception:                       # the window is gone or does not answer: somebody else says so
                self._rows = []
        return self._rows

    def menu(self) -> list[list[str]]:
        if self._menu is None:
            try:
                self._menu = self.screen.menu_commands() if self.screen is not None else []
            except Exception:
                self._menu = []
        return self._menu

    def in_menu(self, want: str) -> dict | None:
        """A menu command said by its name: "new folder", "show sidebar". Only the exact words, and only when there is one of them."""
        if len(want) < 3 or len(want.split()) > 5:
            return None
        hits = [p for p in self.menu() if len(p) > 1 and clean(p[-1]) == want]
        return dict(do="menu", path=hits[0]) if len(hits) == 1 else None

    def has(self, name: str) -> bool:
        return bool(self.desktop is not None and name and self.desktop.has(name))

    def runs(self, name: str) -> bool:
        return bool(self.desktop is not None and name and self.desktop.is_running(name))


def _click(r: Row) -> list[dict]:
    return [dict(do="click", id=r.id)]


def _tab(want: str, rows: list[Row]) -> Row | None:
    """The one open tab of that name."""
    tabs = [r for r in rows if r.kind == "tab" and r.enabled]
    rule = re.compile(_TITLES.get(want) or rf"^{re.escape(want)}\b|\b{re.escape(want)}$")
    hits = [t for t in tabs if want and rule.search(re.sub(r" (?:mozilla firefox|google chrome|chromium)$", "", clean(t.label)))]
    return hits[0] if len(hits) == 1 else None


def _search_box(rows: list[Row]) -> Row | None:
    hits = [r for r in rows if r.kind == "field" and r.enabled and not r.secret and re.match(r"(?i)\W*search\b", r.label or r.hint) and not re.search(r"(?i)\b(?:message|chat|reply|comment|ask|post|address|url)\b", r.label + " " + r.hint)]
    return hits[0] if len(hits) == 1 else None


# A scope like "Project Atlas logs for X" or "X in my logs from yesterday"
# names a local source even when the subject itself is quoted. By contrast,
# "lectures on databases" and "great moments in history" are web topics.
_LOCAL_SOURCE = (r"(?:logs?|files?|documents?|folders?|downloads|(?:desktop|finder|(?:file|windows) explorer)|bookmarks?|notes?|notebooks?|history|vaults?|chats?|"
                 r"e ?mails?|messages?|inbox|databases?|clipboard|contacts?|calendar|repositories|repository|repo|codebase|"
                 r"obsidian|one ?note|notion|evernote|notepad(?: plus plus)?)")
_SOURCE_NAME = r"(?:(?!(?:for|in|on|from|to|about|inside|through|across|or|and) )[\w'’]+ ){0,10}"
_SOURCE_FIRST = r"^(?:here for )?(?:(?:in|inside|through|across|on) )?"
_SOURCE_IN = r"\b(?:in|inside|from|through|across|within|under) "
# "Search piano notes for ..." can identify a source. "Search for piano
# notes for beginners" has already introduced the subject of the search.
# Only search treats single quotes as topic delimiters. Keep apostrophes inside words.
_SEARCH_LITERAL = re.compile(_QUOTED.pattern + r"|(?<!\w)['‘]((?:[^'‘’\r\n]|(?<=\w)['’](?=\w))+)[’'](?!\w)")
_SEARCH_WITHIN = re.compile(rf"{_SOURCE_FIRST}{_SOURCE_NAME}{_LOCAL_SOURCE}(?: (?:from|since|before|after|dated|yesterday|today|last)(?: (?!for\b)[\w'’]+){{0,5}})? for\b")
# A named site disambiguates "indexing in databases", never "in my databases".
_UNSPECIFIED_SCOPE = re.compile(r"\bin databases$|\bon (?:apple notes|(?:microsoft )?one ?note|obsidian|evernote|notion|notepad(?: plus plus)?)\b")
_MEDIA_TITLE = re.compile(r"(?:songs?|music|soundtracks?|scenes?|clips?|trailers?|quotes?) from (?:the|a|an) \w+")
# Naming an engine doesn't turn a personal collection or a file manager into a web topic.
# Require the source with its owner, or the app in destination position ("in Dolphin", not "in Dolphin Bay").
_FILE_MANAGER = r"(?:finder|(?:file|windows) explorer|file manager|nautilus|dolphin|thunar)"
_APP_LESSON = re.compile(rf"(?:tips|tutorials?|a tutorial) on (?:{_FILE_MANAGER}|apple notes|(?:microsoft )?one ?note|obsidian|evernote|notion|notepad(?: plus plus)?)(?: for beginners)?")
_COLLECTION = (rf"(?:{_LOCAL_SOURCE}|pictures|photos|images|pdfs?|gmail|dropbox|icloud|slack|workspace|receipts?|passwords?|"
               r"password manager|home directory|drive|conversations?|local storage|apple mail|drafts?|journal|archive|library|spreadsheets?)")
# A date can be the last word heard before the topic arrives. Keep this
# narrower than _COLLECTION: "NASA photos from yesterday" is a public topic.
_DATED_SOURCE = r"(?:notes?|logs?|files?|documents?|messages?|e ?mails?|drafts?)"
_WHEN = (r"(?:today|yesterday|tonight|(?:(?:the )?(?:this|last|previous) )?(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)|"
         r"(?:the )?(?:this|last|previous) (?:morning|afternoon|evening|night|day|week|month|year)|(?:\d+|one|two|three) days? ago)")
_PERSONAL_SOURCE = re.compile(
    rf"\b{_WHEN}(?:['’]?s)? (?:(?:meeting|project|work|session|call|crash|error|system|server|app|event|log) )?{_DATED_SOURCE}\b|"
    rf"\b{_DATED_SOURCE} (?:(?:from|since|before|after|dated) )?{_WHEN}\b|"
    rf"\b{_COLLECTION} (?:(?:that|which) )?(?:i|we|you)(?:['’](?:ve|d))? (?:just |have |recently ){{0,2}}(?:downloaded|took|typed|jotted|saved|copied|wrote|made|created|edited|received)\b|"
    rf"\b(?:my|our|this|these|those) {_SOURCE_NAME}{_COLLECTION}\b|"
    rf"{_SOURCE_IN}(?:my|our) (?!area$|neighbou?rhood$|city$)\w+|"
    rf"{_SOURCE_IN}(?:the )?(?:home directory|password manager|local storage|downloaded {_COLLECTION})\b|"
    rf"\b(?:in|inside|on|through|using|via|with) (?:the )?{_FILE_MANAGER}$|"
    rf"{_SOURCE_FIRST}(?:the )?{_FILE_MANAGER} for\b|\b(?:in|on) (?:the )?(?:desktop|downloads)$|"
    r"\b(?:(?:mein(?:e[mnrs]?)?|unser(?:e[mnrs]?)?) (?:datei(?:en)?|ordner|dokument(?:e|en)?|notiz(?:en)?|nachricht(?:en)?)|"
    r"(?:mis?|nuestr[oa]s?) (?:archivos?|carpetas?|documentos?|notas?|correos?|mensajes?)|"
    r"(?:mon|ma|mes|nos|notre) (?:fichiers?|dossiers?|documents?|notes?|courriels?|messages?)|"
    r"(?:meus?|minhas?|noss[oa]s?) (?:arquivos?|ficheiros?|pastas?|documentos?|notas?|mensage(?:m|ns))|"
    r"(?:mi[oaie]|miei|nostr[oaie]) (?:file|cartell[ae]|document[oi]|not[ae]|messaggi(?:o)?))\b")
_WITHIN_SOURCE = re.compile(rf"(?!\bin databases$){_SOURCE_IN}(?!history$){_SOURCE_NAME}(?:{_LOCAL_SOURCE}|apple mail|gmail|icloud|dropbox|onedrive|google drive|google docs|slack)\b")
_LOCAL_QUERY = re.compile(
    rf"{_SOURCE_FIRST}{_SOURCE_NAME}{_LOCAL_SOURCE} (?:(?:(?:that|which) )?(?:i|we|you)(?:['’](?:ve|d))?|on (?:my|our|this))\b|"
    rf"\bon (?:the )?(?:desktop|finder|(?:file|windows) explorer)\b|"
    rf"(?:{_SOURCE_FIRST}|\bon )(?:my|our|this|that|these|those|local|saved|private) {_SOURCE_NAME}{_LOCAL_SOURCE}\b|"
    rf"{_SOURCE_FIRST}(?:(?:the|all|of|current|browser|browsing|chat|search|command|system|terminal|error|crash|server|app|recent|one ?note|obsidian) ){{0,5}}"
    rf"{_LOCAL_SOURCE}(?:$| (?:for|from|since|before|after|dated|without|yesterday|today|last)\b)")
_NOT_WHAT = re.compile(r"(?:on|in|by|with|from|to|at|bar|box|field|if|and|through|around|engine|results?|history)\b|the .+ for ")


_PRODUCT = re.compile(r"(?:chrome|slides|docs|sheets|drive|maps|photos|calendar|meet|earth|translate|forms|keep|play|pay|home|chat|classroom|news|one|account|pixel|cloud|gemini|assistant)\b")
_BARE = re.compile(r"(?:search|find|look for) (?:the search (?:bar|box|field)|(?:files|file|documents|mail|emails?|messages|photos|downloads|folders?|settings|menu|everything|everywhere))")


# plain() can drop "in the current tab" as conversational context. A tab
# outside the quoted subject is still a destination, even for a literal query.
_TAB_SCOPE = re.compile(r"\b(?:in|on) (?:this|that|my|the) (?:\w+ )?(?:tab|window|page|screen)$")
_PUBLIC_SUBJECT = re.compile(
    r"(?:filtering|filters?|permissions|tags|links|search syntax|indexing|sorting|metadata|security|notation) in "
    r"(?:relational databases|database systems|file systems|pdf files|music notes|apple mail|gmail|slack|apple notes|one ?note|obsidian|notion)")


def _scoped(m: re.Match, topic: str, text: str, site: str | None) -> bool:
    if _APP_LESSON.fullmatch(topic):
        return False
    if _PERSONAL_SOURCE.search(topic) or re.match(rf"{_SITE} for ", topic):
        return True
    if site and (_MEDIA_TITLE.fullmatch(topic) or _PUBLIC_SUBJECT.fullmatch(topic)):
        return False
    if _WITHIN_SOURCE.search(topic):
        return True
    # An explicit box can receive a bare category, never a query scoped to that category.
    if m[1] or m[8] or _BOXED.search(clean(text)) and re.fullmatch(_LOCAL_SOURCE, topic):
        return False
    return bool(_LOCAL_QUERY.search(topic) or (not site and _UNSPECIFIED_SCOPE.search(topic)) or m[4] and _SEARCH_WITHIN.match(topic))


# A named personal collection is a destination, never a public search term.
_SITE_HOSTS = {"gmail": "mail.google.com", "google drive": "drive.google.com",
               "slack": "app.slack.com", "notion": "www.notion.so"}
_SITE = "(?:" + "|".join(map(re.escape, _SITE_HOSTS)) + ")"
_SITE_PREFIX = re.compile(rf"(?:search|look up|find)(?: in| on)? (?:(?:my|our) )?({_SITE})(?: for (.+))?")
_SITE_SUFFIX = re.compile(rf"(?:search(?: for)?|look up|find) (.+) (?:in|on|inside) (?:(?:my|our) )?({_SITE})")


def site_search(text: str) -> tuple[str, str] | None:
    quoted = list(_SEARCH_LITERAL.finditer(text))
    said = _civil(_SEARCH_LITERAL.sub(f" {_STAND} ", text))
    if m := _SITE_PREFIX.fullmatch(said):
        site, term = m[1], m[2]
    elif m := _SITE_SUFFIX.fullmatch(said):
        if _APP_LESSON.fullmatch(m[1] + " on " + m[2]) or re.match(rf"(?:(?:on|in) )?(?:{_WHERE}) for ", m[1]):
            return None
        term, site = m[1], m[2]
    else:
        return None
    if len(quoted) == 1 and term == _STAND:
        return _SITE_HOSTS[site], quoted[0][0][1:-1]
    return _SITE_HOSTS[site], words.original(term, text) if term and not quoted else ""


_PRIVATE_TAIL = re.compile(
    rf"(?i)(?:\s+on (?:{_WHERE})\b)?(?:[\s,.;!?]*\b(?:and then|and|then)\b,?\s+|[,.;!?]+\s+)"
    r"(?:(?:can you|could you|please|also|just|now) )*(?:note|remember|forget|cancel|snooze|make a note)\b")


def _private_after_search(text: str) -> bool:
    """Never send a separate note or timer request as part of a quoted search."""
    if _WHOLE.match(text) or _KEEPS.match(text.strip()):
        return False
    for literal in _SEARCH_LITERAL.finditer(text):
        if _PRIVATE_TAIL.match(text, literal.end()):
            before = _SEARCH_LITERAL.sub(f" {_STAND} ", text[:literal.start()]) + _STAND
            clauses = re.split(r"(?i)\b(?:and|then)\b,?\s+|[.!;]\s+", before)
            if any(_HUNT.match(plain(clause)) for clause in clauses):
                return True
    return False


def local_search(text: str) -> bool:
    """Carry the shortcut's destination constraint through model fallback."""
    if site_search(text) or _private_after_search(text):
        return True
    masked = _SEARCH_LITERAL.sub(f" {_STAND} ", text)
    said = plain(masked)
    # "Find" and a bare "look up" can reach the planner without a shortcut.
    m = _HUNT.fullmatch(said) or _HUNT.fullmatch(re.sub(r"^(?:find|look up) ", "search for ", said))
    if not m:
        return False
    topic = m[2] or m[4] or m[6] or m[9]
    site = m[1] or m[3] or m[5] or m[7] or m[8]
    return bool(_TAB_SCOPE.search(_civil(masked))) or _scoped(m, topic, text, site)


def _hunting(m: re.Match, text: str, at: _Look, exactly: str | None = None) -> list[dict] | None:
    """Search where the user is, in the page's own box, or on the site they named. exactly: these words stood in quotation marks, so they are taken as they are."""
    if site_search(text):
        return None
    if len(parts(text)) > 1 or exactly is None and (_ODD.search(text) or _TRAILS.search(text)):
        return None                                 # "search for some...": the rest is still to come
    what = exactly or _HUMS.sub("", words.original(_ENTERED.sub("", next(g for g in (m[2], m[4], m[6], m[9]) if g)), text)).strip()
    site = next((g for g in (m[1], m[3], m[5], m[7], m[8]) if g), None)
    if _TAB_SCOPE.search(_civil(_SEARCH_LITERAL.sub(f" {_STAND} ", text))):
        return None
    if exactly is None and _scoped(m, clean(what), text, site):
        return None
    if not what or exactly is None and (_QUESTION.match(clean(what)) or len(what.split()) > 12 or _NO_SEARCH.fullmatch(clean(what)) or clean(what) in ENGINES and not site or re.match(r"(?:my|our|this|these|those|the (?:page|document|file|web|internet|folder))\b", clean(what)) or re.search(r"\b(?:my|our) (?:files|computer|documents|downloads|mail|emails?|photos|notes|disk|drive)$|\bon (?:my|this) \w+$", clean(what))):
        return None                                 # an answer is wanted, or something of their own, not a page of results
    said = plain(text)
    if exactly is None and (_BARE.fullmatch(said) or _joined_order(said) or said.startswith("google ") and _PRODUCT.match(said[7:])):
        return None                                 # a button's name, two things at once, or a program of Google's
    if exactly is None:
        what = re.sub(r"(?i)^here for ", "", what)
    if exactly is None and (m[4] and _NOT_WHAT.match(clean(what)) or re.match(r"look for (?:the|that|a|an)\b", plain(text))):
        return None
    rows = at.rows() if at.screen is not None else []       # first, or the address is the one of the tab before
    host = (urlsplit(at.screen.url if "//" in at.screen.url else "//" + at.screen.url).hostname or "") if at.screen is not None and at.screen.is_browser and at.screen.url else ""
    here = next((name for name, url in ENGINES.items() if host and ("." + host).endswith("." + urlsplit(url).hostname.removeprefix("www."))), None)
    if here == "google" and host not in ("www.google.com", "google.com"):
        here = None
    if site and site != here:
        return [dict(do="search", words=what, url=ENGINES[site] + quote_plus(what))]
    url = ENGINES[here] + quote_plus(what) if here else None
    box = _search_box(rows)
    if box is None and _BOXED.search(clean(text)):
        return None                                 # the one that was meant is not to be found so easily
    if box is None and url is None:
        if at.screen is not None and not at.screen.is_browser and m[8] is None and not re.search(r"\b(?:web|internet|online)\b", clean(text)):
            menu = _search_key(at)
            if menu:
                return None                         # this program has a search of its own, and which one is meant only a model can tell
        url = ENGINES["google"] + quote_plus(what)
    return [dict(do="search", **({"id": box.id} if box else {}), words=what, **({"url": url} if url else {}))]


def _search_key(at: _Look) -> bool:
    return any(len(p) > 1 and clean(p[-1]).startswith(("find", "search")) for p in at.menu())


_TICK = re.compile(r"(un)?(?:tick|check|mark) (?:the |my )?(.+?)(?: (?:check)?box)?")
_TURN = re.compile(r"(?:set|change|switch) (?:the |my )?(.+?) to (?:the )?(.+)")


def _chosen(said: str, text: str, rows) -> dict | None:
    """ "Tick gift wrap", "set country to Spain": a box or a list that is called exactly that."""
    if m := _TICK.fullmatch(said):
        hits = [r for r in rows() if r.kind == "checkbox" and r.enabled and clean(r.label) == m[2]]
        return dict(do="set", id=hits[0].id, value="off" if m[1] else "on") if len(hits) == 1 else None
    if m := _TURN.fullmatch(said):
        hits = [r for r in rows() if r.kind == "popup" and r.enabled and clean(r.label) == m[1]]
        return dict(do="set", id=hits[0].id, value=words.original(m[2], text)) if len(hits) == 1 else None
    return None


def _routine(said: str, routines) -> str | None:
    name = re.sub(r"^(?:run |start |do |activate |begin |launch )?(?:the |my )?", "", said)
    names = {said, name, re.sub(r" routine$", "", name)}
    return next((r for r in routines if clean(r) and clean(r) in names), None)


_CONTINUATION = r"continue|resume|carry on|go on|go ahead|keep going|proceed"
_REPLY = re.compile(rf"(?:{_CONTINUATION})|(?:(?:{_CONTINUATION})(?: with)?|do|finish|complete) "
                    r"(?:it|this|that|(?:(?:the|this|that|my) )?(?:rest|task|job|work|checklist|list|remaining items))")


def shortcut_mention(phrase: str, choices: int, routines) -> bool:
    """Only a short reply, never a question mark in the contents of a longer request."""
    said = plain(phrase)
    return (bool(_REPLY.fullmatch(said)) or bool(_routine(said, routines))
            or bool(choices and pick(phrase, choices) is not None))


def _find(text: str, at: _Look, full: bool = False) -> list[dict] | None:
    said = plain(text)
    w = said.split()
    ctx, desktop = at.ctx, at.desktop
    if not said or len(said) > 240:
        return None
    if url := spelled(text):
        return [dict(do="go", url=url, name=url[8:-1])]
    if _NUMBERING.fullmatch(said):
        return [dict(do="numbers")] if at.there else None
    if _UNWATCH.fullmatch(said):
        return [dict(do="unwatch")]
    if ctx.get("sought") and _ONWARD.fullmatch(said):
        return [dict(do="onward")]
    if _ALOUD.fullmatch(said):
        try:
            return [dict(do="aloud")] if at.screen is not None and at.screen.selection() else None
        except Exception:
            return None
    if at.there:
        if edge := _to_edge(text):
            return [dict(do="scroll", way=edge)]
        if got := _seek(text):
            return [dict(do="seek", words=got[0], up=got[1])]
        if (m := _APPEARS.fullmatch(said)) and m[1] not in ("up", "off", "it", "that", "so") and not _joined_order(m[1]):
            return [dict(do="watch", shows=words.original(m[1], text))]
        if _FINISHED.fullmatch(said):
            return [dict(do="watch", progress=True)]
        if step := _typed(text, at.screen, at.rows) or _chosen(said, text, at.rows):
            return [step]
    if got := _timer(said, text, ctx.get("now") or dt.datetime.now(), full):
        return [got]
    a = _arrange(said)
    if a and any(not s["name"] for s in a) and _SEARCH_LITERAL.search(text):
        # Keep "Current" in 'the "Current" app' a name even after plain() strips quotes.
        masked = _arrange(plain(_SEARCH_LITERAL.sub(f" {_STAND} ", text))) or []
        if [not s["name"] for s in a] != [not s["name"] for s in masked]:
            if [clean(q[0][1:-1]) for q in _SEARCH_LITERAL.finditer(text)] != ["current"] or not any(s["name"] == _STAND for s in masked):
                return None
            a = [dict(s, name="current") if s["name"] == _STAND else s for s in masked]
    if a and all(at.there if not s["name"] else at.has(s["name"]) or at.runs(s["name"]) for s in a) and len({s["name"] for s in a}) == len(a):
        if len(a) == 1 and not a[0]["name"] and a[0]["way"] in ("left half", "right half", "other screen", "maximize", "minimize", "restore", "full screen"):
            return [_pc(a[0]["way"])]
        return [dict(do="arrange", windows=a)]
    if (m := _HOW.fullmatch(said)) and at.screen is not None and (path := menu_command(m[1] or m[2] or m[3], at.menu())):
        return [dict(do="how", path=path)]
    if " " in said and said in HOMES and not at.has(said):  # "Google Maps" is a place, not a search for maps
        return [dict(do="go", url=HOMES[said], name=said)]
    if at.there and (p := _on_page(text)) and _IDEA.search(p):
        return None                                 # "find the typos in this text"
    if at.screen is not None and at.browser and (f := film(said)):
        rows = at.rows()                            # first, or the address is the one of the tab before
        if _TUBE.search(at.screen.url or ""):
            return [f]
        if f.get("skip") == "ad" and (r := next((r for r in rows if r.pressable and r.enabled and _SKIP.fullmatch(r.label.strip())), None)):
            return _click(r)
    quoted = list(_SEARCH_LITERAL.finditer(text))
    if len(quoted) == 1 and (m := _HUNT.fullmatch(plain(_SEARCH_LITERAL.sub(f" {_STAND} ", text)))) and _STAND in m.groups():
        return _hunting(m, text, at, quoted[0][0][1:-1])
    quotes = _QUOTED.findall(text)
    if quotes:
        text = _QUOTED.sub(r"\1", text)
        if not re.match(r"(?:click|press|tap|hit|open|go to|select|choose|close|quit|launch|start|where|show|highlight|circle|point|mark)\b", said):
            return None                             # these words are talked about, or belong in a text
    if (m := re.fullmatch(rf"search(?: up)?(?: (?:on|in|through))? ({_WHERE})", said)) and m[1] in HOMES and desktop is not None:
        return _find("go to " + m[1], at)           # not said what for: the site comes up, and the rest may follow
    # "search in the search bar for ...", "search the search bar for ..."
    boxed = re.sub(r"^search (?:(?:in|on|into) )?(?:the |that |this )?search (?:bar|box|field)(?: for)? (?=\w)", "search for ", said)
    if boxed != said and (m := _HUNT.fullmatch(boxed)):
        return _hunting(m, text, at) if at.screen is not None else None
    if (wiki := re.fullmatch(r"(?:search|look)(?: up)?(?: for)? (.+) (?:in|from) (?:the )?wikipedia", said)):
        said = f"search for {wiki[1]} on wikipedia"
    if m := _HUNT.fullmatch(said):
        return _hunting(m, text, at)
    if at.there and rolls(text):
        return [dict(do="roll", way="up" if re.search(r"\bup\b", said) else "down", slow="slow" in said)]
    if m := _MANY.fullmatch(said):
        step = None if re.match(r"play .*(?:song|track)$", m[1]) else _fixed(m[1])        # "play the next song twice": that one, two times. "Skip twice" is two songs on
        if step and (step["do"] == "scroll" and step["way"] in ("up", "down") and at.there or "page" not in m[2] and (act := step.get("act") or step.get("keys")) in ("louder", "quieter", "next", "previous", "brighter", "darker", "ctrl+plus", "ctrl+minus", "back") and (act not in _IN_BROWSER or at.browser)):
            return [step] * _TIMES[m[2]]
    if m := _UNDO_N.fullmatch(said):
        n = {"couple": 2, "few": None}.get(m[1], number(m[1]))
        return [dict(do="undo", n=n)] if n and n <= 20 else None
    if len(w) > 9 or JOINED.search(said):
        m = re.fullmatch(r"(?:open|launch|start) (?:the |my )?(.+?) and (?:the |my )?(.+)", said)
        if m and len(w) < 8 and not JOINED.search(m[2]) and m[2].split()[0] not in _VERBS.split("|") and at.has(m[1]) and at.has(m[2]):
            return [dict(do="open", app=m[1]), dict(do="open", app=m[2])]
        return None
    if _PACE.fullmatch(said):
        return [dict(do="pace", faster=not said.startswith("slow") and "slower" not in said)] if ctx.get("rolling") else None
    if step := _fixed(said):
        act = step.get("act") or step.get("keys")
        if act in ("next tab", "previous tab") and not at.browser:
            return None
        if said in ("next", "skip", "back", "forward", "save") and (r := best_row(said, [r for r in at.rows() if r.web or not at.browser])):
            return _click(r)
        if act in _IN_BROWSER and not at.browser:
            if at.moved:
                return None
            r = best_row(re.sub(r"^go ", "", said), at.rows()) if len(w) < 3 else None
            return _click(r) if r else [m] if (m := at.in_menu(said)) else None
        if act in _ON_WINDOW and not at.there or step["do"] == "scroll" and not at.there:
            return None
        if step["do"] == "scroll" and ctx.get("rolling") and step["way"] in ("up", "down"):
            return [dict(do="roll", way=step["way"], slow=False)]
        return [dict(step)]
    if re.fullmatch(r"(?:open |go to |switch to )?(?:the )?(?:next|previous|last) (?:tab|field|box|window|app|line|word)", said):
        return None                                 # not the button called "Next"
    if (m := _relative_level(said)) and (n := number(m[4])) is not None:
        if n == 0:
            return None                             # zero more is never an instruction to mute or blank the display
        if n == 100 and m[2] == "up":
            return [_pc("brightness" if m[1] == "brightness" else "volume", to=n)]
        if n > 30 and n < 100 and not m[3]:
            return None                             # "volume up seventy": up to seventy, or that much more? The second would be very loud
        return [_pc(dict(up="brighter", down="darker")[m[2]] if m[1] == "brightness" else dict(up="louder", down="quieter")[m[2]], by=n)]
    for rule, act in ((_LEVEL, "volume"), (_BRIGHT, "brightness")):
        if (m := rule.fullmatch(said)) and (n := number(next(g for g in m.groups() if g))) is not None:
            if 0 < n < 25 and re.search(r" (?:up|down) at (?!.* percent$)", said):
                return None                         # "turn it up at eight" can be a time
            if act == "volume" and m[2] and re.match(r"turn (?:it|that|this) ", said) and (last := ctx.get("last")) and (change := _relative_level(plain(last))) and change[1] == "brightness":
                return None                             # an unresolved correction must not fall back to volume
            return [_pc(act, to=n)]
    if (m := _OUTPUT.fullmatch(said)) and number((m[1] or m[2]).removesuffix(" percent")) is None and (m[2] or re.search(r"\b(?:headphones?|headset|speakers?|earbuds|airpods|hdmi|monitor|tv|usb|bluetooth|laptop|display|dock|soundbar)\b", m[1])):
        return [_pc("sound output", to=words.original(m[1] or m[2], text))]
    for rule, act in ((_WORKSPACE, "workspace"), (_SEND, "move to workspace")):
        if m := rule.fullmatch(said):
            n = _FIRSTS.get(m[2], 5) + 1 if m[2] else number(m[1]) if m[1] not in ("max", "maximum", "full", "half") else None
            return [_pc(act, to=n)] if n and n <= 20 and (act == "workspace" or at.there) else None
    if at.there and (m := _SNAP.fullmatch(said)):
        return [_pc((m[1] or m[2]) + " half")]
    if at.screen is not None:
        for rule, keys in _COPY:
            if rule.fullmatch(said):
                if m := at.in_menu(keys_name := {"ctrl+c": "copy", "ctrl+x": "cut", "ctrl+v": "paste", "ctrl+a": "select all"}[keys]):
                    return [m]
                if _SHELLS.search(f"{at.screen.app} {at.screen.bundle}"):
                    return [dict(do="key", keys=keys.replace("ctrl", "ctrl+shift"))] if keys_name in ("copy", "paste") else None
                return [dict(do="key", keys=keys)]
        if (m := re.fullmatch(r"save(?: (?:it|this|that|the file|this file|the document|this document|my work))", said)):
            return [m] if (m := at.in_menu("save")) else None
    if m := _POINT.fullmatch(said):
        rows = at.rows()
        r = best_row(m[1], rows, any=True) or best_row(_KIND_WORD.sub("", m[1]), rows, any=True)
        if r:
            return [dict(do="mark", id=r.id)]
        path = menu_command(m[1], at.menu()) if at.screen is not None and not said.startswith(("find me", "underline")) else None
        return [dict(do="how", path=path)] if path and set(m[1].split()) <= set(clean(" ".join(path)).split()) else None
    if (m := _CLOSE.fullmatch(said)) and m[1] not in _ITSELF:
        name = m[1]
        if name.endswith(" tab"):
            t = _tab(name.removesuffix(" tab"), at.rows())
            return [_pc("close tab")] if t and t.selected else None         # another one than this is for the brain: closing the wrong one loses something
        if at.runs(name):
            if said.endswith(" window"):            # one window, not the whole app
                return [_pc("close")] if at.screen is not None and clean(at.screen.app) == name else None
            return [dict(do="quit", app=name)]
        if said.startswith("close ") and (r := best_row(said, at.rows())):
            return _click(r)
        return [x] if (x := at.in_menu(said)) else None
    if (m := _NTH.fullmatch(said)) and at.screen is not None and at.browser:
        rows = at.rows()
        r = _nth(_FIRSTS[m[1]], rows, at.screen.url)
        return _click(r) if r else None
    if m := re.fullmatch(r"(?:(?:go|switch|jump) to )?(?:the )?(?:tab(?: number)? (\w+)|(first|second|third|fourth|fifth) tab)", said):
        tabs = [r for r in at.rows() if r.kind == "tab" and r.enabled and not r.web] if at.browser and at.screen is not None else []
        n = _FIRSTS[m[2]] + 1 if m[2] else number(m[1])
        return _click(tabs[n - 1]) if n and 0 < n <= len(tabs) else None
    if r := _routine(said, ctx.get("routines") or ()):
        return [{"do": "run routine", "name": r}]
    # "Switch to budget": the one window with this in its title. What can be pressed in the window in front goes first, and so does an app of that name.
    if (m := _WINDOW.fullmatch(said)) and desktop is not None and (name := m[1] or m[2]) not in _ITSELF and name not in words.LOCAL:
        target = _target_name(name, text)
        if not at.has(target) and name not in HOMES and not rows_named(name, at.rows()) and (hit := _window(target, desktop)):
            return [dict(do="window", window=hit)]
    m = _AIM.fullmatch(said)
    if not m:                                       # just "notifications", or "no, the home button", or a menu command by its name
        alone = _KIND_WORD.sub("", re.sub(r"^(?:the|my) ", "", said))
        if len(alone.split()) <= 3 and len(w) <= 4 and not _QUESTION.match(said) and (r := best_row(alone, at.rows())):
            if ctx.get("from_voice") and len(alone.split()) > 1:
                return [dict(do="click", id=r.id, implicit_label=True)]
            return _click(r)
        if said == "play":
            return [_pc("play")]
        return [x] if (x := at.in_menu(said)) else None
    press, want = bool(m[1]), m[2]
    bare = _KIND_WORD.sub("", want)
    if want in _ITSELF or want.split()[-1] in _UNFINISHED - {"new", "like"} and len(want.split()) > 1:
        return None
    # "Open that file" means one of the user's, not the File menu. "Click file" does mean the menu.
    theirs = not press and want in _NO_APP
    if theirs and re.search(r"\b(?:the|my|that|this|a) \w+$", said):
        return None
    if not press:
        name = re.sub(r" (?:app|website|site|tab|window|program)$", "", want)
        if at.browser and at.screen is not None and (name in HOMES or want.endswith(" tab")) and (t := _tab(name, at.rows())):
            return _click(t)
        local = name in words.LOCAL
        opening = not said.startswith(("go ", "select ", "choose ")) or " to " in said[:16]
        if desktop is not None and opening and not local and not theirs and not want.endswith(" tab"):
            name = _target_name(name, text)
            if want.endswith(" window") and (hit := _window(name, desktop)):
                return [dict(do="window", window=hit)]
            if want in _FOLDERS and not at.has(want):
                return [dict(do="open", app=_FOLDERS[want])]
            if at.has(name):
                return [dict(do="open", app=name)]
        if not local and opening and name in HOMES and not want.endswith(" tab") and desktop is not None:
            return [dict(do="go", url=HOMES[name], name=name)]
        if local and name == "settings" and at.has("settings") and not best_row("settings", at.rows()) and not rows_named("settings", at.rows()):
            return [dict(do="open", app="settings")]
    if theirs:
        return None
    rows = at.rows()
    if press and want in ("play", "pause") and not best_row(want, rows):        # "hit play": the button of the video, or else whatever is playing
        other = dict(play="pause", pause="play")[want]
        button = lambda x: next((r for r in rows if r.pressable and r.enabled and re.fullmatch(rf"(?i){x}(?: video)?(?: \(\w+\))?", r.label)), None)
        if r := button(want):
            return _click(r)
        return [_pc(want)] if not button(other) and not rows_named(want, rows) else None         # it plays already, and the key would stop it
    going = not press
    hits = [rows_named(x, rows, going=going) for x in dict.fromkeys((want, bare))]
    if r := next((x[0] for x in hits if len(x) == 1), None):
        return _click(r)
    if press and not any(hits) and at.screen is not None and not _SHELLS.search(f"{at.screen.app} {at.screen.bundle}"):
        # In a window that is only read in its picture, a menu or a flat button has no box around it. All of the words have to be the same.
        seen = [r for r in rows if r.kind == "text" and r.hint == "seen" and clean(r.label) in (want, bare)]
        if len(seen) == 1:
            return _click(seen[0])
    if press and (keys := _keys(said)) and not hits[0]:
        return keys if at.there else None
    several = next((x for x in hits if len(x) > 1), [])
    which = [dict(do="choose", ids=[r.id for r in in_order(several)])] if 2 <= len(several) <= 9 else None
    if press and which:
        return which
    got = at.in_menu(said) or at.in_menu(want)
    return [got] if got else which


_WINDOW = re.compile(r"(?:switch(?: back| over)?|jump) to (?:the |my )?(.+?)(?: window)?|(?:show|bring up|raise|focus)(?: me)? (?:the |my )?(.+) window")


def _target_name(name: str, text: str) -> str:
    """Recover a non-Latin name before command normalization loses distinctive marks."""
    return words.original(name, text) if not name.isascii() else name


def _window(name: str, desktop) -> int | None:
    """The one open window with this in its title."""
    try:
        from .apps import fold
        normalize = clean if name.isascii() else fold
        name = normalize(name)
        if len(name) == 2 and not name.isascii() and name.isalpha():
            # Two characters can be the whole name. Never use just part of a title here.
            hits = [x for x in desktop.windows() if name in (normalize(x.title), normalize(x.app))]
        elif len(name) > 2 and name[-1].isdigit():
            # Normalization turns dots into spaces. A title may surround a version,
            # but 2.2 must not select either 2.2.1 or 12.2.2.
            start = r"(?<!\d)" if name[0].isdigit() else ""
            title = re.compile(start + rf" {re.escape(name)} (?!\d)")
            hits = [x for x in desktop.windows() if title.search(f" {normalize(x.title)} ") or normalize(x.app) == name]
        else:
            hits = [x for x in desktop.windows() if len(name) > 2 and (f" {name} " in f" {normalize(x.title)} " or normalize(x.app) == name)]
    except Exception:
        return None
    return hits[0].number if len(hits) == 1 else None


_FREE = frozenset(("pc", "timer", "open", "go", "quit", "scroll", "arrange", "remember", "undo", "run routine"))      # what does not depend on what is in the window


_MEDIA_ACTS = frozenset("pause play next previous mute unmute louder quieter volume".split())
_MEDIA_PLACE = re.compile(r"\b(?:in|on|from|using|with) (?:(?:google )?(?:chrome|chromium|firefox|brave)|(?:the|this|my|that) (?:browser|website|site|page|(?:\w+ )*tab))\b")
_MUSIC_APP = re.compile(rf"(?:pause|play|resume|unpause|mute|unmute) music|turn music (?:up|down){_BIT}")


def _music_app(said: str, at: _Look) -> bool:
    """'Pause Music' can name the app. 'Pause the music' is ordinary playback."""
    if many := _MANY.fullmatch(said):
        said = many[1]
    if not _MUSIC_APP.fullmatch(said):
        return False
    return clean(getattr(at.screen, "app", "") or "") == "music" or at.has("music") and at.runs("music")


def _named_media(said: str, at: _Look) -> bool:
    if _MEDIA_PLACE.search(said) or _music_app(said, at):
        return True
    if _fixed(said) or _relative_level(said) or ((m := _LEVEL.fullmatch(said)) and number(next(g for g in m.groups() if g)) is not None):
        return False
    return bool(re.match(r"(?:pause|resume|unpause|play|mute|unmute) .+", said)
                or re.search(r"\b(?:volume|sound)\b", said) or re.fullmatch(r"turn .+ (?:up|down)", said))


def _media_scope(text: str, at: _Look, steps: list[dict] | None) -> list[dict] | None:
    """Never turn a named request into a system-wide action by shortening it or correcting it."""
    if not steps or not any(s["do"] == "pc" and s.get("act") in _MEDIA_ACTS and not s.get("app") for s in steps):
        return steps
    # Read the words before plain() drops a browser/tab or a repeated verb.
    raw = clean(text)
    said = _THANKS.sub("", _START.sub("", raw + " ").strip())
    if _MEDIA_PLACE.search(said):
        return None
    if _music_app(said, at):
        return [dict(s, app="music") for s in steps]
    pieces = re.split(rf" {_WAIT}", said, maxsplit=1)
    if re.search(rf"\b{_PC}\b", pieces[-1]):
        return steps                                # a fresh, explicit system target
    if len(pieces) == 2 and _named_media(pieces[0], at):
        return None
    if (again := _AGAIN.match(said)) and _named_media(again[0].strip(), at):
        return None
    if (last := at.ctx.get("last")) and (re.search(r"\b(?:it|this|that)\b", said) or _MAKE_IT.fullmatch(raw) or re.match(_WAIT, raw)):
        if _named_media(_civil(last), at):
            return None
    return steps


def _one(text: str, at: _Look, lang: str) -> list[dict] | None:
    if "chrome" in clean(text).split() and plain(text).endswith("new tab"):
        return None                                 # never reduce one clause to a tab in the foreground app
    if lang not in ("en", "any"):                   # the language of the user first
        if (e := words.english(text, lang)) and (got := _find(e, at, full=True)):
            return _media_scope(text, at, got)
    got = _find(text, at)
    if got is None and (fixed := _mended(_told(text))):
        got = _find(fixed, at)
    if got is None and lang == "any" and (e := words.english(text)) and clean(e) != clean(text):
        got = _find(e, at, full=True)
    return _media_scope(text, at, got)


def edition_launch(text: str) -> tuple[str, str] | None:
    """An edition isn't an optional word in an app launch."""
    expanded = re.sub(r"(?<=\w)(\+{1,2})(?=$|[\s!?.])", lambda m: " plus" * len(m[1]), text)
    m = re.fullmatch(r"(?:open(?: up)?|launch|run|start) (?:(?:the|my) )?(.+?) "
                     r"(plus(?: plus)?|pro|dev|beta|lite|canary|insiders?|code|\d+(?: \d+)*)(?: app| application| program)?", plain(expanded))
    if m:
        return m[1], f"{m[1]} {m[2]}"
    return None


def launch_question(text: str) -> bool:
    """A bare "Open Calculator?" asks about launching. A polite request still acts."""
    if not words.bare_question(text):
        return False
    outside = text if _SEARCH_LITERAL.fullmatch(text.strip()) else _SEARCH_LITERAL.sub(f" {_STAND} ", text)
    outside = re.sub(r"(?i)\bhttps?://\S+", _STAND, outside)  # a URL's query string is data
    for part in parts(outside):
        if not words.bare_question(part):
            continue
        command = words.english(clean(part)) or plain(part)
        if re.match(r"(?:open|launch|start|run|bring up|pull up|switch(?: back| over)? to|go to) ", command):
            return True
    return False


def match(text: str, screen=None, desktop=None, context: dict | None = None) -> list[Step] | None:
    """What to do for these words, all of it, or None when a model has to."""
    ctx = dict(context or {})
    text = " ".join((text or "").split())
    if not text or len(text) > 1000 or re.fullmatch(r"[\"“][^\"“”]*[\"”]\W*", text):
        return None
    if launch_question(text) or _private_after_search(text):
        return None
    if (phrase := words.mentioned(text)) and shortcut_mention(phrase, ctx.get("choice", 0), ctx.get("routines") or ()):
        return None
    if CHROME_TAB.fullmatch(text):
        return [Step(do="chrome tab")]
    lang = ctx.get("lang") or "any"
    made = lambda steps: [s if isinstance(s, Step) else Step(s) for s in steps] if steps else None
    if n := ctx.get("choice"):
        if (i := pick(text, n)) is not None:
            return [Step(do="pick", n=i)]
    if ctx.get("rolling") and words.is_enough(text):
        return [Step({"do": "halt roll"})]
    if got := kept(text):
        return [got]
    if words.is_stop(text) or words.is_goodbye(text):
        return None                                 # whoever listens knows these before asking here
    if (last := ctx.get("last")) and (fixed := corrected(text, last)):
        at = _Look(screen, desktop, ctx)
        got = _find(fixed[0], at)
        if got and len(got) == 1 and (got[0]["do"] == "timer" and "cancel" not in got[0] or got[0]["do"] in ("open", "go") or got[0].get("act") in ("volume", "brightness", "workspace")):
            if got[0]["do"] == "timer":
                change = got[0]
                if change.get("snooze") or change.get("list"):
                    return None
                # Keep the cancellation approval, but replace the old timer in one write.
                change.update(cancel=change.get("for", "").removeprefix("to ") or ("alarm" if change.get("alarm") else "timer"), correcting=True)
            return made(_media_scope(text, at, got))
    pieces = parts(text)
    if len(pieces) == 1:
        return made(_one(text, _Look(screen, desktop, ctx), lang))
    out: list[dict] = []
    moved: bool | str = False
    if len(pieces) > 5:
        return None
    for i, piece in enumerate(pieces):
        got = _one(piece, _Look(screen, desktop, ctx, moved), lang)
        # After the first one the window may be another, or look different: then only what does not depend on it
        enter = got and out and out[-1]["do"] in ("type", "set") and got[0]["do"] == "key"
        if not got or i and not enter and any(s["do"] not in _FREE for s in got) or i < len(pieces) - 1 and any(s["do"] in ("roll", "numbers", "choose", "how", "aloud", "seek", "watch") for s in got):
            return None
        out += got
        if any(s["do"] in ("open", "go", "quit", "click", "window", "search", "menu", "key", "run routine") or s.get("act") in ("close", "close tab", "new tab", "reopen tab", "next tab", "previous tab", "minimize", "workspace", "next workspace", "previous workspace", "show desktop") for s in got):
            moved = "go" if any(s["do"] in ("go", "search") for s in got) or moved == "go" and got[-1].get("act") in ("new tab", "next tab", "previous tab") else True
    return made(out)


# ---- is it over? ----

def _complete(said: str) -> bool:
    """Nothing more is to be expected after these. "Skip ahead" may still go on with "thirty seconds"."""
    return bool(film(said)) and not _SOME.fullmatch(said) and not re.search(r"\b(?:hours?|minutes?|mins?)$", said)


def orders(text: str) -> bool:
    """Do these words say what to do with the name in them? "Open Notes" does, "Notes" does not, and "open the second one" leaves open the second what."""
    said = plain(text)
    return bool(_AIM.fullmatch(said) or _CLOSE.fullmatch(said) or _TICK.fullmatch(said)) and not _NTH.fullmatch(said)


def shaped(text: str, *, preview: bool = False) -> bool:
    """Does this look like a short command? A preview must also have a stable target."""
    said = plain(text)
    w = said.split()
    if not w or len(said) > 120 or text.rstrip().endswith(",") or words.stump(text):
        return False
    if said in ("play a song", "play music"):
        return False                                # "... by Nina Simone" may still follow. Only the final can resume playback.
    if _complete(said) or rolls(text) or _PACE.fullmatch(said) or _fixed(said) or _NUMBERING.fullmatch(said) or _UNWATCH.fullmatch(said):
        return True
    if spelled(text):
        return not preview
    if a := _arrange(said):
        return not preview and len(a) == 2          # after one window there may come another
    if len(parts(text)) > 1 or len(w) > 6 or JOINED.search(said) or w[-1] in _UNFINISHED or _HUNT.fullmatch(said):
        return False                                # what to search for has no clear end, so that waits for a longer pause
    if m := _LEVEL.fullmatch(said):
        return number(next(g for g in m.groups() if g)) is not None
    if preview:
        # A complete app or button name can still change ("cat" to
        # "calculator"). Only fixed translations like "go back" can run yet.
        return bool((translated := words.english(text)) and _fixed(plain(translated)))
    return bool(_AIM.fullmatch(said) or _POINT.fullmatch(said) or _CLOSE.fullmatch(said) or words.english(text))


# ---- in words ----

def told(step: dict) -> str:
    """What was understood, for the user to hear. Only where they could not see it."""
    if step.get("do") != "timer" or step.get("list"):
        return ""
    if not step.get("correcting") and (name := step.get("cancel")):
        return "Okay, all of them are off." if name == "all" else "Okay, it is cancelled."
    what = str(step.get("for") or "")
    yours = re.sub(r"(?i)\b(?:my|me|i|mine|myself)\b", lambda m: dict(my="your", me="you", i="you", mine="yours", myself="yourself")[m[0].lower()], what)
    if step.get("every"):
        n = step["every"]
        at = "every hour" if n == 60 else f"every {n // 60} hours" if n % 60 == 0 else "every minute" if n == 1 else f"every {n:g} minutes"
    elif step.get("at"):
        h, m = map(int, step["at"].split(":"))
        at = f"at {h % 12 or 12}:{m:02} {'PM' if h > 11 else 'AM'}"
        if days := step.get("days"):
            names = [when.DAYS[d].capitalize() for d in days]
            at = (next((x for x, d in (("every day", when.SOME["daily"]), ("every weekday", when.SOME["weekdays"])) if d == days), None) or "every " + (", ".join(names[:-1]) + " and " + names[-1] if len(names) > 1 else names[0])) + " " + at
        elif step.get("on"):
            day = dt.date.fromisoformat(step["on"])
            far = (day - (dt.datetime.fromisoformat(f"{step['on']}T{step['at']}") - dt.timedelta(seconds=step.get("seconds", 0))).date()).days
            at += "" if far == 0 else " tomorrow" if far == 1 else f" on {day:%A}" if far < 7 else f" on {day:%B} {day.day}"
    else:
        long = lasting(int(step.get("seconds") or 0))
        return f"Okay, I'll remind you in {long} {yours}." if what.startswith("to ") else f"Okay, I'll wake you in {long}." if step.get("alarm") else f"Okay, {long}" + (f" for {yours}." if what else ".")
    if step.get("alarm"):
        return f"Okay, the alarm rings {at}" + (f", {yours if yours.startswith('to ') else 'for ' + yours}." if what else ".")
    return f"Okay, I'll remind you {at}" + (f" {yours}." if what.startswith("to ") else f" about {yours}." if what else ".")

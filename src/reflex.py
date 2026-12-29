"""Short commands about what is on the screen, done at once and without a model.

"Go home" on X means the Home button in front of the user, not a new tab. The words are matched against the controls
that are visible right now. Anything longer, unclear or risky gives nothing here, and the brain takes it as before.
"""
import difflib
import functools
import re
import unicodedata
from collections import namedtuple
from functools import lru_cache
from urllib.parse import quote_plus, urlsplit

import disguise
import effects
import monitors
import tongue
import words

# kind: click (a row), tab (a row), page (back...), scroll, pc, app (a name), go (an address), far tab (window, tab), app on (a name, a screen),
#       move (a name or nothing, a screen), site (a tab or nothing, an address, or window and tab elsewhere), search (the search box, the words, an address), full, unfull,
#       list (a name further up or down in a list of this app), close (a window), close tab (a tab), erase, item (a link among results), roll (which way, how fast: scrolls by itself until he says stop), pace (faster or slower)
Reflex = namedtuple("Reflex", "kind value name")

START = re.compile(r"^(?:(?:hey|hi|okay|ok|alright|all right|cool|perfect|nice|great|now|and|then|so|yo|please|terp ?pilot|terp|just|also|here|man|bro|dude|actually|uh|um|uhm|er|hmm|oh|well|"
                   r"thanks|thank you|gotcha|got it|sorry|my bad|like(?= (?:can|could|just|uh|um|go|open|close|click|play|search|scroll|refresh|reload|pause|start|keep|turn|show)\b)|"
                   r"no(?! (?:cookies?|alarms?|reminders?|timers?)\b)|yeah|yep|yes|can you|could you|would you|will you|i want you to|i need you to|i want to|let's|lets|go ahead and|try to|try and) )+")
END = re.compile(r"(?: (?:it's a (?:web ?)?site|the (?:web ?)?site|please|(?<=please )(?:my )?dear|(?<=thank you )dear|too|as well|for me|for now|now|right now|real quick|quickly|thanks|thank you|bro|man|dude|terp ?pilot|terp|on (?:the|this|that) (?:page|screen|site|website)|"
                 r"if you (?:can|could|don't mind|would)|if possible|(?:thank you|thanks) (?:so much|a lot)|(?:please|thank you|thanks) (?:love|honey)|thanks dear|(?:can|could|will|would) you|real fast|mate|buddy|"
                 r"(?<!^click )(?<!^press )(?<!^tap )(?<!^hit )(?:in|on) (?:the|my|that) (?:\w+ )?tab|(?:it's|its|that's|thats) (?:already )?open|there(?:'s| is) already (?:(?:a|one) (?:tab )?open|a tab)|(?:in|on|from|using|with) (?:google )?chrome|(?:in|on|from|using) (?:the|my) browser|on here|right there|over there|there|up there))+$")
NUMBERS = {w: n for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
                                      "seventeen eighteen nineteen".split())}
TENS = {w: 10 * n for n, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
FIGURE = rf"(?:\d+|(?:a )?hundred|half|halfway|max|maximum|full|{'|'.join([*NUMBERS, *TENS])})\b"
SONG = r"(?: (?:it|this|that|the (?:music|song|video|track|stream|podcast|movie|show)|my music|music|(?:this|that) (?:song|video|stream)))?"
PITCH = r"(?:it|that|this|(?:(?:the|my|this|that) )?(?:(?:pc|computer|system) )?(?:volume|music|sound|audio|video|song|track|podcast|stream|movie|film|show))"          # what can be turned up. "Turn the heat up" is no such thing
LITTLE = r"(?:(?:just )?(?:(?:a )?(?:(?:little|tiny|wee) )?(?:bit|tad|notch|touch|little)(?: more)?|slightly|some more|more))"
VERB = r"(?:open|go|close|click|play|search|scroll|switch|turn|pause|show|move|drag|put|bring|refresh|reload)"
AGAIN = re.compile(rf"({VERB})\b(?: (?!and\b|then\b|but\b)[\w']+){{0,3}}? (?=\1\b(?!(?<=search) (?:bar|box|field)\b))")        # "go to the, um, go to the YouTube tab": he started over. "Search Marlo in the search bar" is no new start
ASKED = re.compile(r"^(?:(?!\b(?:and|then|but)\b).)*?\b(?:can|could|would|will) you\b(?P<first>.*?)(?<!\band )(?<!\bthen )\b(?=(?:can|could|would|will) you\b(?P<next>.*))")
FIXED = [(re.compile(p), kind, value) for p, kind, value in (
    (r"(?:go |take me |navigate )?back(?: (?:a|one) page| to the (?:last|previous) page)?", "page", "back"),
    (r"(?:go |take me |navigate )?forward(?: (?:a|one) page)?", "page", "forward"),
    (r"(?:refresh|reload)(?: (?:it|this|that|the page|this page|the tab|this tab))?", "page", "reload"),
    (r"(?:scroll|keep scrolling|page|go)(?: down| further down)(?: (?:a (?:little|bit)(?: more)?|a little bit(?: more)?|some more|more|again|further))?|scroll", "scroll", "down"),
    (r"(?:scroll|page|go)(?: back)? up(?: (?:a (?:little|bit)(?: more)?|a little bit(?: more)?|some more|more|again|further))?", "scroll", "up"),
    (r"(?:scroll |go )?(?:all the way |back )?(?:up )?to the (?:very )?top(?: of (?:the|this) page)?", "scroll", "top"),
    (r"(?:scroll |go )?(?:all the way )?(?:down )?to the (?:very )?bottom(?: of (?:the|this) page)?", "scroll", "bottom"),
    (r"(?:next|skip)(?: (?:to the )?(?:next )?(?:song|track))|skip(?: this| this one| that)?|skip (?:the|this|that) (?:song|track)|(?:play|go to) (?:the )?next (?:song|track)", "pc", "next"),
    (r"(?:previous|last) (?:song|track)|go back a (?:song|track)|(?:play|go(?: back)? to) (?:the )?previous (?:song|track)", "pc", "previous"),
    (r"pause" + SONG, "pc", "pause"), (r"(?:resume|un ?pause)" + SONG, "pc", "play"),
    (r"mute(?: (?:it|this|that|the (?:sound|volume|pc|computer|video|stream|music)))?|(?:(?:turn|switch) )?(?:the )?(?:sound|audio) off|(?:turn|switch) off the (?:sound|audio|volume)", "pc", "mute"), (r"(?:(?:turn|switch) )?(?:the )?(?:sound|audio) (?:back )?on|(?:turn|switch) (?:back )?on the (?:sound|audio)|un ?mute(?: (?:it|this|that|the (?:sound|volume|pc|computer|video|stream|music)))?", "pc", "unmute"),
    (rf"(?:turn {PITCH} (?:back )?up|turn up (?!(?:it|that|this)\b){PITCH}|volume up|(?:raise|increase) (?:the |my )?(?:volume|sound)|(?:make {PITCH} )?louder)(?: {LITTLE})?|(?:make {PITCH} )?{LITTLE} louder", "pc", "louder"),
    (rf"(?:turn {PITCH} (?:back )?down|turn down (?!(?:it|that|this)\b){PITCH}|volume down|(?:lower|reduce|decrease) (?:the |my )?(?:volume|sound|music)|(?:make {PITCH} )?quieter)(?: {LITTLE})?|(?:make {PITCH} )?{LITTLE} quieter", "pc", "quieter"),
    (r"(?:minimize|minimise)(?: (?:it|this|that|the (?:active |current )?window|this window))?", "pc", "minimize"),
    (r"(?:maximize|maximise|full ?size)(?: (?:it|this|that|the (?:active |current )?window|this window))?", "pc", "maximize"),
    (r"(?:erase|clear|delete|remove|scratch|undo)(?: all)?(?: of)? (?:it|that|this|the text|that text|what (?:you|i)(?: just)? (?:wrote|typed|said)|everything)", "erase", None),
    (r"(?:(?:make|put|get) (?:it|this|that|the video) (?:in |on |into |to )?|go )?full ?screen(?: (?:it|this|that|mode|the (?:video|window|stream)))?", "full", None),
    (r"(?:exit|leave|get out of|end|close|stop|turn off)(?: the)? full ?screen(?: mode)?|full ?screen off|un ?full ?screen(?: (?:it|this|that))?", "unfull", None),
    (r"close (?:this|that|the) tab", "pc", "close tab"),
    (r"(?:go to (?:the )?|switch to (?:the )?|the )?next tab", "next tab", 1), (r"(?:go to (?:the )?|switch to (?:the )?|the )?(?:previous|last) tab", "next tab", -1))]
WHOSE = r"(?:(?:whole |entire )?(?:pc|computer|system|windows|laptop|master)(?:'s|s)? )"
ABOUT = r"(?:(?:like|about|around) )?"
LEVEL = re.compile(rf"(?:(?:set|turn|put|change) )?(?:the |my )?{WHOSE}?(?:(?:volume|sound) (?:(?:up |down |back (?:up |down )?)?(?:to |but |too )|at |on )?|(?:audio|speakers?) (?:to |at |on )){ABOUT}([a-z0-9 ]+?)(?: percent)?|"
                   rf"(?:turn|bring) (?:it|that|this|the (?:volume|sound|music|video|song|stream)) (?:(?:up |down |back (?:up |down )?)?to |at ){ABOUT}([a-z0-9 ]+?)(?: percent)?|"
                   rf"(?:raise|increase|lower|reduce|decrease|(?:turn|bring) (?:up|down)) (?:the |my )?{WHOSE}?(?:volume|sound|music) (?:to |at ){ABOUT}([a-z0-9 ]+?)(?: percent)?")
# "Volume up ten" is ten more than now, and "volume up to ten" is ten. Without a word in between, the first is meant: at sixty, ten would be nearly silent.
BY = re.compile(rf"(?:(?:set|turn|put|bring) )?(?:the |my )?{WHOSE}?(?:volume|sound) (up|down) (?:by )?{ABOUT}([a-z0-9 ]+?)(?: percent| points?)?|"
                rf"(?:turn|bring) (?:it|that|this|the (?:music|video|song|stream)) (up|down) (?:by )?{ABOUT}([a-z0-9 ]+?)(?: percent| points?)?|"
                rf"(raise|increase|lower|reduce|decrease|(?:turn|bring) up|(?:turn|bring) down) (?:the |my )?{WHOSE}?(?:volume|sound|music) by {ABOUT}([a-z0-9 ]+?)(?: percent| points?)?")
ENDS = re.compile(rf"(?:turn |put )?(?:{PITCH} )(?:all the way|right|fully) (up|down)|(?:turn |put )?(?:{PITCH} )(?:up|down) all the way|(half|full|max|maximum) volume|(?:(?:turn|set|put) )?(?:the )?(?:volume|sound) (?:to|on|at) (?:the )?(max|maximum)|"
                  r"(?:(?:turn|set|put) )?(?:the )?(?:volume|sound) to (a third|a quarter|three quarters)")
MUCH = r"(a few|a couple(?: of)?|(?:[a-z]+|\d+)(?:[ -](?!more\b|seconds?\b|secs?\b|minutes?\b|mins?\b)[a-z]+)?|a|half a)(?: more)? (seconds?|secs?|minutes?|mins?)"
FILM = r"(?: (?:the|this|that) (?:video|song|clip|movie|one)| it| this| that)?"
SEEK = re.compile(rf"(skip|go|jump|move|seek|fast forward|forward|rewind)(?: me)?{FILM}(?: (ahead|forwards?|back|backwards?))?{FILM}(?: (?:by|about|like|another|for))* {MUCH}(?: (ahead|forwards?|back|backwards?|in))?{FILM}")
BIT = re.compile(rf"(skip|jump|fast forward|rewind)(?: (ahead|forwards?|back|backwards?))?{FILM}(?: (?:a (?:little|bit)|a little bit))?|(go) (back|forward|ahead) (?:a (?:little|bit)|a little bit)")
AGO = re.compile(rf"(?:(back|ahead|forwards?) {MUCH}|{MUCH} (back|ahead|forwards?))")          # "back ten seconds", "ten seconds back"
SEEK_TO = re.compile(r"(?:skip|go|jump|take me|move|seek|fast forward|rewind)(?: (?:the video|it|this|that))?(?: (?:ahead|forward|back))? to (?:the )?(\d{1,2}(?:[: ][0-5]\d){1,2}|(?:\d{1,3}|[a-z]+(?: [a-z]+)?) (?:minutes?|mins?)(?: mark)?)")
OVER_AGAIN = re.compile(r"(?:start|play|run)(?: (?:the|this|that) (?:video|song|clip)| it| this| that)? (?:over(?: again)?(?: from the (?:start|beginning|top))?|again from the (?:start|beginning|top)|from the (?:very )?(?:start|beginning|top))|restart (?:(?:the|this|that) (?:video|song|clip)|it|this|that)|"
                        r"(?:go |take me |skip |rewind )?(?:it )?(?:back )?to the (?:start|beginning)(?: of (?:the|this) (?:video|song|clip))?")
PLAY_IT = re.compile(r"(?:play|start|continue)(?: (?:it|this|that|the (?:video|song|clip)))?|(?:play|start) again|(?:press|hit) play")        # not "play it again": from here, or from its start? That is for the model
NEXT_ONE = re.compile(r"(?:(?:play|go to|skip to|put on) )?(?:the )?next (?:video|one|song)|skip(?: (?:this|that|the))?(?: (?:video|one|song))?|skip it")
SKIP_IT = re.compile(r"skip(?: (?:it|this|that|this one|that one))?|skip(?: (?:the|this|that|these|those))? (?P<ad>(?:ad|advert|advertisement|commercial)s?)")        # while an advert runs, "skip" means that and not the video
ALL_SOUND = re.compile(r"\b(?:pc|computer|system|windows|laptop|master)\b")       # the PC's own volume, not that of the video in front
# "Can you continue scrolling, like continuously, until I say stop?"
ROLL = re.compile(r"^(?=(?:scroll|keep|continue|resume|carry on|start|begin|auto ?scroll|slowly|automatically|continuously|go)\b)(?=.*\b(?:auto ?)?scroll(?:ing)?\b)"
                  r"(?=.*(?:\b(?:keep|continue|start|begin|auto|autoscroll|automatically|continuous|continuously|constantly|slowly|smoothly|non ?stop|forever|carry on|resume)\b|\b(?:until|till) (?:i|you hear)\b|\b(?:by itself|on (?:its|your) own)\b)).+$")
# "Doom scroll for me", "scroll through my feed": the same. "Doom scroll Twitter" names a site as well.
FEED = re.compile(r"(?:(?:start|begin|go|keep|continue|do|some|a bit of|let's|lets|on) )*(?:doom ?scroll(?:ing)?|scroll(?:ing)? (?:all the way )?(?:through|along)(?= (?:my|the|this|that|it|here)\b))"
                  r"(?: (?:slowly|fast|quickly|down|up))?(?: (?:(?:through|down|on|in|along) )?(?:(?:my|the|this|that) )?(?P<where>[a-z0-9 .]+?))??"
                  r"(?: (?:for me|for (?:a|me a) (?:bit|while|little|little bit|minute)|a bit|a while|until (?:i|you hear)\b.*|by itself|on your own|slowly|please))*")
HERE = {"feed", "page", "timeline", "home feed", "homepage", "home page", "here", "it", "this", "that", "site", "website", "tab", "list", "whole page", "whole thing", "comments", "replies", "results"}
# Every word of it has to be about that: "keep the scroll position" and "go stop the auto scroll" have the same words in them. What he scrolls through may have any name, and why or how long may be said in any words
ROLL_WORDS = set("in window while scroll scrolling autoscroll auto up down upward upwards downward downwards on the this that page screen website site feed timeline list comments posts tweets results article thing it me to go going keep continue resume carry start begin automatically continuous continuously constantly "
                 "slow slowly slower fast faster quickly smoothly gently nicely nice really very super nonstop forever by itself its your own please just like a an at bit little more again my for of all whole through kinda kind sort steady pace speed terp okay".split())
ROLL_THROUGH = re.compile(r"(\bscroll(?:ing)?(?: (?:up|down|slowly|automatically|continuously|on))*) through(?: (?!without\b|until\b|till\b)[\w']+){1,4}")
ROLL_TAIL = re.compile(r" (?:(?:all the way )?to the (?:end|bottom)$|(?:until|till) (?:you (?:reach|get to|hit|are at)|you're at) the (?:end|bottom)$|(?:until|till) (?:the|this|that|my) (?:video|song|movie|film|clip|episode|music) (?:is over|is done|ends|stops)$|(?:until|till|while|because|cause|so|so that) (?:i|i'm|i've|we|you hear)|i|i'm|i'll|i've|it's|we're|there's)\b.*$")
PACE = re.compile(r"(?:(?:go|scroll|make it(?: go)?|keep going) )?(?:a (?:little|bit|little bit) |much |way |even )?(faster|slower|quicker)(?: (?:a (?:little|bit)|a little bit))?|(speed|slow)(?: (?:it|this|that))? (?:up|down)(?: (?:a (?:little|bit)|a little bit))?|slow it down")
AIM = re.compile(r"(?:(click|press|tap|hit|push)(?: on)?|(?:go|take me|bring me|get me|get)(?: back)?(?: over)? (?:to|on)|(?:go)|open(?: up)?|launch|show(?: me)?|switch(?: back| over)? to|check|pull up|bring up|select) "
                 r"(?:(?:the|my|that|this|a) )?(.+)")
FOLDER_NAME = r"(?:downloads|documents|desktop|pictures|videos|music) folder"
FOLDER = re.compile(rf"(?:open(?: up)?|show me|go to|take me to|pull up|bring up) (?:(?P<whose>my|the) )?(?P<folder>{FOLDER_NAME})(?: (?:please|for me|thanks|thank you))*")
STARTS = re.compile(r"(?:start(?: up)?|fire up|boot up) (?:the |my )?(.+?)(?: app)?")          # only what is installed under that name: "start the video" and "start recording" are something else
SCREEN = rf"(?!(?:the |my |your )?(?!left|right|main|primary|first|other|second |next)\w+ one$)({monitors.NAME})"        # "drag this to the top one", "the third one": that can be a row or a column, so it takes the word screen
OPEN_ON = re.compile(rf"(?:open(?: up)?|launch|start|show(?: me)?|pull up|bring up) (?:the |my )?(.+?) (?:up )?(?:on|to|onto|over on) {SCREEN}")
MOVE = re.compile(rf"(?:move|drag|put|bring|throw|slide|send|pull|get) (?:the |my )?(.+?)(?: window)?(?: back)?(?: over)? (?:to|on|onto) {SCREEN}")
OVER = re.compile(r"(?:move|drag|bring|slide|pull) (?:the |my )?(.+?)(?: window)? over(?: here)?")
IT = {"it", "this", "that", "this window", "that window", "window", "this one", "that one"}
CLOSE = re.compile(r"(?:close|quit|exit)(?: out of)? (?:the |my |this |that )?(.+?)(?: (?:app|window|program))?")
FIRSTS = {"first": 0, "1st": 0, "top": 0, "second": 1, "2nd": 1, "third": 2, "3rd": 2, "fourth": 3, "fifth": 4}
THING = r"one|video|result|post|tweet|link|stream|song|track|thread|clip|short"
PICK = re.compile(rf"(?:play|open(?: up)?|click(?: on)?|watch|select|pick|choose|put on|start|show me|go to) (?:the |that )?(?!top$)({'|'.join(FIRSTS)})(?: (?:{THING}))?|(?:the )?({'|'.join(FIRSTS)}) (?:{THING})")
# On these sites a result is a link of this form. Anywhere else, which one is "the first" is for the model to say.
ITEMS = [(re.compile(r"//(?:www\.|m\.)?youtube\.com"), re.compile(r"youtube\.com/(?:watch\?v=|shorts/)([\w-]{6,})")), (re.compile(r"//(?:x|twitter)\.com"), re.compile(r"/status/(\d+)$")),
         (re.compile(r"//(?:www\.)?reddit\.com"), re.compile(r"/comments/(\w+)"))]
# "Search for cats, I mean dogs", "Bitcoin, no, Ethereum", "close the tab and open Discord, wait no, don't close it". With a mark in front of it one such word is enough; without one it can be a title: "No Doubt", "Actually Romantic"
TAKEN = re.compile(r"(?:[,;.!?\u2026\u2013\u2014]|\s-)[\s.\"\u201d]*(?:(?:uh|um|uhm|er|oh|ah|and|but|or|well|okay|ok|hmm)\b[\s,.]*)*(?:(?:no|nope|nah)\b(?! (?:rush|hurry|worries|problem))|wait\b|actually\b|i mean\b(?! it\b)|i meant\b|sorry\b|scratch that\b|never ?mind\b|not\b|"
                   r"(?:mejor no|olv[ií]dalo|d[eé]jalo)\W*$|forget (?:it|that|about)\b|don['\u2019]?t\b(?! worry)|do not\b|make (?:that|it) (?:an? )?\w+\W*$|or rather\b|rather\b|instead\b|"
                   r"just kidding\b|kidding\b|on second thoughts?\b|(?:hang|hold) on\b|w?oops\b|cancel (?:that|it|the)\b|stop\W*$|(?:leave|keep) (?:it|that|this|the|them)\b)|"
                   r"\b(?:no,? wait|wait,? no|oh,? wait\b|(?:just|i'm|only) kidding\W*$|on second thoughts?\b|or rather\b|scratch that|i mean(?! it\b)|i meant|actually,?\s+(?:no|don['\u2019]?t|not)\b|"
                   r"actually,?\s+(?:cancel (?:it|that)|stop (?:it|that|searching|the search))(?:,? please)?\W*$|"
                   r"(?<!\bthat )(?<!\bwhich )(?<!\bwho )(?<!\bfor )actually,?\s+(?:do not\b|stop(?:,? please)?\W*$)|no (?:in|on|for) \w+\W*$|(?<!for )(?<!search )never ?mind\W*$)", re.I)
# "Open Netflix and turn the volume to 40 when I say movie night", "... every night at eleven": what stands at the end is about all of it, so none of it is for now
LATER_SUFFIX = r"later(?:\s+(?:today|tonight|this\s+(?:morning|afternoon|evening)))?(?:,?\s+(?:please|thanks|thank\s+you))?\W*$"
ALL_LATER = re.compile(rf"\b(?:{LATER_SUFFIX}|(?:whenever|each time|every ?time) i\b|(?:when|if|once|as soon as) i(?:'m)? (?:say|get|come|leave|start|finish|wake|press|hit|type|call|go|sit|am|done|back|home|ready)\b|(?:every|each) (?:single )?(?:other )?(?:day|night|morning|evening|afternoon|week|weekday|weekend|hour|(?:mon|tues|wednes|thurs|fri|satur|sun)day)s?\b|(?:and )?call (?:that|this|it|all that) (?!off\b|in\b|back\b|up\b)\w+)", re.I)
ENGINES = {"youtube": "https://www.youtube.com/results?search_query=", "twitter": "https://x.com/search?q=", "x": "https://x.com/search?q=", "google": "https://www.google.com/search?q=",
           "reddit": "https://www.reddit.com/search/?q=", "github": "https://github.com/search?q=", "twitch": "https://www.twitch.tv/search?term=", "amazon": "https://www.amazon.com/s?k="}
WHERE = "|".join(ENGINES)
HUNT = re.compile(rf"(?:search|look)(?: up)?(?: (?:on )?({WHERE}))? for (.+?)(?: on ({WHERE}))?|search(?: up)? (?!for\b)(.+?)(?: on ({WHERE}))?|look up (.+?) on ({WHERE})|(google)(?: search(?! (?:console|engine|bar|history|operators?|trends|ads|lens|api|results|quality|party)\b))?(?: for(?! (?:education|work|work ?space|startups|business)\b))? (.+)")
ODD = re.compile(r"[+#@$%&/\\*=<>]")                # "C++" and "$SOL" do not survive being cut to plain words
HOMEPAGE = re.compile(r"(?:(?:go|take me|bring me|get me)(?: back)?(?: over)? to |open |show me )?(?:the |my )?(?:(?:home ?page|home|main page|front page) (?:of|on|for) (?:the )?([a-z ]+)|([a-z ]+?)(?:'s)? (?:home ?page|main page|front page))")
VERBS = re.compile(rf"^{VERB}\b")
DANGLING = {"should", "could", "would", "can", "will", "if", "and", "but", "or", "because", "when", "while", "we", "i", "you", "they", "he", "she", "was", "is", "are", "be", "not", "don't", "never", "think", "want", "maybe", "about", "than", "then", "so"}
CORRECTS = re.compile(r"^(?:(?:oh|uh|um|uhm|er|ah|hm+|well|so|and|or|yeah|no|wait|okay|ok) )*(?:no|nah|nope|wait|actually|i mean|i meant|sorry|never ?mind|not that|instead|rather|don't|oops|whoops|hold on|hang on|my (?:bad|mistake)|on second thoughts?|(?:scratch|cancel|undo|forget|drop) (?:that|it)|make (?:that|it (?=\d|(?:" + "|".join([*NUMBERS, *TENS]) + r")\b)))\b|^.*\binstead(?: (?:please|thanks|thank you))*$")
UNFINISHED = {"the", "a", "an", "my", "to", "on", "of", "in", "for", "at", "with", "this", "that", "new", "um", "uh", "like"}     # more is coming
JOINED = re.compile(r"\b(?:and|then|but)\b")
LISTED = re.compile(r"(?:(?:chat|dms?|conversation|messages) with )(.+)|(?!(?:new|group|voice|video|live|private|direct|next|last|first|other|same|this|that) \w+$)(.+) (?:channel|chat|dms?|conversation|playlist)")
THINGS = {"file", "folder", "document", "picture", "photo", "image", "video", "screenshot", "recording", "pdf"}      # "open that file" means one of his, not the File menu; "click file" does mean the menu
NAMED = {"me"}              # words of the names here, see half()
NO_SEARCH = re.compile(r"(?:(?:on|in|up|the|for) )*(?:it|this|that|these|those|him|her|them|one|again|the same(?: (?:thing|one))?|something|anything|stuff|things?|up|on|here|bar|box|field|web|internet|(?:this|that|these|those) \w+)?(?: (?:up|on|here|else|again))*")
MEANT = re.compile(r"(?i)[,.!?]\s*(?:okay|ok|yeah|yes|that's (?:it|all)|thats (?:it|all))[\s.!?]*$|^\W*(?:\w+\W+){0,4}?(?:search|look) (?:bing|duckduckgo|yahoo|safari|firefox) for\b")          # "for cats, okay", "search Bing for ...": not all of it is what is looked for
# "Google the error on my screen": what those words are has to be read first
POINTED = re.compile(r"(?:(?:for|up) )?(?:the|this|that|these|those|my|whatever|what) (?:.*\b(?:(?:on|in|from) (?:my|the|this) (?:screen|clipboard)|(?:i(?:'ve)?|i am|i'm) (?:just )?(?:got|get|getting|see|seeing|copied|selected|highlighted|marked))|(?:\w+ )?(?:error|warning)(?: (?:message|code|text|here))?|clipboard|(?:selected|highlighted|marked|copied) \w+|same (?:thing|one)|.*\b(?:of|on|in) (?:this|that) (?:page|video|tab|window|site|article)|.*\bplaying(?: (?:now|right now))?)")
POINTED_TOO = {"the error", "the warning"}         # with nothing behind it that says which
# "Search for the form and print it": the second half is no part of what is looked for
MORE = re.compile(r" (?:and(?: then)?|then) (?:(?:print|forward|send|save|make|turn|put|set|take|close|mute|pause|copy|download|share|post|email|mail|add|delete|bookmark|skip|show|find|start|stop|minimize|maximize) (?:it|them|that|this|these|those|one|the|a|an|my|me|down|up|to)|(?:mute|unmute|pause|print|minimize|maximize|full ?screen)$)\b")
ELSEWHERE = re.compile(r"(?:in|on) (?:a|an|another|a separate) (?:new |other |separate |different |fresh |second |private |incognito )*(?:tab|window) (?:for )?.+|.+ (?:in|on) (?:a|an|another) (?:new |other |separate |different |fresh |second |private |incognito )*(?:tab|window)")
WHICH_TAB = {"new", "empty", "blank", "other", "another", "different", "same", "current", "right", "left", "wrong", "next", "last", "previous", "top"}       # "open a new tab" is not the tab about New York
KINDWORD = re.compile(r" (button|link|icon|page|section|option|menu|feed|timeline|screen)$")
SAME = [{"home", "homepage", "home page"}, {"messages", "dms", "direct messages", "direct massages", "my dms", "chat"}, {"messages", "dms", "direct messages", "my dms", "inbox"}, {"notifications", "notifs", "alerts"},
        {"settings", "preferences"}, {"profile", "account", "my profile"}, {"explore", "search and explore"}, {"subs", "subscriptions"}, {"lists", "list"}]
# "Select all" marks everything and is not the All tab, "go live" is not the page called Live, and "click on" is only half said. Unless a control is called exactly that
NAMELESS = re.compile(r"(?:select|check) (?:all|everything)|show(?: me)? (?:more|less)|go (?:on|in|out|off|up|down|live)|check (?:in|out|on)|(?:click|press|tap|hit|push|open) (?:on|up)|(?:switch|get|show(?: me)?) on|show(?: me)? off")
COUNTED = {*FIRSTS, "last"}             # "the first button" is not the button called First
PLACED = COUNTED | {"new", "next", "previous", "other", "another", "blank", "empty"}        # "a new tab" is not the tab, or the button, called New
NTH_NAMED = re.compile(rf"({'|'.join(FIRSTS)}) (?!page$)(.+?)(?: (button|link|icon))?")
BESIDE = re.compile(r"(.+?)(?: (button|link|icon))? (?:next to|beside) (?:the |my )?(.+)|(.+?) (button|link|icon) for (?:the |my )?(.+)")
SIDED = re.compile(r"(?!(?:left|right)(?: hand)? (?:button|link|icon)$)(?:(.+?)(?: (button|link|icon))? (?:on|to) the (left|right)(?: side)?|(left|right)(?: hand)? (.+?)(?: (button|link|icon))?)")
SMALL = {"the", "a", "an", "my", "of", "for", "and", "on", "in", "to", "with", "from", "about", "that"}
MAIL = {"mail", "mails", "email", "emails", "e", "inbox"}       # "e-mail" arrives as two words
FOXES = {"firefox.exe", "zen.exe", "librewolf.exe", "waterfox.exe", "floorp.exe"}           # see gecko.py
BROWSERS = {"chrome.exe", "msedge.exe", "brave.exe", "vivaldi.exe", "opera.exe", "chromium.exe", "arc.exe"} | FOXES
NOISE = {"unread", "new", "items", "item"}
COUNT = re.compile(r"\d+[kmb]?")
PRESSABLE = {"Button", "Hyperlink", "TabItem", "MenuItem", "RadioButton", "SplitButton", "ListItem"}
SITES = {"twitter": r"(?:/|on) X$", "x": r"(?:/|on) X$", "youtube": r"YouTube$", "gmail": r"Gmail$",
         "hacker news": r"Hacker News$", "claude": r"\bClaude$", "twitch": r"\bTwitch$", "netflix": r"\bNetflix$"}

HOMES = {"twitter": "https://x.com/home", "x": "https://x.com/home", "youtube": "https://www.youtube.com/", "gmail": "https://mail.google.com/", "reddit": "https://www.reddit.com/",
         "github": "https://github.com/", "hacker news": "https://news.ycombinator.com/", "chatgpt": "https://chatgpt.com/", "claude": "https://claude.ai/", "twitch": "https://www.twitch.tv/",
         "netflix": "https://www.netflix.com/", "google": "https://www.google.com/", "tiktok": "https://www.tiktok.com/", "instagram": "https://www.instagram.com/"}
# More places people name out loud. An installed app of that name goes first, and so does a tab that is already open.
PLACES = {"excalidraw": "excalidraw.com", "tldraw": "www.tldraw.com", "figma": "www.figma.com", "canva": "www.canva.com", "notion": "www.notion.so", "linear": "linear.app", "vercel": "vercel.com/dashboard",
          "stack overflow": "stackoverflow.com", "wikipedia": "en.wikipedia.org", "amazon": "www.amazon.com", "ebay": "www.ebay.com", "facebook": "www.facebook.com", "linkedin": "www.linkedin.com",
          "pinterest": "www.pinterest.com", "whatsapp": "web.whatsapp.com", "telegram": "web.telegram.org", "discord": "discord.com/channels/@me", "spotify": "open.spotify.com", "soundcloud": "soundcloud.com",
          "kick": "kick.com", "google docs": "docs.google.com/document/", "google sheets": "docs.google.com/spreadsheets/", "google slides": "docs.google.com/presentation/", "google drive": "drive.google.com",
          "google maps": "www.google.com/maps", "google calendar": "calendar.google.com", "google translate": "translate.google.com", "youtube studio": "studio.youtube.com", "youtube music": "music.youtube.com",
          "gemini": "gemini.google.com", "grok": "grok.com", "perplexity": "www.perplexity.ai", "hugging face": "huggingface.co", "openai": "openai.com", "anthropic": "www.anthropic.com", "roblox": "www.roblox.com",
          "tradingview": "www.tradingview.com", "trading view": "www.tradingview.com", "dexscreener": "dexscreener.com", "dex screener": "dexscreener.com", "pump fun": "pump.fun", "photopea": "www.photopea.com",
          "product hunt": "www.producthunt.com", "tweetdeck": "pro.x.com", "x pro": "pro.x.com", "google photos": "photos.google.com", "google keep": "keep.google.com", "kalshi": "kalshi.com", "polymarket": "polymarket.com"}
HOMES |= {name: "https://" + place for name, place in PLACES.items() if name not in HOMES}


def signed(name):
    """How a site's own tabs are called: its name in front or at the end, set apart. "Amazon rainforest - Wikipedia" and "How I use GitHub - YouTube" only speak of one."""
    name = re.escape(name).replace(chr(92) + ' ', '[ .]?')
    return (rf"(?i)^(?!.*(?: - YouTube| - Wikipedia| : r/\w+| / X)$)(?:\(\d+\+?\) )?(?:\u2022 )?(?:google )?{name}(?: web)?(?:\.com|(?:\.com?)?\.[a-z]{{2}})?(?:$|[.:,]| [-\u2013\u2014|:\u00b7\u2022])|"
            rf"(?:[-\u2013\u2014|:\u00b7\u2022/]|\bon) {name}(?: web| playlist)?$")


SITES |= {name: signed(name) for name in [*PLACES, "github", "chatgpt", "reddit"] if name not in SITES}
SITES["reddit"] += r"|(?:^| : )r/\w"
JOINED_UP = {name.replace(" ", ""): name for name in [*HOMES, *SITES]}


def place(name):
    """"Chat GPT", "Tik Tok" and "what's app" are how the names of sites are often written down."""
    return name if name in HOMES or name in SITES else JOINED_UP.get(re.sub(r"[ ']", "", name), name)


NAMED |= {x for name in [*HOMES, *SITES, *(x for group in SAME for x in group)] for x in name.split()}
ENDINGS = "com|org|net|io|ai|gg|dev|app|fun|tv|xyz|co|so|us|uk|edu|gov"
SPELLED = re.compile(r"(?i)^\W*(?:(?:hey|terp ?pilot|terp|(?:can|could|would|will) you|please|just|now|ok|okay|um|uh|so|then|and|let's|lets|i want (?:you )?to|go ahead and)[ ,]+)*(?:open|go to|take me to|bring up|pull up|navigate to)(?: up)? "
                     r"(?:the (?:web ?)?site )?(?:https://)?(\w[^\s/]*(?: (?!slash\b|forward\b)[^\s/]+){0,11}?)((?:/|(?: forward)? slash )\w.{0,200}?)?(?:,? (?:for me|please|now|right now|real quick|thanks|thank you))*\W*$")
KNOWN = {x for home in HOMES.values() for x in urlsplit(home).hostname.split(".")[:-1] if len(x) > 3}
UNSAID = re.compile(r"(?i)(?<!\bthe)(?<!\ba) dot\b|\b(?:slash|www)\W*$")         # an address that is still being said


def spelled(text):
    """"Go to tradingview dot com", "news dot y combinator dot com slash newest": the address itself, or nothing. Several words before a dot are only put together
    where the site is known here or they are single letters: whether "my bank dot com" has a hyphen in it, nobody said."""
    m = len(text) < 400 and SPELLED.match(text.strip())
    if not m:
        return None
    host = re.sub(r"\b(?:[a-z]\.){2,}(?= dot )", lambda x: x[0].replace(".", ""), m[1].lower().rstrip(".,;:!?"))       # "B.B.C. dot co dot uk"
    labels = []
    for x in re.split(r"\.| dot ", re.sub(r"^(?:triple w|double ?u double ?u double ?u|w w w)(?= dot |\.)", "www", host)):
        whole = x.replace(" ", "")
        if not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?", whole) or " " in x and whole not in KNOWN and not re.fullmatch(r"[a-z](?: [a-z])+", x):
            return None
        labels.append(whole)
    if len(labels) < 2 or not re.fullmatch(ENDINGS, labels[-1]):
        return None
    path = re.sub(r"(?i)(?: forward)? slash (\w+)", lambda x: "/" + x[1].lower(), m[2] or "/")          # what is written keeps its capitals
    if not re.fullmatch(r"/|(?:/[\w~-]+)+", path, re.A):
        return None
    url = "https://" + ".".join(labels) + path
    return None if effects.LEAVES.search(url) or disguise.acts(url, "") else url             # an address that signs him out or deletes something is asked about, and that is not done here


def number(text):
    parts = text.split()
    if len(parts) == 1 and parts[0].isdigit():
        n = int(parts[0])
    elif text in ("max", "full", "a hundred", "one hundred", "hundred", "maximum"):
        n = 100
    elif text in ("half", "halfway"):
        n = 50
    elif parts and parts[0] in TENS and (len(parts) == 1 or len(parts) == 2 and 0 < NUMBERS.get(parts[1], 0) < 10):
        n = TENS[parts[0]] + (NUMBERS[parts[1]] if len(parts) == 2 else 0)
    elif len(parts) == 1 and parts[0] in NUMBERS:
        n = NUMBERS[parts[0]]
    else:
        return None
    return n if 0 <= n <= 100 else None


SPAN = r"(?:[\w.]+(?: [\w.]+)? and a half (?:hours?|minutes?|mins?|seconds?|secs?)|(?:a |three )?quarters? of an hour|(?:half an?|an?|\w+ point \w+|[\d.]+|(?:(?:a|one|two|three|four|five|six|seven|eight|nine) )?hundred(?: and)? \w+(?: \w+)?|\w+(?: \w+)?) (?:hours?|minutes?|mins?|seconds?|secs?)(?: and a (?:half|quarter))?)"
SPANS = rf"({SPAN}(?:(?: and)? {SPAN}){{0,2}})"
SEEK_LONG = re.compile(rf"(skip|go|jump|move|seek|fast forward|forward|rewind)(?: me)?{FILM}(?: (ahead|forwards?|back|backwards?))?{FILM}(?: (?:by|about|like|another|for))* {SPANS}(?: (ahead|forwards?|back|backwards?|in))?{FILM}")        # "back a minute and a half", "ahead a hundred and five seconds"


def hundreds(text):
    """An amount of time: as above, and "a hundred and five" as well. "Half" is a half here and not 50, or a half minute timer rings after 50 minutes."""
    if text in ("half", "halfway", "full", "max", "maximum"):
        return .5 if text == "half" else None
    m = re.fullmatch(r"(?:(\w+) )?hundred(?: and)? (.+)", text)
    if not m:
        whole = re.fullmatch(r"(\w+) hundred", text)
        return 100 * NUMBERS[whole[1]] if whole and 0 < NUMBERS.get(whole[1], 0) < 10 else number(text)
    first, rest = 1 if m[1] in (None, "a") else NUMBERS.get(m[1]), number(m[2])
    return 100 * first + rest if first and rest and rest < 100 else None


CLOCK = [re.compile(x) for x in (
    rf"(?:(?:set(?: up)?|start|make|put on|give me|add|create) )?(?:me )?(?:(?:an?|another|the|my) )?(?:(?P<b>[a-z]+(?: [a-z]+)?) )?timer (?:(?:for|of|to) )?{ABOUT}{SPANS}(?: (?:for|called|named|labeled) (?:the |my |an? )?(?P<a>.+))?",
    rf"(?:(?:set(?: up)?|start|make|put on|give me|add|create) )?(?:me )?(?:(?:an?|another) )?{SPANS} timer(?: (?:for|called|named|labeled) (?:the |my |an? )?(?P<a>.+))?",
    rf"remind me in {ABOUT}{SPANS} (?:to |about |that )(?P<a>.+)", rf"remind me (?:to |about )(?P<a>.+) in {ABOUT}{SPANS}",
    rf"in {ABOUT}{SPANS} remind me (?:to |about |that )(?P<a>.+)", rf"(?:set|make|create|add|give me) (?:me )?a reminder (?:in|for) {ABOUT}{SPANS} (?:to |about |that )(?P<a>.+)",
    rf"(?:(?:set(?: up)?|start|make|put on|give me|add|create) )?(?:an? )?timer for (?:the |my |an? )?(?P<a>[a-z]+(?: [a-z]+)?) for {ABOUT}{SPANS}")]
# A time on the clock behind a length: "a timer for ten minutes for the pasta at five". One of the two would be lost. "Remind me in an hour to call mom at five" is clear
ON_CLOCK = re.compile(rf"\b(?:at|by|before|after|until|till) (?:(?:a )?(?:half|quarter)\b|\d|(?:{'|'.join([*NUMBERS, *TENS])})\b)|\b(?:tomorrow|tonight|today|noon|midnight|every|each|(?<=\d )(?:am|pm|a m|p m)|o'clock)\b(?!')")
LENGTH_FIRST = re.compile(r"in |remind me in |[a-z ]*?\ba reminder (?:in|for) ")
TENTHS = re.compile(r"(?i)(?<![\d.:,/])(?:(\d*)\.(\d+)|(?:(\d+) ?)?([\u00bd\u00bc\u00be]))(?=[ -]?(?:hours?|hrs?|minutes?|mins?|seconds?|secs?)\b)")
PARTS_OF = {"\u00bd": "5", "\u00bc": "25", "\u00be": "75"}
# "Cancel the timer for ten minutes", "change the timer to fifteen", "set a set a timer": these are no names of a new one
NO_NAME = re.compile(r"\b(?:\w|said|says|say|the|my|an|this|that|your|no|not|don't|never|cancel|delete|remove|stop|end|kill|clear|drop|disable|enable|dismiss|silence|mute|skip|forget|move|push|shift|missed|miss|check|pause|resume|unpause|snooze|change|adjust|edit|reset|restart|extend|"
                     r"lengthen|shorten|increase|decrease|reduce|update|switch|turn|on|off|set|start|make|put|add|create|give|keep|use|find|open|show|is|was|were|did|does|do|has|have|had|what|when|why|how|which|old|other|existing|current|running)\b")
# ... but these are: "set a push up timer", "a check in timer for ten minutes"
COMPOUND = re.compile(r"\b(?:check ?(?:in|up|out)|start up|make ?up|push ?ups?|stop motion|show ?time|open house|take ?off)\b")
# He takes it back or says it again in the same breath: "to call mom, no, at six", "for the pasta, make that twelve", "never mind". "To say no to the raffle", "for the no knead bread" and "I mean it" are what it is about
TURNED = re.compile(r"\bnot(?: now)?$|\b(?:(?<!\bto )(?<!\bsay )never ?mind|scratch that|on second thought|i meant|i mean(?! it\b)|(?<!\bto )(?<!\bthe )actually|no don't|or rather|make (?:it|that)(?= (?:\d|at\b|for\b|in\b|a (?:quarter|half)\b|half\b|quarter\b|" + "|".join([*NUMBERS, *TENS]) + r"\b)))\b|\b(?<!\bto )(?:forget|cancel) (?:it|that|about it)$|"
                    r"(?<!\bsay)(?<!\bsays)(?<!\bsaid)(?<!\bsaying)(?<!\bthe)(?<!\ba)(?<!'s)(?<!\bis)(?<!\bare)(?<!\bhas)(?<!\bhave)(?<!\bwith)(?<!\bmy)(?<!\bi'm)(?<!\bam)(?<!\bso)(?<!\bfeel) (?:no|nope|sorry|oops)\b|(?<!\bto)(?<!\bthe)(?<!\ba)(?<!'t)(?<!\bi)(?<!'ll)(?<!\bwill)(?<!\bcan)(?<!\bshould) (?:wait|hold on)(?! (?:for|in|at|on|by|until|till|with|here|there|times?|list)\b)\b|"
                    r"\b(?:to to|the the|a a)\b|\b(?:or|not) at (?=\d|(?:" + "|".join(NUMBERS) + r")\b)")
# A second one without its unit: "for the soup, twelve for the rice", "to pick up Emma, at five to pick up Liam"
SECOND = re.compile(r"\b(?:\d+|" + "|".join([*NUMBERS, *TENS]) + r") for the\b|\b(?:at|in) (?:\d[\d ]*|(?:(?:" + "|".join([*NUMBERS, *TENS]) + r") ?){1,3})(?:o'?clock |[ap]m )?(?<= )(?:to|about) (?!(?:\d|noon|midnight|" + "|".join([*NUMBERS, *TENS]) + r")\b)")
# The time behind it is not the reminder's when the words before it want it: "to tell Sam the meeting is at five", "to ask Ken if he can work on Saturday"
WANTS = re.compile(r"^that\b|\b(?:is|are|was|were|am|be|starts?|starting|begins?|leaves|leaving|closes?|opens|ends|arrives?|arriving|departs?|lands?|due|happens|(?:he|she|it|that|there|who|what|where|when|dinner|lunch|mom|dad|everyone|meeting|call|party|game|show)'s|(?:is|are|he|she|they|we|you) (?:not )?\w+ing)$|"
                   r"\b(?:if|whether|because|when|who|which|why|i'm|i'll|he's|she's|we're|we'll|they're|you're)\b.* |\b(?:trip|meeting|flight|train|book|game|show|shift|flights|trains|class|one|email|bill) that .+")


def unclear(label):
    """Words behind a timer or a reminder that are more than what it is for: a change of mind, or one more of them. Whoever thinks sorts that out."""
    return JOINED.search(label) or TURNED.search(label) or SECOND.search(label + " ")


def pointed(text, said):
    """The command with its lengths as he said them: "1.5 hours" is not "1 5 hours", and ".5 hours" are not five."""
    return plain(TENTHS.sub(lambda m: f"{m[1] or m[3] or 0} point {m[2] or PARTS_OF[m[4]]} ", text)) if TENTHS.search(text) else said


def tenths(amount):
    """"One point five". Nothing for "1.30 hours": that can be ninety minutes as well."""
    whole, _, rest = amount.partition(" point ")
    whole, rest = number(whole), str(NUMBERS.get(rest, rest))
    return float(f"{whole}.{rest}") if whole is not None and (len(rest) == 1 and rest.isdecimal() or rest in ("25", "75")) else None


def seconds(span):
    """"Two and a half hours" as a number, or nothing. "Ten minutes. Ten minutes." is ten, and "five minutes, ten minutes" is no sum: he corrects himself."""
    total, last = 0.0, 4000
    if len(same := re.findall(SPAN, span)) > 1 and len(set(same)) == 1:
        span = same[0]
    for x in re.finditer(SPAN, span):
        words_, more = re.sub(" and a (?:half|quarter)", "", x[0]), .5 if " and a half" in x[0] else .25 if " and a quarter" in x[0] else 0
        amount, unit = words_.rsplit(" ", 1)
        amount = re.sub(r"^and ", "", amount)
        if unit == "hour" and amount.endswith(" of an"):        # "a quarter of an hour"
            amount, more = "a", -.25 if amount.startswith("three") else -.75
        half = more or amount in ("half", "half a", "half an", "a half")
        size = dict(h=3600, m=60, s=1)[unit[0]]
        if size >= last:
            return None
        last = 0 if half else size               # nor are "half an hour. Thirty minutes."
        n = .5 if amount in ("half", "half a", "half an", "a half") else int(amount[0]) + .5 if unit[0] == "h" and re.fullmatch(r"[1-9] 5", amount) else 1 if amount in ("a", "an") else tenths(amount) if " point " in amount else float(amount.replace("point", ".")) if re.fullmatch(r"\d+(?:(?:\.|point)\d+)?", amount) else hundreds(amount)
        if n is None:
            return None
        total += (n + more) * size
    return total


MANNERS = r"(?: (?:please|now|okay|ok|just|thanks|thank you|bro|man|dude|terp ?pilot|terp|for me|if you (?:can|could|please)|if possible))*"
LENGTHS = [(re.compile(x), y) for x, y in ((r"\b(?:an? )?quarter of an hour\b", "15 minutes"), (r"\bthree quarters of an hour\b", "45 minutes"), (r"\bhalf a minute\b", "30 seconds"), (r"\bhalf a hour\b", "30 minutes"),
                                           (r"\b(?:an? )?couple (?:of )?(?=(?:hour|min|sec))", "2 "), (r"\ba few (?=min)", "5 "), (r"\ba few (?=(?:hour|sec))", "3 "), (r"\ban? (hour|min|minute|sec|second) or (two|three)\b(?! (?:and a half )?(?:hour|min|sec))", r"\2 \1s"))]


def quiet_for(text):
    """"Be quiet for ten minutes": how many seconds, or nothing. The marks he puts are kept: "for five minutes, two hours would be too long" is five minutes."""
    said = re.sub(r"(?<=\d)[.,](?=\d{3}(?!\d))", "", words.hushed(smooth(text)))         # 1,000 is a thousand, and 1.5 is one and a half
    said, marks, parts = re.sub(r"(\d)[.,](\d)", r"\1point\2", said), set(), []
    for part in re.split(r"[,;:.!?\u2026\u2014]+", said):
        part = " ".join(words.clean(part))
        for rule, short in LENGTHS:
            part = rule.sub(short, part)
        if part:
            parts.append(part)
            marks.add(len(" ".join(parts)))             # a mark, or the end, stands here
    said = " ".join(parts)
    quiet = words.HUSH.match(said)
    if not quiet:
        return None
    whole = lambda a, b: not any(a <= x < b for x in marks) or b in marks or bool(re.fullmatch(MANNERS, said[b:]))        # what goes on behind a mark has to end at one: otherwise it is a sentence of its own
    for more in (r"(?:(?:[\w']+ ){1,5}?(?:to|or) )?", ""):         # "thirty minutes to one hour": the longer one
        m = re.compile(rf"{MANNERS} for {more}(?:(?:the next|the|about|around|like|just|another|at least) )*({SPAN})(?![\w'])").match(said, quiet.end())        # right behind it: in "be quiet, I have worked for ten hours" that is no length of it
        if m and whole(quiet.end(), m.end()):
            break
    else:
        return None
    total, at, unit, first = seconds(m[1]), m.end(), m[1], m.end()
    sums = [(total, at)]
    while total and (m := re.compile(rf"(?: and)? ({SPAN})(?![\w'])").match(said, at)):       # "one hour and thirty minutes"
        n, size = seconds(m[1]), lambda x: "smh".index(re.findall(r"\b([hms])(?:our|in|ec)", x)[-1])
        if not n or size(m[1]) >= size(unit):
            break
        total, at, unit = total + n, m.end(), m[1]
        sums.append((total, at))
    total = next(n for n, end in reversed(sums) if whole(first, end))
    return total if total and total <= 30 * 86400 else None


def clock(said):
    """"Set a ten minute timer for the pasta": how many seconds, and what for. Nothing unless every word of it is understood."""
    said = re.sub(r"(?<=\w)-(?=(?:hour|minute|min|second|sec))", " ", said)
    m = next((m for m in (rule.fullmatch(said) for rule in CLOCK) if m), None)
    if not m:
        return None
    total = seconds(next(g for g in m.groups() if g and re.fullmatch(SPANS, g)))
    if total is None:
        return None
    before, after = m.groupdict().get("b"), m.groupdict().get("a")
    if before and after and before not in ("new", after):
        return None
    label = (after or before or "").strip()
    if before and NO_NAME.search(COMPOUND.sub("", label)) or re.match(r"make (?:the|my) timer\b", said) or m.re is CLOCK[3] and WANTS.search(label):
        return None                             # "cancel the timer for ten minutes"; "to ask Ken if he is home in an hour"
    label = "" if label in ("new", "me") else label          # "a new timer", "a timer for me": that is not what it is called
    if number(label) is not None or ON_CLOCK.search(label) and not LENGTH_FIRST.match(said):
        return None
    if not 1 <= total <= 86400 or unclear("to " * (" to " + label in said) + label) or re.search(rf"\b(?:timer|{SPAN})\b", label):
        return None                             # two of them, or something else as well: that is for the brain
    if label and re.search(r"\b(?:remind me|a reminder)\b", said) and " to " + label in said:
        label = "to " + label                   # it rings with "Time to call mom"
    return round(total), label


def lasting(seconds):
    """90 is "1 minute 30 seconds"."""
    out = [f"{n} {one}{'s' * (n != 1)}" for n, one in ((seconds // 3600, "hour"), (seconds % 3600 // 60, "minute"), (seconds % 60, "second")) if n]
    return " ".join(out)


# "Install, uh, install VLC", "add an event... add an event called dinner": he began, stopped and began again with the same words. Only with an "uh" or dots between them and with more behind it, so "skip... skip" is two
LEFT_OFF = re.compile(r"(?i)^(\W*)([a-z][\w']*(?: [\w']+){0,5})(?:,? (?:uh|um|uhm|erm),?|\.\.\.|\u2026) (?=\2 \w)")
# The whole of it is taken back at its end: "watch me do this, never mind", "switch the sound to my headphones, no, don't". No part of a name, a title or a question
# Only dots and whitespace may follow the final separator before the next word.
# Backtracking to an earlier dot just rescans the same gap on long pauses.
TAKES_BACK = re.compile(r"(?i)\w(?>[^\w'\"\u201d]*[,.;!?\u2026])[\s.]*(?:(?:oh|uh|um|okay|ok)[\s,]+)*(?:no,? wait|wait,? no|never ?mind|scratch that|forget it|actually,? no|no,? (?:don['\u2019]t|stop)|no\. stop)[\s.!]*$")


def smooth(text):
    """"open, uh, YouTube" without the "uh". In German and Portuguese "um" is a word, and "uh oh" and "I say um too often" stay."""
    if tongue.code == "en" and len(text) < 500:
        text = LEFT_OFF.sub(r"\1", text)
    return re.sub(r"(?i)(?<=\w)(?<!\bsay)(?<!\bsays)(?<!\bsaying),? (?:uh|um|uhm|erm),?(?= (?!huh|oh\b|60)\w)", "", text) if tongue.code == "en" else text


HIS_WORDS = re.compile(r"(?i)[\"\u201c]|\b(?:search|google|look up|find|type|write|dictate|say|spell|play|call(?:ed)?|named?|rename|note|remember|remind|tell|ask|text|message|send|post|reply|add|put)\b")
BROKEN = re.compile(rf"(?i)(?<![\w-])([a-z])-(?:\1-)*(?=(?:{VERB[3:-1]}|mute|unmute|skip|next|stop|resume|volume|set|start|youtube|gmail|google|spotify|discord|twitter|reddit)\b)(?=\1)|(?<![\w-])([a-z])-(?:\2-)+(?=\2)")


# "P, p, pause it", "I'm b... b... back": taken for sentences, the last one of them would be all he said. A letter by itself counts only when it comes twice, so "press p, pause it" stays
SOUNDS = re.compile(r"(?i)(?<![\w'-])([b-hj-z])(?:\.{2,}|\u2026|[,\u2013-])\s+(?:\1(?:\.{2,}|\u2026|[,\u2013-])\s+)+(?=\1[a-z]{2})")


DETERMINER = r"the|a|an|my"
REPEATABLE = rf"{DETERMINER}|to|of"
CAN_REPEAT = re.compile(rf"\b(?:{REPEATABLE})\b", re.I)


def once(text):
    """What came out twice, said once: "open y-youtube", "p-p-pause", "volume to to thirty", "set a set a timer". Not in what is to be written, found or played: "t-test", "The The"."""
    # parts() normalizes each remaining suffix. Skip the full set of
    # stutter checks if none of the words or hyphens they remove occurs.
    if tongue.code != "en" or ("-" not in text and not CAN_REPEAT.search(text)) or HIS_WORDS.search(text):
        return text
    text = re.sub(rf"(?i)\b((?:set|start|make|create) (?:{DETERMINER})),? (?=\1\b)", "", BROKEN.sub("", text))
    return re.sub(rf"(?i)\b({REPEATABLE}),? (?:\1,? )*(?=\1\b(?![ -]do\b))", "", text)


def thanked(text):
    """Without the "please" or "thanks" at its end, for what keeps his words as they are. "She always says please" and "the magic word is please" keep it."""
    return re.sub(r"(?i)(?<!\bsay)(?<!\bsays)(?<!\bsaid)(?<!\bsaying)(?<!\bis)(?<!\bwrite)(?<!\bto)(?<!\bwith)(?<!\band)(?<!\bor)(?<!\ba)(?:,? (?:please|thanks|thank you))+[\s.!]*$", "", text)


FALSE_ENDS = (UNFINISHED - {"this", "that", "new"} | DANGLING - {"i", "you", "we", "he", "she", "they", "was", "is", "are", "be", "about"} | {"sorry", "wait", "no", "nope", "actually", "mean", "meant", "rather", "oops", "er", "erm", "uhm", "hmm", "oh", "mind", "please", "just"}
              ) - {"on", "in", "at", "not", "don't", "never", "or", "if", "when", "while", "because", "than", "will", "can"}
OTHERWISE = {"not", "don't", "dont", "never", "before", "after", "when", "while", "or", "if", "instead", "until", "till", "unless", "without", "except", "because"}


def began(first, again, verb=""):
    """Did he break off and begin anew? "Go to the, um, go to YouTube" and "open Disc, open Discord" yes. "Open Word, open Excel" is two things, and "close Notepad, don't close the calculator" is the opposite of the second."""
    a, b = [w for w in first.split() if w not in ("uh", "um", "uhm", "er")], again.strip()
    if verb == "click" and a[-1:] == ["like"] or verb == "search" and a == ["for"] and b.split()[:1] and b.split()[0] not in {"for", "on", "up", "in", *ENGINES}:
        return False                            # "click like, click save" and "search for search engines"
    return not a or a == ["hear", "me"] or not set(a) & OTHERWISE and (first.split()[-1] in FALSE_ENDS or b.startswith(" ".join(a)))


def anew(said):
    """The same without what he broke off."""
    while m := ASKED.match(said):
        if not began(m["first"].strip(), m["next"]):
            break
        said = said[m.end():]
    said = START.sub("", said + " ").strip()
    while (m := AGAIN.match(said)) and began(m[0][len(m[1]):].strip(), said[m.end() + len(m[1]):], m[1]):
        said = said[m.end():]
    return said


# What the speech model adds by itself when it goes quiet behind a request. Only as a sentence of its own: "search for thank you for watching" is a search
ADDED = re.compile(r"(?i)(?<=[.!?\u2026])\s+(?:(?:thank you|thanks)(?: (?:so|very) much)? for watching|bye(?:[ -]bye)?|please subscribe)[\s.!]*$")
# "No full screen" is not "no, full screen". The comma is all there is to tell them apart, so it is looked at before it is gone
NONE_OF_IT = re.compile(r"(?i)^((?:\W*(?:please|okay|ok|hey|oh|and|so|terp ?pilot|terp)\b)*\W*)no (?=(?:(?:full ?screen(?: mode)?|scrolling|mute|muting|sound|music|(?:dark|light|night|airplane|flight) mode|night light|screen ?shots?|wi-?fi|bluetooth|captions?|subtitles?|dictation)(?:,? (?:please|thanks|thank you|now))*\W*$|(?:alarms?|timers?|reminders?)\b))")


HUSHES = re.compile(r"(?:(?:turn|make|set|put) (?:it|this|that|the (?:volume|sound|music|video)) (?:up|down|to|at|(?:a (?:bit|little) )?(?:louder|quieter))|turn (?:up|down)|(?:the )?volume|louder|quieter|un ?mute|mute)\b")


def ended(said):
    """Without what is only said along with it. "Mute it in Chrome" is about Chrome and not about the whole PC, so there the place stays."""
    m = END.search(said)
    if m and re.search(r"\b(?:chrome|browser|tab|page|site|website)\b", m[0]) and BRIGHT.fullmatch(said[:m.start()]):
        return said                         # a change inside the browser is not a change to every monitor
    return said if not m or HUSHES.match(EASY.sub("", said)) and re.search(r"\b(?:chrome|browser)\b", m[0]) else said[:m.start()]


# "Turn it down, I can't hear myself think": why he wants it, and nothing that changes what he wants. Only what is all understood: "turn it down, it's fine", "mute it, my phone I mean" and "pause it, I'm kidding" are something else
FEELS = r"(?:(?:way|far|just|so|too|a bit|a little|kind of|kinda|really|pretty|super|very|quite|all) )*(?:loud|quiet|noisy|boring|awful|terrible|annoying|much|horrible|bad|amazing|great|awesome|blaring)"
WHY = re.compile(rf"(?:(?:because|cause|cuz|since|sorry) )?(?:(?:it's|that's|this is|this song's|this song is|this one's) {FEELS}|(?:it's|that's|this is) (?:hurting my ears|killing my ears|my (?:jam|song|favou?rite(?: song| part)?))|"
                 r"i (?:(?:really|just) )?(?:love|like|hate|adore) (?:this|that|it)(?: (?:song|one|track|part|bit|tune|band))?|i (?:can't|cannot|can barely|can hardly) (?:even )?(?:hear|think|sleep|focus|concentrate|see)(?: (?:it|a thing|anything|myself(?: think)?|myself over (?:it|this|that)|the rest|them|him|her|what (?:he|she|they)(?:'s|'re| is| are) saying))?|"
                 r"i(?:'m| am) (?:(?:on|in|about to take|about to join) (?:a|the|my) (?:call|phone|meeting)|(?:so )?(?:sick|tired) of (?:it|this|that)(?: (?:song|one))?|trying to (?:sleep|think|focus|concentrate|work|read))|i(?:'ve| have) (?:got )?(?:a|this) (?:headache|call)|i (?:gotta|need to|have to|have got to) (?:take (?:a|this) call|pee|answer (?:the door|this|the phone))|"
                 r"my (?:ears|head) (?:hurts?|(?:is|are) (?:hurting|killing me))|(?:my|the) (?:\w+ ){0,2}?\w+(?:'s| is| are) (?:asleep|sleeping|ringing|calling|starting|here|at the door|on the phone)|(?:someone|somebody)(?:'s| is) (?:at (?:the|my) door|calling(?: me)?|here|on the phone))")
SAFE = {"pause", "play", "next", "louder", "quieter", "mute", "unmute"}


def reasoned(text):
    """The order in front of a reason, for what can be taken back with a word: sound, playing, scrolling. Else nothing."""
    if tongue.code != "en" or '"' in text:
        return None
    for m in re.finditer(r"[,.!;]\s+", text):
        if len(text) - m.end() < 120 and WHY.fullmatch(" ".join(words.clean(text[m.end():]))):         # a reason is short, and somebody may ramble
            said = plain(text[:m.start()])
            return said if loudness(said) or any(rule.fullmatch(said) and (kind == "scroll" or kind == "pc" and value in SAFE) for rule, kind, value in FIXED) else None
    return None


def plain(text):
    """The command without the politeness around it, and without a false start or a stuttered one, and without the reason behind it."""
    return bared(text, tongue.code)


@functools.lru_cache(64)                # a dozen parts ask this about the same words, many times a second while he talks
def bared(text, _):
    if why := reasoned(text):
        return why
    text = words.steadied(text)
    text = NONE_OF_IT.sub(r"\1i do not want any ", ADDED.sub("", text))
    text = re.sub(rf"\bvolume (?:but|too|two) (?=(?:(?:about|around|like) )?{FIGURE})", "volume to ", " ".join(words.clean(words.pluses(once(smooth(text))))))        # how "volume to 30" is often misheard. "Volume two please" is 2
    text = anew(re.sub(r"\byou tube\b", "youtube", text))
    said = casual(ended(text).strip())
    easy = casual(eased(said))
    return easy if easy != said and any(rule.fullmatch(easy) for rule, *_ in FIXED) else unaccented(said)


# How the ears write the words of these commands when he has an accent: "wolume up", "scroll don", "mood it", "close dis tap". In a command of that shape they can only mean one thing.
# Real words count only in the place given here. Left out is what may mean something else: "on mute", "tone it down", "go pack", "the Nest tab", "rezoom", "escape this", "lost tab", "scroll to the button", and "close this tap", which can be about water.
MISHEARD = [(re.compile(p), right) for p, right in (
    (r"\b(?:de|da|ze|za|zee|duh)\b(?= \w)", "the"), (r"\b(?:dis|zis|dees)\b", "this"), (r"\b(?:dat|zat)\b", "that"),
    (r"\b(?:wolume|bolume|folume|volum|wolum|volumn|wolumn)\b|^valium(?= (?:up|down|op|don)\b)", "volume"), (r"\b(?:wideo|bideo|fideo|widio|vidio)\b", "video"), (r"\b(?:musik|muzik|moosic|muzic)\b", "music"),
    (r"^(?:scrawl|scrol|skroll|scroal|escroll)\b(?= \w)", "scroll"), (r"^((?:scroll|volume|turn)(?: (?:it|that|this|(?:the|my) (?:volume|music|sound|video)))?) (?:don|done|dawn|dun|dunn|dow|dune|town)\b", r"\1 down"),
    (r"^((?:scroll|volume|turn)(?: (?:it|that|this|(?:the|my) (?:volume|music|sound|video)))?) (?:op|ap|ub|hup)\b", r"\1 up"), (r"^(?:tern|tarn|toorn)(?= (?:it|that|this|up|down|(?:the|my) (?:volume|music|sound|video))\b)", "turn"),
    (r"^(?:pose|boss)(?= (?:the|my) (?:video|music|song|movie|track|podcast|stream)$)|^(?:paws|pauze|pawz|poz)(?= \w)", "pause"), (r"^(pause|mute|unmute) (?:eat|id|et)$", r"\1 it"), (r"^(?:rezume|resoom|rezum)\b", "resume"),
    (r"^(?:mood|moot|mewt|myut|miut)(?= (?:it|this|that|the (?:sound|volume|pc|computer|video|stream|music))$)", "mute"), (r"^(?:un ?(?:mewt|myut|moot|mood)|un mute)\b", "unmute"),
    (r"^((?:go to |switch to )?(?:the )?)(?:nex|nekst|neck)(?= ta[bp]$)", r"\1next"), (r"\b(?:prewious|prefious|prebious|previus)\b", "previous"), (r"\b(next|previous|last) tap$", r"\1 tab"),
    (r"^go (?:beck|bek|bec|bak|bach)\b", "go back"), (r"\b(?:forvard|forwart|forvart|vorward|foward)\b|(?<=^go )foreword\b", "forward"),
    (r"^(?:refrech|refres|reefresh|rifresh|re fresh|refrash)\b", "refresh"), (r"^(?:relod|re load|riload|reeload)\b", "reload"), (r"\bpaige$", "page"), (r"^(?:skeep|eskip)\b", "skip"),
    (r"^((?:scroll|volume|turn)\b.*) (?:a|ah|uh|eh) (?:bit|beat|beet|bid|bet)$", r"\1 a bit"), (r"^(scroll\b.*) (?:two|too|tu|ta) the (?=top$|bottom$)", r"\1 to the "),
    (r"^(?:clothes|cloze|klose|claws|clause)(?= (?:this|that) tab$)", "close"),
    (r"\b(?:full? (?:scream|skrin|skreen)|(?:fool|ful) ?screen)\b", "full screen"))]
SAID_DIS = re.compile(r"^(?:close|clothes|cloze|klose) (?:dis|zis|dees|dat|zat) ta[bp]$")           # the accent is there for all to see, so the tap is a tab too
MENDS = ("page", "scroll", "pc", "next tab", "full", "unfull")         # nothing that erases


def unaccented(said):
    """A short, harmless command the way it was meant, if that is what comes out. Anything else stays as it was heard, for the model."""
    if not said or len(said.split()) > 9:
        return said
    if SAID_DIS.match(said):
        return "close this tab"
    meant = said
    for wrong, right in MISHEARD:
        meant = wrong.sub(right, meant)
    if meant == said:
        return said
    meant = casual(meant)
    level = LEVEL.fullmatch(meant)
    return meant if NEXT_ONE.fullmatch(meant) or next((kind for rule, kind, _ in FIXED if rule.fullmatch(meant)), None) in MENDS or level and number(next(g for g in level.groups() if g)) is not None else said


# "You can scroll down now", "maybe pause it or something". Only for what is as harmless as that: "you should follow" is talk as often as an order, and "you can look at my bank again" means every word.
EASY = re.compile(r"^(?:(?:you can|you could|you should|we can|can we|could we|feel free to|(?:i'd|i would) (?:like|love) (?:for )?you to|why don't you|do me a (?:favou?r|solid)(?: and)?|if you (?:can|could)|do you(?= mind \w+ing\b)|mind(?= \w+ing\b)|maybe|quickly|real quick) )+")


def eased(said):
    """The same without a loose opening, and without "or something" behind it."""
    return ended(START.sub("", EASY.sub("", re.sub(r" or (?:something|whatever)$", "", said)) + " ").strip()).strip()


# Loose ways to say what needs no thought. Only when every word of it is understood: "scroll through the reasons why" is something else.
AMOUNT = r"(?: (?:(?:just )?(?:a |one )?(?:little|tiny|tad|bit|wee bit|page|notch)|some|more|further|farther|again|once more|one more time))*"
LOOSE_SCROLL = set("scroll the this that for page screen website site thing it me a one just little tiny tad bit wee some more further farther again once time slightly touch downward downwards upward upwards kinda kind sort of like please back here to very all way down up lower higher top bottom end start beginning".split())
TUNE = r"music|song|track|tune|podcast"
PLAYING = rf"(?:it|this|that|(?:(?:the|this|that|my) )?(?:{TUNE}|video|vid|movie|film|show|episode|clip|stream|audio|playback|playing|thing)|(?:the )?(?:whatever|what)(?:'s| is) (?:playing|on))"
VOLUME = r"(?:the |my )?(?:volume|sound)"
HOW = r"(?: (?:just )?(?:(?:a|one) (?:(?:little|tiny|wee) )?(?:bit|little|tad|touch|notch)(?: more)?|some(?: more)?|more|again|slightly))?"        # "a lot" is not among them: one step is not a lot
LOOSE = [(re.compile(p), says) for p, says in (
    (r"(?:crank (?:it|this|that|the (?:volume|sound|music))|(?:bring|put) the (?:volume|sound|music)) up(?: (?:a (?:little|bit|little bit|touch|notch|tad)))?|crank up the (?:volume|sound|music)", "volume up"),
    (r"(?:bring|put) the (?:volume|sound|music) down(?: (?:a (?:little|bit|little bit|touch|notch|tad)))?", "volume down"),
    (r"(?:go|scroll|take me|bring me|get me|head|jump)(?: right| straight)?(?: back)? all the way(?: back)? down", "scroll to the bottom"),
    (r"(?:go|scroll|take me|bring me|get me|head|jump)(?: right| straight)?(?: back)? all the way(?: back)? up", "scroll to the top"),
    (r"(?:go|scroll|take me|bring me|get me|head|jump)(?: (?:right|straight|all the way))?(?: back)?(?: down)? (?:to the (?:very )?bottom(?: of (?:the|this) page)?|to the (?:very )?end of (?:the|this) page)", "scroll to the bottom"),
    (r"(?:go|scroll|take me|bring me|get me|head|jump)(?: (?:right|straight|all the way))?(?: back)?(?: up)? to the (?:very )?top(?: of (?:the|this) page)?", "scroll to the top"),
    (rf"(?:go|slide|head|take me|bring me|get me|move (?:the |this )?(?:page|screen))(?: (?:the |this )?(?:page|screen))?(?: back)?(?: (?:a (?:little|bit|little bit) )?(?:further|farther))? (?:down|lower){AMOUNT}|(?:a (?:little|bit|little bit) )?(?:further|farther|lower) down", "scroll down"),
    (rf"(?:go|slide|head|take me|bring me|get me|move (?:the |this )?(?:page|screen))(?: (?:the |this )?(?:page|screen))?(?: back)? (?:up|higher){AMOUNT}|(?:a (?:little|bit|little bit) )?(?:further|farther|higher) up", "scroll up"),
    (r"(?:give|do|hit|press)(?: (?:it|this|that|(?:the|this|my) (?:page|tab|site|website)))?(?: (?:a|the))?(?: quick)?(?: page)? (?:refresh|reload|f5)(?: button)?(?: on (?:it|this|that|(?:the|this|my) (?:page|tab|site|website)))?|page refresh", "refresh"),
    (r"(?:refresh|reload)(?: (?:it|this|that|(?:(?:the|this|that|my) )?(?:whole )?(?:page|web ?page|tab|site|website|browser|screen|thing|one)))?(?: (?:again|once more|one more time))?", "refresh"),
    (rf"(?:hit|press) pause(?: on {PLAYING})?|put {PLAYING} on pause|pause(?: {PLAYING})?(?: (?:for )?(?:just )?(?:a|one) (?:sec|second|minute|min|moment|bit))?|stop playing(?: {PLAYING})?|"
     rf"(?:stop|hold|halt|freeze) (?:(?:the|this|that) (?:{TUNE}|video|movie|film|episode)|my (?:{TUNE}|movie|film|episode))|"           # "stop my video" is his camera in a call, see meetings.py
     rf"(?:kill|cut|cut off|turn off|shut off|switch off) (?:the|this|that|my) (?:{TUNE})|(?:turn|switch|shut) (?:the|this|that|my) (?:{TUNE}) off|music off", "pause"),
    (rf"(?:keep|continue|resume|carry on|go on) playing(?: {PLAYING})?|(?:continue|carry on with) (?:the|this|that|my) (?:{TUNE}|video|movie|episode)|(?:un ?pause|resume)(?: {PLAYING})?|(?:press|hit) play (?:again|on (?:it|this|that))|start playing again", "resume"),
    (r"go (?:a|one) page back|(?:go )?back to the page before|go back (?:again|once more|one more time)", "go back"), (r"go forward (?:again|once more|one more time)", "go forward"),
    (r"(?:play|put on|(?:go|skip|move|move on|on|onto)(?: to)?) the next (?:song|track)|skip (?:the|this|that) current (?:song|track)", "next song"),        # "the last song" is the one before only behind "back": alone it can be the last of the list
    (r"(?:go back to|put on) the previous (?:song|track)|go back (?:to the last|one) (?:song|track)", "previous song"),
    (rf"mute (?:(?:the|this|that|my) (?:{TUNE}|audio|movie|film|show|tv show|episode|clip)|(?:the|this|that) video)|put (?:it|this|that|the (?:video|sound)) on mute|mute (?:it|this|that) for (?:a|one) (?:sec|second|minute|min|moment|bit)", "mute"),
    (r"unmute (?:the|this|that|my) (?:music|song|audio|video|movie|film|show|episode|clip)|take (?:it|this|that|the (?:video|sound)) off mute", "unmute"),
    (r"mute (?:my (?:pc|computer|laptop)|the laptop)", "mute the pc"), (r"unmute (?:my (?:pc|computer|laptop)|the laptop)", "unmute the pc"),
    (rf"turn {PITCH} (?:back )?up{HOW}|(?:raise|increase|crank up|bump up) {VOLUME}{HOW}|(?:(?:put|bring|push|bump|crank) {VOLUME}|crank (?:it|that|this|the music)) (?:back )?up{HOW}", "louder"),
    (rf"turn {PITCH} (?:back )?down{HOW}|(?:decrease|reduce|lower) {VOLUME}{HOW}|(?:put|bring|push) {VOLUME} (?:back )?down{HOW}", "quieter"),
    (r"(?:go to|go into|enter|switch to|turn on) full ?screen(?: mode)?|(?:make|put) (?:it|this|that|(?:the|this|that) video) (?:in |on |into |to )?full ?screen(?: mode)?(?: again)?", "full screen"),
    (r"(?:come out of|go out of|(?:get|take) (?:it|this|that|the video) (?:out of|off)|turn off) full ?screen(?: mode)?", "exit full screen"))]
DOING = dict(scrolling="scroll", turning="turn", muting="mute", skipping="skip", pausing="pause", refreshing="refresh", reloading="reload", going="go", moving="move", stopping="stop", clearing="clear", closing="close", opening="open", taking="take", getting="get")


def casual(said):
    """"Scroll it down for me just a tiny bit" is "scroll down". Anything that is not all understood stays as it was said, and so does half a sentence."""
    first, _, rest = said.partition(" ")
    said = f"{DOING[first]} {rest}".strip() if first in DOING else said             # "would you mind pausing that"
    if not said or said.split()[-1] in UNFINISHED - {"this", "that"} | {"just", "kind", "kinda", "sort", "very"} | (set() if re.match(r"scroll\b.* (?:up|down)\b", said) else {"slightly"}):        # "scroll down slightly" is all of it, "scroll slightly" is not
        return said
    has = set(said.split())
    if said.startswith("scroll ") and has <= LOOSE_SCROLL:
        down, up, top, end = has & {"down", "lower", "downward", "downwards"}, has & {"up", "higher", "upward", "upwards"}, has & {"top", "start", "beginning"}, has & {"bottom", "end"}
        if top or end:
            return said if top and end or "to" not in has else "scroll to the top" if top else "scroll to the bottom"
        if "way" in has:
            return said if "all" not in has or bool(down) == bool(up) else "scroll to the bottom" if down else "scroll to the top"
        return said if down and up or "back" in has and not (down or up) or has & {"to", "all"} else "scroll up" if up else "scroll down"
    return said if len(said.split()) < 10 and any(rule.fullmatch(said) for rule, *_ in FIXED) else next((says for rule, says in LOOSE if rule.fullmatch(said)), said)


def site_alone(said):
    """"Search YouTube", and not for what: the site he named, or nothing. "Google Maps" is a place as well, and not a search for maps."""
    if said.startswith("google ") and said in HOMES:
        return said
    m = re.fullmatch(rf"search(?: up)?(?: ({WHERE})| (?:on|in|through) (?:the )?([\w ]+?))(?: search)?", said)
    name = m and (m[1] or m[2])
    return name if name in HOMES else None


def half(text):
    """May its last word still be on its way, or the next one? "Go to You" is how "go to YouTube" begins, "get rid of that" how "get rid of that row" does, and "17 times twenty" how "17 times twenty three" does."""
    end = (words.clean(text) or [""])[-1]
    return end in ("this", "that", "dis", "dat", "zis", "zat") or end.isdigit() or end in NUMBERS or end in TENS or end in ("hundred", "thousand") or end not in NAMED and any(x.startswith(end) for x in NAMED)


THEN_ON = r"\b(?:and then|and|then)\b,?\s+(?:(?:after that|afterwards|finally|quickly|if you (?:can|could))\b,?\s+)*"
SOFTLY = r"(?:(?:(?:can|could|would|will) you|i (?:want|need) you to|please|also|just|now|let's|go ahead and|maybe|uh|um|uhm|er)\b,?\s+)*"
THEN = re.compile(rf"[\s,.;]*{THEN_ON}(?={SOFTLY}"
                  r"(tell|open|go|google(?=\s+how\s+to\b)|click|play|search|scroll|refresh|reload|pause|read|write|close|show|find|type|press|turn|what|give|like|check|look|summarize|explain|mute|skip|(?:pick|choose|select)(?= (?:a|an|the|one|any|some|something|whatever|me|out)\b)|"
                  r"(?:hit|press) (?:play|pause|enter)\b|unmute|unpause|resume|rewind|fast forward|drag|move|switch|let me know|see|describe|full ?screen|maximize|minimize|put|make|set|start|post|send|reply|delete|buy|follow)\b)", re.I)
# A note runs to the end of what he says, and "call mom and tell Sam about Friday" can be one thing for a list. Neither is taken apart into requests.
WHOLE = re.compile(r"^\W*(?:(?:hey|ok|okay|terp ?pilot|terp|can you|could you|please|also|and|now|so|um|uh|just)\W+)*(?:(?:(?:take|make|leave)(?: me)? (?:a|another)(?: quick| new)? note\b(?!(?: down)?(?: that)? (?:my|our|i|we)\b)|jot (?:this |that )?down\b|write (?:this|that) down\b|note to (?:self|myself)\b)\W*\w|"
                   r"(?:add|put(?! on\b))\b(?:(?!\b(?:check)?lists?\b).)*(?<!\bgo )(?<!\bswitch )(?<!\bgo back )(?<!\bswitch back )(?<!\bgo over )(?<!\bswitch over )(?<!\bjump )(?<!\breturn )(?<!\bscroll )\b(?:to|on) (?:my|our|the)(?: [\w'-]+){0,3} (?:check)?list\W*$)", re.I | re.S)
# "Read the last hour and give me a summary": he wants the summary, and not both
SUM_UP = r"(?:(?:give|get|tell|read) me (?:a|an|the) (?:[a-z]+ )?(?:summary|recap|rundown|overview|update|digest)|summari[sz]e|sum|recap)(?: (?:of|for|it|that|them|this|me|everything|up|please))*"
SUMMED = re.compile(rf"(?:read|go (?:over|through)|look (?:over|through|at)|check)\b.*\b(?:last|past|since|today|yesterday|tonight|this (?:morning|afternoon|evening))\b.* (?:and|then) {SUM_UP}")
# What stands behind a search is mostly searched for as well. What is not: these, a "then", and what is to be done with "it", "the first one", "me". A comma alone needs such a word, too.
AFTER_SEARCH = r"(?:tell|open(?! (?:late|now|all|on|till|until|\d+)\b)|click|play|read|scroll|what(?! (?:they|you|he|she|we|i|it|to|people)\b)|summarize|explain|give|(?:pick|choose|select)(?= (?:a|an|the|one|any|some|something|whatever|me|out)\b))\b"
ITS_OWN = (r"(?:(?:open|click|play|read|tell|give|pick|choose|select|close|pause|mute|unmute|show|find|check|send|press|type|save|print|copy|download|email|refresh|reload|skip)(?: on)? (?:it|that|this|these|those|them|the|me|us|one|my)\b|"
           r"what(?:'s| is| are) the\b|summari[sz]e (?:it|that|this|them|the)\b|go (?:to|back)\b|switch (?:to|back)\b|look (?:at|up|for)\b|scroll (?:up|down|to)\b|turn (?:it|the (?:volume|sound|music)|up|down)\b|(?:add|put) (?:it|that|them) (?:to|on|in|into)\b|let me know\b)")
HUNTS = re.compile(r"\b(?:search|look|google)", re.I)
AFTER_HUNT = re.compile(rf"[\s,.;]*(?:{THEN_ON}(?={SOFTLY}(?:{AFTER_SEARCH}|{ITS_OWN}|search (?:for|up|on)\b|google\b))|\b(?:and )?then\b,?\s+(?={SOFTLY}(?:close|pause|play|open|mute|go|start|stop|make|set|put)\b)|,\s+(?={SOFTLY}{ITS_OWN}))", re.I)
# "Show and tell", "point and click": a name, not two requests. "Stop and go back" is none.
PAIR = re.compile(r"\b(?:show and tell|wait and see|plug and play|point and click|press and play|pause and play (?:icons?|buttons?|symbols?)|stop and (?:go|start|look|read|think)|start and stop|open and close|give and take|look and see|kiss and make up|pick and (?:choose|select)|"
                  r"set and start|cut and make|(?:(?<=\bfor )|(?<=\bfor a )|(?<=\bsearch )|(?<=\bgoogle )|(?<=\blook up ))(?:work|learn|stay) and play(?=\W*(?:please\W*)?(?:$|(?:then|and)\b)))\b(?! (?:it|that|this|them|the|me|my|a|an|to|back)\b)", re.I)
BUTTON = re.compile(r"(?:click|press|tap|hit|push)\b")      # "click Save and close" is one button, "click save and close the window" is two things
ONE_BUTTON = re.compile(r"\s*and (?:open|go|read|write|close|show|find|type|give|like|check|look|see|start|post|send|reply|delete|buy|follow)(?=\W*(?:please\W*)?(?:$|\b(?:and|then)\b))", re.I)
HOW_TO = re.compile(r"\b(?:how|ways?|tips|steps|when|where|what|best time) (?:to|do|does|can|should)\b")
LEAD_IN = {"go", "come", "do me a favor", "do me a favour", "do me a solid"}       # "go and open Spotify" asks for one thing


LENS = re.compile(r"(?i)\b(?:camera|webcam|cam|my video)\b")
TITLES = re.compile(r"\b(?:show and tell|kiss and tell|plug and play|come and play|stop and play|point and click|click and (?:collect|drag)|pick and choose)\b", re.I)          # one thing each, whatever comes behind


HELD = "thewordsinquotes"
QUOTED = re.compile(r'"[^"]*"|\u201c[^\u201d]*\u201d')
NESTED = r"[“„][^“”„]*“[^“”„]*”[^“”„]*[“”]"          # a quote inside the words of a message
LITERAL = re.compile(NESTED + "|" + QUOTED.pattern + r"|\u201e[^\u201c\u201d]*[\u201c\u201d]|\u00ab[^\u00bb]*\u00bb|\u00bb[^\u00ab]*\u00ab"
                     r"|\u300c[^\u300d]*\u300d|\u300e[^\u300f]*\u300f|\uff02[^\uff02]*\uff02"
                     r"|(?<!\w)(?:'(?=\w)(?:[^'\n]|(?<=\w)'(?=\w)){1,300}'(?!\w)|\u2018(?:[^\u2019\n]|(?<=\w)\u2019(?=\w)){1,300}\u2019(?!\w))")      # single ones as well, but not "don't"
# Said without a pause it would be chatter to has_order(), and what comes behind it would be all that is done
ALSO_ASKS = re.compile(r"(?:email|e mail|call(?! (?:it|me|that|this)\b)|phone|print|download|buy|order|book|subscribe|install|cancel|share|invite|schedule|block|forward|attach|upload|bookmark|unfollow|like (?:this|that|the)|follow (?:him|her|them|this|that|the)|save (?!us\b|yourself\b)) ?(?!(?:is|was|are|were|has|had|came|went|from|says|said|will|just|didn't|isn't|got)\b)\w")


def ambiguous(text):
    """An unmatched quote, or an apostrophe that might have ended the quote too soon: 'the clients' meeting, then open Steam'."""
    if not tongue.QUOTATION.search(text):
        return False
    rest = LITERAL.sub(" ", text)
    return bool(tongue.QUOTATION.search(rest) or rest != text and re.search(r"['\u2019](?!\w)", rest))


def sentences(text):
    """One after the other. What stands in quotes is not taken apart: 'Type "Close the door. Open the window."' is one."""
    text, out, at = text.strip(), [], 0
    quoted = [m.span() for m in LITERAL.finditer(text)]
    for m in re.finditer(r"(?<=[.!?\u2026])\s+", text):
        if not any(a < m.start() < b for a, b in quoted):
            out.append(text[at:m.start()])
            at = m.end()
    return [p for p in out + [text[at:]] if words.clean(p)]


FIRST = re.compile(r"(?i)(?<!\bthe )\b(?:first|beforehand|before (?:that|you do(?: (?:it|that|this))?))\W*$")          # "Close Word. Save it first.": what comes second has to be done before
SUMS = re.compile(r"\b(?:summar|recap|rundown|overview|update|digest|sum)", re.I)           # most sentences have none of these, and then there is nothing to look at


def summed(text):
    """One request: read that and sum it up. With something else in the middle ("... then open Spotify and give me an update") it is not."""
    return len(text) < 200 and SUMS.search(text) and SUMMED.fullmatch(plain(text)) and not any(words.has_order(p) and not re.fullmatch(SUM_UP, plain(p)) for p in re.split(r"[,;.]|\b(?:and|then)\b", text, flags=re.I)[1:])


def parts(text):
    """"Open Hacker News and tell me the top story" is two requests, "search for salt and pepper" is one."""
    if WHOLE.match(text) or ambiguous(text) or summed(text):
        return [text]
    said = sentences(text)
    if any(LITERAL.match(p) for p in said):
        return [text]                                      # 'Open Discord. "Close this tab."' is not two orders
    if len(said) > 1 and all(words.has_order(p) or shaped(p) or ALSO_ASKS.match(plain(p)) for p in said) and not any(FIRST.search(p) for p in said[1:]) and not any(CORRECTS.match(" ".join(words.clean(p))) for p in said[1:]):
        return [p for s in said for p in parts(s)]          # "Open Discord. Click general." is two as well
    if len(said) > 1 and any(FIRST.search(p) for p in said[1:]):
        return [text]
    out, at, pos, hunting, whole = [], 0, 0, bool(HUNT.match(plain(text))), [m.span() for rule in (LITERAL, TITLES, PAIR) for m in rule.finditer(text)]
    while m := (AFTER_HUNT if hunting else THEN).search(text, pos):
        pos = m.end()
        one = plain(text[at:m.start()])
        if m.start() <= at or any(a < m.start() < b for a, b in whole) or not plain(text[at:m.end()]) or (hunting or BUTTON.match(one)) and ONE_BUTTON.match(text, m.start()):
            continue                            # nor is "go ahead and" a request of its own
        if hunting and HOW_TO.search(one) and "then" not in m[0].casefold() and "," not in m[0] and not re.match(SOFTLY + AFTER_SEARCH, text[pos:], re.I):
            continue                            # "search for how to park and close the car": he asks how that is done
        if hunting and not re.match(SOFTLY + AFTER_SEARCH, text[pos:], re.I) and not HUNT.match(plain(text[pos:])):
            return [text]                       # "search for solana and close this tab": before the results are there, or behind them? That is for the model
        if one not in LEAD_IN:
            out.append(text[at:m.start()])
        at = pos
        # Polite lead-ins can be arbitrarily long. Stop looking at the next
        # command boundary, after the verb (so "go ahead and" stays together).
        following = THEN.search(text, m.end(1)) if m.re is THEN else None
        end = following.start() if following else len(text)
        hunting = bool(HUNTS.search(text, at, end) and HUNT.match(plain(text[at:])))
    if out:                                     # he takes something back behind it, or it is all for later: none of it is done before somebody has understood the whole
        rest = LITERAL.sub(" ", text if HUNT.match(plain(out[0])) else text[len(out[0]):])
        if TAKEN.search(rest) or ALL_LATER.search(LITERAL.sub(" ", text[at:])):
            return [text]
    out = [p for p in out + [text[at:]] if plain(p)]
    if any(LENS.search(p) for p in out) and any(re.fullmatch(r"(?:un)?mute", plain(p)) for p in out):
        return [text]                       # "turn my camera off and mute": there it is his microphone, and alone it would be the sound of the PC
    return out


# In front of a request these are no chatter: "Don't do it yet. Close the calculator.", "If my mom calls. Close it.", "In ten minutes. Pause it.", "And then my boss goes. Close it."
# "Like I said. Open Discord." and "That's not what I said. Open Discord." are chatter all the same
NOT_NOW = re.compile(r"(?!(?:(?:like|as) i (?:just )?(?:said|told you)(?: before| already)?|(?:no )?(?:that's|this is|it's) (?:not )?(?:exactly )?what i (?:just )?said)$)(?:(?:(?:please|just|okay|ok|no|but|and|so|hey|well|terp ?pilot|terp) )*(?:(?:don't|dont|do not)\b(?! (?:worry|mind|know|think|care|like|get me wrong|panic|need|have|want|feel|understand|remember)\b)|wait (?:until|till|for|a|with)\b|hold off\b|not (?:yet|now)\b|never\b(?! ?mind)|under no\b|i (?:don't|never) want you to\b|you (?:should|must) (?:never|not)\b|(?:say|suppose|imagine|pretend|let's say|assume) (?:that )?(?:i|he|she|they|you|we)\b|repeat after me\b|"
                     r"(?:each|every) (?:other )?(?:\w+ )?(?:day|night|morning|evening|afternoon|week|weekend|weekday|month|hour|\w+day)\b|on (?:weekdays|weekends|the weekend|(?:mon|tues|wednes|thurs|fri|satur|sun)days?)\b|(?:next|this) (?:week|month|weekend|(?:mon|tues|wednes|thurs|fri|satur|sun)day)\b(?! (?:was|is|has|i|we)\b)|"
                     r"in a (?:(?:little )?(?:bit|while)|moment)$|soon$|in case\b|at the (?:very )?end of\b|"
                     r"(?:only (?:if|when|later)|a (?:bit|little) later)\b|(?:if|when|whenever|once|until|till|unless|as soon as|after|every time|while)\b(?! (?:you (?:can|could|would|don't mind|(?:get|have) a (?:chance|moment|minute))$|all$|that$|again$|more$|possible|(?:we're|i'm|you're) at it|it's (?:ok|okay|not|no|possible)))|(?:in|for) (?:(?!i\b|the\b|my\b)[\w.]+ ){1,4}?(?:seconds?|minutes?|mins?|hours?|days?)$|(?:at|by|around) (?!the way$|last$|least$|all$)(?:[\w:'.]++ ?){1,4}$|(?:tomorrow|tonight|later)(?: (?:at|on|in|morning|night|evening|today|tonight)\b.*)?$).*|"
                     r".*\b(?:not|don't|dont) .*\byet|.*\b(?:say|says|said|saying|goes|asks?(?: me)?|asked(?: me)?|(?:was|were|is|am|are|i'm|he's|she's|they're|be) like|(?:said|says|say) to (?:me|him|her|them|us)|(?:told|tells?|telling) (?:me|him|her|them|us)|for example|for instance))")


def gist(text):
    """The request itself, for the commands here: "Gotcha. We're going to fix that. Can you open Hacker News?" asks for one thing.
    What is left out is chatter in front, a request he broke off and began again, and one he then said again with more in it.
    The brain still gets every word, because for it "My mom turns 60 tomorrow" may matter."""
    if ambiguous(text):
        return text
    text = words.steadied(text)
    if WHOLE.match(text):
        return text
    # A false start inside a message ("wait— open Spotify") must never discard
    # its opening quote or its recipient. Only clean up the spoken lead-in.
    literal = LITERAL.search(text)
    text, kept = (text[:literal.start()], text[literal.start():]) if literal else (text, "")
    text = LEFT_OFF.sub(r"\1", text) if tongue.code == "en" and len(text) < 500 else text
    if not HIS_WORDS.search(text):
        text = SOUNDS.sub("", text)
    text = re.sub(r"\s++([,!?]|\.(?!\d))\s*(?=\w)", r"\1 ", text)          # the voice service writes "right, cool .Um, go back"
    text = re.sub(r"^.*\b[\w']+(?:-|\u2014|\u2013)(?=[\s,.]+(?:(?:uh|um|no|just|can you|like)[\s,]+)*(?:open|go|click|play|search|scroll|pause|close|show)\b)[\s,.]*", "", text, flags=re.I)      # "go to the general chan- uh, just click Robin"
    text += kept
    said = sentences(text)
    if any(LITERAL.match(p) for p in said):
        return text                                 # keep the context of a quote, even if it repeats the words in front
    said = [p for i, p in enumerate(said) if not i or words.clean(p) != words.clean(said[i - 1]) or not re.match(r"close\b", plain(p))]          # heard twice, or said twice because nothing seemed to happen: that closes one tab, not two
    while len(said) > 1:
        first, rest = said[0], " ".join(said[1:])
        core = plain(first).split()
        if not any(words.has_order(p) or shaped(p) for p in said[1:]) or CORRECTS.match(" ".join(words.clean(said[1]))) and words.has_order(first):
            break
        if NOT_NOW.fullmatch(" ".join(words.clean(first))) and not words.has_order(first):
            break
        broken = bool(core) and core[-1] in UNFINISHED and bool(VERBS.match(" ".join(core))) and not HUNT.match(" ".join(core))
        chatter = (not words.has_order(first) and not shaped(first) and not ALSO_ASKS.match(" ".join(core)) and "?" not in first and not (core and core[-1] in DANGLING | UNFINISHED - {"this", "that", "new", "like"})
                   or bool(re.match(r"oh my\b", " ".join(words.clean(first)))) and len(core) < 3)
        anew = plain(said[1]) if len(core) == 2 and core[0] in ("open", "close", "play", "search") and not {"again", "another", "too", "also", "well"} & set(words.clean(said[1])) else ""
        again = bool(core) and core[0] in words.clean(said[1]) and not re.match(r"(?:and )?(?:then|also|after that)\b", " ".join(words.clean(said[1])))        # "turn it up. Then turn it up some more" is twice, and "mute" is not in "unmute"
        if not (broken or chatter or anew.startswith(" ".join(core) + " ") or again and len(core) > 2 and len(words.clean(rest)) > len(core) and not words.heard_better(rest, first)):
            break
        said = said[1:]
    return " ".join(said)


def names(want):
    found = {want, want.replace(" ", "")}
    for group in SAME:
        if want in group:
            found |= group
    return found


UNREAD = re.compile(r"\(\s*\d[\d,.]*[kmb+]*(?:\s+(?:unread|new|notifications?|messages?|items?|mentions?|updates?|requests?|alerts?))*\s*\)", re.I)


@functools.lru_cache(4096)
def called_first(text):
    """lead() of a label. The names on a page are asked for up to six times for one request, and at the next one most of them are still the same."""
    for p in re.split(r"\s*[(,]\s*", text):
        if set(said := words.clean(p)) - NOISE and not COUNT.fullmatch(p.strip()):
            return " ".join(said)
    return ""


def lead(row):
    """The name itself, where a control says more than that: "Robin (direct message), Offline"."""
    return called_first(row.get("label") or "")


def plain_letters(text):
    """"Beyonc\u00e9" as it is typed in a hurry. Only our own letters: in other alphabets such a mark makes another letter."""
    return text if text.isascii() else unicodedata.normalize("NFC", re.sub("(?<=[a-z])[\u0300-\u036f]+", "", unicodedata.normalize("NFD", text)))


def written(name):
    """One way to write what is only spelled differently: "log in" and "login", "Theo's" and "Theos", "episode three" and "Episode 3"."""
    return re.sub(r"(?<=[^\W\d]) (?=[^\W\d])", "", " ".join(str(NUMBERS.get(w, w)) for w in plain_letters(name).replace("'", "").split()))


@lru_cache(8192)
def bald(word):
    """Without its accents: "Müller" is written "muller" as well."""
    return "".join(c for c in unicodedata.normalize("NFD", word) if not unicodedata.combining(c))


@lru_cache(8192)
def sound(word):
    """How it is said: the same for "Anderson" and "Andersen", "Organisation" and "Organization", "Theatre" and "Theater". A vowel counts, "Shipping" is not "Shopping" and "Exports" are no "experts":
    only one that is swallowed near the end or before an r, l or n in the middle, as in "Advisor" and "Katherine", may be another."""
    if re.fullmatch(r"[^aeiou]*[aeiou]([^aeiou])\1(?:ing|er|ed)", word):
        return word                             # "Filling" is not "Filing", nor "Dinner" a "diner"
    x = re.sub(r"(?<=[bct])re$", "er", re.sub(r"^mac(?=[a-z]{4})", "mc", word).replace("ph", "f").replace("z", "s"))
    x = re.sub(r"(?<=.)h", "", re.sub(r"[ck]+|q", "k", re.sub(r"c(?=[eiy])", "s", x)))
    x = re.sub(r"[ae]e|ea", "e", re.sub(r"oe", "e", re.sub(r"ou", "o", re.sub(r"[ei]i|ie|y", "i", re.sub(r"(.)\1+", r"\1", x)))))
    return re.sub(r"(?<=[aeiou])([^aeiou]+)[aeiou](?=[nrl](?:s?$|[aeiou])|n[tds])", r"\1a", x)


HEARD = {"massage": "message", "massages": "messages"}          # one vowel apart, and speech recognition writes the one for the other. Never the other way round


def alike(want, name):
    """The same name in another spelling, "Robin" and "Robin". Not "follow" and "unfollow", "subscribe" and "subscribed", "on" and "off". What only sounds nearly like it is a word of its own,
    "contracts" and "Contacts", "installer" and "Installed", and so is every other number."""
    a, b = [HEARD.get(x, x) for x in bald(want).split()], bald(name).split()
    return len(a) == len(b) and all(x == y or min(len(x), len(y)) > 4 and x[0] == y[0] and not x.startswith(y) and not y.startswith(x) and not re.search(r"\d", x + y) and sound(x) == sound(y)
                                    and (difflib.SequenceMatcher(None, x, y).ratio() >= .84 or len(a) > 1 and x.replace("y", "i") == y.replace("y", "i") or x[-2:] in ("re", "er") and sorted(x) == sorted(y)) for x, y in zip(a, b))


def label(row):
    return _label(row.get("label") or "")


@lru_cache(8192)
def _label(text):
    """"Notifications (3 unread)" is the Notifications button, "Pull requests 1k+" the pull requests one. "new" on its own is a name, and "New message" is not the messages."""
    whole = words.clean(text)
    said = words.clean(UNREAD.sub(" ", text))
    left = [w for w in said if not COUNT.fullmatch(w)]
    fresh = NOISE if len(left) < len(whole) else NOISE - {"new"}
    return " ".join([w for w in left if w not in fresh] or left)


@lru_cache(8192)
def bare_words(text):
    """The words of a name, and the same with its numbers as digits."""
    return " ".join(words.clean(text)), " ".join(words.numbers(text))


def literally(want, row):
    """Is it called exactly that? "Step two" is Step 2, but "that one" is not the page called 1."""
    plainly, counted = bare_words(row.get("label") or "")
    return plainly == want or " " in want and counted == bare_words(want)[1]


def usable(row):
    return (row["role"] in PRESSABLE or bool(row.get("seen")) and row["role"] == "Text") and row.get("web", True) and row.get("enabled") is not False


def on_page(want, rows, going=False, kind=""):
    """The one visible control with that name. Two different ones are the brain's business, unless he wants to go there and only one
    of them is a link (YouTube has a Shorts page and a Shorts filter). kind: what he called it, "button" or "link"."""
    wanted = names(want)
    able = [r for r in rows if usable(r)]
    hits = [r for r in able if label(r) in wanted or literally(want, r)] or [r for r in able if lead(r) == want] or [r for r in able if want not in NUMBERS and written(want) in (written(lead(r)), written(" ".join(words.clean(r.get("label") or ""))))] or [r for r in able if alike(want, label(r)) or alike(want, lead(r))]
    hits = hits or [r for r in able if len(want) > 4 and " " not in want and label(r).replace(" ", "") == want]         # "logout" is Log out
    exact = [r for r in hits if literally(want, r)] or [r for r in hits if label(r) == want] or hits
    if exact and not literally(want, exact[0]):
        if any(r.get("enabled") is False and r["role"] in PRESSABLE and literally(want, r) for r in rows):
            return None                         # the one he means cannot be pressed now, and "Submit (draft)" is another one
        more = [x for r in able if r not in exact and (x := bare_words(r["label"])[0]).startswith(want + " ")]
        counts = re.search(r"(?:^| )(?:inbox|cart|spam|drafts|messages|notifications|alerts|issues|pull requests|comments)$", want) and not re.search(r"\b(?:19|20)\d\d$", exact[0]["label"]) and not any(re.search(r"\d", x) for x in more)       # "Alerts 5" beside "Alerts settings". "Notes 3" can be a file
        if more and not counts and not UNREAD.search(exact[0]["label"]) and re.search(r"\d$", exact[0]["label"]):
            return None                         # "Report 2025" beside "Report March 2026": the number is no count, and either can be the report
    if not going and not kind and any(r["role"] in ("Edit", "ComboBox", "CheckBox") and r.get("enabled") is not False and literally(want, r) for r in rows):
        return None                             # the box called Email, or the button of that name beside it?
    links = [r for r in exact if r["role"] == "Hyperlink"]
    exact = links if going and links else exact
    places = {(r.get("value") or r["id"]) if r["role"] == "Hyperlink" else r["id"] for r in exact}
    return exact[0] if exact and len(places) == 1 else None


KEYS_BEHIND = re.compile(r"\(([^()]*\+[^()]*)\)\s*\Z")       # "Back to Photos (Alt + Left Arrow)"
ALT_ARROW = re.compile(r"alt\+(?![a-z0-9]\Z)[^+]+")


def own_way(way, rows, app=""):
    """An app that is no browser goes back and forward with a button of its own: Explorer, the Windows settings, Spotify, T3 Code. Only one that is called just that, and only if there is one of it.
    "Forward" alone sends a mail or a message on in many apps, so that name counts in Explorer only. "Go forward" is clear anywhere.
    In a German Windows it is called "Zurück". The name that its programmer gave it is the same in every language: these are Explorer's, and those of the apps that are built like the Windows settings of Windows 11 and 10.
    Explorer in Windows 10 has none. There back, forward and up stand next to each other in this order, and they are the only ones with their keys behind the name."""
    names = [f"go {way}", f"navigate {way}"] + [way] * (way == "back" or app == "explorer.exe")
    inside = {"backbutton", "navigationviewbackbutton", "back"} if way == "back" else {"forwardbutton"} if app == "explorer.exe" else set()
    able = [r for r in rows or [] if r["role"] in ("Button", "SplitButton")]
    hits = [r for r in able if " ".join(words.clean(r.get("label") or "")) in names or str(r.get("automation_id") or r.get("hint") or "").lower() in inside]
    if not hits and app == "explorer.exe":
        # Only the old toolbar. Back and Forward are side by side, with at most Recent locations before Up.
        keyed = [(i, "".join(m[1].split()).casefold()) for i, r in enumerate(able) if (m := KEYS_BEHIND.search(r.get("label") or ""))]
        if len(keyed) == 3 and len({key for _, key in keyed if ALT_ARROW.fullmatch(key)}) == 3:
            back, forward, up = (i for i, _ in keyed)
            if forward == back + 1 and up - forward <= 2 and not any(able[i].get("automation_id") or able[i].get("hint") for i, _ in keyed):
                hits = [able[forward if way == "forward" else back]]
    return hits[0] if len(hits) == 1 and hits[0].get("enabled") is not False else None


FILL = re.compile(r"(?:set|change) (?:the |my )?(.+?) to (.+)")
SIGNED = re.compile(r"(?:^|\s)[^\w\s]*[-+.,\u2010-\u2015\u2212][^\w\s]*\d")          # "-5" and ".5": what is left of them without their signs is another number
TICK = re.compile(r"(?:(?:check|tick)|(uncheck|untick)) (?:the |my )?(.+?) (?:check ?)?box")


def field(said, rows, options):
    """"Set the quantity to five", "set the priority to high", "check the gift wrap box": gives the control and what it has to say then, if only one has exactly that name and
    only one thing can be meant. Words he wants written are not that: how they are spelled cannot be heard."""
    m, tick = FILL.fullmatch(said), TICK.fullmatch(said)
    want = m and m[1] or tick and tick[2]
    named = [r for r in rows if r["role"] != "Text" and " ".join(words.clean(r.get("label") or "")) == want] if want else []
    if len(named) != 1 or named[0].get("enabled") is False or named[0].get("is_password") or named[0].get("seen"):
        return None
    r = named[0]
    if tick:
        return (r, not tick[1]) if r["role"] == "CheckBox" and r.get("selected") is not None else None
    if r["id"] in options:
        fits = [x for x in options[r["id"]] if " ".join(words.clean(x)) == m[2]]
        return (r, fits[0]) if len(fits) == 1 and not SIGNED.search(fits[0]) and not re.search(r"\w[+#]", fits[0]) else None        # "C" is not C++
    n = m[2] if m[2].isdigit() else number(m[2]) if m[2].split()[0] in {*NUMBERS, *TENS} else None
    had = str(r.get("value") or "").strip()
    if n is None or r["role"] not in ("Edit", "Spinner") or not re.fullmatch(r"\d+", had) or not m[2].isdigit() and re.fullmatch(r"(?:19|20)\d\d", had):
        return None                         # a number has to stand in it now, and "twenty six" where 2024 stands is most likely 2026
    return r, str(n)
def drawn_tab(name, rows):
    return any(r["role"] == "TabItem" and name in (label(r), lead(r)) for r in rows)


def in_full(text, said, rows):
    """The longest part of what he said that is the whole name of something here: "Show more" and not More, "My account" and not Account, "Start now" and not Start."""
    tries = []
    for x in (START.sub("", " ".join(words.clean(text)) + " ").strip(), said):
        m = AIM.fullmatch(x)
        tries += [x, *([re.search(r"(?:^| )((?:the |my |that |this |a )?" + re.escape(m[2]) + ")$", x)[1], m[2]] if m else [])]
        if m and m[1] and (m[2] == "okay" and re.search(r"(?i)\w okay\W*$", text) or words.DIGITS.get(m[2], "1") != "1"):       # "click okay", "click nine". "Click that one" is not the page called 1, and in "Click. Okay." he only broke off
            tries.append(words.DIGITS.get(m[2], "ok"))
    there = [r for r in rows if r["role"] in PRESSABLE and (r.get("label") or "").count(" ") < 12]
    exact, counted = {bare_words(r["label"])[0] for r in there}, {bare_words(r["label"])[1] for r in there}       # as in literally(), for all of them at once
    return next((x for x in dict.fromkeys(tries) if x and (x in exact or " " in x and " ".join(words.numbers(x)) in counted)), None)


def one_of(want, rows, page):
    """Which one of several with the same name: "the second edit button", "the edit button next to Ada", "the copy button on the right". Only where it can be seen from their places alone. (whether it was said, which one)"""
    n = NTH_NAMED.fullmatch(want)
    beside, sided = BESIDE.fullmatch(want), SIDED.fullmatch(want)
    if not (n or beside or sided):
        return False, None
    name, kind = (n[2], n[3]) if n else (beside[1] or beside[4], beside[2] or beside[5]) if beside else (sided[1] or sided[5], sided[2] or sided[6])
    same = [r for r in rows if r["role"] in PRESSABLE - {"TabItem"} and literally(name, r)]           # tabs are also listed when they are out of sight
    if not same:
        return False, None                      # "Top stories" is a name
    if len(same) < 2 or not all("at" in r and usable(r) and not r.get("seen") for r in same) or len({r["role"] for r in same}) > 1:
        return True, None
    if same[0]["role"] not in dict(button=("Button", "SplitButton"), link=("Hyperlink",)).get(kind, PRESSABLE):
        return True, None
    middle, across = lambda r: (r["at"][1] + r["at"][3]) / 2, lambda a, b: a["at"][1] <= middle(b) <= a["at"][3]
    if beside:
        what = f" {beside[3] or beside[6]} "
        by = [r for r in rows if r not in same and "at" in r and what in f" {bare_words(r['label'])[0]} "]
        there = [r for r in same if any(across(x, r) or across(r, x) for x in by)]
        tall = max((r["at"][3] - r["at"][1] for r in by), default=0) > 2.5 * min(r["at"][3] - r["at"][1] for r in same)
        return True, there[0] if len(there) == 1 and not tall and all(across(x, there[0]) or across(there[0], x) for x in by) else None
    if sided:
        same.sort(key=lambda r: r["at"][0])
        a, b = same[0], same[-1]
        return True, (a if (sided[3] or sided[4]) == "left" else b) if len(same) == 2 and across(a, b) and across(b, a) and a["at"][2] <= b["at"][0] else None
    same.sort(key=lambda r: (r["at"][1], r["at"][0]))
    pairs, k = list(zip(same, same[1:])), FIRSTS[n[1]]
    column = all(a["at"][3] <= b["at"][1] and a["at"][0] < b["at"][2] and b["at"][0] < a["at"][2] for a, b in pairs)
    line = n[1] != "top" and all(across(a, b) and across(b, a) and a["at"][2] <= b["at"][0] for a, b in pairs)
    links = [r["value"] for r in same if r["role"] == "Hyperlink" and r.get("value")]
    other = any(r not in same and r["role"] != "Text" and f" {name} " in f" {bare_words(r['label'])[0]} " for r in rows)       # "Edit profile" may count for him
    if k >= len(same) or not (column or line) or len(set(links)) < len(links) or other or not hasattr(page, "lands"):
        return True, None
    for r in same[:k + 1]:                      # one that lies under a bar at the edge is in the list, and he does not count it
        x0, y0, x1, y1 = r["at"]
        try:
            if page.lands(r["at"], round((x0 + x1) / 2), round((y0 + y1) / 2)) is not True:
                return True, None
        except Exception:                       # it cannot be told, so it is not certain
            return True, None
    return True, same[k]


def called(want, rows):
    """Is anything to press here called that? Two buttons of one name are nobody's to choose from, but he may mean one of them."""
    wanted = names(want)
    return any(r["role"] in PRESSABLE and label(r) in wanted for r in rows)


# What he may call an icon that glyphs.py knows by its shape. Not what throws away, sends or shares, and not "mute": the crossed out speaker can mean that it is off, or turn it off
SHAPES = {"close": "close|x|cross", "menu": "menu|hamburger", "settings": "settings|gear|cog|gear wheel|cogwheel", "search": "search|magnifying glass|magnifier", "plus": "plus", "minus": "minus", "back": "back", "forward": "forward", "up": "up", "down": "down",
          "home": "home|house", "edit": "edit|pencil|pen", "save": "save|floppy|floppy disk", "download": "download", "upload": "upload", "print": "print|printer", "pause": "pause", "next": "next", "previous": "previous", "volume": "volume|speaker",
          "microphone": "microphone|mic", "camera": "camera", "star": "star", "heart": "heart", "bell": "bell|notifications", "user": "user|person|profile", "mail": "mail|email|envelope", "attach": "attach|paperclip|paper clip", "link": "link|chain", "copy": "copy",
          "refresh": "refresh|reload", "undo": "undo", "redo": "redo", "more": "more|three dots|dots", "filter": "filter|funnel", "calendar": "calendar", "lock": "lock|padlock", "eye": "eye", "folder": "folder"}


def pictured(text, rows, press=False):
    """The one painted icon that looks like that: "click the gear". Only a guess, so nothing if two look like it, or if any words there say it. press: only when he asks for a press, because "open settings" can be another thing."""
    said, rows = plain(text), list(rows)
    m = AIM.fullmatch(said)
    if press and not (m and m[1]):
        return None
    want = KINDWORD.sub("", re.sub(r"^(?:the|my) ", "", m[2] if m else said))
    guess = next((g for g, x in SHAPES.items() if want in x.split("|")), None)
    hits = [r for r in rows if r["role"] == "Icon" and r.get("guess") == guess] if guess else []
    known = {want, guess, *SHAPES[guess].split("|")} if guess else ()
    if len(hits) != 1 or any(f" {x} " in f" {' '.join(words.clean(r.get(k) or ''))} " for r in rows for k in ("label", "value") for x in known):
        return None
    return hits[0]


AD = re.compile(r"googleadservices\.com/|doubleclick\.net/|/aclk\?")


def paid(rows):
    """Which heights of the page belong to an advert. Its links look like any other; only where they are gives them away."""
    marks = sorted((r["at"][1], r["at"][3]) for r in rows if "at" in r and (r["role"] == "Hyperlink" and AD.search(r.get("value") or "") or r["label"] in ("Sponsored", "My Ad Center", "Ad", "Promoted")))
    bands = []
    for top, bottom in marks:
        if bands and top - bands[-1][1] < 80:
            bands[-1][1] = max(bands[-1][1], bottom)
        else:
            bands.append([top, bottom])
    return lambda r: "at" in r and any(a <= (r["at"][1] + r["at"][3]) / 2 <= b for a, b in bands)


def nth(n, rows, url):
    """The nth result on the page, by the form its links have on this site. Nothing on a site that is not known."""
    rule = next((item for site, item in ITEMS if site.search(url or "")), None)
    if not rule:
        return None
    here, found, advert = rule.search(url), {}, paid(rows)
    for r in rows:
        m = rule.search(r.get("value") or "") if r["role"] == "Hyperlink" and not advert(r) else None
        if m and not (here and m[1] == here[1]):            # a video's own page links to itself
            old = found.setdefault(m[1], r)
            if len(r["label"]) > len(old["label"]) and rule.pattern.startswith("youtube"):
                found[m[1]] = r                             # its title rather than its picture
    return list(found.values())[n] if n < len(found) else None


FINDS = re.compile(r"(?i)\bsearch\b|\b(?:suchen?|suchfeld|suchbegriff\w*|buscar|b[u\u00fa]squeda|busca|pesquisar?|procurar|recherche[rz]?|chercher|cerca(?! de\b)|ricerca)\b")         # as sites write it in the languages of languages.toml
WRITES = re.compile(r"(?i)\b(?:nachricht|kommentar|antwort\w*|mensaje|comentario|mensagem|coment\u00e1rio|commentaire|r\u00e9pon\w+|messaggio|commento)\b")           # "Nachricht an #suche" is a chat


def box_of(rows):
    """The page's one search box, if it has exactly one."""
    hits = [r for r in rows if r["role"] in ("Edit", "ComboBox") and r.get("web", True) and r.get("enabled") is not False and FINDS.search(f"{r['label']} {r.get('hint') or ''}") and not effects.TALKS.search(front := FINDS.split(r["label"] or "")[0]) and not WRITES.search(front) and not effects.sends(r["label"] or "")]       # "Message #search-team" is none, nor "Search or send a message": enter is pressed there without asking
    return hits[0] if len(hits) == 1 else None


def bare(title):
    """A tab's title without the number of unread things in front of it, which changes by itself."""
    return re.sub(r"^\(\d+\+?\) ", "", title)


def tab_for(want, tabs, recent={}, sure=False):
    """The one open tab of that site, or whose title starts or ends with those words. With several of a known site, the one he looked at last; sure: then none, unless he is in one."""
    rule = SITES.get(want)
    fits = (lambda t: re.search(rule, bare(t["label"]))) if rule else (lambda t: len(want) > 2 and not set(want.split()) <= words.COMMON and re.search(rf"^{re.escape(want)}\b|\b{re.escape(want)}$", " ".join(words.clean(bare(t["label"])))))
    address = lambda t: " " not in t["label"] and "." in t["label"] and re.search(rf"\b{re.escape(want.replace(' ', ''))}\b", t["label"].casefold())   # still loading
    if want == "youtube":
        address = lambda t: re.fullmatch(r"(?i)(?:https?://)?(?:www\.)?youtube\.com(?:/\S*)?", t["label"])
    hits = [t for t in tabs if fits(t) or address(t)]
    showing = [t for t in hits if t["selected"]]
    if rule and len(hits) > 1 and not showing and not sure:
        return max(hits, key=lambda t: recent.get(bare(t["label"]), 0))
    return showing[0] if showing else hits[0] if len(hits) == 1 else None


def tab_with(want, tabs, recent={}):
    """The one open tab with all of these words somewhere in its name, or nothing. "Invoices" and "invoice" are the same word here."""
    same = lambda a, b: a == b or min(len(a), len(b)) > 3 and (a.rstrip("s") == b.rstrip("s"))
    need = [x for x in want.split() if x not in SMALL]
    fits = lambda like: [t for t in tabs if need and words.same_numbers(want, t["label"]) and all(any(like(n, x) for x in re.findall(r"\w+", t["label"].casefold())) for n in need)]
    if hits := fits(same):
        return hits[0] if len(hits) == 1 else None
    # the title of Gmail says neither mail nor email. With several, the one he is at or looked at last
    return max(fits(lambda a, b: same(a, b) or a in MAIL and b in ("mail", "gmail")), key=lambda t: (t["selected"], recent.get(bare(t["label"]), 0)), default=None)


def anywhere(text):
    """Sound, playing, scrolling and full screen itself: none of these needs the tabs, so a full screen video can stay as it is."""
    said = plain(text)
    return any(rule.fullmatch(said) and kind in ("pc", "full", "unfull", "scroll") and value != "close tab" for rule, kind, value in FIXED) or bool(LEVEL.fullmatch(said) or loudness(said) or PACE.fullmatch(said) or moves(said))


def aims(text):
    """Is this a request to press or go to one named thing? Then it is worth waiting for a page that is still coming up."""
    said = plain(text)
    return bool(said) and len(said.split()) <= 9 and not JOINED.search(said) and bool(AIM.fullmatch(said))


EXTRA = []              # what the add-ons know for certain, asked the same way


def loudness(said):
    """"Volume up ten", "set the sound to thirty", "half volume": dict(act=, to=) or dict(act=, by=), or nothing."""
    whole = dict(of="pc") if ALL_SOUND.search(said) else {}
    if m := ENDS.fullmatch(said):
        way = next((g for g in m.groups() if g), None) or ("up" if " up " in said else "down")
        return dict(act="volume", to={"up": 100, "down": 0, "half": 50, "a third": 33, "a quarter": 25, "three quarters": 75}.get(way, 100), **whole)
    if m := BY.fullmatch(said):
        way, n = [g for g in m.groups() if g]
        up, n = way.endswith("up") or way in ("raise", "increase"), None if n in ("half", "halfway") else number(n)
        if n and 30 < n < 100 and " by " not in said:
            return None                         # "volume up seventy": up to seventy, or that much more? The second would be very loud
        if n:
            return dict(act="volume", to=100, **whole) if n == 100 and up else dict(act="louder" if up else "quieter", by=n, **whole)
    if re.search(r" (?:up|down) at \w+$", said):
        return None                             # "turn the volume up at eight" can be a time
    m = LEVEL.fullmatch(said)
    n = number(next(g for g in m.groups() if g)) if m else None
    return None if n is None else dict(act="volume", to=n, **whole)


LIGHT = r"(?:the |my )?(?:screen |monitor )?brightness(?: of (?:the|my) (?:screen|monitor))?"
SOME = rf"(?: {LITTLE})?"
BRIGHT = re.compile(rf"(?:(?:set|turn|put|bring) )?{LIGHT} (?:(up|down){SOME}|(?:(?:up |down )?(?:to |at ))?(.+?)(?: percent)?)|(dim|brighten(?: up)?) (?:the |my )?(?:screens?|monitors?|displays?|brightness){SOME}|"
                    rf"make (?:the|my) (?:screen|monitor|display){SOME} (?P<look>brighter|dimmer|darker|less bright)|"
                    rf"(?:turn |bring )?(?P<way>up|down|raise|increase|lower|reduce|decrease) {LIGHT}(?:{SOME}| to (?P<at>.+?)(?: percent)?| by (?P<by>.+?)(?: percent)?)")
BRIGHTER = re.compile(rf"(?:(?:set|turn|put|bring) )?{LIGHT} (?P<way>up|down) (?:by )?(?P<by>.+?)(?: percent)?")       # "brightness up ten" is ten more than now, and not ten


def brightness(said):
    """Recognize a brightness control without loading Windows or looking at a monitor."""
    ways = dict(up="up", raise_="up", increase="up", brighten="up", down="down", lower="down", reduce="down", decrease="down", dim="down")
    if m := BRIGHT.fullmatch(said):
        if m["look"]:
            return dict(act="brightness", to="up" if m["look"] == "brighter" else "down")
        way, exact = ways.get(m[1] or (m[3] or "").removesuffix(" up") or (m["way"] or "").replace("raise", "raise_")), m[2] or m["at"]
        by, to = number(m["by"] or ""), number(exact) if exact else way
        if to is not None and (by or not m["by"]):
            return dict(act="brightness", to=to, **(dict(by=by) if by else {}))
    if (m := BRIGHTER.fullmatch(said)) and (by := number(m["by"])) and m["by"] not in ("half", "halfway") and (by <= 30 or " by " in said):       # "down seventy" would be nearly black
        return dict(act="brightness", to=m["way"], by=by)


def moves(said):
    """"Skip ahead 30 seconds", "rewind", "jump to 2:30", "start it over": dict(by=) or dict(to=) in seconds, or nothing."""
    if OVER_AGAIN.fullmatch(said):
        return dict(to=0)
    if m := SEEK_TO.fullmatch(said):
        if " m" in m[1]:                        # "the last minute" is none that can be counted
            return dict(to=int(n)) if (n := seconds(m[1].removesuffix(" mark"))) is not None else None
        return dict(to=sum(int(x) * 60 ** k for k, x in enumerate(reversed(re.findall(r"\d+", m[1])))))
    much = lambda x: {"a": 1, "half a": .5, "a few": 5, "a couple": 2, "a couple of": 2}.get(x) or (int(x) if x.isdigit() else number(x))
    if (m := AGO.fullmatch(said)) and (n := much(m[2] or m[4])):
        return dict(by=(-1 if "back" in (m[1], m[6]) else 1) * n * (60 if (m[3] or m[5]).startswith("m") else 1))
    if m := SEEK.fullmatch(said):
        way, n = m[2] or m[5] or "", much(m[3])
        if n is None or way == "in" or m[1] in ("go", "move", "jump", "seek") and not way:
            return None
        back = way.startswith("back") or m[1] == "rewind"
        return dict(by=(-1 if back else 1) * n * (60 if m[4].startswith("m") else 1))
    if (m := SEEK_LONG.fullmatch(said)) and (n := seconds(m[3])) and not (m[1] in ("go", "move", "jump", "seek") and (m[2] or m[4] or "") in ("", "in")):
        return dict(by=(-1 if (m[2] or m[4] or "").startswith("back") or m[1] == "rewind" else 1) * (int(n) if n == int(n) else n))
    if (m := BIT.fullmatch(said)) and (m[2] or m[4] or m[1] in ("fast forward", "rewind")):
        return dict(by=-10 if m[1] == "rewind" or (m[2] or m[4] or "").startswith("back") else 10)
    return None


def shaped(text):
    """Do these words look like a finished short command? Then it can be tried before the voice has passed it on."""
    text = tongue.en(text)
    said = plain(text)
    if said and any(ask(text) for ask in EXTRA):
        return True
    if address := spelled(text):
        return address.endswith("/") and not address.endswith(".co/")           # "bbc dot co" goes on with "dot uk", and "slash r" with "slash programming"
    if UNSAID.search(text):
        return False
    # A long chain is not a short command to act on mid-sentence. Splitting
    # every growing partial transcript here repeats the work on every word.
    # The final transcript still goes through the full planner and parts().
    if len(said.split(None, 48)) > 48 and JOINED.search(said):
        return False
    if len(parts(text)) > 1:
        return False
    if moves(said) or loudness(said):
        return True
    if rolls(said) or (feed := FEED.fullmatch(said)) and (not feed["where"] or feed["where"] in HERE) or PACE.fullmatch(said) or said and said.split()[-1] in ("that", "this") and any(rule.fullmatch(said) for rule, *_ in FIXED):
        return True                                 # "clear that" is finished, "open that" is not
    if any(rule.fullmatch(said) for rule in (OPEN_ON, MOVE, OVER)) and len(said.split()) < 10 and not JOINED.search(said):
        return True
    if not said or len(said.split()) > 6 or JOINED.search(said) or said.split()[-1] in UNFINISHED or HUNT.fullmatch(said):
        return False                                # what to search for has no clear end, so that waits for a longer pause
    if any(rule.fullmatch(said) for rule, *_ in FIXED) or PICK.fullmatch(said) or CLOSE.fullmatch(said) or HOMEPAGE.fullmatch(said) and home_of(said):
        return True
    return bool(AIM.fullmatch(said))


# "Keep the page from scrolling", "continue without scrolling", "start scrolling when I say go", "keep the scroll bar visible": the words are there, and it must stay where it is
NO_ROLL = re.compile(rf"\b(?:from|without|instead|against|about|avoid|not|how|is|if|unless|when|whenever|once|before|after|tomorrow|tonight|later|every|minimum|scroll ?bars?|settings?|in (?:\w+ ){{1,3}}?(?:sec(?:ond)?|min(?:ute)?|hour|bit|moment|while)s?|at (?:\d|(?:{'|'.join([*NUMBERS, *TENS, 'noon', 'midnight'])})\b))")


def rolls(said):
    """Does he want the page to keep moving by itself? Not when he only talks about it, or wants something else done meanwhile."""
    does = ROLL_THROUGH.sub(r"\1", ROLL_TAIL.sub("", said)).replace("non stop", "nonstop")
    if not set(does.split()) <= ROLL_WORDS or re.search(r"\b(?:the|this|that|my|a) scroll\b|\bkeep scroll\b|\bnot\b", does) or not re.search(r"\bscroll|\bautoscroll", does):
        return False
    said = re.sub(r"\b(until|till) i (?:tell|say to) you(?: to stop| otherwise| not to)?$", r"\1 i say stop", said)
    return bool(ROLL.match(said)) and len(said.split()) <= 18 and said.split()[-1] not in UNFINISHED and not re.search(r"\b(?:and|then|but|find|see|look|tell|don't)\b", said) and not NO_ROLL.search(ROLL_TAIL.sub("", said).partition(" until ")[0])


def in_front(where, tabs, recent):
    """Is what he wants to scroll what he looks at? A site that lies elsewhere has to be opened first, and then it is no quick thing."""
    if not where or where in HERE:
        return True
    there = tab_for(where, tabs, recent) if where in SITES else None
    return bool(there and there["selected"])


def home_of(said):
    """"The homepage of Twitter": which site is that?"""
    m = HOMEPAGE.fullmatch(said)
    name = m and (m[1] or m[2]).strip()
    return name if name in HOMES else None


def far_from(site, page, desktop):
    """That site's tab in another browser window, or nothing."""
    far = desktop.elsewhere(lambda found: tab_for(site, found, getattr(desktop, "seen", {})), page and page.at["window_id"]) if desktop and site in SITES else None
    return far and (far[0], far[1]["id"])


# Only search treats single quotes as topic delimiters. Keep apostrophes inside words.
_SEARCH_LITERAL = re.compile(QUOTED.pattern + r"|(?<!\w)['‘]((?:[^'‘’\r\n]|(?<=\w)['’](?=\w))+)[’'](?!\w)")


def held(text):
    """The first words in quotes, taken out and kept as they are: what is to be found is no order, whatever it says. A site named as the place to search is no such thing."""
    for m in _SEARCH_LITERAL.finditer(text):
        exact, before, after = " ".join(m[0][1:-1].split()), text[:m.start()], text[m.end():]
        if exact and not (re.fullmatch(WHERE, exact.casefold()) and (re.search(r"\bon\s*$", before, re.I) or re.match(r"\s*for\b", after, re.I))):
            return f"{before} {HELD} {after}", exact
    return text, None


COMMENTS = re.compile(r"(?:(?:scroll|go)(?: (?:all the way|right|on))?(?: down)?(?: (?:to|until i (?:can )?see|(?:so (?:that )?)?i can (?:see|read)|so we can (?:see|read)|and show me))|show me|let me see|let's (?:see|read)) the comments?(?: section)?")

SECTION = re.compile(r"\s*(?:[\d.,][\d.,\s]*[kmb]?\s*)?comments(?:\s*[\d.,]+[kmb]?|\s+are turned off.*)?\s*", re.I)      # how that part of the page is headed. A video called "Reading your comments" is not it


# The words after "and" are an order about what is found: "and add them to cart", "and buy the cheapest one"
THEREUPON = re.compile(r".+ (?:and|then) (?:(?:then|also|just|please) )*(?:add|buy|order|book|send|save|download|copy|paste|delete|remove|share|write|put|show|check|compare|sort|filter|message|text|call|email|reply|follow|like|close|start|go|find) "
                       r"(?:it|them|that|this|those|these|one|the|a|an|me|him|her|to|by|all)\b.*")
GOOGLES = set("meet chat play home chrome classroom cloud ads analytics earth news lens voice one pay wallet search scholar forms sites store tasks contacts account books finance flights images".split())          # "Google Meet" is a place, and no search for "meet"


# "Cats on Google and YouTube", "shoes on Amazon under fifty dollars". "Tribes in Amazon rainforest" names no site
ON_A_SITE = re.compile(rf"(?:online|everywhere) for .+|.+ on (?:{WHERE})(?: .+)?|.+ in (?:{WHERE})")


def placed(what, said, site, desktop):
    """Is more in it than what to search for: a place that is not known here, or something to do with what is found? In the search box of the page in front those words would find nothing."""
    if THEREUPON.fullmatch(what) or re.search(r"\b(?:in (?:a|another) (?:new |private |incognito )?(?:tab|window)|but(?: not)?)$|.\b(?:never ?mind|no wait|wait no|no don't|actually no(?:t)?|not yet|just kidding|forget (?:it|that))$|\bwithout (?:opening|leaving|closing)\b", what):
        return True
    if site:
        return said.startswith("google ") and (what in GOOGLES or any(name.startswith("google ") and f"google {what}".startswith(name + " ") for name in HOMES))
    m, known = re.fullmatch(r".+ (?:on|in) ([\w ]+?)", what), lambda name: name in HOMES or name == "wikipedia" or name.startswith("google ") and name[7:] in GOOGLES or bool(desktop and desktop.has(name))
    if ON_A_SITE.fullmatch(what) or m and known(m[1]):
        return True
    target, sep, _ = what.partition(" for ")
    if not sep or re.match(r"(?:search|look) for ", said):
        return False                               # "search for Spotify for kids"
    return known(target) or bool((at := re.fullmatch(r"(?:in|on|through) (.+)", target)) and known(at[1]))   # "search In Touch for ...", "search in Outlook for ..."


_MINE = r"(?:my|our|the|this|that|these|those|his|her|their|your)"
_LOCAL = r"(?:all (?:of )?)?(?:my|this|the) (?:computer|pc|laptop|files)"
LOCAL_FILES = re.compile(rf"search (?:(?:in|on|through|across) )?{_LOCAL} for\b")
LOCAL_AFTER = re.compile(rf"(?:search|look) for (.+?) (?:in|on|across) {_LOCAL}")
# Reserve even incomplete vault requests for Files. Stop at "for" so a web
# query about a vault never supplies a local folder.
VAULT_SEARCH = re.compile(r'(?:please\s+)?search\s+(?:(?:in|through)\s+)?(?:my|our|the)\s+'
                          r'("[^"]+"\s+|(?:(?!for\b)\S+\s+)*?)vaults?\b', re.I)
WEB_END = re.compile(rf" (?:on|in) (?:(?:{WHERE})(?: (?:dot )?(?:com|tv))?|the web|the internet)$")


def local_files(text):
    """The requested filename and any conflicting web destination. Quoted text is data."""
    said = plain(text)
    if not said.startswith(("search ", "look ")):
        return None
    literals = LITERAL.findall(text)
    if literals:
        said = plain(LITERAL.sub(HELD, text))
    where = WEB_END.search(said)
    if where:
        said = said[:where.start()]
    if m := LOCAL_FILES.match(said):
        query = said[m.end():].strip()
    elif m := LOCAL_AFTER.fullmatch(said):
        query = m[1]
    elif where and PRIVATE_SCOPE.fullmatch(said):
        # A more specific place (e.g. Downloads) isn't the whole filename
        # cache. Don't broaden that request or type it into the named site.
        return "", True
    else:
        return None
    query = re.sub(r"^(?:a |the )?file (?:called|named) ", "", query)
    if literals:
        query = query.replace(HELD, literals[0][1:-1]) if len(literals) == 1 and query.count(HELD) == 1 else ""
    return query, bool(where)


_KEPT = (r"(?:files?|folders?|documents?|docs?|pdfs?|spreadsheets?|sheets?|downloads|desktop|computer|pc|laptop|(?:hard |usb |external )?(?:drives?|disks?)|e ?mails?|mails?|inbox|messages?|texts|dms?|chats?|conversations?|"
         r"notes?|photos?|pictures?|screenshots?|recordings?|calendar|contacts|history|bookmarks|tabs?|code|repo|repository|project|page|clipboard|"
         r"statements?|tax returns?|medical records?|blood tests?|diary|passports?|passwords?|(?:credit|debit) cards?|insurance details|account numbers?|routing numbers?|social security numbers?)")


def _scope(places):
    # A folder or vault name can span several words. Never cross the "for" in "search Google for ...".
    named = r"(?:(?!(?:for|in|on|across) )\w+ )*(?:folders?|vaults?)"
    place = rf"(?:(?:(?:all|of|my|the|our|this) )*{places}|{named})"
    return re.compile(rf"search (?:(?:through|across|in|on) )?{place} for .+|(?:search|look) for .+ (?:in|on|across) {place}|"
                      r"(?:search|look) for (?:my|our) (?:obsidian|markdown) note\b.*")


# A folder or vault is a location even without "my". Other words can be topics, like "great moments in history".
_STORE = r"(?:local files?|obsidian|(?:obsidian|markdown) notes?)"
STORE_SCOPE = _scope(_STORE)
PRIVATE_SCOPE = _scope(rf"(?:{_KEPT}|{_STORE})")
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
_SEARCH_WITHIN = re.compile(rf"{_SOURCE_FIRST}{_SOURCE_NAME}{_LOCAL_SOURCE}(?: (?:from|since|before|after|dated|yesterday|today|last)(?: (?!for\b)[\w'’]+){{0,5}})? for\b")
# An explicit engine still doesn't make a personal collection a web topic.
# Quoted titles have been held aside. Match the owner and source together:
# "my favorite movies", "file formats" and "mi amor" are ordinary topics.
_PERSONAL_SOURCE = re.compile(
    r"\b(?:this|these|my|our|the current|the active) (?:private |group |recent )?(?:conversations?|chats?|threads?|messages?)\b|"
    rf"\b(?:my|our) {_SOURCE_NAME}{_LOCAL_SOURCE}\b|"
    r"\b(?:(?:mein(?:e[mnrs]?)?|unser(?:e[mnrs]?)?) (?:datei(?:en)?|ordner|dokument(?:e|en)?|notiz(?:en)?|nachricht(?:en)?)|"
    r"(?:mis?|nuestr[oa]s?) (?:archivos?|carpetas?|documentos?|notas?|correos?|mensajes?)|"
    r"(?:mon|ma|mes|nos|notre) (?:fichiers?|dossiers?|documents?|notes?|courriels?|messages?)|"
    r"(?:meus?|minhas?|noss[oa]s?) (?:arquivos?|ficheiros?|pastas?|documentos?|notas?|mensage(?:m|ns))|"
    r"(?:mi[oaie]|miei|nostr[oaie]) (?:file|cartell[ae]|document[oi]|not[ae]|messaggi(?:o)?))\b")
# A named site disambiguates "indexing in databases", never "in my databases".
_UNSPECIFIED_SCOPE = re.compile(r"\bin databases$|\bon (?:apple notes|(?:microsoft )?one ?note|obsidian|evernote|notion|notepad(?: plus plus)?)\b")
_FILE_MANAGER = r"(?:finder|(?:file|windows) explorer|file manager|nautilus|dolphin|thunar)"
_APP_LESSON = re.compile(rf"(?:tips|tutorials?|a tutorial) on (?:{_FILE_MANAGER}|apple (?:notes|mail)|gmail|icloud|dropbox|one ?drive|google drive|google docs|slack|(?:microsoft )?one ?note|obsidian|evernote|notion|notepad(?: plus plus)?)(?: for beginners)?")
# A named engine or an open search box can still receive a request meant
# for local files. Match the destination, leaving "in Dolphin Bay" alone.
_PERSONAL_FOLDER = rf"(?:my|our) {_SOURCE_NAME}(?:pictures|home directory|drive)"
_MAILBOX = r"(?:(?:apple|windows|yahoo|google) mail|gmail|(?:microsoft )?outlook|thunderbird)"
_MAIL_LOOKUP = re.compile(rf"^(?:search|look up|find) (?:(?:on|in|through|inside) )?(?:(?:my|our|the) )?{_MAILBOX} for\b")
_DATED_SOURCE = r"(?:notes?|logs?|files?|documents?|messages?|e ?mails?|drafts?)"
_SOURCE_DATE = (r"(?:today|yesterday|tonight|(?:(?:the )?(?:this|last|previous) )?(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)|"
                r"(?:the )?(?:this|last|previous) (?:morning|afternoon|evening|night|day|week|month|year)|(?:\d+|one|two|three) days? ago)")
_LOCAL_TARGET = re.compile(
    rf"\b{_SOURCE_DATE}(?:['’ ]?s)? (?:(?:meeting|project|work|session|call|crash|error|system|server|app|event|log) )?{_DATED_SOURCE}\b|"
    rf"\b{_DATED_SOURCE} (?:(?:from|since|before|after|dated) )?{_SOURCE_DATE}\b|"
    r"\b(?:in|from|through|across|inside) (?:the )?(?:chrome|safari|edge|firefox|browser|browsing|search|chat) history\b|"
    rf"\b(?:in|inside|on|from|through|across|under) (?:(?:my|our|the) )?(?:{_MAILBOX}|apple notes|icloud|dropbox|one ?drive|google drive|google docs|slack)\b|"
    r"\b(?:in|inside|on|from|through|across|under) (?:the )?(?:downloaded|saved|private) (?:notes?|pdfs?|files?|documents?|photos?|messages?)\b|"
    r"\b(?:my|our) (?:\w+ ){0,3}(?:archives?|one ?drive|google drive|dropbox|icloud|gmail|slack)\b|"
    r"\bnotes? (?:i|we)(?:['’]ve| have)? (?:(?:recently|just) )?jotted down\b|"
    rf"\b(?:{_LOCAL_SOURCE}|pdfs?|spreadsheets?) (?:(?:that|which) )?(?:i|we)(?:['’](?:ve|d)| have| had)? "
    r"(?:(?:just|recently|previously) )?(?:downloaded|took|taken|saved|copied|wrote|written|made|created|edited|received)\b|"
    rf"\b(?:in|inside|on|through|using|via|with) (?:the )?{_FILE_MANAGER}$|"
    rf"{_SOURCE_FIRST}(?:the )?{_FILE_MANAGER} for\b|\b(?:in|on) (?:the )?(?:desktop|downloads)$|"
    rf"\b(?:in|inside|on|from|through|across|under) {_PERSONAL_FOLDER}\b|\b{_PERSONAL_FOLDER} for\b")
_BOXED_SEARCH = re.compile(r"\bsearch (?:box|bar|field)\b")
_MEDIA_TITLE = re.compile(r"(?:songs?|music|soundtracks?|scenes?|clips?|trailers?|quotes?) from (?:the|a|an) \w+")
# A personal clause identifies the source before the query, as in "the files I downloaded for X".
_LOCAL_QUERY = re.compile(
    rf"{_SOURCE_FIRST}{_SOURCE_NAME}{_LOCAL_SOURCE} (?:(?:(?:that|which) )?(?:i|we|you)(?:['’](?:ve|d))?|on (?:my|our|this))\b|"
    rf"\bon (?:the )?(?:desktop|finder|(?:file|windows) explorer)\b|"
    rf"(?!\bin databases$){_SOURCE_IN}(?!(?:history|art history|history of art)$){_SOURCE_NAME}{_LOCAL_SOURCE}\b|"
    rf"(?:{_SOURCE_FIRST}|\bon )(?:my|our|this|that|these|those|local|saved|private) {_SOURCE_NAME}{_LOCAL_SOURCE}\b|"
    rf"{_SOURCE_FIRST}(?:(?:the|all|of|current|browser|browsing|chat|search|command|system|terminal|error|crash|server|app|recent|one ?note|obsidian) ){{0,5}}"
    rf"{_LOCAL_SOURCE}(?:$| (?:for|from|since|before|after|dated|without|yesterday|today|last)\b)")
# More places to look in, but "the man in the window" and "food on the table" are none
_SPOT = rf"(?:(?!the (?:windows?|table|net)\b){_MINE} (?:\w+ )?(?:{_KEPT}|web|internet|net|site|website|phone|channel|server|notepad|windows?|app|list|table|settings))"
# What is his, or here on this PC, and any other place that is not the box in front. In the search box of the site he happens to be on, his words would only be shown to strangers
PRIVATE = re.compile(rf"(?:(?:all|through|across|in|inside|on|of) )*(?:{_SPOT}|files|documents|downloads|messages|e ?mails?|mails?)(?: (?:on|in|inside|under) {_MINE} (?:\w+ )?{_KEPT})? for .+|.+ (?:in|on|inside|from|under|through|across) (?:(?:all|of) )*(?:{_SPOT}|documents|downloads)|"
                     rf".+ (?:in|inside|from|through) (?:{_MINE} (?:\w+ )?(?:logs?|terminals?|output|code ?base)|vs ?code|visual studio code)|"
                     rf".*\b(?:(?:mis?|nuestr[oa]s?) {_KEPT}|(?:my|our|mis?|nuestr[oa]s?|en (?:el|la|los|las)) (?:correos?|mensajes?|archivos?|carpetas?|documentos?|contactos?|fotos?|computadoras?|calendario|historial)|(?:en|mi|my|our|nuestr[oa]) (?:gmail|outlook|whatsapp|telegram))\b.*|"
                     rf"(?:(?:an?|any|some|all|{_MINE}) )*(?:files?|folders?|documents?|e ?mails?|mails?|messages?) (?:called|named|from|to|i|we|that|with)\b.*|(?:my|our) (?:\w+ )?{_KEPT}\b.*|"
                     r"my (?:own|name|address|favou?rite|last|latest|old|new|first|next|current|city|town|street|school|company)\b.*")

# The same in the five other languages, where the words after "search for" stay as he said them. One of these is enough, and the brain looks at the rest
THEIRS = re.compile(r"(?i)\b(?:mein(?:e[mnrs]?)?|unser(?:e[mnrs]?)?|datei(?:en)?|ordner|"
                    r"(?:(?:e ?)?mails?|nachricht(?:en)?) (?:von|vom|an|mit)|im (?:postfach|posteingang|chat|chatverlauf|verlauf|kalender)|in den (?:downloads|dokumenten|(?:e ?)?mails|nachrichten|chats|notizen|kontakten)|auf (?:der festplatte|dem (?:computer|pc|rechner|laptop|desktop))|(?:in|auf) (?:whatsapp|telegram|outlook|gmail|teams|onedrive|dropbox)|"
                    r"mis?|nuestr[oa]s?|archivos?|carpetas?|mon|ma|mes|nos|notre|fichiers?|dossiers?|meus?|minhas?|noss[oa]s?|arquivos?|ficheiros?|pastas?|"
                    r"mi[oae]|miei|nostr[oaie]|file|cartell[ae]|en los contactos)\b")

NAMES = "|".join(sorted(map(re.escape, [*HOMES, "maps"]), key=len, reverse=True))
ABROAD = r"(?:(?: dot)? (?:com|org|net|tv|co uk|uk|us|de|ca))?"
OWN = r"(?:the |my |our |this |that )(?:whole )?(?:web|internet|page|site|website|app|folder|files|e ?mails?|mails?|inbox|drive|computer|pc|history|messages|chats?)"
# "Search eBay for shoes", "search the web for lamps", "search for boots on bestbuy.com": he says where, and that is not known here. Typed into the box in front, it would be the wrong site.
ELSE_SITE = re.compile(rf"(?:(?:on|in|through) )?(?:(?:{NAMES}){ABROAD}|{OWN}) for .+|.+ (?:on|in|from|through|via) (?:(?:the |my )?(?:{NAMES}){ABROAD}|{OWN})|(?:{NAMES}) (?:dot )?com")
ADDRESSED = re.compile(rf"(?i)\bsearch (?:up )?(?!for\b)[\w .-]{{2,40}}?(?:\.| dot )(?:{ENDINGS}) for\b|\b(?:on|from) [\w .-]{{2,40}}?(?:\.| dot )(?:{ENDINGS})\W*$|\bgoogle(?:\.| dot )\w")


_TAB_SCOPE = re.compile(r"\b(?:in|on) (?:this|that|my|the (?:current|active|same)) (?:tab|page|window|screen)\b", re.I)


def search_name(text, choosing):
    """A short answer can be 'Google Messages' or 'Search notes.pdf'. Keep explicit searches distinct."""
    masked, exact = held(text)
    said = plain(masked)
    if exact and said == HELD:
        return choosing or plain(exact).startswith("google ")
    m = HUNT.fullmatch(said)
    if said == "google" or said.startswith("google "):
        if not m or not m[8]:
            return True
        # HUNT keeps 'for' in product names such as Google for Education.
        prefix = said.removesuffix(m[9])
        return m[9] != HELD and not prefix.endswith(" for ")
    return bool(choosing and m and m[4] and not m[5] and m[4] != HELD)


def local_search(text):
    """A local source stays local when the planner takes over from the shortcut."""
    if tongue.code != "en" and tongue.known(tongue.code).local_search(text):
        return True
    masked, exact = held(text)
    said = plain(masked)
    m = HUNT.fullmatch(said)
    if not m and not re.match(r"(?:find|look up|search|look for|google)\b", said):
        return False
    topic = next(g for g in (m[2], m[4], m[6], m[9]) if g) if m else said
    scope = topic.replace(HELD + " ", "") if exact else topic
    if tongue.code != "en" and THEIRS.search(scope):
        return True
    if _MAIL_LOOKUP.match(said) or _TAB_SCOPE.search(masked) or _PERSONAL_SOURCE.search(scope):
        return True
    if _APP_LESSON.fullmatch(topic) or _MEDIA_TITLE.fullmatch(topic):
        return False
    if _LOCAL_TARGET.search(scope):
        return True
    if not _LOCAL_QUERY.search(topic):
        if re.fullmatch(r"(?:this|the current) (?:web)?site for .+", topic):
            return False
        if re.fullmatch(r".+ in the (?:python|javascript|rust|java|kotlin|swift) (?:docs|documentation)", topic):
            return False
    if m and (m[1] or m[8]):
        return False
    # In "search yesterday's logs for X", logs are the source. In
    # "search for piano notes for beginners", notes are part of the topic.
    return bool(_LOCAL_QUERY.search(topic) or PRIVATE.fullmatch(topic)
                or m and m[4] and _SEARCH_WITHIN.match(topic))


def hunt(text, page, look, tabs, recent, desktop):
    """Search where he is, in the page's own box, or on the site he named."""
    text, exact = held(text)
    said = re.sub(r"^search (?:(?:in|on|into) (?:the |that |this )?search (?:bar|box|field)(?= \w)|(?:(?:the |that |this )?search )?(?:bar|box|field)(?= for )|here(?= for ))", "search", plain(text))      # "search in the search bar for ..."
    said = re.sub(r"(?<=\w) (?:in|on|into) (?:the |that |this )?search (?:bar|box|field)$", "", said)
    said = re.sub(rf"((?:search|on) (?:{WHERE}))(?: dot)? (?:com|tv)(?= for )|( on (?:{WHERE}))(?: dot)? (?:com|tv)$", r"\1\2", said)          # "search youtube.com for cats"
    if said.startswith("look up ") and re.search(r"YouTube|Wikip", next((t["label"] for t in tabs if t["selected"]), "")) and not re.search(rf" (?:on|in) (?:{WHERE}|the web|the internet)$", said):
        look()                                  # the name of a tab is anybody's words. Which site it is, its address says
        if re.search(r"(?:^|\.)(?:youtube\.com|wikipedia\.org)$", urlsplit(getattr(page, "url", "") or "").hostname or ""):
            said = "search " + said[8:]         # on these two that is what it means. Elsewhere it can be a question to answer
    said = re.sub(r"^(?:search|look)(?: (?:on|in|through))?(?: the)? (?:whole )?(?:web|internet|net) for ", "search google for ", said)
    m = HUNT.fullmatch(said)
    if not m or ODD.search(text) or len(parts(text)) > 1 or m[8] and tongue.code != "en":
        return None                                 # "Google ist heute langsam" is a remark. "Google mal Wetter Wien" has come here as "search google for ..."
    what, site = next(g for g in (m[2], m[4], m[6], m[9]) if g), next((g for g in (m[1], m[3], m[5], m[7], m[8]) if g), None)
    what = re.sub(r"^(?:(?:um|uh|uhm) )+(?=\w)", "", what)
    what = re.sub(r"\b(the|a|an|that|this|some|my) (?:(?:um|uh|uhm) )*(?:\1 |(?<=m |h ))(?=\w)", r"\1 ", what) if tongue.code == "en" else what         # "the, um, the dinosaur song"
    # An explicit box can receive a bare category, never a query scoped to that category.
    category = _BOXED_SEARCH.search(plain(text)) and re.fullmatch(_LOCAL_SOURCE, what)
    title = site and _MEDIA_TITLE.fullmatch(what)
    lesson = _APP_LESSON.fullmatch(what)
    # A quoted collection name can sit between the owner and the kind of
    # source. Keep the quoted words themselves out of the privacy check.
    scope = what.replace(HELD + " ", "") if exact else what
    # plain() can drop a tab qualifier. Inspect the original with quotes held.
    if _MAIL_LOOKUP.match(said) or _TAB_SCOPE.search(text):
        return None
    if (site and _PERSONAL_SOURCE.search(scope)) or (not lesson and _LOCAL_TARGET.search(scope)):
        return None                                 # "Google my downloaded files for X" names a personal source
    if not (m[1] or m[8] or category or title) and (
            _LOCAL_QUERY.search(what) or (not site and _UNSPECIFIED_SCOPE.search(what) and not lesson) or m[4] and _SEARCH_WITHIN.match(what)):
        return None                                 # quoted topics are still held, before choosing the browser or box
    if re.search(r" " + LATER_SUFFIX, what) and not re.fullmatch(r"\d+ (?:days|weeks|months|years) later", what):
        return None                                 # "search for bread recipes later" can wait. "28 Days Later" is a title
    if TAKEN.search(text) or MEANT.search(text) or POINTED.fullmatch(what) or what in POINTED_TOO or MORE.search(what) or ELSEWHERE.fullmatch(what) or re.search(r"\b(?:search for|(?:can|could|would) you|(?<= )(?:please (?:don'?t|do not)|only (?:if|when)|(?:if|when|unless) i (?:say|ask|tell|nod)))\b", what):
        return None                                 # he changed his mind on the way, or it has to be read first, or it is two things
    if not site and not lesson and ((at := re.fullmatch(r".+ (?:on|in) (?:the )?([\w ]+)", what)) and at[1] in HOMES and at[1] not in {*ENGINES, "wikipedia"} or m[4] and re.match(r"(?:(?:in|on|through) )?(?:(?:the|my|our|this|these|those) (?:\w+ )?(?:logs?|code|code ?base|docs?|documentation|manual|wiki|registry|settings|terminal|output|library|playlists?|channel|server|store|app|transcript|chat|thread|results?|list|table|sheet)|online) for \w", what)
                     or m[4] and (at := re.match(r"(?:(?:in|on) )?(\w+(?: \w+)?) for \w", what)) and at[1] in HOMES):
        return None                                 # "a ThinkPad on eBay", "search eBay for ...", "search the logs for ...": not a thing to type in here
    wiki = lambda: re.match(r"https://[\w-]+\.(?:m\.)?wikipedia\.org/", getattr(page, "url", "") or "")       # only right once the page has been read
    if not site and (named := re.fullmatch(r"(.+) (?:on|in|from) (?:the )?wikipedia|(?:(?:on|in) )?wikipedia for (.+)", what)):
        if not tabs or look() is None or not wiki():
            return None                             # it is not in front, and it is none of the sites that are known here
        what = named[1] or named[2]
    if (not lesson and placed(what, said, site, desktop)) or (more := AGAIN.match(said)) and more[0] != "search for " and re.search(r"(?i)\bsearch\b.*\w(?:\W*[,;.!?]\s*search| search (?:for|up|on))\b", text):
        return None                                 # "search for cats, search for dogs" is two, "search for job search sites" is one
    if any(words.is_stop(p) or FIRST.search(p) or CORRECTS.match(" ".join(words.clean(p))) for p in re.split(r"(?<=[.!?\u2026])\s+", text.strip())[1:]):
        return None                                 # "Search for cats. Never mind.", "... Actually, dogs." and "... Copy the link first."
    if exact and HELD in what:
        what = what.replace(HELD, exact)
    elif re.fullmatch(r"(?:(?:the|this|that) )?search (?:bar|box|field)", what) or words.QUESTION.match(what) or len(what.split()) > 12 or NO_SEARCH.fullmatch(what) or words.trails(what) or words.trails(text):
        return None                                 # he wants an answer, not a page of results
    if not site and tongue.code != "en" and not exact and re.search(r" (?:en|sur|na|su) internet$", what):
        return None                                 # "busca vuelos en internet": the web, or part of the title. The page in front is no safe guess
    if not site and tongue.code != "en" and (web := re.fullmatch(r"(?:en|por|em|na|no|sur|dans|su|in) (?:la |le |l'|el )?(?:internet|web|red|rede|rete) (.+)", what)):
        site, what = "google", web[1]               # "busca en internet un fontanero"
    public_lesson = lesson and said in ("search for " + what, "look for " + what)
    if not site and (STORE_SCOPE.fullmatch(said) and not public_lesson or PRIVATE.fullmatch(what) or tongue.code != "en" and THEIRS.search(what) or said.startswith("look for my ")):
        return None                                 # that is for who can look there: "search my files for the lease", "search Discord for the address"
    if not exact and (not site and not lesson and ELSE_SITE.fullmatch(what) and not re.match(rf"(?:search|look) for (?:{NAMES}) for ", said) or (not site or m[8]) and ADDRESSED.search(text)):
        return None
    address = ENGINES[site] + quote_plus(what) if site else None
    tab = tab_for(site, tabs, recent) if site and site in SITES else None
    if site and not (tab and tab["selected"]):
        return Reflex("site", (tab, address, None if tab else far_from(site, page, desktop)), f"{site} results for {what}")
    box = box_of(look()) if tabs else None
    if not site and (showing := next((t for t in tabs if t["selected"]), None)):
        at = (urlsplit(getattr(page, "url", "") or "").hostname or "").split(".")
        here = next((s for s in ENGINES if s in SITES and re.search(SITES[s], showing["label"]) and (at == [""] or urlsplit(ENGINES[s]).hostname.split(".")[-2] in at)), None)
        address = here and ENGINES[here] + quote_plus(what)     # an article about GitHub is not GitHub, so its address has to say so too
    if tabs and not site and (at := wiki()):
        box, address = None, f"{at[0]}w/index.php?search={quote_plus(what)}"      # further down an article its search box is out of sight, and it is drawn anew when it is clicked
    if category and not box:
        return None
    return Reflex("search", (box, what, address), f"results for {what}") if box or address else None


IN_TAB = re.compile(r"\b(?:in|on) (?:the|my|that) (?!(?:current|same|active|open|browser|chrome)\b)(\w+) tab\b")         # plain() leaves that out
ONLINE = re.compile(r"\b(?:in|on|from|using|with) (?:google |the |my )?(?:chrome|browser)\b|\bit's a (?:web ?)?site\b|(?<!\bon )\bthe (?:web ?)?site$")      # "open Spotify in the browser" is not the app


def find(text, page, look=None, desktop=None):
    """What to do for these words in this window, or nothing. look() reads the window and gives what is visible; it is only called
    when the words are about something in it, because the tabs alone are ten times faster to read. desktop knows the
    installed apps and the tabs of other browser windows."""
    if tongue.code == "en" and TAKES_BACK.search(text):
        return None
    if ambiguous(text) or LITERAL.search(text) and any(LITERAL.match(p) for p in sentences(text)):
        # plain() would turn 'Open Disc. "Open Discord."' into "open discord".
        return None
    said = plain(text)
    if VAULT_SEARCH.match(said) or local_files(text) or re.match(r"look for (?:my |the |a )?(?:markdown|obsidian) note\b", said):
        return None                             # even a trailing "on Google" cannot turn a local request into a web search
    look, tabs, web = look or (lambda: getattr(page, "body", [])), getattr(page, "tabs", ()), hasattr(page, "tap")
    recent, raw = getattr(desktop, "seen", {}), " ".join(words.clean(text))
    if (m := IN_TAB.search(raw)) and not said.endswith(" tab") and not (m[1] in SITES and (t := tab_for(m[1], tabs, recent)) and t["selected"]):
        return None                                 # "go back in the GitHub tab", and another one is in front
    online = bool(ONLINE.search(raw))               # "open Spotify in my browser" is not the app
    if _SEARCH_LITERAL.search(text) and HUNT.fullmatch(plain(held(text)[0])):
        return hunt(text, page, look, tabs, recent, desktop)
    if desktop and (address := spelled(text)):
        return Reflex("go", address, address[8:].rstrip("/"))
    if desktop and (m := STARTS.fullmatch(said)) and desktop.has(m[1]):
        return Reflex("app", m[1], m[1])
    site = site_alone(said)
    if site:                                        # he did not say what for: the site comes up, and the rest may follow
        r = find("go to " + site, page, look, desktop)
        return r if r and not (r.kind == "tab" and r.value["selected"]) else None
    if HUNT.fullmatch(said):
        return hunt(text, page, look, tabs, recent, desktop)
    if said.startswith("look up ") and (r := hunt(text, page, look, tabs, recent, desktop)):
        return r                                    # on YouTube and Wikipedia. Elsewhere it goes on
    moving = web and bool(getattr(desktop, "rolling", lambda: False)())
    if web and (rolls(said) or (feed := FEED.fullmatch(said)) and in_front(feed["where"], tabs, recent)):
        way = "up" if re.search(r"\bup\b", said) else "down"
        if moving and not re.search(r"\b(?:up|down)\b", said):          # "scroll more slowly" while it goes up: slower, and still up
            return Reflex("pace", "slower", "slower") if "slow" in said else Reflex("pace", "faster", "faster") if re.search(r"\b(?:fast|quick)", said) else Reflex("roll", (None, None), "until you say stop")
        return Reflex("roll", (way, "slower" if "slow" in said else "faster" if re.search(r"\b(?:fast|quick)", said) else None), "until you say stop")
    over = lambda label: re.search(r"(?<!\bMr)(?<!\bMrs)(?<!\bMs)(?<!\bDr)(?<!\bSt)(?<!\bJr)(?<!\bProf)(?<!\b\w)[.!?]\s+\w", label)        # "for the pasta. Liam, stop that": the next sentence is not what it is for
    timed = pointed(text, said)
    if step := when.asked(timed):               # "wake me at half past six", "remind me every day at nine to ..."
        if "for" in step:
            step["for"] = (re.search(r"\W+".join(map(re.escape, step["for"].split())), text, re.I) or [step["for"]])[0]
            if over(step["for"]):
                return None
        return Reflex("timer", step, "set")
    timer = clock(timed)
    if timer:
        label = timer[1] and (re.search(r"\W+".join(map(re.escape, timer[1].split())), text, re.I) or [timer[1]])[0]        # "call Sam", as he wrote it
        if label and over(label):
            return None
        return Reflex("timer", {"seconds": timer[0], **({"for": label} if label else {})}, lasting(timer[0]) + (f", {'' if label.startswith('to ') else 'for '}{label}" if label else ""))
    if not said or len(said.split()) > 9 or JOINED.search(said):
        return None
    m = PACE.fullmatch(said)
    if m:
        return Reflex("pace", "slower" if "slow" in said else "faster", "slower" if "slow" in said else "faster") if moving else None
    def filming():                              # which page it is, is only known once it has been read
        look()
        return re.search(r"youtube\.com/(?:watch|live/)", getattr(page, "url", "") or "")
    if web and (skips := SKIP_IT.fullmatch(said)) and filming():       # before the key for the next song: "skip" means the advert while one runs
        return Reflex("pc", dict(act="next", skips="ad" if skips["ad"] else "any"), "skipped the ad" if skips["ad"] else "skipped")
    if web and COMMENTS.fullmatch(said) and filming():
        return Reflex("down to", "Comments", "the comments")
    for rule, kind, value in FIXED:
        if rule.fullmatch(said):
            if value in ("minimize", "maximize") and (online or re.search(r"\b(?:tab|page|site|website)\b", raw)):
                return None                         # the active window need not be the browser he named
            if kind == "next tab":
                at = next((i for i, t in enumerate(tabs) if t["selected"]), None)
                return Reflex("tab", tabs[(at + value) % len(tabs)], tabs[(at + value) % len(tabs)]["label"]) if at is not None and len(tabs) > 1 else None
            app = str(getattr(page, "app", "") or "").lower()
            if value in ("back", "forward") and not tabs and page is not None and app not in BROWSERS | {"duckduckgo.exe", "whale.exe", "thorium.exe"}:
                r = own_way(value, look(), app)
                return Reflex("click", r, r["label"]) if r else None
            if kind in ("full", "unfull", "erase", "scroll") and page is None or value in ("back", "forward", "reload", "close tab") and not tabs:
                return None
            if kind == "scroll" and moving and value in ("up", "down"):
                return Reflex("roll", (value, None), "until you say stop")
            if kind == "pc" and value in ("louder", "quieter", "mute", "unmute") and ALL_SOUND.search(said):
                return Reflex("pc", dict(act=value, of="pc"), value)
            return Reflex(kind, value, f"scrolled {'to the ' * (value in ('top', 'bottom'))}{value}" if kind == "scroll" else value or dict(full="full screen", unfull="normal size").get(kind, kind))
    film = web and bool(PLAY_IT.fullmatch(said) or NEXT_ONE.fullmatch(said) or moves(said)) and filming()
    if film and (PLAY_IT.fullmatch(said) or NEXT_ONE.fullmatch(said)):
        return Reflex("pc", "play" if PLAY_IT.fullmatch(said) else "next", "play" if PLAY_IT.fullmatch(said) else "next video")
    if film and (to := moves(said)):
        return Reflex("pc", dict(to, act="seek"), "back to the start" if to.get("to") == 0 else f"went to {to['to'] // 60}:{to['to'] % 60:02}" if "to" in to else f"{'back' if to['by'] < 0 else 'ahead'} {abs(to['by']):g} seconds")
    if level := loudness(said):
        if page is not None and not web and "to" in level and not level.get("of") and "volume" in said.split():
            from small import FIELDS, flat
            if any(r.get("role") in FIELDS and flat(r.get("label")).split()[-1:] == ["volume"] for r in look()):
                return None  # let the planner resolve the form instead of changing the PC
        return Reflex("pc", level, f"volume {level['to']}" if "to" in level else f"{level['by']} {level['act']}")
    if page is not None and (FILL.fullmatch(said) and not SIGNED.search(text) or TICK.fullmatch(said)) and (hit := field(said, look(), getattr(page, "options", None) or {})):
        return Reflex("field", hit, f"{hit[0]['label']} is {dict([(True, 'on'), (False, 'off')]).get(hit[1], hit[1])}")
    m = OPEN_ON.fullmatch(said)
    if m:
        return Reflex("app on", (m[1], monitors.word(m[2])), f"{m[1]} on the {monitors.word(m[2])} screen") if desktop and (m[1] not in HOMES or m[1] in PLACES) and desktop.has(m[1]) else None
    m = MOVE.fullmatch(said) or OVER.fullmatch(said)
    if m:
        name, where = m[1] if m[1] not in IT else None, monitors.word(m[2]) if m.re is MOVE else "over"
        if name is None and page is None or name and not (desktop and desktop.running(name)):
            return None
        return Reflex("move", (name, where), f"{name or 'window'} moved")
    m = PICK.fullmatch(said)
    if m:
        r = nth(FIRSTS[m[1] or m[2]], look(), getattr(page, "url", "")) if web else None
        return Reflex("item", r, r["label"]) if r else None
    site = home_of(said)
    if site:
        t = tab_for(site, tabs, recent)
        r = on_page("home", look(), True) if t and t["selected"] else None
        return Reflex("click", r, r["label"]) if r else Reflex("site", (t, HOMES[site], None if t else far_from(site, page, desktop)), f"{site} home")
    m = CLOSE.fullmatch(said)
    if m:
        if online and not m[1].endswith(" tab"):
            return None
        if m[1].endswith(" tab"):
            which = place(m[1].removesuffix(" tab"))
            t = tab_for(which, tabs, recent, True) if which not in WHICH_TAB and which not in FIRSTS else None      # a closed tab is a loss: never one of several
            return Reflex("close tab", t, t["label"]) if t and len(tabs) > 1 else None
        x = desktop.running(m[1]) if desktop and m[1] not in IT else None
        return Reflex("close", x, m[1]) if x else None        # browsers, with all their tabs, are not among these
    aim = AIM.fullmatch(said)
    titled = getattr(desktop, "titled", lambda name: None)
    if not aim:                                     # just "notifications", or "no, the home button"
        alone = KINDWORD.sub("", re.sub(r"^(?:the|my) ", "", said))
        whole = in_full(text, said, look()) if len(alone.split()) <= 2 and said != "not" else None         # "check now" is not Check if there is a Check now. "Not now" is said to us
        r = on_page(whole or alone, look()) if len((whole or alone).split()) <= 2 else None
        if r:
            return Reflex("click", r, r["label"])
        return Reflex("app", alone, alone) if titled(alone) and not called(alone, look()) else None
    want, press, tab = aim[2].removesuffix(" tab"), bool(aim[1]), aim[2].endswith(" tab")
    name = place(want) if place(want) in SITES else place(re.sub(r" (?:app|website|site)$", "", want))       # "what's app" ends in app as well
    folder = name.endswith(" folder") and re.fullmatch(FOLDER_NAME, name)
    if not press and (want in THINGS or tab and want in ("new", "another", "a new", "empty", "blank")):          # "open a new tab" is not the link called New
        return None
    if tab and not press and (want in WHICH_TAB or want in FIRSTS):
        n = FIRSTS.get(want, 99) if want != "top" else 99
        return Reflex("tab", tabs[n], tabs[n]["label"]) if n < len(tabs) else None
    if press and tab and name in SITES and (t := tab_for(name, tabs, recent)):
        return Reflex("tab", t, t["label"])         # "click the YouTube tab" is no link to YouTube in the page
    online = name in HOMES and bool(re.search(r"site$", want) or ONLINE.search(" ".join(words.clean(text))))
    if not press and want.endswith(" app") and desktop and name in HOMES and desktop.has(name):
        return Reflex("app", name, name)            # he said the app, so not its tab
    if not press:
        named = name in SITES or tab
        if tab and name in FIRSTS and name != "top":
            return Reflex("tab", tabs[FIRSTS[name]], tabs[FIRSTS[name]]["label"]) if FIRSTS[name] < len(tabs) and not any(r["role"] == "TabItem" for r in look()) else None
        t = tab_for(name, tabs, recent) if named else None
        if not t and tab and (t := tab_with(name, tabs, recent)) and (r := on_page(want, look(), True)):
            return Reflex("click", r, r["label"])   # a tab of the page itself is called that, and the other one only has the word somewhere in its name
        if t:
            if tab and name not in SITES and drawn_tab(name, look()):
                return None                     # the page has a tab of that name as well
            return Reflex("tab", t, t["label"])
        far = desktop.elsewhere(lambda found: tab_for(name, found, recent), page and page.at["window_id"]) if named and desktop else None
        if far:                                     # already open in another window: never open it twice
            return Reflex("far tab", (far[0], far[1]["id"]), far[1]["label"])
        if desktop and not folder and not tab and name not in HOMES and ONLINE.search(" ".join(words.clean(text))) and desktop.has(name):
            return None                             # "open Calculator in Chrome"
        if desktop and not folder and not tab and not online and not any(name in group for group in SAME) and desktop.has(name):
            return Reflex("app", name, name)
        if desktop and not tab and name in HOMES:
            return Reflex("go", HOMES[name], name)
        if name in SITES:
            return None
    rows = look()                                   # also a tab drawn by the page itself, such as "For you"
    if (whole := in_full(text, said, rows)) and (whole != want or not NAMELESS.fullmatch(said)):
        r = on_page(whole, rows, not press)
        return Reflex("click", r, r["label"]) if r else None
    bare_, kind = KINDWORD.sub("", want), (KINDWORD.search(want) or [""])[0].strip()
    if NAMELESS.fullmatch(said) or tab and want in PLACED or bare_ in COUNTED and kind not in ("", "page"):
        return None
    if press and (one := one_of(want, rows, page))[0]:
        return Reflex("click", one[1], one[1]["label"]) if one[1] else None
    r = on_page(want, rows, not press) or (None if called(want, rows) else on_page(bare_, rows, not press, kind))       # one of two "Next page" is not "Next"
    if not r and web and not tabs and hasattr(page, "find") and (m := LISTED.fullmatch(want)):     # "the support channel" is a row that is called support
        name = m[1] or m[2]                         # not in a browser: there "the music channel" is not the Music link of the site
        r = on_page(name, rows, not press)
        if not r:
            return Reflex("list", name, name)       # an app such as Discord shows only a part of its lists
    if r:
        return Reflex("click", r, r["label"])
    t = tab_for(want, tabs, recent) if press and tab else None if press else tab_for(bare_, tabs)
    if desktop and not t and folder:
        # Desktop.open resolves these names as Windows folders even if an app or window shares the name.
        m = FOLDER.fullmatch(START.sub("", raw))
        if not m or called(want, rows):
            return None
        short = m["folder"].removesuffix(" folder")
        if m["whose"] != "my" and (called(short, rows) or any(r["role"] in PRESSABLE and lead(r) == short for r in rows)):
            return None
        return Reflex("app", m["folder"], m["folder"])
    return Reflex("tab", t, t["label"]) if t else Reflex("app", name, name) if not press and not tab and titled(name) else None


import when     # at the end, because it reads numbers with what is above

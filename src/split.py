"""One long request, taken apart: "First open OBS, then start the recording, after that open Twitch and finally mute Discord".

    steps(raw)      the requests in it, one after the other, each in his own words. [] unless it is clearly a list of three or more

A cut in the wrong place acts on half a sentence, and [] only leaves the sentence to the model. So every doubt ends in one of two ways:
  no cut        what leans on a step that is no longer in front stays with it: "take a screenshot, open Discord, send it to Sam" is one step
  []            what is no plain list at all: conditions, times, questions, corrections, stories, and text he dictates with more behind it

It is for longer lists than reflex.parts, which cuts two short commands apart and lets each be tried at once. Here a step may run minutes after he said it. The steps run one after the other, so "paste it" and "sort it by price" may stand alone,
as long as the step before put there what they are about.
"""
import re

import reflex
import tongue

MOST_WORDS, MOST = 250, 20
any_of = lambda names: "|".join(sorted(map(re.escape, names), key=len, reverse=True))
rule = lambda text: re.compile(text, re.I)

KNOWN = any_of({*reflex.HOMES, *"obs|obs studio|discord|slack|teams|zoom|steam|spotify|chrome|edge|firefox|word|excel|powerpoint|outlook|notepad|paint|notion|figma|vs code|visual studio|photoshop|premiere|blender|task manager|calculator|file explorer|explorer|telegram|whatsapp|signal|skype|onenote|"
                "youtube|youtube music|twitch|gmail|google docs|google drive|google maps|google calendar|vlc|itunes|obsidian|cursor|lightroom|audacity".split("|")})
N = rf"(?:\d+|an?|{any_of([*reflex.NUMBERS, *reflex.TENS])})"
A = r"(?:the|my|a|an|all|our|every|some|both)"

# ---- what is not a plain list ----------------------------------------------
SCHEDULE = rule("|".join((
    rf"\b(?:at|by|around|past) (?:about |around |exactly |like )?(?:{N}\b(?! (?:time|once))|noon|midnight|half|quarter)|\b\d+(?::\d\d)? ?[ap]\.?m\b|\bo'?clock\b|\b\d+:\d\d\b",
    rf"\b(?:in|after|within) (?:about |like )?(?:half an|a few|a couple(?: of)?|{N}(?: {N})?)(?: more)? (?:seconds?|secs?|minutes?|mins?|hours?|days?|weeks?|months?)\b|\bfrom now\b",
    r"\b(?:tomorrow|tonight|later|daily|hourly|nightly|weekly|monthly|weekdays?|weekends?|(?:next )?(?:mon|tues|wednes|thurs|fri|satur|sun)days?|(?:this|in the|next) (?:morning|afternoon|evening|week|month))\b",)))
NO = rule("|".join((
    r"\b(?:if|unless|when|whenever|while|until|till|once|as soon as|before|after(?! (?:that|this)\b)|every|each|in case|where|wherever|or|otherwise|depending)\b",       # a condition or a choice. "After that" only counts on
    r"\b(?:no|nope|nah|not|never|nevermind|don't|dont|doesn't|won't|can't|cannot|without|except|instead|rather|actually|sorry|oops|whoops|i mean|i meant|hold on|hang on|scratch|forget|cancel|but|correction)\b",
    rf"\bwait\b(?! (?:for )?(?:about )?{N}(?: {N})? (?:seconds?|minutes?)\b)",
    SCHEDULE.pattern,
    r"\b(?:remind|wake|alarm|let me know|notify|alert|ping|warn|watch (?:me|for|out|this|the)|keep|monitor|look out)\b",
    r"\b(?:routines?|macros?|shortcuts?|means?|(?:i|i'm) (?:say|saying)|from now on|teach|learn|remember|steps?|(?:call|name) (?:it|this|that)|save (?:it|this|that) as|modes? (?:called|named|that|to|should|is))\b",
    r"\b(?:at the same time|at once|simultaneously|together|respectively|repeat|loop|twice|times|over and over|vice versa)\b",
    r"\b(?:imagine|pretend|suppose|(?<!top )(?<!latest )(?<!first )(?<!news )story|joke|poem|lyrics|recipe|for example|for instance|the plan|supposed)\b",
    r"\w[-\u2013](?=\s|$)|\u2014|\.\.|\u2026")))                                                                     # he broke off: "open the downl- open Discord"
PROSE = rule(r"\b(?:i|i'm|i'll|i've|i'd|we|we're|we'll|he|he's|she|she's|they|they're|you|your|you're|it's|that's|there's|is|are|was|were|has|had|have|been|do|does|did|would|should|could|can|will|might|must|because|cause|since|so|although|though|than|which|who|why)\b")
WONDERS = rule(r"\b(?:how|whether|ways? to(?! (?:the|my)\b))\b|(?<!tell me )(?<!check )(?<!read me )\bwhat\b|\bwhat\b(?!'s| (?:it|the)\b)")                  # "how to open a jar then close it" has no clear end
DICTATES = rule(r"(?:type|write|say|tell (?!me\b)|text|message|dm|e-?mail|mail|reply|respond|answer(?! (?:the|my|this|that) (?:\w+ )?(?:call|phone)\b)|post|tweet|dictate|jot|note|draft|ask|translate|explain|compose|comment|spell|sing|sign(?! (?:in|out|up|into)\b)|describe|(?:make|take|leave|add|create)(?: me)? (?:a|an|another) (?:\w+ )?(?:note|reminder|list|message|comment|script|program|prompt|event|task)|"
                r"send (?!(?:the|my|this|that|it|them|these|those)\b)|(?:add|put)\b(?!.*\b(?:to|on|in|into) (?:the|my|our)\b)|(?:set|change) .*\btitle)\b|.*\b(?:saying|(?<!it )says|telling|asking|to say|to tell|subject|prompt)\b")
FREE = rule(r"(?:(?:call|name) it|search|google|look up|look for|find|play|watch|listen|add|put|show me|rename)\b|.*\b(?:called|named|about|titled)\b")       # it ends with words of his own, and "cozy, open world games" is no order

# ---- where one step ends and the next begins --------------------------------
KIND = r"(?:please|just|quickly|now|go ahead and|go and|can you|could you|would you|will you|i want you to|i need you to|i'd like you to|let's|for me)"
COUNTS = r"(?:second(?:ly)?|third(?:ly)?|fourth|fifth|next|also|finally|lastly|last of all|last thing|(?:number )?(?:two|three|four|five|six|seven|eight|nine|ten)(?=[,:])|\d\d?[.)](?=\s))"
ON = r"(?:and then|and|then|after that|after this|afterwards?|finally|lastly)"
SEP = rule(rf"(?:[\s,.;!?]*\b{ON}\b|(?<!\bthe)(?<!\bmy)(?<!\bclick)(?<!\bpress)(?<!\bhit)(?<!\bto)(?<!\bplay)[\s,]+(?:next|also)(?=\s)|[,;]|[.!?]+(?=\s)|(?<!\bthe)(?<!\bmy)(?<!\ba)(?<!\bevery)[\s,]+(?:second|third|fourth|fifth)(?=,? (?:open|close|launch|start|stop|mute|unmute|go to|turn|set|take|play|search)\b))(?:[\s,:]+|\b{ON}\b|\b{COUNTS}|\bplus\b|\b{KIND}\b)*")
FIRM = rule(r"\b(?:then|after|afterwards?)\b|[.!?;]")                        # behind these something new has to begin, or the sentence is not understood
CLEAR = rule(r"\b(?:then|after|afterwards?|finally|lastly|next|second(?:ly)?|third(?:ly)?|also|last|two|three|four|five|six)\b|[.!?;]|\d[.)]")
LEAD = rule(rf"(?:[\s,:.!]+|(?:hey|hi|hello|ok|okay|alright|all right|so|now|well|terp ?pilot|terp|{KIND}|first(?:ly)?(?: of all| off| up)?(?! (?:person|class|aid)\b)|to (?:start|begin)(?: with| off)?|(?:start|begin)(?: off)? (?:by|with)(?= \w+ing\b)|for starters|first things first|start by(?= )|number one(?=[,: ])|one(?=[,:])|"
            r"(?:(?:can|could) you |please |i need you to |i want you to )?(?:do )?(?:(?:a )?(?:few|couple(?: of)?)|a bunch of|two|three|four|five|six|these|the following|some)(?: \w+)? things(?: for me)?(?: in (?:this |that )?order)?(?: please)?(?=[\s,:.])|"
            r"(?:do|here's what i (?:need|want)(?: you to do)?|i need|do the following|do this)(?=[:]))\b)*")
TAIL = rule(r"(?:[\s,.;!?]+(?:please|thanks|thank you|thanks(?: (?!thanks\b)\w+){1,4}(?<! please)(?<! ok)(?<! okay)(?<! and)(?<! for me)(?<! thank you)(?<! that is all)(?<! in that order)(?<! in this order)|for me|that's it|that's all|that is all|in that order|in this order|okay|ok|and))*[\s,.;!?]*$")       # "thanks a lot" ends in no word that may stand here by itself: with two ways to read it, "thanks thanks thanks ..." takes minutes
VERBS = rule(r"(?:(?:open|close|launch|start|stop|quit|exit|kill|mute|unmute|pause|unpause|resume|play|skip|minimi[sz]e|maximi[sz]e|turn|switch|set|lower|raise|increase|decrease|dim|change|show|find|search|google|look up|look for|look at|check|read|tell|give|pull up|bring up|go|take|make|create|move|copy|"
             r"paste|cut|rename|delete|remove|empty|clear|download|upload|install|export|import|save|print|share|send|attach|submit|click|press|hit|tap|type|write|say|text|message|email|reply|post|tweet|ask|call|join|leave|log|sign|scroll|select|pick|choose|fill|drag|drop|put|add|undo|zoom|refresh|"
             r"reload|crop|resize|rotate|highlight|draw|translate|summari[sz]e|explain|compare|lock|connect|disconnect|enable|disable|activate|deactivate|snap|full ?screen|wait|watch|listen|run|record|stream|calculate|convert|unzip|zip|note|draft|restart|focus|hide|order|buy|book|pay|load(?= \w)|shuffle(?= (?:it|them|the|my|this|that)\b)|answer(?= (?:the|my|this|that) (?:\w+ )?(?:call|phone)\b)|shut(?= (?:down|off|(?:the|my|this) (?:pc|computer|laptop|app|program|browser))\b)|reboot|sort|format|insert|use|enter|dictate|continue)\b(?!'))")
NOUNS = rule(r"(?:open (?:world|source|office|ai|table|sea|mic|air|issues?|tabs?|windows?|beta|end|ended)|close (?:up|combat|call|friends|to|by)|start (?:menu|screen|button|up|page|date)|stop (?:motion|sign|watch)|play (?:store|station|button|list|lists|games?|by)|search (?:bar|box|engine|results?|and|history|field)|"
             r"find my(?! \w+(?:,| \w))|google (?:docs?|drive|chrome|maps|calendar|sheets|slides|meet|photos|play|earth|translate|home|keep|chat)|print screen|show (?:desktop|notes|time)|type c|call (?:of|center|centre|log|history)|check (?:lists?|box|boxes|out|in|point)|text (?:edit|editor|box|file|files)|turn (?:based|table|left|right|around|over|into)|"
             r"set (?:list|theory|pieces?)|cut (?:the rope|scenes?)|drop (?:box|down)|read (?:me|only)$|message board|save (?:game|file|files|data)|post (?:malone|office|it)|go (?:pro|kart|daddy|figure)|copy (?:cat|right|paste|and)|draw (?:io|the line)|mark ?down|sign (?:in|up) (?:page|form|sheet)|"
             r"run time|record (?:label|player|deal)|stream (?:deck|labs|elements|mode)|zoom (?:meetings?|calls?)|book (?:club|store)|order of|make up|take (?:out|away|that)|hide and|move (?:on|along)|load (?:of|times?|balanc\w+|bearing)|go (?:home|away|on|ahead|for it|crazy|nuts)|post (?:production|its?))\b")
SURE = rule(rf"(?:mute|unmute|launch|minimi[sz]e|maximi[sz]e|quit|turn (?:on|off|up|down)|turn (?:the|my|all) (?:\w+ ){{1,3}}(?:on|off|up|down)|go to (?:{KNOWN})|switch to (?:{KNOWN})|(?:open|close|pause|start|check|show)(?: up)? (?:the |my )?(?:{KNOWN})|(?:start|stop) (?:the )?(?:recording|streaming|stream)|take a screenshot|set (?:the|my) volume)\b")
PLAIN = rule(rf"(?:\w+|pull up|bring up|look (?:up|for|at)|go to|switch to|open up|tell me|read me|show me|give me) (?:{A}|{KNOWN})\b")
BARE = rule(r"(?:open|close|launch|start|stop|quit|exit|kill|mute|unmute|minimi[sz]e|maximi[sz]e|turn|switch|set|lower|raise|increase|decrease|change|show|find|search|google|look (?:up|for|at)|check|read|tell|give|pull up|bring up|go|take|make|create|move|copy|cut|rename|delete|remove|clear|download|upload|export|share|send|"
            r"type|write|say|text|message|email|ask|call|join|pick|choose|put|add|wait|watch|run|play|use|enter|order|buy|install|connect|enable|disable|select|drag|drop|attach|insert|highlight|rotate|resize|crop|fill|press|hit|click)(?: (?:me|up|the|to))?")
HANGS = (reflex.UNFINISHED | reflex.DANGLING) - {"this", "that", "so", "like", "new"} | {"your", "our", "into", "from", "by", "me", "some"} - {"me"}

# ---- the same thing said in a longer way ---------------------------------------
OPENS = r"(?:\W|(?:okay|ok|so|now|well|please|hey|terp ?pilot|terp|alright)\b)*"
FIRST_OF_ALL = rule(rf"^({OPENS})before (?:(?:you do )?anything|everything) else\b[,:]? ")
STEP_ONE = rule(rf"^{OPENS}(?:step|number) (?:one|1)\b[,.:)]* ")
ORDINARY = r"(?:open|close|print|save|send|rename|move|delete|mute|unmute|copy|minimi[sz]e|maximi[sz]e|quit|empty)"
THAT_DONE = rule(rf"((?:^|[,.;] |\b(?:and|then) ){ORDINARY} [^,.;]{{1,60}})[,.;] (?:and |then ){{0,2}}(?:once|when|after|as soon as) that(?:'s| is) (?:done|finished),? ")          # that is only "then", as long as the step before is over at once
LASTING = rule(r"\b(?:render\w*|export\w*|download\w*|upload\w*|install\w*|updat\w*|record\w*|stream\w*|build\w*|scan\w*|sync\w*|back ?up|meeting|call|film|movie|videos?|song|episode|game|timer)\b")
FILLER = rule(rf"(\b(?:and|then|so),? )(?:like|basically),? (?=(?:open|close|join|start|stop|launch|mute|unmute|turn|go|take|play|pause|save|send|set|switch|check) (?:{A}|{KNOWN}|it|to|up)\b)")
ALL_OF = rule(r"\b((?:close|quit|exit|minimi[sz]e|mute|unmute|save) )every (?=(?:other |open |single )?(?:window|tab|app|program|document|file)\b)")          # no "every day"
MADE = r"(?:sheet|slide|page|folder|file|document|tab|playlist|scene|layer|project|table|chart|album|presentation)"
NAMES_NEW = rule(rf"\b((?:add|make|create|insert) (?:an?|another) (?:new |blank |empty )?{MADE}[,.;]* (?:(?:and|then) ){{0,2}})(?:call|name) it (?!.*\b(?:modes?|routines?|setups?|macros?)\b)")

# ---- what a step leaves in front, and what leans on it ------------------------
MANY = rule(r"\b(?:them|these|those|they|both|all three|the (?:two|three|rest|others?|same)|other|others|else|same|again|another)\b")
WHICH = rule(r"\bthe (?:first|second|third|last|latter|former|cheapest|best|newest|latest|top(?= ))(?: (?:one|result))?$")
POINTS = rule(r"\b(?:it|its|this|that|there|here|him|her|his|one|ones|inside|whatever)\b")
LOOSE = rule(r"\b(?:it|its|that|there|him|her|his|one|ones|whatever)\b")                          # at the very beginning there is no step before. "This tab" is the one he looks at
PERSON = rule(r"\b(?:him|her|his)\b")
THING = r"(?:files?|documents?|docs?|pages?|videos?|links?|results?|buttons?|tabs?|texts?|titles?|pictures?|images?|photos?|names?|windows?|chats?|messages?|channels?|servers?|scenes?|playlists?|albums?|songs?|menus?|inbox|settings|preferences|options|form|fields?|box|cells?|columns?|rows?|sheet|slides?|fonts?|colou?rs?|sizes?|" \
        r"status|comments?|repl(?:y|ies)|sections?|story|stories|articles?|headlines?|attachments?|versions?|copy|copies|output|category|description|thumbnail|app|program|site|website|profile|cart|header|table|chart|layer|draft|summary|selection|clip|clips|item|items|total|answer)"
VAGUE = rule(rf"\b(?:the|an?|all|all the|new|some)(?: (?:new|first|second|third|last|next|top|right|left|latest|newest|other|whole|entire|current|bottom|blank|empty))? {THING}\b(?! (?:manager|explorer|editor|folder|library))|^(?:open|show|close|check|join|go to)(?: up)?(?: my)? (?:settings|preferences|options|chat|inbox|menu|status|profile)\b|"
             r"\bmy (?:status|cart|draft|profile|selection)\b|\b(?:first|second|third|last|next|top|previous|latest|newest) \w+|\bnew (?:\w+)$|\b(?:channel|server|scene|playlist|tab|section|category|page|button|chat)$")
HERE = rule(r"(?:click|press|hit|tap|type|enter|scroll|paste|select|pick|choose|fill|submit|save|copy|cut|drag|drop|put|add|undo|zoom|refresh|reload|crop|resize|rotate|highlight|insert|attach|log|sign|skip|format|sort|leave|say|write|draw|post|reply|comment|use|enter|full ?screen|resume|unpause|summari[sz]e|translate|explain|compare|import|dictate|confirm|continue|"
            r"exit$|go (?:back|down|up|full)|(?:play|pause|mute|unmute|search|print|share|record|stream|run|zip|unzip|export|download|upload|delete|clear|maximi[sz]e|minimi[sz]e)$)\b")
AT_PLACE = rule(rf"\b(?:on|in|with|from|using|through) (?:the |my )?(?:{KNOWN}|web|internet|downloads?|documents?|desktop)\b|^(?:search|google)(?: on| in)? (?:{KNOWN}) for\b|^google\b")
HUNTS = rule(r"(?:search|find|look (?:up|for))\b")
TELLS = rule(r"(?:tell|give|read|show|look at|check)\b")
OWN = rule(r"\b(?:my (?!name)|weather|news|time|date|battery|forecast|calendar|scores?|price|updates?)\b|\b(?:price|score) of\b")
GOES = rule(r"(?:go|switch|get|jump)(?: over)? to (?:the |my )?(.+)")
GIVES = rule(rf"(?:open|find|create|make|download|export|pull up|bring up|show me|copy|cut|record|print|save|send|move|rename|zip|select|play)(?: up)? (?:{A}|this|{N}) |(?:select|highlight|copy|cut|zip) (?:everything|all)\b|(?:search|find|look (?:up|for)|google|take a|write|type|draw|paste)\b|.*\.\w{{2,4}}$")
HANDS_ON = rule(r"(?:send|share|upload|e-?mail|attach|post|put|move|save|drop|copy|rename|delete|print|zip|read|summari[sz]e|translate|crop|edit|insert|import|export|download)\b")
MOVES = rule(r"(?:put|move|drag|bring|snap) (?:it|this|that) .*\b(?:screen|monitor|display|left|right|front|corner|cent(?:er|re)|middle|side)\b|put (?:it|this|that) on (?:speaker|hold|mute|shuffle|full ?screen)$")
CLIP = rule(r"\b(?:copy|cut|screenshot)\b")
LEVEL = rule(r"\b(?:volume|brightness|sound|music|play|lights?|heat|heating)\b")
PC_ENDS = rule(r"(?:(?:restart|reboot|shut ?down|turn off|log out of|log off|lock|hibernate) (?:the |my |this )?(?:pc|computer|laptop|machine|windows)\b|(?:shut|turn|put) (?:the |my |this )?(?:pc|computer|laptop|machine) (?:down|off|to sleep)\b|(?:reboot|shut down)$)")
WAITS = rule(r"wait\b")
QUIET = rule(r"wait\b|(?:turn|set|lower|raise|increase|decrease|dim) .*\b(?:volume|brightness|sound|lights?)\b|(?:start|stop|pause|resume) (?:the |my )?(?:recording|streaming|stream|music)$|(?:mute|unmute) my \w+$")         # what was in front before it still is
SHUTS = rule(r"(?:close|shut|quit|exit|kill|mute|unmute|pause|stop|minimi[sz]e|lock|empty|delete|remove|leave|restart|lower|raise|dim)\b")         # nobody knows what is in front now
SEVERAL = rule(r"(?:select|find|open|copy|download|zip|get|pick|search for|look for|show me|pull up)(?: up)? (?:all|both|every|the|my|these|those|two|three)\b.*\w{2}s\b")
IDIOM = rule(r"(?:.* )?(?:(?:drag|point|click|copy|cut|pick|search|find|plug|play|pause|start|stop|zip|cut|save|text|mute|unmute|open|close|ctrl|control|alt|shift|windows))\Z")
GOODS = rule(r"\b(?:ovens?|stoves?|pans?|pots?|bowls?|doughs?|flour|sugar|eggs?|butter|milk|onions?|garlic|sauces?|soups?|jars?|lids?|fridge|kettle|rice|pasta|cheese|carrots?|potato(?:es)?|chicken|salt|batter|engine|wheels?|screws?|bolts?|glue|hood|faucet|valve|bucket|curtains?|drawers?|umbrella|backpack|suitcase|envelope|"
             r"eyes?|mouth|arms?|legs?|knees?|breath|teeth|shoes?|coat|hat|dishes|laundry|bed|trash bags?|gate|treasure|dragon|castle|sword|candles?|tent|coffee|tea|bread|dishwasher|washing machine|washer|dryer|a break|bottles?|cans?|cork)\b")          # a recipe or a story: nothing of that is on a PC
SEEKS = rule(r"(?:search|google|look up|look for|find|play|watch|listen|show me)\b")
WINDOW = rule(rf"(?:(?:open|close|launch|start|quit|mute|unmute|minimi[sz]e|maximi[sz]e|restart|go to|switch to)(?: up)? (?:the |my )?(?:{KNOWN})|(?:start|stop) (?:the |my )?(?:recording|streaming|stream)|take a screenshot|turn (?:(?:up|down|on|off) (?:the |my )?(?:volume|brightness|lights?|sound|music)|(?:the |my )?(?:volume|brightness|lights?|sound|music) (?:up|down|on|off))|"
              rf"(?:pause|resume|stop) (?:the |my )?(?:music|video|song)|set (?:the |my )?(?:volume|brightness) to {N}(?: percent)?)")                                               # orders with a clear end, whatever follows them
GLUED = {"to", "the", "a", "an", "my", "and", "or", "of", "for", "how", "new", "this", "that", "your", "our", "on", "in", "me"}
HE_SAYS = rule(r"(?:type|write|say|tell|text|message|e-?mail|reply|post|ask|search|play|google|find)\b")
NEW_THING = rule(r"add (?:an?|another|one more) (?:(?:new|blank|empty) )?(?:sheet|slide|page|row|column|tab|layer|scene|folder|track|table|chart|header|footer|section|text box)$")
SHORT_TEXT = rule(r"(?:type|write|enter|insert)(?: in)? (?:the |my |today's |the current )?(?:date|time|full name|name|address|phone number|e-?mail address|signature)(?: (?:at|on|in) the (?:top|bottom|end|start|beginning|first line|header|corner))?$")
NAMES_FILE = rule(r"\b((?:paste|crop|resize|rotate|edit|type|write|draw|format|insert|fill|convert|export) [^,.;]{0,40}(?:[,.;]\s*|\s+)(?:(?:and|then|after that|finally) ){0,2})save (?=it as (?!.*\b(?:mode|routine|setup|macro)\b))")
BY = {"opening": "open", "closing": "close", "launching": "launch", "starting": "start", "muting": "mute", "turning": "turn", "going": "go", "playing": "play", "pausing": "pause", "setting": "set", "taking": "take", "searching": "search", "checking": "check", "making": "make", "creating": "create", "minimizing": "minimize", "reading": "read"}
BEGUN = rule(rf"^((?:\W|ok(?:ay)?\b|so\b|first\b|please\b|hey\b)*)(?:start|begin) (?:by|with) ({any_of(BY)})\b")
QUOTES = re.compile(reflex.LITERAL.pattern + r'|\u201e[^\u201c\u201d]*[\u201c\u201d]|\u00ab[^\u00bb]*\u00bb|(?<!\w)\'[^\']+\'(?!\w)')
UMS = re.compile(r'(' + QUOTES.pattern + r')|(,?)\s*\b(?:um+|uh+|uhm|erm?|hmm+)\b[,.]*\s*', re.I)


def hidden(text):
    """The same letters with what stands in quotes blotted out, so a word in there is no order. Nothing if a quote never ends."""
    out = QUOTES.sub(lambda m: "\u0001" + "q" * (len(m[0]) - 2) + "\u0001", text)
    if out != text and re.search(r"['\u2019](?!\w)", out):     # in 'the clients' meeting' the first apostrophe may not end the quote
        return None
    return None if tongue.QUOTATION.search(out) else out.replace("\u2019", "'")


HIS_LIST = re.compile(r"(?:write|type|enter|insert) (?:down )?(?:my|our|the) (?:\w+ ){0,2}lists?$")          # that is written somewhere already, he does not say it


def dictates(said):
    """Is this text of his that only ends when he stops? In quotes it has an end, and so has "email it to Anna"."""
    return bool(DICTATES.match(said)) and not SHORT_TEXT.match(said) and not NEW_THING.match(said) and not re.search(r"^\S+ (?:it|this|that|them)(?: (?:to|in|into|for|on) \w+)?$", said) and not re.search(r"\u0001(?: (?:to|in|on|into|for) (?:\w+ ?){1,4})?$", said)


def stays(said):
    """Does it go on with what is before it, "click the first one", "send it to Sam"? Then a mere "and" is enough."""
    return bool(HERE.match(said) and re.match(rf"\w+(?:$| (?:{A}|{KNOWN}|it|them|this|that|up|down|back|on|in|to|out|enter|here|there|as|by|all)\b)", said) or re.match(rf"(?:\w+ ){{1,3}}?{POINTS.pattern}", said))


def begins(said, sep, before):
    """Does a new request begin here? Behind a mere comma or "and" it has to look like one, the more so if words of his own came before."""
    if not VERBS.match(said) or NOUNS.match(said):
        return False
    if CLEAR.search(sep):
        return True
    if "," not in sep and (IDIOM.match(before) or re.match(r"(?:press|hit|hold)\b", before)):          # "drag and drop", "press control and enter"
        return False
    if FREE.match(before) and not MOVES.match(before):                              # "play Shake It Off and Save It for Later"
        if "," in sep and HUNTS.match(before) and re.match(r"(?:click|select|pick|sort|add|copy|scroll|filter|save|download|send)\b", said) and PLAIN.match(said):
            return not re.search(r"\b(?:called|named|titled)\b", before)
        if "," in sep and re.match(r"find (?:the|my) ", before) and re.match(r"(?:shuffle|play|print|open|copy) (?:it|them)(?=$|[,.;]| (?:and|then)\b)", said):
            return not re.search(r"\b(?:called|named|titled)\b", before)       # "delete it" stays with what was found
        return bool(SURE.match(said) or re.match(r"turn it (?:up|down)\b", said) or not re.match(r"(?:play|watch|listen)\b", before) and re.match(r"(?:sort|send|open|save|copy|put|move|e-?mail|download|print|read|share) (?:it|them) (?:to|by|on|in|into|as|out|with)\b", said))
    if stays(said):
        return True
    return "," in sep or bool(SURE.match(said) or PLAIN.match(said))


def whole(said):
    """Is it all there? "Open" and "send the" are not."""
    last = said.split()[-1:]
    return bool(last) and not BARE.fullmatch(said) and (last[0] not in HANGS or last[0] in ("on", "in") and bool(re.match(r"(?:turn|log|sign|switch|zoom)\b", said)))


def leans(said, before):
    """The first of the steps before that this one has to stay with, or None if it makes sense when its turn comes."""
    last = len(before) - 1
    if last < 0:                                        # about what he looks at now is fine, about what was said before is not
        return 0 if MANY.search(said) or WHICH.search(said) or LOOSE.search(re.sub(r"\bthat (?=\w+$)", "", said)) and not re.search(r"\bwhat it says\b", said) else None
    if PC_ENDS.match(said):
        return None
    near = next((n for n in range(last, -1, -1) if not QUIET.match(before[n])), last)            # what is in front comes from this one
    shut = bool(SHUTS.match(before[near]))
    source = next((n for n in range(near, -1, -1) if GIVES.match(before[n])), 0)
    if re.match(r"paste\b", said):
        clip = next((n for n in range(last, -1, -1) if CLIP.search(before[n])), None)
        return 0 if clip is None else clip if shut else None
    if re.match(r"(?:turn|bring|crank) (?:it|that) (?:back )?(?:up|down)\b", said):
        level = next((n for n in range(last, -1, -1) if LEVEL.search(before[n])), last)
        return None if level == last else level
    if re.match(r"(?:turn|switch) (?:it|that) (?:back )?(?:on|off)(?: again)?$", said):
        thing = next((n for n in range(last, -1, -1) if not WAITS.match(before[n])), 0)
        return None if re.match(r"(?:turn|switch|enable|disable|go to|open|find|select|click)\b", before[thing]) else thing
    many = re.sub(r"\b(?:on|to) (?:the|my) other (?:screen|monitor|display)\b|\banother (?=(?:tab|window)$)|\ball the (?!rest|others?)", "", said)
    if MANY.search(many):
        if re.search(r"\bside by side\b|\bnext to each other\b", said) and re.search(r"\b(?:them|both|these|those|the two)\b", said):
            return None if last and all(re.match(r"(?:open|launch|start)\b", x) for x in before[-2:]) else 0
        if re.search(r"\b(?:them|these|those)\b", many) and not MANY.search(re.sub(r"\b(?:them|these|those)\b", "", many)):
            lot = next((n for n in range(near, -1, -1) if SEVERAL.match(before[n])), 0)
            return None if SEVERAL.match(before[lot]) and all(QUIET.match(x) or not SHUTS.match(x) and re.search(r"\bthem\b", x) for x in before[lot + 1:]) else 0
        return 0
    if PERSON.search(said):
        return None if re.match(r"(?:find|click|select)\b", before[last]) and not re.search(r"\bhis\b", said) else 0
    if WHICH.search(said):
        return None if re.match(r"(?:search|find|look|go|sort|open|google|show|filter|scroll)\b", before[near]) else source
    about = re.search(r"\b(?:it|its|this|that|one|ones|whatever)\b", said)
    if about and HANDS_ON.match(said) and not MOVES.match(said) and not TELLS.match(said):
        if GIVES.match(before[source]) and all(QUIET.match(x) or HERE.match(x) or HANDS_ON.match(x) or re.match(r"(?:make|set|change|click)\b", x) and not GIVES.match(x) for x in before[source + 1:]) and not any(re.match(r"(?:close|quit|mute)\b", x) for x in before[source:]):
            return None
        return source                                   # "open the report, open Discord, send it to Sam": it is the report
    named = re.findall(r"\bthe ((?!and\b)\w+)", said)
    for n, one in enumerate(before[:near]):               # "make a folder, open Slack, move the invoice to the folder"
        if named and set(named) & set(re.findall(r"\b(?:an?|new|another) (?:new )?(\w+)", one)) and not all(QUIET.match(x) or HERE.match(x) for x in before[n + 1:]):
            return n
    if re.match(r"go back to (?:the|my) \w", said):
        return None
    if not about and not POINTS.search(said) and VAGUE.search(said) and QUIET.match(before[near]):
        return None                                     # "stop the recording, rename the clip": all that he looked at is still there
    if about or POINTS.search(said) or VAGUE.search(said):
        return (source if HANDS_ON.match(said) or not re.match(r"(?:mute|close|minimi[sz]e)\b", said) else near) if shut else None
    place = AT_PLACE.search(said)
    to = GOES.match(said)
    alone = place or not HERE.match(said) and not HUNTS.match(said) and not re.match(r"play\b", said) and not (TELLS.match(said) and not OWN.search(said) and not re.fullmatch(rf"check (?:{KNOWN})", said)) and not (
        to and not re.fullmatch(rf"(?:{KNOWN})|\S+\.\w{{2,}}(?:/\S*)?", to[1]))
    if alone or not shut:
        return None
    return near


def seams(said):
    """Where one order follows another without a word between them, "open obs start the recording". None if that is so, and it is not clear where."""
    cuts, begun = [], 0
    if re.match(r"(?:type|write|say|tell|text|message|e-?mail|reply|post|ask|note)\b", said):
        return cuts
    at = [m.start() for m in re.finditer(r"(?<=\s)\w", said)]
    for i in at:
        rest, now = said[i:], said[begun:i].strip()
        if len(now.split()) < 2 or now.split()[-1] in GLUED or not VERBS.match(rest) or NOUNS.match(rest):
            continue
        if WINDOW.fullmatch(now):
            if HE_SAYS.match(rest) and not re.fullmatch(r"\w+ (?:it|them) .*", rest) or not (SURE.match(rest) or PLAIN.match(rest)):
                return None
            cuts.append(i)
            begun = i
        elif SURE.match(rest) or PLAIN.match(rest) and not FREE.match(now):
            return None
    return cuts


def steps(raw):
    """What he asked for, one request after the other. [] when it is not clearly a list of at least three things that can be done one by one."""
    text = " ".join(re.sub(r"\s*\n\s*", lambda m: ". ", str(raw or "").strip()).split())
    if tongue.code != "en" or not 5 < len(text.split()) <= MOST_WORDS or len(text) > 3000:
        return []
    text = UMS.sub(lambda m: m[0] if m[1] or m[0].isupper() else ", " if m[2] else " ", text).strip()     # "ER Support" is a name
    text = BEGUN.sub(lambda m: m[1] + BY[m[2].lower()], text)
    if not QUOTES.search(text):
        text = FILLER.sub(r"\1", FIRST_OF_ALL.sub(r"\1", text.replace("\u2019", "'") if THAT_DONE.search(text.replace("\u2019", "'")) else text, count=1))
        if not LASTING.search(text):
            text = THAT_DONE.sub(r"\1, then ", text)
        if STEP_ONE.match(text):                        # "step one open Notepad step two type my name". One that is left over is no list
            text = STEP_ONE.sub("", text, count=1)
            for n, word in enumerate("two three four five six seven eight nine ten".split(), 2):
                text = re.sub(rf"[\s,.;]+(?:(?:and|then) ){{0,2}}(?:step|number) (?:{word}|{n})\b[,.:)]* ", ". ", text, count=1, flags=re.I)
    if re.match(r"\W*1[.)] ", text):                    # "1. Open Slack 2. Close Steam"
        text = re.sub(r"\W*1[.)] ", "", text, count=1)
        for n in range(2, MOST + 1):
            text = re.sub(rf"[\s,.;]+{n}[.)] ", ". ", text, count=1)
    said = hidden(text)
    if not said:
        return []
    said = said.casefold() if len(said.casefold()) == len(said) else said.lower()
    if len(said) != len(text):
        return []
    said = said.replace("do not disturb", "q" * 14)     # the name of a switch, and no "not"
    end = TAIL.search(said).start()
    asked = "?" in said[end:]
    start = at = LEAD.match(said, 0, end).end()
    if not VERBS.match(said, at) or NOUNS.match(said[at:end]):          # first, because most of what he says ends here
        return []
    if "?" in said[:end] or asked and not re.search(r"\b(?:can|could|would|will) you\b", said[:start]) or ":" in re.sub(r"https?:", "", said[start:end]) or NO.search(ALL_OF.sub(r"\1all ", NAMES_NEW.sub(r"\1", NAMES_FILE.sub(r"\1", said)))) or reflex.WHOLE.match(said[start:end]):
        return []
    spans = []
    for m in SEP.finditer(said, at, end):
        now, rest = said[at:m.start()].strip(" ,.;"), said[m.end():end]
        if not begins(rest, m[0], now):
            if FIRM.search(m[0]) or "," in m[0] and FREE.match(now) and not MOVES.match(now) and PLAIN.match(rest) and VERBS.match(rest) and not NOUNS.match(rest):
                return []                               # "a playlist called open the door, close the window": is that still the name?
            continue
        if dictates(now) and not CLEAR.search(m[0]) and stays(rest):
            continue                                    # "type hello and press enter"
        if dictates(now) or WONDERS.search(now):         # who knows whether that still belongs to what he dictates
            return []
        if not whole(now):
            if CLEAR.search(m[0]) or now == "stop":     # "stop, open Slack": stop what he is hearing now
                return []
            continue
        spans.append((at, m.start()))
        at = m.end()
    if dictates(said[at:end]) and not HIS_LIST.match(said[at:end]):          # "text Sam thanks" is the message, not a thank you to us
        if reflex.THEN.search(said, end):              # "thanks then open Steam" may still be his message
            return []
        end = len(said.rstrip(" ,.;!?"))
    spans.append((at, end))
    if not whole(said[at:end]):
        return []
    apart = []
    for a, b in spans:                                  # "open obs start the recording, then ..."
        cuts = seams(said[a:b])
        if cuts is None:
            return []
        apart += zip([a, *(a + c for c in cuts)], [*(a + c for c in cuts), b])
    spans, out, last = apart, [], len(apart) - 1
    for n, (a, b) in enumerate(spans):
        one = said[a:b].strip(" ,.;")
        if not dictates(one):
            one = re.sub(r"(?<!the)(?<!my) first$", "", one)         # "open Discord first, then ..."
        b = a + len(one)
        if not (n == last and dictates(one)) and PROSE.search(one) or n < last and re.search(r"\btimer\b", one):         # "a ten minute timer and open Twitch": now, or then?
            return []
        if n < last and PC_ENDS.match(one):
            return []                                   # what comes behind that has nobody to do it
        if GOODS.search(one) and not SEEKS.match(one) or not whole(one):
            return []
        back = leans(one, [said[x:y] for x, y in out])
        if back is None:
            out.append((a, b))
        elif not out:
            return []                                   # it leans on what is on the screen now, or on what was said before
        else:
            out[back:] = [(out[back][0], b)]
    got = [text[a:b].strip(" ,.;") for a, b in out]
    return got if 3 <= len(got) <= MOST and len({x.casefold() for x in got}) == len(got) else []

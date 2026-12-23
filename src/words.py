"""What counts as a spoken yes, no or stop. Decided here, never by a model."""
import difflib
import re

FILLER = {"uh", "um", "er", "please", "terp", "terppilot", "terp", "terppilot", "hey", "oh", "well", "man", "bro", "thanks", "thank", "you", "just", "so", "and"}
YES = {"yes", "yeah", "yep", "yup", "sure", "absolutely", "definitely", "confirm", "confirmed", "approved", "do it", "go ahead",
       "go for it", "send it", "delete it", "yes do it", "of course", "affirmative", "ok do it", "okay do it", "ok yes", "okay yes"}
AFTER_YES = {"yes", "yeah", "yep", "do", "it", "go", "ahead", "for", "that", "that's", "thats", "fine", "right", "correct", "i'm",
             "im", "sure", "delete", "send", "remove", "them", "this", "one", "now", "ok", "okay"}
AGAINST = {"no", "nope", "nah", "not", "don't", "dont", "stop", "cancel", "never", "wait", "hold", "actually", "but", "leave", "skip",
           "forget", "abort", "undo", "instead"}
# Names that every listener gets wrong in the same few ways. Mended before anything else looks at the words.
NAMES = [(re.compile(p, re.I), n) for p, n in (
    (r"\b(?:(?:ex|x)[ -]?)?(?:c|k|sc|sk|g)ali?(?:e|i)?[ -]?draw\b|\b(?:a )?scal[ae] ?draw\b|\bexcal(?:i|a|e)?[ -]?(?:draw|dra|drawl)\b|\bex(?:tra)? cali ?draw\b", "Excalidraw"),
    (r"\bgr(?:o|ou|aw)(?:k|ck|g|c)[ -]?(?:bot|bott|but|bought)\b", "Grokbot"), (r"\banti[ -]gravity\b", "Antigravity"),
    (r"\bco(?:dex|decs|decks|dacks|-dex)\b|\bcode ?x\b", "Codex"), (r"\b(?:terp|turp|turb|terb|tirp|tirb|tarp) ?pilot\b", "TerpPilot"), (r"\bhey,? (?:turp|tarp|derp|turf|terb)\b", "Hey Terp"),
    (r"(?<=play )(?:some )?(?:x+ ?x+ ?|x )(?:extension|tentacion|tentation)\b|\bx+ ?tentac?t?ion\b", "XXXTentacion"), (r"\bskydrive\b(?= (?:can|does|is|did|has))", "Skydive"), (r"\bo ?b ?s\b", "OBS"))]


def names(text):
    for wrong, right in NAMES:
        text = wrong.sub(right, text)
    return re.sub(r"\s+([.,!?])(?=[A-Z\s]|$)\s*", r"\1 ", re.sub(r"^[\s.,;:!?\u2014-]+(?!\d)", "", text)).rstrip(" ")      # the voice service writes ". And then .So": the marks go where they belong


STOP = re.compile(r"^(?:(?:no|wait|okay|ok|hey|terp|terp ?pilot|terp|please|just|whoa|yo) )*(?:stop|cancel|abort|never ?mind|forget it|hold on|"
                  r"stop (?:it|that|everything|right there|now)|cancel (?:it|that|everything)|forget (?:about )?(?:it|that))(?: (?:please|terp ?pilot|terp|now|it|that))*$")


# While a page is scrolling by itself, these end it as well.
ENOUGH = re.compile(r"^(?:(?:ok|okay|alright|all right|yeah|yep|terp ?pilot|terp|terp|right|perfect|nice|cool|and|just|you can|please) )*(?:stop (?:the )?scroll(?:ing)?|stop there|(?:right )?there|that's (?:good|enough|fine|it|perfect)|"
                    r"enough|hold it|hold up|pause|pause it|pause (?:the )?scroll(?:ing)?|wait|good|quit scrolling|don't scroll)(?: (?:please|now|there|terp ?pilot|terp|for now|thanks|thank you))*$")


def is_enough(text):
    return bool(ENOUGH.match(" ".join(clean(text)))) or is_stop(text)


# "No wait, the contact page instead", said while it works: that is about what it is doing, and does not wait for the end of it.
OH = r"(?:(?:oh|uh|um|uhm|er|hmm|hey|okay|ok|well|sorry|shit|terp ?pilot|terp|please) )*"
WAVERS = re.compile(rf"^{OH}(?:(?:no|oh) )*(?:wait|hang on|hold up|no no)(?: (?:no|wait|hang on|hold up|a (?:sec|second|minute|moment)|stop|actually|terp ?pilot|terp))*$")
# After these a few words are enough: "no wait, the contact page".
TURNS = re.compile(rf"^{OH}(?:(?:no|nope|nah)(?: (?:no|nope|sorry|actually))* (?:wait|i (?:said|meant|mean))|(?:wait|hang on|hold up)(?: (?:wait|no|sorry|actually))* (?:no|i (?:said|meant)|actually)|wait|hang on|hold up|(?:actually )?i (?:meant|said)|sorry i mean|"
                   r"no (?:not|sorry)|not (?:that|this)(?: (?:one|page|tab|window))?(?: (?:no|but))?|(?:that's |it's )?(?:the )?wrong(?: (?:one|page|tab|window|button|site))?|change of plans?|scratch that|on second thought|rather|"
                   r"(?:never ?mind|cancel|stop|forget)(?: (?:it|that))?|no|nope|nah|actually)(?: (?:wait|no|actually|sorry|please|just))* (?=\S)")
SOFT = re.compile(rf"^{OH}(?:no|nope|nah|actually|stop|cancel|forget(?: (?:it|that))?|never ?mind|wait|hang on|hold up|rather)(?: (?:no|please|just|sorry))* ")       # these begin other things as well, so what follows has to ask for something
MORE = re.compile(r"\b(?:also|too|as well|after that|afterwards|once (?:you're|it's|that's)|when (?:you're|it's|that's)|in addition|besides)\b")
LEAVE = re.compile(r"^(?:please |just )*(?:(?:don't|do not|never|leave|keep going|go on|go ahead(?! and)|continue|carry on|for|until|till|that's (?:fine|good|okay|ok|right)|it's (?:fine|good|okay|ok|right)|problem|worries|thanks|thank|rush|need|idea|way|matter)\b|(?:you|you're|i'm|it|he|she|they|we)\b)")
ASKING = re.compile(r"^(?:what|what's|who|who's|how|why|where|where's|when|is|are|did|does|do you|should)\b")


def wavers(text):
    """"No, wait": he does not want it to go on like this, and has not said yet what he wants."""
    return bool(WAVERS.match(" ".join(clean(text))))


def corrects(text):
    """Does he change what is being done right now, and say into what? "Also open my notes" is one more thing, and "wait for it to load" is neither."""
    parts = [] if wavers(text) or is_stop(text) else [" ".join(clean(p)) for p in re.split(r"[.!?;\u2014]+\s*", text)]
    for at in range(len(parts)):
        said = " ".join(p for p in parts[at:] if p)
        m = TURNS.match(said)
        rest = said[m.end():] if m else said
        if not said or MORE.search(rest) or ASKING.match(rest) or LEAVE.match(rest):
            continue
        order = has_order(rest) or rest.startswith("go ")
        if re.search(r"\binstead\b", rest) and (order or m or len(rest.split()) < 9):
            return True
        if m and (order or len(rest.split()) < 9 and (not SOFT.fullmatch(m[0]) or re.match(rf"(?:the|to|in|on|at|with|make|{COUNT})\b", rest) and not re.search(r"\b(?:stop|cancel|forget|is|are|was|were|looks?|sounds?)\b", said))):
            return True
    return False


SMALL = {"a", "an", "the", "to", "is", "are", "am", "my", "me", "i", "i'm", "for", "like", "of", "in", "on", "at", "it", "its", "it's", "that", "this", "can", "could", "would", "will", "what's", "what", "do", "does", "be", "or", "from", "with", "up",
         "yeah", "no", "yes", "okay", "ok", "right", "here", "there", "now", "then", "about", "some", "s", "we", "we're", "going"}
DIGITS = {w: str(n) for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())}
DIGITS |= {w: str(10 * n) for n, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}


def numbers(text):
    """The words, with "forty seven" as 47."""
    out, open_ = [], False
    for x in clean(text):
        n = DIGITS.get(x)
        if n and open_ and len(n) == 1 and n != "0":
            out[-1], open_ = str(int(out[-1]) + int(n)), False
        else:
            out.append(n or x)
            open_ = bool(n) and len(n) == 2 and n[1] == "0" and n != "10"
    return out


SCRAPS = set("open tab already there here now up please too it that this one window page site app somewhere".split())


def is_scrap(text):
    """One word left over from a sentence that was carried out before it had ended."""
    said = clean(text)
    return len(said) == 1 and said[0] in SCRAPS


THEN = re.compile(r"(?:\b(?:and|then)\b|,)(?: (?:and|then|also|please|just|there|in it|can you|could you))* (?:draw|sketch|paint|write|type|put|add|make|create|set|start|play|pause|search|find|look|go|open|close|click|press|scroll|read|tell|show|send|save|copy|paste|fill|turn|move|change|rename|delete|remove|pick|select|calculate|check|give|summarize|explain)\b", re.I)


def goes_on(text):
    """"Open Paint and draw me a mouse": there is more to do once the window is up."""
    m = THEN.search(text := re.sub(r"(?i)^\W*(?:(?:no|nah|nope|okay|ok|yes|yeah|wait|actually|hey|alright|cool|so|and|then|just|please|instead)\b\W*)+", "", text or ""))
    return bool(m and len(clean(text[:m.start()])) > 1)                 # "No, just open the folder" is one thing


def wants_words(text):
    """Is part of the request something to be told, or only something to be done?"""
    return "?" in text and not re.match(r"(?i)\W*(?:(?:hey|terp|ok|okay|and|so)\W+)*(?:can|could|would|will) you\b", text) or bool(re.search(
        r"(?i)\b(?:tell (?:me|us)|what|what's|which|who|who's|when|where|why|how|read|explain|summari[sz]e|sum up|short version|tldr|describe|check|is there|are there|do i|did|let me know|find out|look up|count|say(?! (?:hi|hello|hey|yo|thanks|thank|sorry|good|happy)\b))\b", text))      # "tell him hi" is something to do


def heard_better(first, second):
    """Two listeners wrote down the same request. Does the second one have something that matters and the first one does not?
    "40 sounds 12" and "47 times 12" are two different sums; "lofi" and "lo-fi" are the same music."""
    a, b = numbers(first), numbers(second)
    whole = "".join(a)
    near = lambda x: x in a or not x.isdigit() and (len(x) > 1 and x in whole or any(not y.isdigit() and (difflib.SequenceMatcher(None, x, y).ratio() >= .8 or x[:4] == y[:4] and len(y) > 3) for y in a))
    return any(not near(x) for x in b if x not in SMALL | FILLER | {"percent", "dollars", "times", "plus", "minus", "divided", "by"}) or [x for x in a if x.isdigit()] != [x for x in b if x.isdigit()] and any(x.isdigit() for x in b)


# Things only the hands can do. If the voice answers one of these itself, nothing has happened, whatever it says.
ORDER = re.compile(r"^(?:(?:hey|hi|ok|okay|alright|terp ?pilot|terp|terp|please|and|then|also|now|so|yo|just|quickly|actually|um|uh|uhm|er|hmm|like|well|oh|yeah|yep|yes|no|nice|cool|perfect|great|gotcha|thanks|thank you|sorry|here|can you|could you|would you|will you|"
                   r"i want you to|i need you to|i'd like you to|go ahead and|let's|for me|do me a favor and|(?:two|three|a (?:couple|few)(?: of)?) things|first(?: of all| off| up)?|second|secondly|third|finally|"
                   r"(?:number )?(?:one|two|three)(?= (?:open|close|go|pause|play|press|turn|find|switch|scroll|tell|read|start|stop|can you)\b)|go(?: and)?(?= (?:open|close|pause|play|press|click|turn|mute|scroll|search|read|type|write|delete|send)\b)) )*"
                   r"(?:press (?!release|conference|coverage|is|was)|tap (?!water|dance)|hit (?:the|that|on) (?!gym|road|sack|hay|wall|jackpot)|exit|open(?: up)? \w+|close|launch|play (?!devil|along|it cool)|pause|resume|skip|next (?:song|track|one)|mute|unmute|volume|minimize|maximize|"
                   r"turn (?:it|that|this|the|my|up|down|on|off)|set (?:a|an|the|my|it|volume)|(?:start|cancel|stop) (?:a|an|the|my) (?:timer|alarm|reminder)|"
                   r"wake me|remind me|remember (?!when|the time|how|what)|don't forget|forget (?:that|about|what) \w+|note (?:that|down)|(?:make|take) a note|"
                   r"write (?:that|this|it) down|search|google|look up|pull up|bring up|go (?:back )?to (?!sleep|bed|hell)|switch (?:to|back|over)|scroll|click|"
                   r"clear (?:it|that|this|the)|continue scrolling|(?:keep|start) (?:\w+ )?scrolling|type|post|tweet|send|message|text|reply|delete|add|dictate|refresh|reload|erase|drag|full ?screen|(?:move|put) (?:it|this|that|the|my)|make (?:it|this) full|"
                   r"draw|sketch|circle|underline|highlight|cross (?:out|off)|point (?:at|to)|mark (?!my)|label|solve|sign (?:this|that|it|here)|crop|resize|rotate|split|cut|"
                   r"trim|export|explain (?:this|that|what|how|it)|show (?:me|where)|teach me|walk me through|take me|jump to|skip (?!lunch|it if)|read (?:me|this|that|it|what)|"
                   r"translate|summari[sz]e|compare|find|look (?:for|at this)|grab|copy|paste|rename|zip|clean up|undo|put (?!simply|differently)|get rid|get (?:that|this|it) (?:\w+ ){0,3}(?:off|out|out of)|"
                   r"bring back|fill (?:this|that|it|out)|tell (?!me (?:about|a|more|something|how|why))\w+|ask (?!me|you|yourself)\w+|have (?!you|to|a|an|fun|been|we|i)\w+ (?:\w+ )?(?:do|fix|make|write|check|run|look|clean|test|build)|"
                   r"spawn|spin up|run (?!that by|it by|out|into)|push|publish|start (?!over)|stop (?!it|that|being|lying)|end (?:the )?(?:stream|recording)|kill|make (?:it|this|that|me|a|all) (?!sense|sick|happy|laugh|think|feel)|"
                   r"clip (?:that|it|this)|record (?:this|that|my|the|it|me)|(?:write|save|upload|answer) (?:me|a|an|back|this|that|it|him|her|the|my|\w+ \w+ \w+ across)|keep (?:it|this|that) (?!real|up bro)|"
                   r"don't (?:let|show)|what's (?:wrong with|eating|taking)|watch (?:this|what|my|the|for)|let me know|every (?:\d+ |morning|day|night|hour|minute|monday|tuesday|wednesday|thursday|friday|saturday|sunday)|"
                   r"from now on|when(?:ever)? .+ (?:tell|open|let|play|start|remind|stop) |if .+ (?:tell|open|let|play|start|remind) |(?:do|run) \w+(?: \w+)? (?:but|again)|"
                   r"bookmark|block|unfollow|follow (?!your|the money)\w+|repost|schedule|react|invite|hop in|join|cancel|unsubscribe|change (?:my|the|this|that|it)|fix (?:my (?!life)|this|that|it|the)|"
                   r"lock|clean|move|select|copy|throw|what(?:'d| did) (?:he|she|they|i miss)|what's (?:\w+ ){1,2}(?:working on|doing)|where(?:'d| did) (?:that|the|my)|give me (?!a (?:sec|second|minute|break))|"
                   r"go (?:find|do|through|get|check))\b")


# "Priya actually wants five of those", "the lamps should be four": said like news, meant as a change. Only with a number in it, because without one it may be just talk.
COUNT = r"(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|twenty|thirty|fifty|a dozen|half a dozen|another|an extra)"
CHANGE = re.compile(r"\b(?!(?:i|you|we|who|they|everyone|everybody|nobody|somebody|someone|people|one)\b)[\w']+ (?:(?:actually|really|now|just|also|only) )*(?:wants?|needs?|asked for|would like) (?:only |just )?" + COUNT + r"\b(?! (?:to|hours?|minutes?|days?|weeks?|months?|years?|sec)\b)"
                    r"|\b(?:should|is supposed to|are supposed to|was supposed to) (?:(?:actually|really|only|just) )*(?:be|say) (?:only |just )?" + COUNT + r"\b(?! (?:to|of (?:us|them|you)|hours?|minutes?|days?|weeks?|months?|years?)\b)")


def has_change(text):
    return any(CHANGE.search(" ".join(clean(part))) for part in re.split(r"[.!?;\u2014]+\s*", text))


def caught_up(said, got):
    """This PC's ears have the whole request, the other listener is still writing. Its words without the end of the request before this one,
    and whether they go as far as the request does. "three no wait make that" is not another way to hear "no wait make that 4"."""
    skip = next((k for k in range(1, 4) if len(said) > 1 and got[k:k + 2] == said[:2] and got[:2] != said[:2]), 0)
    got = got[skip:]
    behind = len(got) < len(said) and said[:len(got)] == got or len(got) > 1 and got[-2:] != said[-2:] and any(said[i:i + 2] == got[-2:] for i in range(len(said) - 2))
    return got, not behind


GOODBYE = re.compile(r"^(?:(?:okay|ok|alright|all right|cool|great|perfect|thank you|thanks|thank|you|terp ?pilot|terp|well|now|so|that's (?:it|all)(?: for (?:now|today))?|we're done|i'm done|please|just|and|you can|"
                     r"can you|you may|go ahead and|bye|goodbye) )*"
                     r"(?:turn (?:yourself|your self) off|turn off yourself|shut (?:yourself|your self) (?:off|down)|hang up|end (?:the|this) call|stop listening|go to sleep|sign off|"
                     r"(?:good ?bye|bye bye|bye|see you later|see you|talk to you later|good night)(?: terp ?pilot| terp)?)(?: (?:now|please|terp ?pilot|terp|thanks|thank you|bro|man))*$")


START = r"^(?:(?:okay|ok|alright|all right|hey|yo|bro|dude|man|actually|now|and|so|please|well|terp|terp ?pilot|terp|hang on|can you|could you|just|i need you to|i want you to|for now|oh|wait) )*"
# He wants it to work on without talking.
HUSH = re.compile(START + r"(?:(?:be|stay|keep) (?:quiet|silent)|(?:stop|quit|no more) talking|shut (?:up|the fuck up)|hush|quiet mode|silent mode|don't (?:talk|say anything)|mute yourself|talk less)\b(?! about)")
LOUD = re.compile(START + r"(?:(?:you can|start) (?:talk|speak|talking|speaking)(?: again)?|unmute yourself|talk to me(?: again)?|quiet mode off|(?:turn off|end|stop|leave) (?:quiet|silent) mode|you can unmute)\b")
# He turns to somebody else for a moment.
HOLD = re.compile(START + r"(?:(?:(?:hold on|hang on|give me)(?: (?:a|one|for a|for one|just a))? |(?:just )?(?:a|one) )(?:sec|second|minute|min|moment)|hold on|hang on|(?:stop|pause) listening(?: for)? (?:a|one) (?:sec|second|minute|min|moment|bit)|"
                  r"(?:i'll|i will|i'm gonna|let me)? ?be right back|brb)(?: (?:please|bro|man|dude|terp|(?:i|i'm|i've|let|somebody|somebody's|someone|someone's|my|the|there's|got|gotta|just|this|he|she|they|we)\b.*))?$")
BACK = re.compile(START + r"(?:i'm back|(?:i am|we're) back|back|keep going|go on|go ahead|continue|(?:where were we|you there)|i'm here)\b")
# Everything he says goes into the box under his cursor until he says he is done.
DICTATE = re.compile(START + r"(?:type (?:everything|what|whatever) i say|(?:start|take|begin) (?:a )?dictat\w+|dictation(?: mode)?|write down everything i say|let me dictate|i'm (?:gonna|going to) dictate)\b")
DONE = re.compile(r"^(?:(?:okay|ok|alright|and|now|yeah|terp|terp ?pilot|terp) )*(?:(?:i'm |we're |that's it |all )?done(?: (?:dictating|typing|with that))?|(?:stop|end|finish) (?:dictating|dictation|typing)|dictation off|that's (?:it|all))$")


def mode(text):
    """The way of listening he asks for with these words: hush, loud, hold, back, dictate, or nothing."""
    said = " ".join(clean(text))
    return next((name for name, rule in (("dictate", DICTATE), ("loud", LOUD), ("hush", HUSH), ("hold", HOLD), ("back", BACK)) if rule.match(said)), None)


SCRATCH = re.compile(r"^(?:(?:um|uh|no|wait|okay|oh|actually) )*(?:scratch|delete|erase|undo|remove|forget) (?:that|the last (?:one|bit|part|sentence|line)|that last (?:one|bit|part|sentence|line))$")
BREAKS = [(re.compile(r"[ ,.]*\bnew paragraph\b[,.]? *", re.I), "\n\n"), (re.compile(r"[ ,.]*\b(?:new|next) line\b[,.]? *", re.I), "\n")]


def dictated(text):
    """One spoken phrase as it should be written, or None for "scratch that"."""
    if SCRATCH.match(" ".join(clean(text))):
        return None
    text = re.sub(r"^(?:um+|uh+|uhm)[,.]? +", "", text.strip(), flags=re.I)
    text = re.sub(r",? \b(?:um+|uh+|uhm)\b,?", "", text, flags=re.I)
    for rule, mark in BREAKS:
        text = rule.sub(mark, text)
    return text


def is_goodbye(text):
    """He is done and wants the microphone closed. "Turn it off" is about something else."""
    return bool(GOODBYE.match(" ".join(clean(text))))


TRAILS = re.compile(r"(?:\.\.+|\u2026)\W*$|\b(?:for|some|a|an|the|to|and|or|like|uh|um|uhm)\W*$", re.I)


def trails(text):
    """"Can you search for some...": the rest is still to come."""
    return bool(TRAILS.search(text.strip()))


DRAWING = re.compile(r"(?<!do you )(?<!did you )(?<!\bi )(?<!the )(?<!a )\b(?:draw|sketch)\b(?! (?:a )?(?:conclusions?|attention|the line|the curtains?))|\b(?:make|create|give|do|show|build|put)\b(?: \w+){0,6} (?:diagram|flow ?chart|mind ?map|drawing|sketch)\b", re.I)


def wants_drawing(text):
    return bool(DRAWING.search(text))


def has_order(text):
    return any(ORDER.match(" ".join(clean(part))) for part in re.split(r"[.!?;\u2014]+\s*", text))


# A decision or a plan of his. The live voice likes to answer these itself, and not nearly as well as the thinker behind it.
ADVICE = re.compile(r"\b(?:(?:should|shall) (?:i|we)\b(?! (?:say|press|click|see|just say)\b)|(?:is|was|would|will) it (?:be )?(?:worth|better|smarter|smart|a good idea|a bad idea|a mistake)|(?:what|which)(?:'s| is| would be)? the (?:best|smartest|right|better) (?:way|move|option|strategy|approach|plan)|"
                    r"what would you (?:do|pick|choose|go with)|help me (?:decide|choose|plan|figure out|think through)|pros and cons|(?:am i|are we) better off|how (?:should|would you|do) (?:i|we)? ?(?:grow|price|market|launch|monetize|position|prioriti[sz]e|decide)|"
                    r"make (?:me )?a (?:plan|strategy) (?:for|to))\b", re.I)


def wants_advice(text):
    return bool(ADVICE.search(text)) and len(clean(text)) >= 6


# He is telling TerpPilot it did something wrong, or how it should have been done.
COMPLAINT = re.compile(r"\b(?:mistake|you (?:should|could) (?:have|ve|of)|you shouldn't|shouldn't have|wouldn't (?:do|have done|have) (?:it|that)|(?:that's|that was|this is|it's) (?:\w+ ){0,2}(?:annoying|wrong|not what i)|"
                       r"not what i (?:asked|said|meant|wanted)|don't (?:ever )?do that again|you (?:messed|screwed|fucked) (?:it |that )?up|"
                       r"skydive (?:would|wouldn't|does|doesn't|can)|didn't work)\b", re.I)


def is_complaint(text):
    return bool(COMPLAINT.search(" ".join(clean(text))))


REMARK = re.compile(r"\balready\b|^(?:there's|there is|there are|it's|it is|because|cause|since)\b")
QUESTION = re.compile(r"^(?:what|who|how|why|where|when|which|is|are|do|does|did|can|could|will|would|should|tell|read)\b")


def is_remark(text):
    """"There's already a tab open", said behind "go to Hacker News": nothing more to do."""
    said = " ".join(clean(text))
    return bool(REMARK.search(said)) and "?" not in text and not QUESTION.match(said) and not has_order(text) and len(said.split()) < 10


def only_complaint(text):
    """Nothing in it asks for anything: "That was wrong, you should have clicked Home" is about before, "that was wrong, go back" is not."""
    parts = [p for p in re.split(r"[.!?,;:\u2014]+", text) if p.strip()]
    return is_complaint(text) and not any(has_order(p) or p.strip().casefold().startswith("go ") for p in parts if not is_complaint(p))


def clean(text):
    return re.sub(r"[^a-z0-9' ]+", " ", text.casefold().replace("’", "'")).split()


def same_start(first, whole):
    """Is this the beginning of the same sentence? Two listeners write "eight seconds" and "8 seconds", or hear a name differently."""
    part = whole[:len(first) + 1]
    return max(difflib.SequenceMatcher(None, " ".join(first), " ".join(part[:n])).ratio() for n in range(max(1, len(part) - 2), len(part) + 1)) > .65


def tail(text, n):
    """The last n words as they were written. "Biscuit ." is one word and "number\u2014nothing" is two, which a plain split gets wrong."""
    parts = text.split()
    at = len(parts)
    while at and n > 0:
        at -= 1
        n -= len(clean(parts[at]))
    return " ".join(parts[at:])


def verdict(text):
    """True for a clear yes, False for a clear no, None for anything else."""
    said = [w for w in clean(text) if w not in FILLER]
    if not said or len(said) > 8:
        return None
    if AGAINST & set(said):
        return False
    for n in (3, 2, 1):
        if " ".join(said[:n]) in YES and set(said[n:]) <= AFTER_YES:
            return True
    return None


ASKS = re.compile(r"\b(?:should i|shall i|(?:do you |you )?want me to|can i|may i|okay to|ok to|good to|are you sure)\b")
OPEN = re.compile(r"\b(?:where|which|what|how|who|when)\b")


def puts(said, what):
    """Did the voice really ask whether to do this, or some question of its own? "Should I post it?" yes, "Where should I post it?" no."""
    label = set(clean(what.split(": ")[0].split(' "')[0])) - {"the", "in", "on", "to", "it", "a"}
    need = {w for w in clean(what) if len(w) > 2}
    last = ""
    for part in re.findall(r"[^.!?;\u2014]+[.!?;\u2014]?", said):
        words = " ".join(clean(part))
        named = set(words.split()) | (set(last.split()) if len(words.split()) < 4 else set())      # "Delete the mat order. Should I?"
        last = words
        if OPEN.search(ASKS.split(words)[0]) or " or " in words:
            continue
        if ASKS.search(words) and (label & named or re.search(r"\b(?:go ahead|do (?:it|that|this))\b", words)):
            return True
        if "?" in part and 2 * len(need & named) >= len(need) > 0:
            return True
    return False


def only_answer(text):
    """Nothing in it but an answer, or a leftover of one. "No, delete the lamp order instead" is an answer and a new request."""
    return set(clean(text)) <= FILLER | AGAINST | AFTER_YES


def instead(text):
    """Does this no go on with something else to do? "No, just open the folder" does; "no, don't open it" and "no, leave it" do not."""
    rest = re.sub(r"(?i)^\W*(?:(?:no|nope|nah|wait|actually)\b\W*)+", "", text)
    return not only_answer(text) and has_order(rest) and not re.match(r"(?i)(?:please |just )*(?:don'?t|do not|never|leave|cancel|forget|stop|skip)\b", rest)


def settles(text):
    """How many seconds of quiet mean that he is done. After half a sentence, or a sentence that only tells something, more is likely to come."""
    if re.search(r"(?i)\b(?:and|or|but|so|because|then|to|the|a|an|of|with|for|like|um|uh)\W*$", text):
        return 1.8
    if "?" in text or re.match(r"(?i)\W*i(?:'d like| want| need| would like)\b", text):
        return .7
    return 1.4 if re.match(r"(?i)\W*(?:(?:so|well|okay|ok|and|hey|um|also|but)\W+)*(?:i|i'm|i've|i'll|we|we're|we've|my|our|there's|there|it|it's|he|she|they|this|that|the|actually|basically)\b", text) else .7


def is_stop(text):
    return bool(STOP.match(" ".join(clean(text))))

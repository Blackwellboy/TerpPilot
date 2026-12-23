"""Short commands about what is on the screen, done at once and without a model.

"Go home" on X means the Home button in front of the user, not a new tab. The words are matched against the controls
that are visible right now. Anything longer, unclear or risky gives nothing here, and the brain takes it as before.
"""
import difflib
import re
from collections import namedtuple
from urllib.parse import quote_plus

import words

# kind: click (a row), tab (a row), page (back...), scroll, pc, app (a name), go (an address), far tab (window, tab), app on (a name, a screen),
#       move (a name or nothing, a screen), site (a tab or nothing, an address, or window and tab elsewhere), search (the search box, the words, an address), full, unfull,
#       close (a window), close tab (a tab), erase, item (a link among results), roll (which way, how fast: scrolls by itself until he says stop), pace (faster or slower)
Reflex = namedtuple("Reflex", "kind value name")

START = re.compile(r"^(?:(?:hey|hi|okay|ok|alright|all right|cool|perfect|nice|great|now|and|then|so|yo|please|terp ?pilot|terp|terp|terppilot|just|also|here|man|bro|dude|actually|uh|um|uhm|er|hmm|oh|well|"
                   r"thanks|thank you|gotcha|got it|sorry|my bad|like(?= (?:can|could|just|uh|um|go|open|close|click|play|search|scroll|refresh|reload|pause|start|keep|turn|show)\b)|"
                   r"no|yeah|yep|yes|can you|could you|would you|will you|i want you to|i need you to|i want to|let's|lets|go ahead and|try to|try and) )+")
END = re.compile(r"(?: (?:it's a (?:web ?)?site|the (?:web ?)?site|please|too|as well|for me|now|right now|real quick|quickly|thanks|thank you|bro|man|dude|terp ?pilot|terp|terp|terppilot|on (?:the|this|that) (?:page|screen|site|website)|"
                 r"(?:in|on) (?:the|my|that) (?:\w+ )?tab|(?:it's|its|that's|thats) (?:already )?open|there(?:'s| is) already (?:a|one) (?:tab )?open|there(?:'s| is) already a tab(?: open)?|(?:in|on|from|using|with) (?:google )?chrome|(?:in|on|from|using) (?:the|my) browser|on here|right there|over there|there|up there))+$")
NUMBERS = {w: n for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
                                      "seventeen eighteen nineteen".split())}
TENS = {w: 10 * n for n, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
SONG = r"(?: (?:it|this|that|the (?:music|song|video|track|stream|podcast|movie|show)|my music|music|(?:this|that) (?:song|video|stream)))?"
VERB = r"(?:open|go|close|click|play|search|scroll|switch|turn|pause|show|move|drag|put|bring|refresh|reload)"
AGAIN = re.compile(rf"({VERB})\b(?: (?!and\b|then\b|but\b)[\w']+){{0,3}}? (?=\1\b)")        # "go to the, um, go to the YouTube tab": he started over
ASKED = re.compile(r"^(?:(?!\b(?:and|then|but)\b).)*\b(?:can|could|would) you\b.*(?<!\band )(?<!\bthen )\b(?=(?:can|could|would) you\b)")
FIXED = [(re.compile(p), kind, value) for p, kind, value in (
    (r"(?:go |take me |navigate )?back(?: (?:a|one) page| to the (?:last|previous) page)?", "page", "back"),
    (r"(?:go |take me |navigate )?forward(?: (?:a|one) page)?", "page", "forward"),
    (r"(?:refresh|reload)(?: (?:it|this|that|the page|this page|the tab|this tab))?", "page", "reload"),
    (r"(?:scroll|keep scrolling|page|go)(?: down| further down)(?: (?:a (?:little|bit)(?: more)?|a little bit(?: more)?|some more|more|again|further))?|scroll", "scroll", "down"),
    (r"(?:scroll|page|go)(?: back)? up(?: (?:a (?:little|bit)(?: more)?|a little bit(?: more)?|some more|more|again|further))?", "scroll", "up"),
    (r"(?:scroll |go )?(?:all the way |back )?(?:up )?to the (?:very )?top(?: of (?:the|this) page)?", "scroll", "top"),
    (r"(?:scroll |go )?(?:all the way )?(?:down )?to the (?:very )?bottom(?: of (?:the|this) page)?", "scroll", "bottom"),
    (r"(?:next|skip)(?: (?:to the )?(?:next )?(?:song|track))|skip(?: this| this one| that)?", "pc", "next"),
    (r"(?:previous|last) (?:song|track)|go back a (?:song|track)", "pc", "previous"),
    (r"pause" + SONG, "pc", "pause"), (r"(?:resume|unpause)" + SONG, "pc", "play"),
    (r"mute(?: (?:it|this|that|the (?:sound|volume|pc|computer|video|stream|music)))?", "pc", "mute"), (r"unmute(?: (?:it|this|that|the (?:sound|volume|pc|computer|video|stream|music)))?", "pc", "unmute"),
    (r"(?:turn (?:it|that|this|(?:the |my )?(?:(?:pc|computer|system) )?(?:volume|music|sound|video)) up|turn up(?: the (?:volume|music|sound))|volume up|louder)(?: (?:a (?:little|bit)|a little bit|some more|more))?", "pc", "louder"),
    (r"(?:turn (?:it|that|this|(?:the |my )?(?:(?:pc|computer|system) )?(?:volume|music|sound|video)) down|turn down(?: the (?:volume|music|sound))|volume down|quieter)(?: (?:a (?:little|bit)|a little bit|some more|more))?", "pc", "quieter"),
    (r"(?:minimize|minimise)(?: (?:it|this|that|the window|this window))?", "pc", "minimize"),
    (r"(?:maximize|maximise|full ?size)(?: (?:it|this|that|the window|this window))?", "pc", "maximize"),
    (r"(?:erase|clear|delete|remove|scratch|undo)(?: all)?(?: of)? (?:it|that|this|the text|that text|what (?:you|i)(?: just)? (?:wrote|typed|said)|everything)", "erase", None),
    (r"(?:(?:make|put|get) (?:it|this|that|the video) (?:in |on |into |to )?|go )?full ?screen(?: (?:it|this|that|mode|the (?:video|window|stream)))?", "full", None),
    (r"(?:exit|leave|get out of|end|close)(?: the)? full ?screen(?: mode)?|un ?full ?screen(?: (?:it|this|that))?", "unfull", None),
    (r"close (?:this|that|the) tab", "pc", "close tab"),
    (r"(?:go to (?:the )?|switch to (?:the )?|the )?next tab", "next tab", 1), (r"(?:go to (?:the )?|switch to (?:the )?|the )?(?:previous|last) tab", "next tab", -1))]
WHOSE = r"(?:(?:whole |entire )?(?:pc|computer|system|windows|laptop|master)(?:'s|s)? )"
LEVEL = re.compile(rf"(?:(?:set|turn|put) )?(?:the |my )?{WHOSE}?(?:volume|sound) (?:up |down |back )?(?:to |at |but |too )?([a-z0-9 ]+?)(?: percent)?|"
                   r"turn (?:it|that|this|the (?:volume|sound|music|video|song|stream)) (?:up |down |back )?(?:to |at )([a-z0-9 ]+?)(?: percent)?")
ALL_SOUND = re.compile(r"\b(?:pc|computer|system|windows|laptop|master)\b")       # the PC's own volume, not that of the video in front
# "Can you continue scrolling, like continuously, until I say stop?"
ROLL = re.compile(r"^(?=(?:scroll|keep|continue|start|begin|auto ?scroll|slowly|automatically|continuously|go)\b)(?=.*\b(?:auto ?)?scroll(?:ing)?\b)"
                  r"(?=.*(?:\b(?:keep|continue|start|begin|auto|autoscroll|automatically|continuous|continuously|constantly|slowly|smoothly|non ?stop|forever)\b|\buntil (?:i|you hear)\b|\b(?:by itself|on (?:its|your) own)\b)).+$")
PACE = re.compile(r"(?:(?:go|scroll|make it(?: go)?|keep going) )?(?:a (?:little|bit|little bit) |much |way |even )?(faster|slower|quicker)(?: (?:a (?:little|bit)|a little bit))?|(speed|slow)(?: (?:it|this|that))? (?:up|down)(?: (?:a (?:little|bit)|a little bit))?|slow it down")
AIM = re.compile(r"(?:(click|press|tap|hit|push)(?: on)?|(?:go|take me|bring me|get me|get)(?: back)?(?: over)? (?:to|on)|(?:go)|open(?: up)?|show(?: me)?|switch(?: back| over)? to|check|pull up|bring up|select) "
                 r"(?:(?:the|my|that|this|a) )?(.+)")
SCREEN = r"(?:the |my |your )?(main|primary|first|other|second|next|left|right|left hand|right hand)(?: (?:screen|monitor|display)| one)"
OPEN_ON = re.compile(rf"(?:open(?: up)?|launch|start|show(?: me)?|pull up|bring up) (?:the |my )?(.+?) (?:up )?(?:on|to|onto|over on) {SCREEN}")
MOVE = re.compile(rf"(?:move|drag|put|bring|throw|slide|send|pull|get) (?:the |my )?(.+?)(?: window)?(?: back)?(?: over)? (?:to|on|onto) {SCREEN}")
OVER = re.compile(r"(?:move|drag|bring|slide|pull) (?:the |my )?(.+?)(?: window)? over(?: here)?")
IT = {"it", "this", "that", "this window", "that window", "window", "this one", "that one"}
CLOSE = re.compile(r"(?:close|quit|exit)(?: out of)? (?:the |my |this |that )?(.+?)(?: (?:app|window|program))?")
FIRSTS = {"first": 0, "1st": 0, "top": 0, "second": 1, "2nd": 1, "third": 2, "3rd": 2, "fourth": 3, "fifth": 4}
THING = r"one|video|result|post|tweet|link|stream|song|track|thread|clip|short"
PICK = re.compile(rf"(?:play|open(?: up)?|click(?: on)?|watch|select|pick|choose|put on|start|show me|go to) (?:the |that )?({'|'.join(FIRSTS)})(?: (?:{THING}))?|(?:the )?({'|'.join(FIRSTS)}) (?:{THING})")
# On these sites a result is a link of this form. Anywhere else, which one is "the first" is for the model to say.
ITEMS = [(re.compile(r"//(?:www\.|m\.)?youtube\.com"), re.compile(r"youtube\.com/(?:watch\?v=|shorts/)([\w-]{6,})")), (re.compile(r"//(?:x|twitter)\.com"), re.compile(r"/status/(\d+)$")),
         (re.compile(r"//(?:www\.)?reddit\.com"), re.compile(r"/comments/(\w+)"))]
ENGINES = {"youtube": "https://www.youtube.com/results?search_query=", "twitter": "https://x.com/search?q=", "x": "https://x.com/search?q=", "google": "https://www.google.com/search?q=",
           "reddit": "https://www.reddit.com/search/?q=", "github": "https://github.com/search?q=", "twitch": "https://www.twitch.tv/search?term=", "amazon": "https://www.amazon.com/s?k="}
WHERE = "|".join(ENGINES)
HUNT = re.compile(rf"(?:search|look)(?: up)?(?: (?:on )?({WHERE}))? for (.+?)(?: on ({WHERE}))?|search(?: up)? (?!for\b)(.+?)(?: on ({WHERE}))?|look up (.+?) on ({WHERE})|(google) (.+)")
ODD = re.compile(r"[+#@$%&/\\*=<>]")                # "C++" and "$SOL" do not survive being cut to plain words
HOMEPAGE = re.compile(r"(?:(?:go|take me|bring me|get me)(?: back)?(?: over)? to |open |show me )?(?:the |my )?(?:(?:home ?page|home|main page|front page) (?:of|on|for) (?:the )?([a-z ]+)|([a-z ]+?)(?:'s)? (?:home ?page|main page|front page))")
VERBS = re.compile(rf"^{VERB}\b")
DANGLING = {"should", "could", "would", "can", "will", "if", "and", "but", "or", "because", "when", "while", "we", "i", "you", "they", "he", "she", "was", "is", "are", "be", "not", "don't", "never", "think", "want", "maybe", "about", "than", "then", "so"}
CORRECTS = re.compile(r"^(?:(?:oh|uh|um|no|wait|okay|ok) )*(?:no|wait|actually|i mean|i meant|sorry|never ?mind|not that|instead|rather|don't)\b")
UNFINISHED = {"the", "a", "an", "my", "to", "on", "of", "in", "for", "at", "with", "this", "that", "new", "um", "uh", "like"}     # more is coming
JOINED = re.compile(r"\b(?:and|then|but)\b")
THINGS = {"file", "folder", "document", "picture", "photo", "image", "video", "screenshot", "recording", "pdf"}      # "open that file" means one of his, not the File menu; "click file" does mean the menu
KINDWORD = re.compile(r" (button|link|icon|page|section|option|menu|feed|timeline|screen)$")
SAME = [{"home", "homepage", "home page"}, {"messages", "dms", "direct messages", "my dms", "chat", "inbox"}, {"notifications", "notifs", "alerts"},
        {"settings", "preferences"}, {"profile", "account", "my profile"}, {"explore", "search and explore"}, {"subs", "subscriptions"}, {"lists", "list"}]
NOISE = {"unread", "new", "items", "item"}
COUNT = re.compile(r"\d+[kmb]?")
PRESSABLE = {"Button", "Hyperlink", "TabItem", "MenuItem", "RadioButton", "SplitButton", "ListItem"}
SITES = {"twitter": r"(?:/|on) X$", "x": r"(?:/|on) X$", "youtube": r"YouTube(?: Music)?$", "gmail": r"Gmail$", "reddit": r"(?:: r/|\breddit\b)", "github": r"\bGitHub\b",
         "discord": r"\bDiscord\b", "hacker news": r"Hacker News$", "chatgpt": r"\bChatGPT\b", "claude": r"\bClaude$", "twitch": r"\bTwitch$", "netflix": r"\bNetflix$", "spotify": r"\bSpotify\b"}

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
SITES |= {name: rf"(?i)\b{re.escape(name)}\b" for name in PLACES if name not in SITES}
SPELLED = re.compile(r"(?i)^\W*(?:(?:hey|terp|can you|could you|please|just|now|ok|okay)[ ,]+)*(?:open|go to|take me to|bring up|pull up)(?: up)? ((?:[a-z0-9-]+(?:\.| dot ))+(?:com|org|net|io|ai|gg|dev|app|fun|tv|xyz|co|so|us|uk|edu|gov))(?: (?:for me|please))*\W*$")


def spelled(text):
    """"Go to tradingview dot com": the address itself, or nothing."""
    m = SPELLED.match(text.strip())
    return m and "https://" + re.sub(r" dot ", ".", m[1], flags=re.I).lower() + "/"


def number(text):
    parts = text.split()
    if len(parts) == 1 and parts[0].isdigit():
        n = int(parts[0])
    elif text in ("max", "full", "a hundred", "one hundred", "hundred"):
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


SPAN = r"(?:[\w.]+(?: [\w.]+)? and a half (?:hours?|minutes?|mins?)|(?:half an|an?|[\d.]+|\w+(?: \w+)?) (?:hours?|minutes?|mins?|seconds?|secs?)(?: and a half)?)"
SPANS = rf"({SPAN}(?:(?: and)? {SPAN}){{0,2}})"
CLOCK = [re.compile(x) for x in (
    rf"(?:(?:set|start|make|put on|give me|add|create) )?(?:me )?(?:(?:an?|another|the|my) )?(?:(?P<b>[a-z]+(?: [a-z]+)?) )?timer (?:for|of|to) {SPANS}(?: (?:for|called|named|labeled) (?:the |my |an? )?(?P<a>.+))?",
    rf"(?:(?:set|start|make|put on|give me|add|create) )?(?:me )?(?:(?:an?|another) )?{SPANS} timer(?: (?:for|called|named|labeled) (?:the |my |an? )?(?P<a>.+))?",
    rf"remind me in {SPANS} (?:to |about |that )(?P<a>.+)", rf"remind me (?:to |about )(?P<a>.+) in {SPANS}")]


def clock(said):
    """"Set a ten minute timer for the pasta": how many seconds, and what for. Nothing unless every word of it is understood."""
    said = re.sub(r"(?<=\w)-(?=(?:hour|minute|min|second|sec))", " ", said)
    m = next((m for m in (rule.fullmatch(said) for rule in CLOCK) if m), None)
    if not m:
        return None
    total, span = 0.0, next(g for g in m.groups() if g and re.fullmatch(SPANS, g))
    for x in re.finditer(SPAN, span):
        words_, more = x[0].replace(" and a half", ""), .5 if " and a half" in x[0] else 0
        amount, unit = words_.rsplit(" ", 1)
        amount = re.sub(r"^and ", "", amount)
        n = .5 if amount == "half an" else 1 if amount in ("a", "an") else float(amount) if re.fullmatch(r"\d+(?:\.\d+)?", amount) else number(amount)
        if n is None:
            return None
        total += (n + more) * dict(h=3600, m=60, s=1)[unit[0]]
    label = (m.groupdict().get("a") or m.groupdict().get("b") or "").strip()
    if not 1 <= total <= 86400 or JOINED.search(label) or re.search(rf"\b(?:timer|{SPAN})\b", label):
        return None                             # two of them, or something else as well: that is for the brain
    if label and said.startswith("remind me") and " to " + label in said:
        label = "to " + label                   # it rings with "Time to call mom"
    return round(total), label


def lasting(seconds):
    """90 is "1 minute 30 seconds"."""
    out = [f"{n} {one}{'s' * (n != 1)}" for n, one in ((seconds // 3600, "hour"), (seconds % 3600 // 60, "minute"), (seconds % 60, "second")) if n]
    return " ".join(out)


def plain(text):
    """The command without the politeness around it, and without a false start."""
    text = re.sub(r"\bvolume (?:but|too|two) (?=\w)", "volume to ", " ".join(words.clean(text)))        # how "volume to 30" is often misheard
    text = START.sub("", ASKED.sub("", text) + " ").strip()
    while AGAIN.match(text):
        text = text[AGAIN.match(text).end():]
    return END.sub("", text).strip()


THEN = re.compile(r"[\s,.;]*\b(?:and then|and|then)\b,?\s+(?=(?:(?:can|could) you |please |also |just |go ahead and |maybe )*"
                  r"(tell|open|go|click|play|search|scroll|refresh|reload|pause|read|write|close|show|find|type|press|turn|what|give|like|check|look|summarize|explain|mute|skip|"
                  r"drag|move|switch|let me know|see|describe|full ?screen|maximize|minimize|put|make|set|start|post|send|reply|delete|buy|follow)\b)", re.I)
AFTER_SEARCH = {"tell", "open", "click", "play", "read", "scroll", "what", "summarize", "explain", "give"}


def parts(text):
    """"Open Hacker News and tell me the top story" is two requests, "search for salt and pepper" is one."""
    said = [p for p in re.split(r"(?<=[.!?\u2026])\s+", text.strip()) if words.clean(p)]
    if len(said) > 1 and all(words.has_order(p) or shaped(p) for p in said) and not any(CORRECTS.match(" ".join(words.clean(p))) for p in said[1:]):
        return [p for s in said for p in parts(s)]          # "Open Discord. Click general." is two as well
    out, at, hunting = [], 0, bool(HUNT.match(plain(text)))
    for m in THEN.finditer(text):
        if m.start() > at and not (hunting and not out and m[1].casefold() not in AFTER_SEARCH):
            out.append(text[at:m.start()])
            at, hunting = m.end(), bool(HUNT.match(plain(text[m.end():])))
    return [p for p in out + [text[at:]] if plain(p)]


def gist(text):
    """The request itself, for the commands here: "Gotcha. We're going to fix that. Can you open Hacker News?" asks for one thing.
    What is left out is chatter in front, a request he broke off and began again, and one he then said again with more in it.
    The brain still gets every word, because for it "My mom turns 60 tomorrow" may matter."""
    text = re.sub(r"\s+([.,!?])\s*(?=\w)", r"\1 ", text)          # the voice service writes "right, cool .Um, go back"
    text = re.sub(r"^.*\b[\w']+(?:-|\u2014|\u2013)(?=[\s,.]+(?:(?:uh|um|no|just|can you|like)[\s,]+)*(?:open|go|click|play|search|scroll|pause|close|show)\b)[\s,.]*", "", text, flags=re.I)      # "go to the general chan- uh, just click Robin"
    said = [p for p in re.split(r"(?<=[.!?\u2026])\s+", text.strip()) if words.clean(p)]
    while len(said) > 1:
        first, rest = said[0], " ".join(said[1:])
        core = plain(first).split()
        if not any(words.has_order(p) or shaped(p) for p in said[1:]) or CORRECTS.match(" ".join(words.clean(said[1]))) and words.has_order(first):
            break
        broken = bool(core) and core[-1] in UNFINISHED and bool(VERBS.match(" ".join(core))) and not HUNT.match(" ".join(core))
        chatter = (not words.has_order(first) and not shaped(first) and "?" not in first and not (core and core[-1] in DANGLING | UNFINISHED - {"this", "that", "new", "like"})
                   or bool(re.match(r"oh my\b", " ".join(words.clean(first)))) and len(core) < 3)
        if not (broken or chatter or len(core) > 2 and len(words.clean(rest)) > len(core) and not words.heard_better(rest, first)):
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


def lead(row):
    """The name itself, where a control says more than that: "Robin (direct message), Offline"."""
    return next((" ".join(words.clean(p)) for p in re.split(r"\s*[(,]\s*", row.get("label") or "") if set(words.clean(p)) - NOISE and not COUNT.fullmatch(p.strip())), "")


def alike(want, name):
    """The same name in another spelling, "Robin" and "Robin". Not "follow" and "unfollow", "subscribe" and "subscribed", "on" and "off"."""
    a, b = want.split(), name.split()
    return len(a) == len(b) and all(x == y or min(len(x), len(y)) > 4 and x[0] == y[0] and not x.startswith(y) and not y.startswith(x)
                                    and difflib.SequenceMatcher(None, x, y).ratio() >= .84 for x, y in zip(a, b))


def label(row):
    """"Notifications (3 unread)" is the Notifications button, "Pull requests 1k+" the pull requests one. "new" on its own is a name."""
    said = words.clean(UNREAD.sub(" ", row.get("label") or ""))
    left = [w for w in said if not COUNT.fullmatch(w)]
    return " ".join([w for w in left if w not in NOISE] or left if len(left) < len(said) else left)


def on_page(want, rows, going=False):
    """The one visible control with that name. Two different ones are the brain's business, unless he wants to go there and only one
    of them is a link (YouTube has a Shorts page and a Shorts filter)."""
    wanted = names(want)
    able = [r for r in rows if r["role"] in PRESSABLE and r.get("web", True) and r.get("enabled") is not False]
    hits = [r for r in able if label(r) in wanted] or [r for r in able if lead(r) == want] or [r for r in able if alike(want, label(r)) or alike(want, lead(r))]
    exact = [r for r in hits if " ".join(words.clean(r["label"])) == want] or [r for r in hits if label(r) == want] or hits
    links = [r for r in exact if r["role"] == "Hyperlink"]
    exact = links if going and links else exact
    places = {(r.get("value") or r["id"]) if r["role"] == "Hyperlink" else r["id"] for r in exact}
    return exact[0] if exact and len(places) == 1 else None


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


def box_of(rows):
    """The page's one search box, if it has exactly one."""
    hits = [r for r in rows if r["role"] in ("Edit", "ComboBox") and r.get("web", True) and r.get("enabled") is not False and re.search(r"\bsearch\b", f"{r['label']} {r.get('hint') or ''}", re.I)]
    return hits[0] if len(hits) == 1 else None


def bare(title):
    """A tab's title without the number of unread things in front of it, which changes by itself."""
    return re.sub(r"^\(\d+\+?\) ", "", title)


def tab_for(want, tabs, recent={}):
    """The one open tab of that site, or whose title starts or ends with those words. With several of a known site, the one he looked at last."""
    rule = SITES.get(want)
    fits = (lambda t: re.search(rule, t["label"])) if rule else (lambda t: len(want) > 2 and re.search(rf"^{re.escape(want)}\b|\b{re.escape(want)}$", " ".join(words.clean(t["label"]))))
    address = lambda t: " " not in t["label"] and "." in t["label"] and re.search(rf"\b{re.escape(want.replace(' ', ''))}\b", t["label"].casefold())   # still loading
    hits = [t for t in tabs if fits(t) or address(t)]
    showing = [t for t in hits if t["selected"]]
    if rule and len(hits) > 1 and not showing:
        return max(hits, key=lambda t: recent.get(bare(t["label"]), 0))
    return showing[0] if showing else hits[0] if len(hits) == 1 else None


def anywhere(text):
    """Sound, playing, scrolling and full screen itself: none of these needs the tabs, so a full screen video can stay as it is."""
    said = plain(text)
    return any(rule.fullmatch(said) and kind in ("pc", "full", "unfull", "scroll") and value != "close tab" for rule, kind, value in FIXED) or bool(LEVEL.fullmatch(said) or PACE.fullmatch(said))


def aims(text):
    """Is this a request to press or go to one named thing? Then it is worth waiting for a page that is still coming up."""
    said = plain(text)
    return bool(said) and len(said.split()) <= 9 and not JOINED.search(said) and bool(AIM.fullmatch(said))


EXTRA = []              # what the add-ons know for certain, asked the same way


def shaped(text):
    """Do these words look like a finished short command? Then it can be tried before the voice has passed it on."""
    said = plain(text)
    if said and (spelled(text) or any(ask(text) for ask in EXTRA)):
        return True
    if len(parts(text)) > 1:
        return False
    if rolls(said) or PACE.fullmatch(said) or said and said.split()[-1] in ("that", "this") and any(rule.fullmatch(said) for rule, *_ in FIXED):
        return True                                 # "clear that" is finished, "open that" is not
    if any(rule.fullmatch(said) for rule in (OPEN_ON, MOVE, OVER)) and len(said.split()) < 10 and not JOINED.search(said):
        return True
    if not said or len(said.split()) > 6 or JOINED.search(said) or said.split()[-1] in UNFINISHED or HUNT.fullmatch(said):
        return False                                # what to search for has no clear end, so that waits for a longer pause
    if any(rule.fullmatch(said) for rule, *_ in FIXED) or PICK.fullmatch(said) or CLOSE.fullmatch(said) or HOMEPAGE.fullmatch(said) and home_of(said):
        return True
    level = LEVEL.fullmatch(said)
    return bool(AIM.fullmatch(said)) or bool(level) and number(next(g for g in level.groups() if g)) is not None


def rolls(said):
    """Does he want the page to keep moving by itself? Not when he only talks about it, or wants something else done meanwhile."""
    return bool(ROLL.match(said)) and len(said.split()) <= 18 and said.split()[-1] not in UNFINISHED and not re.search(r"\b(?:and|then|but|find|see|look|tell|don't)\b", said)


def home_of(said):
    """"The homepage of Twitter": which site is that?"""
    m = HOMEPAGE.fullmatch(said)
    name = m and (m[1] or m[2]).strip()
    return name if name in HOMES else None


def far_from(site, page, desktop):
    """That site's tab in another browser window, or nothing."""
    far = desktop.elsewhere(lambda found: tab_for(site, found, getattr(desktop, "seen", {})), page and page.at["window_id"]) if desktop and site in SITES else None
    return far and (far[0], far[1]["id"])


def hunt(text, page, look, tabs, recent, desktop):
    """Search where he is, in the page's own box, or on the site he named."""
    said = re.sub(r"^search (?:bar|box|field)(?= for )", "search", plain(text))                 # "search in the search bar for ...", of which plain() leaves this
    said = re.sub(r"(?<=\w) (?:in|on|into) (?:the |that |this )?search (?:bar|box|field)$", "", said)
    m = HUNT.fullmatch(said)
    if not m or ODD.search(text) or len(parts(text)) > 1:
        return None
    what, site = next(g for g in (m[2], m[4], m[6], m[9]) if g), next((g for g in (m[1], m[3], m[5], m[7], m[8]) if g), None)
    if words.QUESTION.match(what) or len(what.split()) > 12 or what in IT or words.trails(what) or words.trails(text):
        return None                                 # he wants an answer, not a page of results
    showing = next((t for t in tabs if t["selected"]), None)
    here = showing and next((s for s in ENGINES if s in SITES and re.search(SITES[s], showing["label"])), None)
    address = ENGINES[site or here] + quote_plus(what) if site or here else None
    tab = tab_for(site, tabs, recent) if site and site in SITES else None
    if site and not (tab and tab["selected"]):
        return Reflex("site", (tab, address, None if tab else far_from(site, page, desktop)), f"{site} results for {what}")
    box = box_of(look()) if tabs else None
    return Reflex("search", (box, what, address), f"results for {what}") if box or address else None


def find(text, page, look=None, desktop=None):
    """What to do for these words in this window, or nothing. look() reads the window and gives what is visible; it is only called
    when the words are about something in it, because the tabs alone are ten times faster to read. desktop knows the
    installed apps and the tabs of other browser windows."""
    said = plain(text)
    look, tabs, web = look or (lambda: getattr(page, "body", [])), getattr(page, "tabs", ()), hasattr(page, "tap")
    recent = getattr(desktop, "seen", {})
    if desktop and spelled(text):
        return Reflex("go", spelled(text), spelled(text)[8:-1])
    if HUNT.fullmatch(said):
        return hunt(text, page, look, tabs, recent, desktop)
    moving = web and bool(getattr(desktop, "rolling", lambda: False)())
    if web and rolls(said):
        way = "up" if re.search(r"\bup\b", said) else "down"
        return Reflex("roll", (way, "slower" if "slow" in said else "faster" if re.search(r"\b(?:fast|quick)", said) else None), "until you say stop")
    timer = clock(said)
    if timer:
        label = timer[1] and (re.search(r"\W+".join(map(re.escape, timer[1].split())), text, re.I) or [timer[1]])[0]        # "call Sam", as he wrote it
        return Reflex("timer", {"seconds": timer[0], **({"for": label} if label else {})}, lasting(timer[0]) + (f", {'' if label.startswith('to ') else 'for '}{label}" if label else ""))
    if not said or len(said.split()) > 9 or JOINED.search(said):
        return None
    m = PACE.fullmatch(said)
    if m:
        return Reflex("pace", "slower" if "slow" in said else "faster", "slower" if "slow" in said else "faster") if moving else None
    for rule, kind, value in FIXED:
        if rule.fullmatch(said):
            if kind == "next tab":
                at = next((i for i, t in enumerate(tabs) if t["selected"]), None)
                return Reflex("tab", tabs[(at + value) % len(tabs)], tabs[(at + value) % len(tabs)]["label"]) if at is not None and len(tabs) > 1 else None
            if kind in ("full", "unfull", "erase") and page is None or kind == "scroll" and not web or value in ("back", "forward", "reload", "close tab") and not tabs:
                return None
            if kind == "scroll" and moving and value in ("up", "down"):
                return Reflex("roll", (value, None), "until you say stop")
            if kind == "pc" and value in ("louder", "quieter", "mute", "unmute") and ALL_SOUND.search(said):
                return Reflex("pc", dict(act=value, of="pc"), value)
            return Reflex(kind, value, value or dict(full="full screen", unfull="normal size").get(kind, kind))
    level = LEVEL.fullmatch(said)
    n = number(next(g for g in level.groups() if g)) if level else None
    if n is not None:
        return Reflex("pc", dict(dict(act="volume", to=n), **(dict(of="pc") if ALL_SOUND.search(said) else {})), f"volume {n}")
    m = OPEN_ON.fullmatch(said)
    if m:
        return Reflex("app on", (m[1], m[2]), f"{m[1]} on the {m[2]} screen") if desktop and (m[1] not in HOMES or m[1] in PLACES) and desktop.has(m[1]) else None
    m = MOVE.fullmatch(said) or OVER.fullmatch(said)
    if m:
        name, where = m[1] if m[1] not in IT else None, m[2] if m.re is MOVE else "over"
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
        if m[1].endswith(" tab"):
            t = tab_for(m[1].removesuffix(" tab"), tabs, recent)
            return Reflex("close tab", t, t["label"]) if t and len(tabs) > 1 else None
        x = desktop.running(m[1]) if desktop and m[1] not in IT else None
        return Reflex("close", x, m[1]) if x else None        # browsers, with all their tabs, are not among these
    aim = AIM.fullmatch(said)
    if not aim:                                     # just "notifications", or "no, the home button"
        alone = KINDWORD.sub("", re.sub(r"^(?:the|my) ", "", said))
        r = on_page(alone, look()) if len(alone.split()) <= 2 else None
        return Reflex("click", r, r["label"]) if r else None
    want, press, tab = aim[2].removesuffix(" tab"), bool(aim[1]), aim[2].endswith(" tab")
    name = re.sub(r" (?:app|website|site)$", "", want)
    if not press and want in THINGS:
        return None
    if not press:
        named = name in SITES or tab
        t = tab_for(name, tabs, recent) if named else None
        if t:
            return Reflex("tab", t, t["label"])
        far = desktop.elsewhere(lambda found: tab_for(name, found, recent), page and page.at["window_id"]) if named and desktop else None
        if far:                                     # already open in another window: never open it twice
            return Reflex("far tab", (far[0], far[1]["id"]), far[1]["label"])
        if desktop and not tab and not any(name in group for group in SAME) and desktop.has(name):
            return Reflex("app", name, name)
        if desktop and not tab and name in HOMES:
            return Reflex("go", HOMES[name], name)
        if name in SITES:
            return None
    rows = look()                                   # also a tab drawn by the page itself, such as "For you"
    r = on_page(want, rows, not press) or on_page(KINDWORD.sub("", want), rows, not press)
    if r:
        return Reflex("click", r, r["label"])
    t = None if press else tab_for(KINDWORD.sub("", want), tabs)
    return Reflex("tab", t, t["label"]) if t else None

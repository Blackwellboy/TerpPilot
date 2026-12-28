"""His own names for things, and the apps he prefers: "when I say the studio I mean OBS", "my browser is Brave", and "no, I meant OBS" after "open the studio".

Nothing is kept here. Both are read out of his notes (memory.md) and his corrections (memory/learned.json) each time, so what shows, changes or erases a note does the same to what it says here.
A note that is not certain says nothing: two apps in it, a condition, somebody else's habit, a joke, a question. Then the brain has the note itself, as before.

With it, "bring up my browser" is understood without a model. That is only for opening, showing, switching to, moving and closing an app, never for typing, sending, calling or anything else that somebody could feel.
What the plain words mean already goes first: a control, a tab or a window on the screen, or an app of just that name. And a name put in for his is not his own word: an app that lets others in is still asked about, see hit().
"""
import json
import re
from functools import lru_cache

import envelope
import reflex
import words

# Which app is which kind. With these "I prefer Firefox" says enough, and "the board is Trello" is a name while "the board is great" is not. Any other app needs a clearer note.
APPS = dict(
    browser="chrome, google chrome, firefox, mozilla firefox, edge, microsoft edge, brave, opera, opera gx, vivaldi, arc, safari, zen, librewolf, tor browser, duckduckgo, chromium, waterfox, floorp",
    music="spotify, tidal, deezer, apple music, youtube music, amazon music, soundcloud, winamp, foobar2000, qobuz, itunes, pandora, bandcamp, musicbee, aimp",
    mail="gmail, outlook, thunderbird, proton mail, protonmail, superhuman, yahoo mail, spark, mailbird, em client, fastmail, hotmail, betterbird",
    notes="notion, obsidian, onenote, evernote, google keep, logseq, joplin, sticky notes, simplenote, standard notes, notepad",
    editor="vs code, vscode, visual studio code, visual studio, cursor, zed, sublime, sublime text, neovim, vim, emacs, pycharm, notepad plus plus, windsurf, intellij, intellij idea, webstorm, rider, clion, phpstorm, android studio",
    calendar="google calendar, outlook calendar, notion calendar, proton calendar, fantastical",
    chat="discord, slack, teams, microsoft teams, whatsapp, telegram, signal, messenger, skype, wechat, viber, mattermost, zulip",
    terminal="windows terminal, powershell, git bash, warp, wezterm, alacritty, command prompt, hyper, tabby, cmder",
    video="vlc, vlc media player, mpv, netflix, plex, potplayer, kodi, jellyfin, windows media player, prime video",
    files="file explorer, explorer, windows explorer, total commander, directory opus, double commander, onedrive, google drive, dropbox")
KIND = {app: kind for kind, apps in APPS.items() for app in apps.split(", ")}
OTHERS = ("trello, linear, miro, jira, asana, todoist, photoshop, premiere, lightroom, davinci resolve, blender, krita, gimp, figma, canva, inkscape, obs, obs studio, audacity, ableton, fl studio, steam, epic games, minecraft, roblox, unity, godot, "
          "excel, word, powerpoint, libreoffice, libreoffice writer, quickbooks, shopify, bitwarden, keepass, zoom, calculator, paint, task manager, chatgpt, claude, codex, wikipedia, instagram, tiktok, facebook, linkedin").split(", ")
KNOWN = set(KIND) | set(OTHERS) | set(reflex.HOMES) | set(reflex.SITES)

# What he calls each kind. APP: the program itself, whatever stands before it. HIS: only as "my mail", because "the mail" is one letter and "the chat" a part of the page. TASK: only in a note, "I use Cursor for coding".
APP = dict(
    browser="browser, web browser, internet browser, internet", music="music app, music player", mail="mail app, mail client, mail program, email app, email client, email program", notes="notes app, note app, note taking app",
    editor="editor, text editor, code editor, ide", calendar="calendar, calendar app", chat="chat app, chat program, messaging app", terminal="terminal, terminal app, console, command line",
    video="video player, media player, movie player, video app", files="file manager, file browser")
HIS = dict(music="music, tunes, songs", mail="mail, mails, email, emails, inbox", notes="notes", chat="chat, chats, messages, messenger", files="files")
TASK = dict(
    browser="browsing, web browsing, web, surfing, browsing web, everything on web, links", music="playlists, listening to music", mail="mailing, email accounts, mail accounts", notes="note taking, taking notes, note", editor="code, coding, programming, text editing, writing code",
    calendar="appointments, schedule, meetings", chat="chatting, messaging, texting", video="videos, movies, films, video, video files, watching videos, watching movies, watching films", files="file management, managing files", terminal="shell")
table = lambda *of: {x: kind for d in of for kind, said in d.items() for x in said.split(", ")}
FOLDERS = {"downloads", "documents", "desktop", "pictures", "videos"}       # those of Windows: one correction does not take the word away from them
APP, HIS, KINDS, ALL = table(APP), table(HIS), table(APP, HIS), table(APP, HIS, TASK)

# None of these is in the name of an app, however it was put: a place, a time, a choice, something about how it is.
NOT_APP = set("a an and or but both either nor not no never none nothing wait actually sorry like this that these those it its he she they him her them you me i i'm we us my your his their our one ones other another same thing things stuff something anything everything "
              "at in on by for from with without into to of over under about than as if when while because so too also only just again once now then today tonight tomorrow yesterday week weekend month minutes minute hours hour times time moment later soon percent "
              "is are was were be been has have had can could should would will may might must do does did open close press push play pause turn click start stop send call go "
              "slow slower fast broken full empty down closed gone late great good bad best better worse worst fine okay ok nice terrible annoying old weird crashing here there anymore longer sometimes maybe".split()) - {"word"}
# Nobody's name for an app: what points at the screen, every app's own parts, and people, who get no app put in for them.
NOT_NAME = NOT_APP - {"one", "now", "good", "best", "old", "full", "down", "home", "thing", "week", "time", "times", "play", "start", "stop"} | set(
    "settings setting page tab window screen button menu file folder link video image picture first second third last next previous new problem issue question answer reason point idea meeting job name password "
    "favourite favorite main app boss chief manager wife husband sister brother mom mum mother dad father son daughter friend girlfriend boyfriend partner roommate colleague teacher doctor lawyer captain baby cat dog".split())
VERBS = r"open|launch|start|go to|switch to|bring up|pull up|show(?: me)?|check"

ADV = r"(?:(?:always|usually|mostly|normally|generally|mainly|typically|just|actually|still|only|really|now|basically|pretty much|do|all) )*"
MAIN = r"(?:(?:own|main|default|usual|normal|regular|primary|preferred|everyday|daily|go[- ]to|favou?rite|only) )*"
LEAD = re.compile(r"(?i)^(?:(?:so|um+|uh+|yeah|yes|yep|okay|ok|hey|terp ?pilot|terp|no|well|and|also|basically|please|actually|(?:note|keep in mind|don't forget|remember|make a note)(?: that)?|from now on|for me|by the way|btw)\b[\s,:.]+)+")
TAIL = re.compile(r"(?i)(?:[\s,.!]+(?:okay|ok|please|got it|by the way|for me|around here|from now on|when i say (?:it|that)|haha|always|now|these days))+[\s,.!]*$|[\s,.!;]+$")
NOW = re.compile(r"(?i)\b(?:from now on|now|actually|instead|these days)\b")
UNLIKE = re.compile(r"(?i)(?:,? (?:and |but )?not| instead of| rather than| over) (?!only\b)[^,.]+$")      # "Outlook, not Gmail", "Firefox over Chrome": what he does not want goes
DROPPED = re.compile(r"(?i)^i (?:don't|do not|no longer) (?:use|like) [^,.]+?(?: any ?more)?[,.] (?:and |but )?(?:now )?(?=i\b)")
NOTES = [(re.compile("(?i)" + rule), how) for rule, how in (
    # his names. known: only with an app that is known here, because the same words are said about anything
    (r"(?:whenever|when|if|every time|each time) i(?: say|'m saying| talk about| mention| ask for| tell you to) (?P<own>.+?)[,.]? (?:then )?(?:i(?: always| really)? (?:mean|want)|i'm (?:talking about|after)|it means|that means|that's|it's) (?P<app>.+)", "name"),
    (r"(?:by|with) (?P<own>.+?),? i(?: always| really)? mean (?P<app>.+)", "name"),
    (r"i mean (?P<app>.+?) (?:when|whenever|if) i say (?P<own>.+)", "name"),
    (r"i say (?P<own>.+?),? (?:but|when|and) i mean (?P<app>.+)", "name"),
    (r"what i mean by (?P<own>.+?) is (?P<app>.+)", "name"),
    (r"(?P<own>.+?) is (?:what|how) (?:i|we) call (?P<app>.+)", "name"),
    (r"(?P<own>.+?) is (?:my|our) (?:own )?(?:nick ?name|name|word|term) for (?P<app>.+)", "name"),
    (r"(?:my|our) (?:own )?(?:nick ?name|name|word|term) for (?P<app>.+?) is (?P<own>.+)", "name"),
    (r"(?:i|we)(?: always| usually| like to)? call (?P<app>.+?) (?P<own>(?:the|my|our) .+)", "name"),
    (r"i (?:refer to|think of) (?P<app>.+?) as (?P<own>.+)", "name"),
    (r"i (?:nick)?named (?P<app>.+?) (?P<own>the .+)", "name"),
    (r"(?:let'?s )?call (?P<app>.+?) (?:just )?(?P<own>(?:the |my )?\S+(?: \S+)?)", "known"),
    (r"(?:in my house )?(?P<app>.+?) is called (?P<own>the .+)", "known"),
    (r"(?P<own>.+?) (?:means|refers to|stands for|equals|is short for) (?P<app>.+)", "known"),
    # his apps. {kind} is looked up in what is above
    (rf"(?:all )?(?:of )?(?:my|the) {MAIN}(?P<kind>.+?)(?: of choice)? (?:is|are) (?:still |now )*(?:in |on |with )?(?P<app>.+)", "is"),
    (rf"(?P<app>.+?) is (?:still |now )*my {MAIN}(?P<kind>.+?)(?: of choice)?", "is"),
    (rf"i(?:'m| am)? {ADV}(?:use|using|prefer|like|love|like to use|want|on|want you to use|switched to|moved to) (?P<app>.+?) (?:for|as) (?P<kind>.+)", "for"),
    (r"(?:always )?(?:use|open|prefer) (?P<app>.+?) (?:for|as) (?P<kind>.+)", "for"),
    (rf"(?:for|as) (?P<kind>.+?),? (?:i {ADV})?(?:always )?(?:use|prefer|like|want) (?P<app>.+)", "for"),
    (rf"i {ADV}(?:keep|take|write|do|read|check|watch|listen to|play|put|have|make|manage|handle) (?P<kind>.+?) (?:in|on|with|using|through) (?P<app>.+)", "for"),
    (r"(?:always )?(?:keep|take|write|do|read|watch|play|put|open) (?P<kind>.+?) (?:in|on|with|using) (?P<app>.+)", "for"),
    (rf"i {ADV}(?P<does>browse|code|program|chat)(?: the web)? (?:in|on|with|using) (?P<app>.+)", "for"),
    (r"i(?:'ve| have)? (?:switched|moved|changed|went) (?P<kind>.+?) (?:over )?(?:from .+? )?to (?P<app>.+)", "for"),
    (r"i(?:'ve| have)? (?:switched|moved|changed|went) from .+? to (?P<app>.+?) for (?P<kind>.+)", "for"),
    (r"(?:when|whenever|if) i (?:say|ask for|want) (?P<kind>.+?),? (?:then )?(?:always )?use (?P<app>.+)", "for"),
    # and only the app: which kind that is has to be known
    (r"i(?:'ve| have)? (?:switched|moved|changed|went) (?:from .+? )?(?:over )?to (?P<app>.+?)(?:, (?:and )?it's my .+)?", "bare"),
    (rf"i {ADV}(?:use|prefer) (?P<app>.+)", "bare"),
    (r"always use (?P<app>.+)", "bare"), (r"i(?:'d)? (?:like|rather use) (?P<app>.+?) (?:(?:better|more) )?than .+", "bare"),
    (r"(?P<own>(?:the )?[\w' ]+?)(?: is|'s|,? that's) (?P<app>.+)", "known"))]
ASKS = re.compile(r"(?i)\?|^(?:what(?! i mean by)|which|who|how|why|where|do|does|did|is|are|should|shall|can i|could i|maybe|perhaps|what if|never ?mind|forget)\b")
AGAINST = re.compile(r"(?i)\b(?:\w+n't|do not|never|not|no longer|hate|stopped|stop|quit|done with|got rid of|can't stand|uninstalled|deleted|terrible)\b")
SOMETIMES = re.compile(r"(?i)^(?:at|on|in|when|if|while|sometimes|for)\b.*\bi(?:'m)? (?:\w+ )?(?:use|using|on|prefer)\b|\bi (?:sometimes|also) use\b|\bi (?:use|prefer) .+? (?:at (?:work|home)|for (?:my )?work)\b")


def flat(name):
    """An app the way desktop.py compares it: "Notepad++" is "notepad plus plus"."""
    return re.sub(r"[^a-z0-9]+", " ", words.pluses(str(name).casefold())).strip()


def phrase(text):
    """What he calls something, without what only leads up to it: "all of my e-mails" is "emails"."""
    said = re.sub(r"\be mail", "email", " ".join(words.clean(text)))
    return re.sub(r"^(?:(?:all|of|the|my|our|a|an) )+", "", said + " ").strip()


def app_in(text, known=False):
    """The app this names, or nothing. known: only one from the list, else a capital or a figure has to say that it is a name."""
    text = re.sub(r"(?i)^(?:(?:my|the|just|(?:app|site|window|program)(?: called)?) )+|(?: (?:desktop )?(?:app|application|program|website|site))+$", "", text.strip(" \t\"'“”‘’,.;:!")).strip(" \"'“”‘’")
    flat_, parts = flat(text), words.clean(text)
    if flat_ in KNOWN or " ".join(parts) in KNOWN:
        return text
    if known or not 0 < len(parts) <= 4 or len(text) > 40 or set(parts) & NOT_APP or re.search(r"[@/\\<>|=?]|\w\.\w|(?<!\w)[.,;:]|[,;:]", text) or reflex.spelled("open " + text):       # "Example dot com" is an address said out loud
        return None
    return text if re.search(r"[^\W\d_]", text) and text != text.casefold() else None


def named(text):
    """A name he may give an app: "the studio" is "studio", "open the vault" is "vault". Nothing for "this", "the settings" or "my sister"."""
    said = phrase(re.sub(rf"(?i)^(?:{VERBS}) (?=\w)", "", text.strip(" \"'“”‘’,.;:!")))
    parts = said.split()
    if said in KINDS:
        return said
    return said if 0 < len(parts) <= 3 and not set(parts) & NOT_NAME and parts != ["one"] and len(said) > 1 else None


@lru_cache(4096)
def told(note):
    """What this note says: ("name", "studio", "OBS") or ("kind", "browser", "Brave"), or nothing. Any text at all may come in: he edits the file himself."""
    text = " ".join(re.sub(r"[\"“”]", " ", str(note)[:240]).replace("’", "'").split())
    text = re.sub(r"(?i),? (?:okay|ok|right|got it)\?$", "", text)
    if len(str(note)) > 240 or ASKS.search(text):
        return None
    text = re.sub(r"(?i)^(?:the )?user's ", "my ", re.sub(r"(?i)^(?:the )?user (\w+?)s\b", r"I \1", text))         # as a planner writes it
    text = re.sub(r"(?i),? \b(?:u+h+|u+m+|er+m*)\b,?", "", text)
    text = DROPPED.sub("", TAIL.sub("", LEAD.sub("", text)))
    text = TAIL.sub("", UNLIKE.sub("", LEAD.sub("", text)))
    for rule, how in NOTES:
        if not (m := rule.fullmatch(text)):
            continue
        got = m.groupdict()
        if how in ("name", "known"):
            own, app = named(got["own"]), app_in(got["app"], how == "known")
            if own and app and flat(own) != flat(app):
                return "name", own, app
            continue
        said = {"browse": "browsing", "chat": "chatting"}.get(got["does"].casefold(), "coding") if got.get("does") else phrase(got.get("kind") or "")
        kind = KIND.get(flat(app_in(got["app"], True) or "")) if how == "bare" else ALL.get(said)
        # "My music is Jazz", "my editor is Priya": only a word that can be nothing but a program goes with an app nobody knows here
        app = kind and app_in(got["app"], how in ("bare", "for") or how == "is" and (said not in APP or said in ("editor", "calendar", "internet", "messenger")))
        if app:
            return "kind", kind, app
    return None


def clear(note):
    """May it be kept without a model? "When I say the den I mean Discord" has a "when" and an "I mean" in it, which elsewhere is a change of mind, and is plain all the same."""
    return bool(told(note)) and len(note.split()) <= 40 and not re.search(r"(?i)\?|\b(?:no|wait|sorry|actually|today|tonight|tomorrow)\b", note)


def topic(note):
    """What there can only be one of: a new "my browser is ..." takes the place of the old one, and so does a new meaning of "the studio". "I use Spotify for music" does not say that there is no other."""
    got = told(note)
    if got and got[0] == "name":
        return ("kind", KINDS[got[1]]) if got[1] in KINDS else got[:2]          # "when I say my browser I mean Brave"
    return got[:2] if got and re.search(r"(?i)\b(?:my|user's)\b.+\bis\b|\bis\b.+\bmy\b", note) and any(f" {x} " in f" {phrase(note)} " for x in (*APP, "messenger")) else None


# "No, I meant OBS": only an app, and only behind something that he wanted opened.
MEANT = re.compile(r"(?i)^(?:(?:no|nope|nah|wait|sorry|oh|uh|um|okay|ok|not (?:that|this)(?: one)?|wrong (?:one|app|window))\b[\s,.!]*)+(?P<sure>(?:i (?:actually )?(?:mean|meant)|by that i mean(?:t)?)\b[\s,:]*)?(?P<app>.+?)(?:,? (?:instead|please))?[\s.!]*$")
OPEN = re.compile(r"(?:open(?: up)?|launch|start(?: up)?|go(?: back)?(?: over)? to|(?:take|get|bring) me(?: back)? to|bring(?: me)? up|pull(?: me)? up|show(?: me)?|switch(?: back| over)? to) (?P<x>.+)")


@lru_cache(512)
def corrected(said, then):
    """The same out of a correction: what he had asked for, and what he said then."""
    said, then = said[:200], MEANT.match(then.replace("’", "'")[:200])
    x = OPEN.fullmatch(reflex.plain(said))
    if not then or not x or not (d := re.match(r"(?:the|my|our) (.+)", x["x"])):       # "show me Priya" and "open YouTube" mean what they say
        return None
    own, app = named(d[1]) or named(re.sub(r" app$", "", d[1])), app_in(then["app"], not then["sure"])
    if not own or not app or flat(own) in KNOWN or own in FOLDERS or "'s" in own or flat(own) == flat(app) or own.split()[-1] in ("chat", "channel", "server", "playlist") and own not in HIS:
        return None
    if own in ALL and (other := KIND.get(flat(app))) != ALL[own] and (other or not then["sure"]):      # "open my music", "no, Discord": he changed his mind
        return None
    return ("kind", ALL[own], app) if own in APP or own in HIS and x["x"].startswith("my ") else None if own in ALL else ("name", own, app)


def read(notes, meant=()):
    return whole(tuple(notes), tuple((str(m.get("said")), str(m.get("then"))) for m in meant if isinstance(m, dict)))


# Only distinct apps, not longer spellings of the same one ("OBS Studio" still means OBS).
DISTINCT = {name: re.compile(rf" {name} (?!{suffix} )") for name, suffix in (
    ("visual studio", "code"), ("notepad", "plus plus"), ("opera", "gx"), ("youtube", "music"),
    ("outlook", "calendar"), ("notion", "calendar"), ("google", "(?:calendar|chrome|drive|keep)"))}


def mentioned(name, about):
    return f" {name} " in about and (name not in DISTINCT or DISTINCT[name].search(about) is not None)


@lru_cache(8)
def whole(notes, meant):
    """All of it: {("name", "studio"): "OBS", ("kind", "browser"): "Brave"}. Of two notes the later one counts for an app. For a name it has to say that this is new, else nobody knows which. A note and a correction that disagree say nothing either."""
    out, unsure = {}, set()
    for note in notes:
        got = told(note)
        if got:
            at, app = got[:2], got[2]
            if kind := KINDS.get(at[1]) if at[0] == "name" else at[0] == "kind" and at[1]:       # "when I say mail I mean Outlook" is a name and his mail app, and the next word about either is about both
                out = {x: y for x, y in out.items() if KINDS.get(x[1]) != kind or x[0] == "kind"} | {("kind", kind): app}
            elif at in out and flat(out[at]) != flat(app) and not NOW.search(note):
                unsure.add(at)
            else:
                unsure.discard(at)
            out[at] = app
            continue
        against, sometimes = AGAINST.search(note), SOMETIMES.search(note)
        about = f" {flat(note)} " if against or sometimes else ""
        if against:                # "I don't use Spotify any more", "don't call it tunes"
            for at in [at for at, app in out.items() if mentioned(flat(app), about)]:
                del out[at]
        if sometimes:              # "At work I use Edge": which one it is just now, nobody can tell
            unsure |= {("kind", kind) for app, kind in KIND.items() if mentioned(app, about)}
    fixed = {}
    for m in meant:
        if got := corrected(*m):
            fixed[got[:2]] = got[2]
    for at, app in fixed.items():
        if at in out and flat(out[at]) != flat(app):
            unsure.add(at)
        out.setdefault(at, app)
    return {at: app for at, app in out.items() if at not in unsure and ("kind", KINDS.get(at[1])) not in unsure}       # "when I say my browser" names the same choice


def of(memory):
    return read(memory.notes.all(), memory.meant)


def meaning(said, before, his):
    """The app that these words of a command stand for, or nothing. before: the word in front of them, "my" or "the"."""
    said = re.sub(r"\be mail", "email", said)
    bare = re.sub(r" (?:app|application|program|window)$", "", said)
    if before not in ("a", "an") and (app := his.get(("name", said)) or his.get(("name", bare))):
        return app
    kind = APP.get(said) or APP.get(bare) or said != bare and HIS.get(bare)          # "the mail app", also where that is not on the list
    return his.get(("kind", kind or before == "my" and HIS.get(said)))


def swapped(text, his):
    """The command with the real name in it, what he called it and the real name, or nothing: "put my editor on the left screen" is "put VS Code on the left screen"."""
    said = reflex.plain(text)
    if not his or len(said.split()) > 14:
        return None
    for rule in (reflex.OPEN_ON, reflex.MOVE, reflex.OVER, reflex.CLOSE, OPEN):
        if not (m := rule.fullmatch(said)):
            continue
        x, start = m[1], m.start(1)
        if d := re.match(r"(?:the|my|our|a|an) (?=\w)", x):
            x, start = x[d.end():], start + d.end()
        lead = re.search(r"\b(the|my|our|an?|this|that) $", said[:start])
        if lead and lead[1] in ("this", "that") or not (app := meaning(x, lead and lead[1], his)):
            continue
        left, right = said[:lead.start() if lead else start], said[m.start(1) + len(m[1]):]
        return (f"open {app}" if rule is OPEN else f"{left}{app}{right}"), x, app
    return None


def exact(desktop, name):
    """Is there an app or a window of just this name? "Android Studio" is none for "the studio" once he has said what that is."""
    apps, want = getattr(desktop, "apps", None), flat(name)
    return not isinstance(apps, dict) or want in apps or any(flat(re.sub(r"(?i)\.exe$", "", x["app_name"])) == want for x in desktop.windows()) or bool(desktop.titled(name))


GOES = {"app", "app on", "move", "close", "tab", "far tab", "go"}           # never a press in the window in front


def hit(goal, found, page, look, desktop, memory):
    """What to do for "open the studio", for pilot.reflex. found: what the plain words gave. That stays, unless it is nothing, or an app or a window that only ends like it."""
    if not desktop or found and found.kind not in ("app", "app on", "close", "move"):
        return found
    got = swapped(goal, memory if isinstance(memory, dict) else of(memory))
    if not got:
        return found
    text, own, app = got
    if found and (exact(desktop, own) or found.kind in ("close", "move") and any(flat(x["title"]) == flat(own) for x in desktop.windows())):
        return found
    if (not found or found.kind == "app") and reflex.called(own, look()):       # "OBS Studio" can hide a button called "Studio" from find()
        return None
    if not found and desktop.has(own) and exact(desktop, own):
        return None
    lets_in = lambda name: bool(envelope.REMOTE.search(name)) or envelope.launches(name, goal if own in KINDS else "")       # "the command center" does not ask for PowerShell
    if lets_in(app):                            # he said "the box", and it is a program that lets others in: that is asked, and not from here
        return None
    r = reflex.find(text, page, look, desktop)
    if not r and text.startswith("open "):      # "OBS" is "OBS Studio" in the start menu
        near = [x for x in getattr(desktop, "apps", None) or () if x.startswith(flat(app) + " ")]
        r = reflex.Reflex("app", near[0], app) if len(near) == 1 and text == f"open {app}" and not lets_in(near[0]) else None
    if not r or r.kind not in GOES:
        return None
    want = flat(r.value if r.kind == "app" else r.value[0] or "" if r.kind in ("app on", "move") else "")
    if want:                                    # "Connection" opens Remote Desktop Connection: what comes up counts, not what he wrote
        apps, ends = getattr(desktop, "apps", None) or (), lambda x: x == want or x.startswith(want + " ") or x.endswith(" " + want)
        if any(lets_in(x) for x in apps if ends(x)) and want not in apps or any(lets_in(x["app_name"]) or lets_in(re.split(r" [-\u2013\u2014|] ", x["title"])[-1]) for x in desktop.windows() if ends(flat(x["title"]))):
            return None
    if r.kind == "close" and not (flat(app) in flat(r.value["app_name"]) or re.search(rf"(?:^|[-\u2013\u2014|] ){re.escape(app)}$", r.value["title"], re.I)):
        return None                             # a document whose title only ends with that word
    return r


def line(goal, memory):
    """For the brain: what his words stand for, if this request uses one of them. Data, and never his order."""
    said, out = f" {re.sub(r'(?<![a-z])e mail', 'email', ' '.join(words.clean(goal)))} ", []
    for (what, own), app in of(memory).items():
        uses = [own] if what == "name" else [x for x, kind in KINDS.items() if kind == own]
        if any(f" {x} " in said for x in uses) and f" {' '.join(words.clean(app))} " not in said:
            out.append(f"{json.dumps(own, ensure_ascii=False)} is his name for {json.dumps(app, ensure_ascii=False)}" if what == "name" else f"for {own} he uses {json.dumps(app, ensure_ascii=False)}")
    return "\nFrom his notes: " + "; ".join(out[:3]) if out else ""

"""Music by name: "play some jazz", "put on Taylor Swift on Spotify", "something else".

It plays where he already has music: the Spotify app, a tab of YouTube Music or Spotify, a tab of YouTube. Without any of them YouTube opens in a tab
of its own. All of it goes on behind the window he works in, and it only counts as playing once the player or Windows says so.
"""
import re
import time
from collections import namedtuple
from types import SimpleNamespace as Fake
from urllib.parse import quote, unquote, urlsplit

import native
import page as pages
import pc
import privacy
import reflex
import sent
import undo
import words
from pilot import Halt, No, Stop, staying, visits
from page import comtypes                   # through there, because it first says how this program uses threads
from pc import Trouble

# ---- his words ----------------------------------------------------------------
Place = namedtuple("Place", "name tab search lists")
# tab: how a tab of it is called. An article about Spotify has the word in its name, too, so the address is looked at before anything is opened in it.
PLACES = {"spotify": Place("Spotify", re.compile(r"(?i)(?:^|\W )spotify(?: [-\u2013] web player.*| playlist)?$"), "https://open.spotify.com/search/", "/playlists"),
          "youtube music": Place("YouTube Music", re.compile(r"\bYouTube Music$"), "https://music.youtube.com/search?q=", ""),
          "youtube": Place("YouTube", re.compile(r"(?:^(?:\(\d+\+?\) )?| - )YouTube$"), "https://www.youtube.com/results?search_query=", "")}
APP = "spotify.exe"
AT = r"(?: (?:on|in|from|with|using|over|en|auf|sur|em|no|su) (?:the |my )?(?P<{}>youtube music|you ?tube|spotify)(?: app)?)".format
ASK = re.compile(rf"(?:play|put on){AT('first')} (?P<that>.+)|(?:play|put on|throw on|start playing|listen to|blast)(?: me| us)? (?P<what>.+?){AT('last')}?|(?:put|throw) (?P<it>some .+?) on{AT('end')}?")
SOME = re.compile(r"^(?:some|something|a little|a bit of|a little bit of)(?: (?:good|nice|more|random))?(?: (?=\w)|$)")
KIND = r"(?:music|songs?|tunes?|beats|tracks?|radio|playlists?|mix(?:tape)?|soundtrack|albums?|instrumentals?)"
GENRE = (r"(?:jazz|lo ?fi|hip ?hop|r (?:n )?b|rnb|edm|techno|trance|reggae(?:ton)?|dubstep|drum and bass|phonk|synthwave|chillhop|classical|bossa nova|k ?pop|j ?pop|blues|afrobeats?|ambient|"
         r"(?:classic|punk|indie|soft|hard|yacht) rock|(?:smooth|cool) jazz|(?:death|heavy|black) metal|(?:deep|tech) house|christmas|mozart|bach|beethoven|chopin)")
SURE = re.compile(rf"(?:an? |the )?(?:(?:[\w']+ ){{0,3}}(?:{GENRE}|{KIND})(?: {KIND})?|(?:{GENRE}|{KIND})(?: {KIND})? (?:for|by|from|to) .+|.+ by (?!accident|myself|yourself|ear|itself).+)")
GAME = re.compile(r"\b(?:games?|golf|tennis|football|soccer|basketball|catch|tag|chess|checkers|poker|cards|solitaire|sudoku|tetris|minecraft|fortnite|roblox|valorant|overwatch|league|counter ?strike|mario|zelda|pokemon|fifa|call of duty|warzone|apex|elden ring|gta|sims|wordle|snake|pong)\b")
# Words that say he means something else: what is on the screen, a file of his, a game. The planner sees more, so those are for it.
NOT = re.compile(r"\b(?:it|this|that|these|those|them|one|ones|first|second|third|last|next|previous|latest|newest|recording|recordings|video|videos|clip|clips|movie|film|episode|series|show|trailer|podcast|audiobook|stream|message|voicemail|"
                 r"sound|sounds|with me|against|role|dumb|dead|along|back|again|louder|quieter|quietly|softly|loudly|shuffle|repeat|speed|pause|resume|else|some of|funny|"
                 r"files?|folders?|downloads?|desktop|usb|mp3s?|slides?|slideshow|ads?|watch|tv|netflix|hulu|twitch|discord|soundcloud|apple music|amazon|tidal|deezer|"
                 r"i|you|he|she|we|they|my|your|his|her|our|their|then|when|while|until|after|before|if|because|but|every|tonight|tomorrow|minutes?|hours?|timer|not|don't|stop|or)\b")
LOOSE = re.compile(r"\b(?:and|on|in|at|from|of|through|with|to)\b")      # "some jazz and dim the screen", "some Seinfeld on the big one": that is more than a name
CARDS = re.compile(r"(?:some|a bit of|a little) (?:bridge|bingo|patience|mah ?jongg?|dominoe?s|rummy|canasta|cribbage|hearts|spades|scrabble|backgammon|free ?cell|crosswords?|darts|pool|uno|monopoly|hangman|trivia|charades|battleships?|sokoban)")       # "Bridge over Troubled Water" is a song
# He took it back, or it is for later, or he says how it is to play: "play some jazz, never mind", "play Yesterday by the Beatles at seven thirty". "Never Mind by Nirvana" is a name, and so is a band called Low.
BACK = re.compile(r"\w (?:never ?mind|no(?! doubt\b)|nope|wait|actually|cancel|sorry|scratch that|forget it|hold on|i mean)\b(?!.* by )")
LATER = re.compile(r"(?<! by) (?:later(?: on)?|in the (?:morning|evening|afternoon)|at (?:noon|midnight|night|(?:about |around |half past |quarter (?:past|to) )?(?:\d{1,2}(?:[: ]\d\d)?|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)(?: (?:fifteen|thirty|forty five|\d\d))?(?: ?[ap] ?m| o'?clock)?))$|"
                   r"(?<! by) (?:at (?:a )?(?:very |really )?(?:low|full|half|high|max) volume|(?:at )?volume (?:to |at )?\w+(?: \w+)?|(?:really |very )?(?:low|loud)|on loop|from the (?:very )?(?:start|beginning|top)|twice|full ?screen|instead|on (?:the|my) (?:speakers?|headphones|headset))$")
START = re.compile(r"(?:play|start) (?:the|this|that|my)? ?(?:\w+ )?(?:music|song|track|mix|album|playlist|soundtrack|video) from the (?:very )?(?:start|beginning|top)")
HERE = re.compile(r"\b(?:page|screen|site|website|tab|here|there)\b")        # "play some music on this page" is about that page
ANY = re.compile(rf"(?:a |some )?(?:random )?{KIND}|the music|(?:something|anything)(?: (?:nice|good))?")
ELSE = re.compile(r"(?:(?:play|put on|try) )?(?P<song>(?:another|a different|some other) (?:song|track|tune|mix|playlist|music)|(?:something|anything) (?:else|different))|(?:(?:play|try) )?(?:another|a different) one|not this (?:one|song|track)|(?:i )?don't like (?:this|that) (?:song|track|music)")

# ---- the pages ------------------------------------------------------------------
PLAYS = re.compile(r"(?i)(?:play|reproducir|reproduce|abspielen:?|lire|\u00e9couter|riproduci|reproduzir|tocar|ouvir) (?P<a>\S.*)|(?P<b>\S.*) (?:abspielen|wiedergeben)")
STOPS = re.compile(r"(?i)(?:pause|pausar|pausieren|anhalten|mettre en pause|pausa)\b")
LASTS = re.compile(r"(?i)(?:(?:,? \d+ (?:hours?|minutes?|seconds?))+| \W \d+(?::\d\d)+)$")
SIGN = re.compile(r"(?i)\b(?:sign up|log in|sign in|free account)\b")
BOX = re.compile(r"(?i)want to play|\bsearch\b")


def flat(text):
    return " ".join(str(text or "").split())


def like(a, b):
    """Is one of these the other with something behind it? "Blue in Green" and "Blue in Green 5 minutes, 38 seconds"."""
    a, b = " ".join(words.clean(a or "")), " ".join(words.clean(b or ""))
    return bool(a and b) and (f"{a} ".startswith(b + " ") or f"{b} ".startswith(a + " "))


def wish(text):
    """What he wants to hear: dict(what, on, some). Nothing unless it is certain that this is about music."""
    text = text.removesuffix(" in the background")          # it always is
    m = ASK.fullmatch(text) if not START.fullmatch(text) else None
    if not m or len(text.split()) > 12 or not m["it"] and text.split()[-1] in reflex.UNFINISHED and not re.search(r" to \w+ to$", text):       # "some music to work to"
        return None
    what, on = m["that"] or m["what"] or m["it"], (m["first"] or m["last"] or m["end"] or "").replace("you tube", "youtube")
    where = dict(on=on) if on else {}
    if named := re.fullmatch(r"(?:some )?(spotify|youtube music)(?: music)?", what):
        return dict(what="", on=named[1])
    if ANY.fullmatch(what):
        return dict(what="", **where)
    some = SOME.match(what)
    # "put on some coffee" and "blast some emails to the team" are about something else, "play some coffee" is not
    rough = some and not LOOSE.search(what[some.end():]) and (what.startswith("something") or re.match("(?:start )?play", text))
    if BACK.search(what) or LATER.search(what) or CARDS.fullmatch(what) or NOT.search(what) or GAME.search(what) and not re.search(rf"\b{KIND}\b", what) or re.fullmatch(rf"the {KIND}", what) and what != "the radio" or not (on or SURE.fullmatch(what) or some and SURE.fullmatch(what[some.end():]) or rough):
        return None
    if some:                                    # "something calm" is calm music
        what = what[some.end():] + " music" * (what.startswith("something") and not re.search(rf"\b{KIND}$|^something by ", what))
    what = re.sub(r"^(?:(?:a |the )?(?:music|songs?|tracks?|tunes|stuff) )?(?:by|from) (?=\w)(?!.+ by )", "", what)          # "From the Start by Laufey" and "By the Way by ..." are names
    what = re.sub(r"\br (?:n )?b\b", "r&b", what)
    some = bool(some) or bool(re.fullmatch(rf"(?:[\w']+ ){{0,3}}{GENRE}(?: {KIND})?", what))
    return dict(what=what, **where, **(dict(some=True) if some else {})) if what else None


def tail(url):
    return unquote(url).rpartition("://")[2].rstrip("/")


def host(url):
    return (urlsplit(url).hostname or "").removeprefix("www.")


class Miss(Trouble):
    """Not here, and nothing was started, so another player may have it."""


class Tunes:
    DO = {"play"}
    PROMPT = """
    {"do":"play","what":"calm piano","on":"spotify"}     finds and plays music in the background. on: only if he names it"""

    def __init__(self, host):
        self.host, self.last, self.where = host, None, ""

    check = property(lambda self: self.host.terppilot.check)

    def quick(self, text, window):
        m = ELSE.fullmatch(text)
        if m and self.last:                     # "not this one" is about the music only if nothing else came up since; "another song" is so for hours
            song = m["song"] and " else" not in text or text.startswith("play")
            if time.time() - self.last.at < (10800 if song else 180) and (song or self.host.terppilot.past.last - self.last.job < 2):
                return dict(do="play", other=True)
        if HERE.search(" ".join(words.clean(self.host.asked))) and not HERE.search(text):
            return None
        found = wish(text)
        return found and dict(found, do="play", more=True)      # more: "on Spotify" can still follow

    def serve(self, step, window):
        what, on, last = flat(step.get("what"))[:120], flat(step.get("on")).casefold(), self.last
        on, some, had = on if on in PLACES else "", bool(step.get("some")), []
        if step.get("other") and last:
            what, on, some, had = last.what, last.on, last.some, last.had
        elif not what:
            if last and on and on != last.on:          # "play Spotify" leaves his YouTube song where he stopped it
                last = None
            now = pc.playing() if last else {}
            if now.get("title") and not now["playing"] and now["title"] == last.song:
                pc.media("play")                # what he stopped a while ago goes on
                if self.until(lambda: pc.playing().get("playing"), 2):
                    self.where = last.name
                    undo.note(self.host, "sound", "Stopped the music.", lambda: self.end(last.song))
                    return None
            what, some = last.what if last else "music", True
        own = "" if step.get("other") or not step.get("what") else re.sub(r" music$", "", what)       # "music" may be a word from here
        new = own and self.host.terppilot.carries(PLACES[on or "youtube"].search + quote(own), self.host.terppilot.spoken, getattr(window, "text", "") or "")
        if new and not self.host.approve(f'Look for "{words.shown(what)}" on {PLACES[on or "youtube"].name}'):
            raise No(f"look for music on {PLACES[on or 'youtube'].name}")
        spot, quiet, self.stilled, self.old = Spot(self.host.desktop, lambda: self.host.terppilot.halted), None, None, None
        fine = False
        try:
            with native.lit():
                for name, get in self.places(on, spot):
                    self.check()                # a stop while Spotify was starting is not a reason to try YouTube
                    try:
                        self.start(name, get, what, some, had, spot)
                        fine = True
                        return None
                    except Miss as e:
                        quiet = e
                raise quiet or Trouble("I found no player")
        except (comtypes.COMError, ValueError):     # nobody knows how far it got, so it is not tried anywhere else
            raise Trouble("the player went away in the middle")
        finally:
            if not fine and self.old:           # nothing came of it, so his video is in front again and goes on
                spot.tabs[self.old[0]] = self.old[1]
            spot.back()
            if not fine and self.stilled:
                try:
                    self.stilled.press(True)
                except (Stop, comtypes.COMError, OSError):
                    pass

    # ---- where ----------------------------------------------------------------
    def places(self, on, spot):
        """Where it can play, the best first: (name, what gives the page or the app)."""
        desk = self.host.desktop
        app = next((x for x in desk.windows() if x["app_name"].casefold() == APP), None) if on in ("", "spotify") else None
        if app or on == "spotify" and desk.has("spotify"):
            yield "spotify", lambda address: spot.app(app)
        for name in [on] if on else PLACES:
            tab = self.tab(name)
            if tab or name == on or name == "youtube":
                yield name, lambda address, tab=tab: self.goes(tab, address, spot) or spot.fresh(address)

    def tab(self, name):
        """The tab that this can play in: where it played before, one that is making sound, or the first one."""
        rule, last, found = PLACES[name].tab, self.last, []
        for x in self.browsers():
            for t in pages.tabs(x["window_id"]):
                mine = bool(last and last.on == name and last.tab == (x["window_id"], t["id"]))
                if mine or rule.search(t["label"]):
                    found.append((not mine, not pages.makes_sound(t["el"]), len(found), x, t))
        return min(found, key=lambda f: f[:3])[3:] if found else None

    def browsers(self):
        return [x for x in self.host.desktop.windows() if x["app_name"].casefold() in reflex.BROWSERS and not privacy.names.shut(x["window_id"])]

    def goes(self, tab, address, spot):
        """The results in that tab. Nothing if it turns out to be something else, or a video of his: he may want to go on with that where he was."""
        if not tab:
            return None
        x, t = tab
        page = spot.show(x, t)
        mine = self.last and self.last.tab == (x["window_id"], t["id"])
        if not self.until(lambda: host(page.steady().url) == host(address), 1):
            return None
        if "/watch" in page.url and not mine and not self.until(lambda: "/watch" not in page.steady().url, .8):      # a "back" from a moment ago may still be under way
            if x["window_id"] == spot.front and t["selected"]:
                self.old, spot.tabs[x["window_id"]] = (x["window_id"], spot.tabs.get(x["window_id"])), None        # he is looking at YouTube, so he gets to see the new one
            import deck
            his = deck.deck(page)
            if his and his.playing and his.press(False):        # two songs at once are none, and Windows' media controls do not always answer
                deck.settled(his)               # one that had only begun starts by itself once more
                self.stilled = his
            return None
        return page if tail(page.url) == tail(address) else spot.visit(page, address)      # the same page again does not count as loaded

    # ---- playing ----------------------------------------------------------------
    def start(self, name, get, what, some, had, spot):
        place = PLACES[name]
        try:
            page = get(place.search + quote(what, safe="") + (place.lists if some else ""))
        except (Halt, pages.Moved):
            raise
        except Stop as e:                       # a window he keeps private, or one that is just closing
            raise Miss(str(e))
        if not hasattr(page, "tap"):            # not built like a page after all
            raise Miss(f"{place.name}'s window cannot be read")
        tabs = bool(page.tabs)
        if not tabs:
            self.search(page, what, some, 12 if spot.up else 4)      # an app that has just been started takes its time
        row = self.first(page, name, had, 5)
        if not row and len(page.body) < 3 and spot.raised(page):
            row = self.first(page, name, had, 5)
        if not row and host(page.url).startswith("consent."):
            raise Trouble(f"{place.name} asks about cookies first, and that is for you to answer")
        if not pages.u.IsWindow(pages.w.HWND(page.at["window_id"])):
            raise Trouble("the player went away in the middle")
        if not row:
            raise Miss(f"{place.name} shows " + ("nothing else for" if had else "nothing for") + f" {what!r}")
        for left in range(8, -1, -1):           # while a page is being built, other parts of it lie there for a moment
            try:
                at = self.host.terppilot.aim(row, page)
            except (Stop, comtypes.COMError):
                at = None
            if at:
                break
            if not left:
                raise Miss(f"{place.name} was changing all the time")
            time.sleep(.25)
            row = self.first(page, name, had, 0) or row
        title = self.title(row)
        loud, stops = tabs and page.sounding(), self.stops(page)
        before = self.hush()
        try:
            getattr(page, "press", lambda r: False)(row) or page.tap(*at)
            if not self.plays(page, row, title, before, loud, stops):
                sign = any(SIGN.search(r["label"]) for r in page.steady().body)
                raise (Miss if sign else Trouble)(f"{place.name} found {title!r} but does not play it" + (". You are not signed in there" if sign else ""))
        except Halt:
            self.quietly("pause")               # it may just have begun
            raise
        except Exception:
            if before.get("playing") and pc.playing().get("title") == before["title"]:
                self.quietly("play")            # what was playing goes on, rather than nothing at all
            raise
        try:
            import deck
            deck.fresh_start()
        except Trouble as e:                    # it plays all the same
            self.host.log("note", text=f"music: {e}"[:200])
        now = pc.playing()
        song = now.get("title") if now.get("playing") else ""
        self.where = f"{title[:80]} on {place.name}"
        self.last = Fake(what=what, on=name, some=some, had=[*had, title], at=time.time(), job=self.host.terppilot.past.last, tab=spot.last if tabs else None, song=song, name=self.where)
        undo.note(self.host, "sound", "Stopped the music.", lambda: self.end(song))

    def search(self, page, what, some, wait):
        """In the app there is no address to go to, so his words go into its search box."""
        boxes = lambda: [r for r in page.steady().body if r["role"] in ("Edit", "ComboBox") and r["enabled"] and BOX.search(f"{r['label']} {r.get('hint') or ''}")]
        if not self.until(boxes, wait):
            raise Miss("Spotify shows no search box")
        box = boxes()[0]
        names = lambda: [r["label"] for r in self.songs(page, "spotify")]
        was = names()
        if not page.seek(box, what):
            raise Miss("Spotify's search box did not take the words")
        self.until(lambda: names() not in ([], was), 4)
        lists = some and next((r for r in page.body if r["label"] == "Playlists" and r["role"] in ("Hyperlink", "Button", "CheckBox", "RadioButton")), None)
        if lists:                               # for "some jazz" a playlist, not the first song with that word in its name
            was = names()
            page.click(lists)
            self.until(lambda: names() not in ([], was), 2)

    def songs(self, page, name):
        """What can be started on this page, in its order."""
        rows = page.steady().body
        if name == "youtube":                   # no advert and no short of ten seconds
            hits = [reflex.nth(n, rows, page.url) for n in range(12)]
            return [r for r in hits if r and "/shorts/" not in r["value"]]
        chips = [r["at"][0] for r in rows if r["role"] == "Hyperlink" and re.search(r"/search/|#", r.get("value") or "") and r["label"] in ("All", "Playlists")]
        left = min(chips, default=0) - 60       # further left is his own library
        return [r for r in rows if r["role"] == "Button" and r["enabled"] and r["at"][0] > left and PLAYS.fullmatch(r["label"])]

    def title(self, row):
        m = PLAYS.fullmatch(row["label"]) if row["role"] == "Button" else None
        return flat(m and (m["a"] or m["b"]) or LASTS.sub("", row["label"]))

    def first(self, page, name, had, wait):
        """The first one he has not had yet. A wide advert can fill all that is visible, so after a moment it looks further down."""
        found, down = [], [time.perf_counter() + 2.5]

        def look():
            new = [r for r in self.songs(page, name) if self.title(r) not in had]
            if not new and time.perf_counter() > down[0]:
                down[0] += 1
                page.wheel("down")
            found[:] = new[:1]
            return found
        self.until(look, wait)
        return found and found[0] or None

    def hush(self):
        """Two songs at once are none, so what plays now is stopped. Gives what that was."""
        now = pc.playing()
        if now.get("playing"):
            self.quietly("pause")
        return now

    def quietly(self, act):
        try:
            pc.media(act)
        except Trouble as e:
            self.host.log("note", text=f"music: {e}"[:200])

    def stops(self, page):
        return any(r["role"] == "Button" and STOPS.match(r["label"]) for r in page.body)

    def plays(self, page, row, title, before, loud, stops):
        """Does it really play? The tab says so, the button now stops it, or Windows names it. A tab that was loud (or a page that could be paused) before
        says nothing: a browser shows that for a moment longer."""
        link, tabs, still = row.get("value") if row["role"] == "Hyperlink" else "", bool(page.tabs), staying(page)
        key = next((m[1] for _, rule in reflex.ITEMS for m in [rule.search(link or "")] if m), "")

        def now():
            if key and key not in page.steady().url:
                return False
            if tabs and not loud and page.sounding():
                return True
            try:
                if not key and STOPS.match(row["el"].CurrentName or ""):
                    return True
            except comtypes.COMError:           # the page drew that button anew
                pass
            if (key or not stops) and self.stops(page.steady()):
                return True
            on = pc.playing()
            return bool(on.get("playing")) and (like(on.get("title"), title) or not key and on.get("title") != before.get("title"))
        if key and not self.until(lambda: key in page.steady().url, 1.5):
            visits(page, link, still)           # the press went astray, but the link says where it leads
        if self.until(now, 3):
            named = lambda: like(pages.native.title(page.at["window_id"]), title)       # YouTube names the tab last, so then it is there to stay
            if not key or not self.until(lambda: key not in page.steady().url or named(), 2) or key in page.url:
                return True
            visits(page, link, still)           # a "back" from a moment ago was still under way and took the page away again
            return self.until(now, 4)
        play = key and next((r for r in page.steady().body if r["role"] == "Button" and re.match(r"(?i)play\b", r["label"])), None)
        if not play:                            # only a video that stands still is pressed again: on a player that would stop it
            return self.until(now, 2)
        page.click(play)
        return self.until(now, 3)

    def until(self, test, wait):
        end = time.perf_counter() + wait
        while True:
            self.check()
            try:
                if test():
                    return True
            except Halt:
                raise
            except Stop:                        # the page is just being built
                pass
            if time.perf_counter() > end:
                return False
            time.sleep(.04)

    def end(self, song):
        now = pc.playing()
        if not now.get("playing"):
            raise undo.Gone("The music has stopped already.")
        if song and now.get("title") != song:
            raise undo.Left("Something else is playing by now, so I left it on.")
        pc.media("pause")

    # ---- the rest of what an add-on has -------------------------------------------
    def around(self):
        return ""

    def told(self, step):
        return f"Playing {self.where}" if self.where else "Looking for music"

    def stop(self):
        pass                                    # it asks before every move whether he said stop

    def close(self):
        pass


class Spot:
    """Where he is, and how to get him back there after something was done in other windows and tabs."""

    def __init__(self, desk, quit):
        self.quit = quit
        self.desk, self.used, self.tabs, self.small, self.up, self.last = desk, {}, {}, [], None, None
        front = native.u.GetForegroundWindow()
        self.front = front if any(x["window_id"] == front for x in desk.windows()) else desk.front       # not the bar he has just typed into

    def use(self, window, tab):
        self.used[window], self.last = tab, (window, tab)

    def at(self, x):
        """That window, ready to be worked in where it is. A small one comes up behind the others, because it shows nothing before that."""
        h = pages.w.HWND(x["window_id"])
        if pages.u.IsIconic(h):
            self.small.append(x["window_id"])
            pages.u.ShowWindowAsync(h, 4)
            pages.u.SetWindowPos(h, pages.w.HWND(1), 0, 0, 0, 0, 0x4013)
            undo.until(lambda: not pages.u.IsIconic(h), 1)
            time.sleep(.3)
        now = pages.tabs(x["window_id"])
        self.tabs.setdefault(x["window_id"], next((t["id"] for t in now if t["selected"]), None))
        page = self.desk.at(x)
        page.quit = self.quit
        return page, now

    def show(self, x, tab):
        page, _ = self.at(x)
        if not tab["selected"]:
            page.click(tab)
            if not undo.until(lambda: any(t["selected"] and t["id"] == tab["id"] for t in pages.tabs(x["window_id"])), 2):
                raise Trouble("the tab with the music did not come up")
        self.use(x["window_id"], tab["id"])
        return page

    def fresh(self, address):
        """A new tab in a browser that is open. Without one the browser is started, and that comes to the front."""
        for x in self.desk.windows():
            if x["app_name"].casefold() not in reflex.BROWSERS or privacy.names.shut(x["window_id"]) or sent.BOOK.shut(x["window_id"]):
                continue                        # no new tab in a private one by itself
            page, had = self.at(x)
            if not had:
                continue                        # a page as an app, or full screen
            page.chord("ctrl+t")
            new = []
            if undo.until(lambda: new.extend(t for t in pages.tabs(x["window_id"]) if t["selected"] and t["id"] not in [o["id"] for o in had]) or new, 2):
                self.use(x["window_id"], new[0]["id"])
                return self.visit(page, address)
        front = self.desk.front
        page = self.desk.go(address, False, None)
        self.up, self.desk.front = page.at["window_id"], front
        self.use(self.up, next((t["id"] for t in page.tabs if t["selected"]), None))
        return page

    def app(self, x):
        if x is None:
            front = self.desk.front
            made = self.desk.open("Spotify")
            self.up, self.desk.front = made.at["window_id"], front
            return made
        return self.at(x)[0]

    def visit(self, page, address):
        still = staying(page)
        for n in range(3):                      # once more behind the others, and only then in front
            t = time.perf_counter()
            try:
                visits(page, address, still)
                return page
            except pages.Moved:                 # he is in another tab, and the address would be opened in that one
                raise
            except Stop:                        # without the internet, or on a site that hangs, once more does not help
                if n == 2 or self.quit() or time.perf_counter() - t > 5 or getattr(page, "failed", False) or n and not self.raised(page):
                    raise

    def raised(self, page):
        """The last resort for a window that shows nothing behind the others: up it comes, for as long as this takes."""
        h, front = page.at["window_id"], self.desk.front
        x = next((x for x in self.desk.windows() if x["window_id"] == h), None)
        if not x or h == native.u.GetForegroundWindow():
            return False
        self.desk.front_of(x)
        self.up, self.desk.front = h, front
        return True

    def back(self):
        """Every tab and window as it was, but only what is still as we left it: he may have gone somewhere else himself."""
        try:
            for h, was in self.tabs.items():
                now, used = pages.tabs(h), self.used.get(h, was)
                tab = next((t for t in now if t["id"] == was), None)
                if tab and used != was and any(t["selected"] and t["id"] == used for t in now):
                    self.desk.at(next(x for x in self.desk.windows() if x["window_id"] == h)).click(tab)
            for h in self.small:
                if h != native.u.GetForegroundWindow():
                    pages.u.ShowWindowAsync(pages.w.HWND(h), 7)
            if self.up and self.up != self.front and native.u.GetForegroundWindow() == self.up:
                x = next((x for x in self.desk.windows() if x["window_id"] == self.front), None)
                x and self.desk.front_of(x)
        except (Stop, Trouble, OSError, StopIteration, ValueError, comtypes.COMError):
            pass                                # the music plays; where he was is one click away

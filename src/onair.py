"""His stream the way viewers see it: title, category and chat on Twitch, YouTube and Kick, in the browser he is signed in to. No key, no sign-in of its own, no app to register.

    title, category   the site's own form is opened in a new tab of his browser window and filled in there; he is asked with exactly what the form says then, and only
                      a yes presses its button. After that the form is opened afresh: what it shows then is what the site has kept. The tab is closed again
    chat              read from the window it is showing in, also behind a game. What he wants to say there is asked with the exact words, every time
    going live        a moment after OBS went live the bar says which title and category the viewers see

It never touches the notification that goes out to followers, the tags or anything else in the form.
"""
import collections
import contextlib
import json
import re
import threading
import time
from pathlib import Path
from types import SimpleNamespace as Site

import page                                 # first: it decides how COM runs in this program
import comtypes
import gaming
import gecko
import habits
import handover
import helper
import obs
import pc
import privacy
import reader
import reflex
import sent
import system
import undo
import words
from pilot import No, Stop, staying, visits
from pc import Trouble

# home: where the site sends him to his own dashboard. form: the page with title and category, for a site that has one by itself. mine, chat: which pages are his dashboard, and which can show a chat.
# name, edge: how the page calls whoever wrote a line, and where a line begins, by class or id. The two addresses with {} are the ones OBS opens for Twitch in its own panels.
SITES = dict(
    twitch=Site(called="Twitch", home="https://dashboard.twitch.tv/stream-manager", form="https://dashboard.twitch.tv/popout/u/{}/stream-manager/edit-stream-info", most=140, long=500,
                mine=r"https://dashboard\.twitch\.tv/(?:popout/)?u/(\w+)",
                chat=r"https://(?:dashboard\.twitch\.tv/u/(\w+)/stream-manager|(?:www\.)?twitch\.tv/(?:popout/|moderator/)?(?!(?:directory|videos|settings|search|downloads|drops|inventory|wallet|subscriptions|p|u|login|popout|moderator)\b)(\w+)(?:/chat)?/?(?:[?#]|$))",
                name=re.compile(r"\bchat-line__username(?![\w-])"), edge=re.compile(r"\bchat-line__(?:message|status)(?![\w-])"), list="chat-scrollable-area__message-container"),
    youtube=Site(called="YouTube", home="https://www.youtube.com/live_dashboard", form="", most=100, long=200,
                 mine=r"https://studio\.youtube\.com/(?:channel|video)/[\w-]+/livestreaming()",
                 chat=r"https://(?:www\.youtube\.com/(?:live_chat|watch|live/)|studio\.youtube\.com/(?:live_chat|(?:channel|video)/[\w-]+/livestreaming))()",
                 name=re.compile(r"^author-name"), edge=re.compile(r"^author-photo"), list=""),
    kick=Site(called="Kick", home="https://dashboard.kick.com/stream", form="", most=0, long=500,
              mine=r"https://dashboard\.kick\.com/()stream",
              chat=r"https://(?:dashboard\.kick\.com/stream()|kick\.com/(?:popout/)?(?!(?:browse|category|categories|following|search|popout)\b)([\w-]+)(?:/chat(?:room)?)?/?(?:[?#]|$))",
              name=re.compile(r"\bfont-bold\b.*\btruncate\b"), edge=re.compile(r"(?!)"), list=""))
# How the forms call things, in the languages most streamers use these sites in
TITLE = re.compile(r"(?i)\btitle\b|\btitel\b|\bt[ií]tulo\b|\btitre\b|\btitolo\b|\btytuł\b|\bbaşlık|назван|заголов|タイトル|제목|标题|標題")
CATEGORY = re.compile(r"(?i)categor|catégor|kategor|\bspiel\b|\bjuego\b|\bjeu\b|\bgame\b|категор|カテゴリ|카테고리|分类|類別|分類")
OTHER = re.compile(r"(?i)notif|benachricht|\btags?\b|game title|descripti|уведомл|通知|알림")
EDIT = re.compile(r"(?i)(?:edit|bearbeiten|editar|modifier|modifica|edytuj|düzenle|редактировать|編集|수정|编辑)|(?:edit|update) (?:your )?(?:live )?(?:stream|broadcast)(?: info(?:rmation)?| details| settings)?|"
                  r"stream-?info(?:s|rmationen)? bearbeiten|editar (?:la |a )?info\w*(?: d[eo]l?a?)? (?:stream|transmisión|directo|transmissão)|modifier les infos? du stream")
SAVE = re.compile(r"(?i)(?:done|save|update)(?: (?:changes|information|info|stream info))?|fertig|speichern|aktualisieren|listo|hecho|guardar(?: cambios)?|actualizar|terminé|enregistrer|mettre à jour|concluído|salvar|atualizar|"
                  r"fatto|salva|aggiorna|gotowe|zapisz|bitti|kaydet|готово|сохранить|完了|保存|完成|완료|저장")
SEND = re.compile(r"(?i)(?:send )?chat|send(?: message)?|senden|chatten|enviar|envoyer|invia|wyślij|gönder|отправить|送信|チャット|채팅|보내기|发送|發送")
BOX = re.compile(r"\b(?:chat-wysiwyg-input__editor|editor-input|yt-live-chat-text-input-field-renderer)(?![\w-])")
LOGIN = re.compile(r"(?i)https://(?:[^/]*\.)?(?:accounts\.google\.com/|(?:twitch\.tv|kick\.com)/(?:login|sign-?in|auth))")
BOTS = {"nightbot", "streamelements", "streamlabs", "moobot", "fossabot", "wizebot", "soundalerts", "botrix", "kickbot", "sery_bot"}

# ---- his words -------------------------------------------------------------------
NAME = r"(?:live|twitch|youtube|kick|stream|streaming|broadcast)"
OF, ON = rf"(?:(?:the |my |our )?(?:{NAME}(?:'s)? )+)", rf"(?:of|on|for) (?:the |my |our )?{NAME}(?: {NAME})*"
SETS = r"(?:set|change|update|switch|rename|make|put)"
ALSO = r"(?:(?:set|change|put|switch|make) )?(?:the |my )?(?:stream )?"
THEN = rf"(?:(?:[,.;]? (?:and )?{ALSO}category(?: to| as| is)?|(?:[,.;](?: and)?| and) {ALSO}game (?:to|as))(?: on)? (?P<c>.+?))"         # "Playing the game as intended" is all title
PUT = [re.compile(rf"(?i){x}[.]?") for x in (
    rf"{SETS} (?:{OF}title|(?:the |my )?title {ON})(?: to| as)?:? (?P<t>.+?){THEN}?", rf"{SETS} (?:the |my )?title (?:to|as) (?P<t>.+?){THEN}", rf"(?:call|name) (?:the |my )(?:live ?)?stream (?P<t>.+?){THEN}?",
    rf"{SETS} (?:{OF}(?:category|game)|(?:the |my )?(?:category|game) {ON}) (?:to|as) (?P<c>.+?)")]
START = re.compile(r"(?i)^(?:(?:hey|okay|ok|please|terp|now|and|so|can you|could you|would you)[, ]+)+")
END = re.compile(r"(?i)(?:,? please|, (?:for me|thanks|thank you))+[.!?]?$")
LOOSE = re.compile(r"(?i)(?:something|some|anything|whatever|what(?!')|that|this|it|the same|an? (?:better|new|good|funny|short|different|catchy|cool|joke|poem|message)|match)\b")       # not a title but a wish for one: that needs a brain
MORE = re.compile(r"(?i)\b(?:and|then) (?:then )?(?:start|go live|open|tell|switch|mute|unmute|play|read|turn|set|close|begin|end|stop|clip|post|send)\b")
ASKS = re.compile(rf"(?:what(?:'s| is)|check|read(?: me)?|tell me|look at|is) (?:{OF}(?:title|category|info)(?: and (?:the |my )?(?:title|category))?|(?:the |my )?(?:title|category) {ON})(?: right now| now| right| okay| correct| still right)?|check my stream")
CHAT = rf"(?:(?:the |my |our )?(?:{NAME} )*chat)"
READ = re.compile(rf"(?:read|show)(?: me)?(?: out)? {CHAT}(?: out(?: loud)?| to me)?|what(?:'s| is) (?:in |happening in |going on in )?{CHAT}(?P<sum> saying| talking about| up to)?|(?P<gist>sum up|summarize) {CHAT}|"
                  rf"what (?:are (?:they|people|viewers) saying|(?:did|does) (?:they|people) say) in {CHAT}|(?:is there )?anything (?:new )?in {CHAT}")
LISTEN = re.compile(rf"(?:tell me|let me know|say something) (?:when(?:ever)?|if|every time) (?:(?:somebody|someone|anybody|anyone) in )?{CHAT} (?:asks?|has)(?: me)?(?: (?:something|anything|a question|questions))?|"
                    rf"read(?: me)?(?: out)? {CHAT}(?:'s)? questions(?: out loud| to me)?|"
                    rf"(?P<all>(?:keep reading|read)(?: me)?(?: out)? {CHAT}(?: out loud| to me)? while i(?:'m| am)? (?:play|playing|stream|streaming|live)|read every(?:thing in| message in) {CHAT})")
HUSH = re.compile(rf"(?:stop|quit|no more) (?:reading|listening to|watching)(?: me)? {CHAT}(?: questions| out loud| to me)?")
LIVE = re.compile(rf"(?P<no>(?:don't|do not|stop|never) )?check(?:ing)? (?:{OF}|my |the )?(?:title|category|stream)(?: and category)? when(?:ever)? i go live(?: any ?more)?")
TELL = re.compile(rf"(?i)(?:tell|say to|write to) {CHAT}(?! ?gpt)(?: that\b|:|,)? (?!(?:to|about|why|what|when|how|who|where|if|a|not)\b)(?P<a>.+)|(?:say|write|post|type) (?P<b>.+?) (?:in|into|to) {CHAT}[.!]?")
SAYS = re.compile(r"(?i)\b(?:twitch|youtube|kick|stream)\b")
ABOUT = re.compile(r"(?i)\b(?:twitch|kick|viewers)\b|\b(?:stream|streaming|live|broadcast)\b.*\b(?:title|category|chat|game|called)\b|\b(?:title|category)\b.*\b(?:stream|live|category|title)\b")
ANY_CHAT = re.compile(r"(?i)\b(?:tell|in|my|read|the) chat\b")         # about his stream only once he has one
TALKS = {"discord.exe", "whatsapp.exe", "whatsapp.root.exe", "telegram.exe", "slack.exe", "ms-teams.exe", "teams.exe", "signal.exe", "claude.exe", "chatgpt.exe"}      # there "the chat" is another one
TALKS_ON = re.compile(r"(?i)\b(?:discord|whatsapp|messenger|telegram|slack|teams|instagram|google chat|claude|chatgpt|gemini)\b")       # the same in a browser, by its title

flat = lambda x: " ".join(words.clean(str(x)))
joined = lambda x: flat(x).replace(" ", "")
bare = lambda x: words.shown(x).replace("\u034f", "").strip()         # Twitch puts that mark behind a message that was sent twice


def clean(text):
    """A title from what he said: without the quotes he may have typed, and with a capital."""
    text = text.strip()
    text = text[:-1] if text[-1:] in (".", ",") and text[-3:] != "..." else text
    text = text.strip("\"\u201c\u201d").strip()
    return text[:1].upper() + text[1:] if re.match(r"[^\W\d_][^A-Z]*\b", text) and text.split()[0].islower() else text


def short(text, most=200):
    return text if len(text) <= most else text[:most].rsplit(" ", 1)[0] + "..."


def key(url):
    """(site, whose) when this is his dashboard, or nothing."""
    return next(((s, m[1] or "") for s, x in SITES.items() if (m := re.match(x.mine, url or ""))), None)


def talks(url):
    """(site, channel) when a chat can be on this page. The channel is "" where the address does not say it."""
    return next(((s, next(filter(None, m.groups()), "")) for s, x in SITES.items() if (m := re.match(x.chat, url or ""))), None)


field = lambda r: r["role"] in ("Edit", "ComboBox") and r.get("web") and not OTHER.search(r["label"])
saves = lambda r: r["role"] == "Button" and SAVE.fullmatch(bare(r["label"]))


class Sheet(page.Page):
    """A page with his form. In a small window the category or the button is often scrolled out of sight; those count as well, and are brought into view when they are used."""
    PARTS = (lambda r: field(r) and TITLE.search(r["label"])), (lambda r: field(r) and CATEGORY.search(r["label"])), saves

    def once(self):
        super().once()
        lacks = [part for part in self.PARTS if not any(map(part, self.body))]
        if self.doc and 0 < len(lacks) < len(self.PARTS):
            a, has = page.client(), {r["id"] for r in self.body}
            try:
                rows = page.rows_of(self.doc.FindAllBuildCache(4, a.CreatePropertyCondition(page.OFF, True), a.wanted), self.known_page, True)
            except comtypes.COMError:
                raise Stop("the page changed while it was read")
            self.body += [r for r in rows if r["id"] not in has and any(part(r) for part in lacks)]
        return self


def form_in(body):
    """The box for the title and the one for the category among what a page shows, or nothing."""
    boxes = [r for r in body if field(r)]
    titles = [r for r in boxes if TITLE.search(r["label"])]
    if len(titles) > 1:
        raise Trouble("there are two boxes for a title on that page, and I cannot tell which one viewers see")
    return Site(title=titles[0], category=next((r for r in boxes if r is not titles[0] and CATEGORY.search(r["label"])), None)) if titles else None


def fit(want, names):
    """The category he means among those the site offers. Between two it never guesses."""
    w = set(flat(want).split())
    for test in (lambda n: flat(n) == flat(want), lambda n: joined(n) == joined(want), lambda n: w and w <= set(flat(n).split())):
        if hits := [n for n in dict.fromkeys(names) if test(n) and words.same_numbers(want, n)]:
            return hits[0] if len(hits) == 1 else None
    return None


def digits(text):
    """"Counter-Strike two" is written with a 2."""
    return re.sub(r"(?i)\b(two|three|four|five|six|seven|eight|nine)$", lambda m: str(reflex.number(m[1].casefold())), text)


def beside(a, b):
    """Do these two boxes stand in one line?"""
    return min(a[3], b[3]) - max(a[1], b[1]) > .4 * min(a[3] - a[1], b[3] - b[1])


def lines(items, site):
    """What a chat shows, the newest last: [(who, what)]. items: (kind, name, class, id, box) of everything in it, in the order of the page. An emote counts by its name.
    What belongs to a message stands behind its name or right under that; badges and the time stand before it."""
    out, who, home, bits, wait = [], "", None, [], False       # home: where that name stands; wait: the next text is a name

    def done():
        if who and bits:
            out.append((who, bare(" ".join(x for x, _ in bits))))
    for kind, name, cls, id_, box in items:
        name = bare(name)
        if site.edge.search(cls) or site.edge.search(id_):
            done()
            who, bits = "", []
        elif site.name.search(id_) and not name:                    # YouTube: the name is the text in it
            wait = True
        elif name and (wait and kind == 50020 or kind in (50000, 50020) and (site.name.search(cls) or site.name.search(id_))):
            while bits and beside(bits[-1][1], box) and bits[-1][1][0] < box[0]:
                bits.pop()
            done()
            who, home, bits, wait = name.strip(" :"), box, [], False
        elif who and name and kind in (50006, 50020) and not page.inside(box, home):        # not the name once more, as the text of its button
            last = bits[-1][1] if bits else home
            if beside(last, box) or 0 <= box[1] - last[3] < .6 * (home[3] - home[1]):
                bits += [(name, box)] if name != ":" else []
            else:                                                   # what stands further down is not part of the chat
                done()
                who, bits = "", []
    done()
    return out


def fresh(had, now):
    """The lines that have come in since. A chat moves up, and old lines leave at the top or are taken out by a moderator, mostly the newest: then the last one that is still there counts."""
    for end in range(len(had), 0, -1):
        for most in dict.fromkeys((end, 4, 2, 1)):
            for i in range(len(now), 0, -1):
                n = min(i, end, most)
                if now[i - n:i] == had[end - n:end]:
                    return now[i:]
    return now


def question(text, mine):
    """Does a viewer ask the streamer something? Not what is said to somebody else in the chat, and not "???"."""
    to = re.match(r"@([\w-]+)", text)
    return "?" in text and len(flat(re.sub(r"@[\w-]+", "", text)).split()) > 1 and (not to or not mine or to[1].casefold() == mine.casefold())


class Onair:
    WHOLE = True                                # quick gets his words as they are: a title keeps its capitals and marks
    DO, PROMPT = {"onair"}, ""                  # the planner is told in seen, and only when he talks about his stream
    STEPS = """What viewers of his stream see, done in his own browser. These steps ask him with the exact text, so never type or press it yourself:
{"do":"onair","act":"info","title":"...","category":"..."}   only what he wants changed. "site":"twitch", "youtube" or "kick" if he named one.
{"do":"onair","act":"look"}  the title and category now.  {"do":"onair","act":"chat"}  the last lines of his chat.  {"do":"onair","act":"say","text":"..."}  a message in it, as he would write it.
{"do":"onair","act":"listen","to":"questions"}  reads out what his chat asks from now on; "all" or "off"."""

    def __init__(self, host):
        self.host, self.file, self.lock = host, Path(host.data) / "stream.json", threading.RLock()
        self.on, self.off, self.came, self.looks = None, threading.Event(), "", None        # on: which chat is listened to, and for what
        try:
            self.state = {k: v for k, v in dict(json.loads(self.file.read_text("utf-8"))).items() if isinstance(v, (str, bool))}
        except (OSError, ValueError, TypeError):
            self.state = {}

    def note(self, **new):
        """Where he streams, so that he says it once."""
        now = self.state | new
        if now != self.state:
            self.state = now
            try:
                pc.keep(self.file, json.dumps(now))
            except (OSError, Trouble) as e:     # it is known until he closes the program
                self.host.log("note", text=f"stream.json: {e!r}"[:200])

    def over(self):
        """Did he say stop? That ends what he asked for. The look at the title when he goes live ends when he wants something himself: both would work in the same browser."""
        return bool(self.host.s.active) if threading.current_thread() is self.looks else self.host.terppilot.halted

    def check(self):
        if threading.current_thread() is not self.looks:
            self.host.terppilot.check()
        elif self.over():
            raise Trouble("he wants something else now")

    # ---- his browser -----------------------------------------------------------
    def browsers(self):
        """His browser windows that are showing, the one used last first. Not the private ones: nobody is signed in there."""
        return [self.host.desktop.at(x) for x in self.host.desktop.windows() if x["app_name"].casefold() in reflex.BROWSERS and not x["minimized"]
                and not reader.PRIVATE.search(x["title"]) and not sent.BOOK.shut(x["window_id"]) and not privacy.names.shut(x["window_id"])]

    def named(self, step, said=None):
        """The site he said, if he said one. "Open YouTube" may have been another request, a minute ago."""
        words_ = " ".join((said or getattr(self.host, "order", "") or self.host.said or "").replace("\u2019", "'").split())
        for x in filter(None, map(step.get, ("title", "category", "text"))):       # "Kick back and relax" is a title and no site
            words_ = re.sub(re.escape(str(x)), " ", words_, flags=re.I)
        said = [s for s in SITES if s == str(step.get("site") or "").casefold()] or [s for s in SITES if re.search(rf"(?i)\b{s}\b", words_)]
        return said[0] if len(said) == 1 else None

    def site(self, step):
        """Which one he means: what he says, what is open, what it was last time."""
        site = self.named(step) or next((k[0] for x in self.browsers() if (k := key(page.address(x.at["window_id"])))), None) or self.state.get("site") or self.named(step, self.host.said)
        if site not in SITES:
            raise Trouble("I do not know yet where you stream. Say it once with Twitch, YouTube or Kick in it")
        return site

    def window(self, site):
        """A window of his browser to work in: the one with his dashboard, or else the last one. While he is in one window of Firefox, its others come last, see gecko.raised."""
        behind = lambda x: getattr(x, "fox", False) and gecko.elsewhere(x.at["window_id"])
        some = lambda: sorted((x for x in self.browsers() if page.tabs(x.at["window_id"])), key=lambda x: ((key(page.address(x.at["window_id"])) or [""])[0] != site, behind(x)))
        if not (found := some()):
            if gaming.games.at(page.u.GetForegroundWindow()):
                raise Trouble("I need your browser for that. Open it behind the game, then ask me again")
            self.host.desktop.go(SITES[site].home)
            found = some()
        if not found:
            raise Trouble("I need a window of your browser for that. Open it, then ask me again")
        return found[0]

    @contextlib.contextmanager
    def aside(self, window, url):
        """A new tab in that window, which stays where it is. Afterwards the tab is closed and his own shows again."""
        hwnd, new = window.at["window_id"], None
        showing = lambda: next((t for t in page.tabs(hwnd) if t["selected"]), {})
        undo.until(lambda: not habits.by_hand(hwnd, 400), 2)        # what he types at this moment would go into the new tab
        had, was = {t["id"] for t in page.tabs(hwnd)}, showing().get("id")
        side = Sheet(window.hands, window.at["pid"], hwnd)
        side.app, side.quit = window.app, self.over
        try:
            side.chord("ctrl+t")
            if not undo.until(lambda: showing().get("id", was) not in had, 2):
                raise Trouble("your browser did not open another tab")
            new = side.mine = showing()["id"]
            self.check()
            try:
                side.visit(url)
            except Stop:
                self.check()                    # he said stop while the address was typed: then that is all
                raise
            yield side
        except comtypes.COMError:
            raise Trouble("your browser does not answer")
        finally:
            self.shut(side, new or next((t["id"] for t in page.tabs(hwnd) if t["id"] not in had and t["selected"]), None), was)

    @staticmethod
    def leaves(side):
        """The button that is ready in the browser's own question whether to leave a page."""
        return next((r for r in side.body if r.get("win") and r["role"] == "Button" and r["focused"]), None) if side.steady().asks else None

    def shut(self, side, id_, was):
        """Close the tab that was opened here, never another one. When the browser asks whether to leave the page, that is about what was typed here."""
        hwnd = side.at["window_id"]
        find = lambda i: next((t for t in page.tabs(hwnd) if t["id"] == i), None)
        try:
            if id_ is None or not (mine := find(id_)):
                return
            here = mine["selected"]
            side.close_that(id_)
            end = time.perf_counter() + 3
            again = end - 2.5
            while find(id_) and time.perf_counter() < end:
                time.sleep(.05)
                if leave := self.leaves(side):
                    side.click(leave)
                    undo.until(lambda: not find(id_), 1)
                elif time.perf_counter() > again:
                    again += .8
                    side.close_that(id_)
            shows = lambda: (t := find(was)) and t["selected"]
            if here and not find(id_) and find(was) and not undo.until(shows, .3):
                side.click(find(was))
        except (Stop, comtypes.COMError):       # the window went away
            pass

    def front(self, side):
        """The tab that was opened here is the one that shows, also after he went somewhere else in that window: keys and presses land in whatever shows."""
        find = lambda: next((t for t in page.tabs(side.at["window_id"]) if t["id"] == side.mine), None)
        if not (mine := find()):
            raise Trouble("the tab I worked in was closed. Look at your stream before you ask again")
        if not mine["selected"]:
            side.click(mine)
            if not undo.until(lambda: (t := find()) and t["selected"], 2):
                raise Trouble("the tab I worked in did not come up again. Look at your stream before you ask again")
        return side.steady()

    # ---- title and category ----------------------------------------------------------
    @contextlib.contextmanager
    def dashboard(self, site):
        """The form with his title, opened and read: gives (the page, the form)."""
        x, window = SITES[site], self.window(site)
        open_ = key(page.address(window.at["window_id"])) or ("", "")
        whose = open_[1] if open_[0] == site else ""
        whose = whose or self.state.get("site") == site and self.state.get("name") or ""
        with gecko.raised(self.host, window, threading.current_thread() is not self.looks), self.aside(window, x.form.format(whose) if x.form and whose else x.home) as side:
            if x.form and not whose:
                still = staying(side)

                def came():
                    self.check()
                    self.signed_in(side.steady(), x)
                    return (key(side.url) or ("", ""))[1]
                whose = undo.until(came, 12)
                if not whose:
                    raise Trouble(f"{x.called} did not open your dashboard")
                visits(side, x.form.format(whose), still)
            try:
                form = self.form(side, x)
            except Trouble:
                self.note(name="")              # he may use another account now: next time his dashboard says which
                raise
            self.note(site=site, name=whose)
            side.whose = whose
            yield side, form

    @staticmethod
    def signed_in(side, x):
        if LOGIN.match(side.url or "") or handover.wall(side):
            raise Trouble(f"{x.called} wants you to sign in first. Do that in your browser, then ask me again")

    def form(self, side, x, wait=15):
        """Wait until the form is there and the site has filled it in. Where it lies behind an Edit button, that is pressed."""
        begun, last, since, pressed = time.perf_counter(), None, 0, 0
        while (now := time.perf_counter()) < begun + wait:
            self.check()
            self.signed_in(side.steady(), x)
            if form := form_in(side.body):
                seen = self.says(side, form)
                if seen != last:
                    last, since = seen, now
                elif now - since > (.25 if seen[0] else 1.5) and not side.loading():       # an empty title may only not have arrived yet
                    return form
            elif now - pressed > 5 and not side.loading():
                edit = [r for r in side.body if r["role"] == "Button" and r["enabled"] and EDIT.fullmatch(bare(r["label"]))]
                if len(edit) == 1:
                    side.click(edit[0])
                    pressed = now
            time.sleep(.08)
        raise Trouble(f"I do not find the box for the title on {x.called}'s page")

    @staticmethod
    def says(side, form):
        return bare(side.value_of(form.title)), bare(side.value_of(form.category)) if form.category else ""

    def stands(self, side, name):
        """Is that the category in the form? It is in the box, or on a card beside the empty box."""
        form = form_in(side.body)
        now = form and self.says(side, form)[1]
        return flat(now) == flat(name) if now else any(flat(r["label"]) == flat(name) for r in side.body if r["role"] != "ListItem")

    def pick(self, side, box, want, x):
        """Type into the box for the category, and take the one that is meant from the list that comes. Gives its exact name."""
        names = []
        for text in dict.fromkeys((want, digits(want))):
            old = {r["id"] for r in side.steady().body}
            side.set({**box, "role": "Edit"}, text)          # only typed: the choice is made here, where its whole name is seen
            rows, last, since, end = [], [], 0, time.perf_counter() + 5
            while time.perf_counter() < end and not (last and time.perf_counter() - since > .5):      # the list still changes while the site is looking
                self.check()
                time.sleep(.06)
                rows = [r for r in side.steady().body if r["role"] == "ListItem" and r["selected"] is not None and r["id"] not in old and r["label"]]
                if [r["label"] for r in rows] != last:
                    last, since = [r["label"] for r in rows], time.perf_counter()
            names = last or names
            if not (name := fit(text, last) or (last[0] if len(last) == 1 and words.same_numbers(digits(text), last[0]) else None)):
                continue
            row = next(r for r in rows if r["label"] == name)
            if side.named(row) != name:
                raise Trouble("the list of categories changed while I was choosing. Ask me again")
            side.click(row)
            if not undo.until(lambda: self.stands(side.steady(), name) and all(r["id"] != row["id"] for r in side.body), 2):
                raise Trouble(f"{x.called} did not take {name}, so nothing was changed")
            return name
        raise Trouble(f"which category? {x.called} has {system.listed(names[:4])}" if names else f"{x.called} finds no category for {want[:40]}")

    def change(self, site, title="", category="", ours=None):
        """ours: what has to stand there now, when something of ours is put back."""
        x, title = SITES[site], bare(title)
        if x.most and len(title) > x.most:
            raise Trouble(f"that title has {len(title)} characters, and {x.called} takes {x.most}. Say a shorter one")
        with self.lock, self.dashboard(site) as (side, form):
            had = self.says(side, form)
            if ours and any(a and b and flat(a) != flat(b) for a, b in zip(ours, had)):
                raise undo.Left(f"You changed it on {x.called} since, so I left it.")
            if category and not form.category:
                raise Trouble(f"I find no box for the category on {x.called}'s page" + (", only for the title" if title else ""))
            title = "" if title == had[0] else title
            category = "" if had[1] and flat(category) == flat(had[1]) else category
            if not title and not category:
                undo.note(self.host, "other", "", undo.gone("That was like this before you asked."))
                self.came = f"That is what {x.called} shows already."
                return self.came
            if category:
                category = self.pick(side, form.category, category, x)
                form = form_in(side.steady().body) or form
            if title:
                side.set(form.title, title)
            now = self.says(side, form)
            if now[0] != (title or had[0]):
                raise Trouble(f"the box for the title says {now[0][:60]!r} instead, so nothing was changed")
            what = "title and category" if title and category else "title" if title else "category"
            shown = json.dumps(title, ensure_ascii=False) + (f", in {category}" if category else "") if title else category
            if not self.host.approve(f"Change the {x.called} {what} of {side.whose}" if side.whose else f"Change your {x.called} {what}", shown):          # always: everybody who watches sees it. An editor has more than one channel
                raise No("you said no")
            self.check()
            form = form_in(self.front(side).body)
            if not form or self.says(side, form) != now or category and not self.stands(side, category):
                raise Trouble("the page changed while I asked, so nothing was saved. Ask me again")
            save = [r for r in side.body if saves(r)]
            if len(save) != 1 or not side.awake(save[0]):
                raise Trouble(f"I do not find the button that saves on {x.called}'s page, so nothing was changed")
            both, blind = f"your {x.called} {what}", title and not had[0] or category and not had[1]
            side.click(save[0])                 # once. What came of it is read, and it is never pressed again
            undo.note(self.host, "other", f"I changed {both}, and I could not see what it was before." if blind else both,      # now: he may say stop while the site is saving
                      None if blind else lambda: self.change(site, title and had[0], category and had[1], (title, category)) and None)
            self.kept(side, x, title, category)
        self.came = f"{undo.big(both)} {'are' if ' and ' in what else 'is'} {shown} now."
        return self.came

    def kept(self, side, x, title, category):
        """What the site has now, from the form opened afresh. A site takes a moment to save, so it is asked more than once before this is called a failure."""
        undo.until(lambda: not form_in(side.steady().body) or not any(saves(r) and r["enabled"] for r in side.body), 1.5)
        for wait in (.3, 1.5, 3):
            time.sleep(wait)
            self.front(side)
            try:
                side.travel("reload")
            except Stop:                        # the browser asks whether to leave, or the page is slow: both show below
                pass
            time.sleep(.3)
            if self.leaves(side):
                raise Trouble(f"I pressed the button, but {x.called} has not saved it. Look there before you ask again")
            now = self.says(side, self.form(side, x))
            if (not title or now[0] == title) and (not category or self.stands(side, category)):
                return
        raise Trouble(f"I pressed the button, but {x.called} still shows {now[0][:60]!r}" + (f" in {now[1]}" if now[1] else "") + ". Look there before you ask again")

    def look(self, site):
        with self.lock, self.dashboard(site) as (side, form):
            return self.says(side, form)

    # ---- the chat --------------------------------------------------------------------
    def chats(self, site=None):
        """Windows that can show a chat: [(is it his own, site, channel, window)], his own first, then the one used last."""
        out, mine = [], (self.state.get("site"), (self.state.get("name") or "").casefold())
        for x in self.browsers():
            found = talks(url := page.address(x.at["window_id"]))
            if found and site in (None, found[0]) and not privacy.names.shut(x.at["window_id"], url):
                out.append((bool(key(url)) or bool(found[1]) and (found[0], found[1].casefold()) == mine, *found, x))
        return sorted(out, key=lambda c: not c[0])

    @staticmethod
    def seen(hwnd, site):
        """The lines that chat shows now."""
        a, x = page.client(), SITES[site]
        doc = page.awake(a.ElementFromHandle(hwnd), hwnd)
        if not doc or (talks(doc.GetCurrentPropertyValue(page.VALUE) or "") or [""])[0] != site:
            raise Trouble("the chat is not showing any more")
        if x.list:
            doc = doc.FindFirst(4, a.CreatePropertyConditionEx(page.CLASS, x.list, 2)) or doc
        ask = a.CreateCacheRequest()
        for p in (page.NAME, page.KIND, page.CLASS, page.AUTO, page.RECT):
            ask.AddProperty(p)
        ask.TreeFilter = a.RawViewCondition
        found, items = doc.FindAllBuildCache(4, a.CreatePropertyCondition(page.OFF, False), ask), []
        for e in map(found.GetElement, range(found.Length)):
            b = e.CachedBoundingRectangle
            items.append((e.CachedControlType, e.CachedName or "", e.CachedClassName or "", e.CachedAutomationId or "", (b.left, b.top, b.right, b.bottom)))
        return lines(items, x)

    def open_chat(self, step):
        """The chat he means, as in chats, and the lines it shows."""
        for c in self.chats(self.named(step)):
            try:
                got = self.seen(c[3].at["window_id"], c[1])
            except (Trouble, comtypes.COMError):
                continue
            if not got and c[1] == "youtube" and page.fox(c[3].at["window_id"]):
                raise Trouble("Firefox does not say who wrote what in YouTube's chat, so I cannot work with it there. Open the chat in Chrome or Edge")
            if got or c[0]:
                return c, got
        raise Trouble("your chat is not showing in any window. Open it in a window of its own, it may lie behind the game")

    @staticmethod
    def where(own, site, channel):
        return f"your {SITES[site].called} chat" if own else f"the {SITES[site].called} chat" + (f" of {channel}" if channel else "")

    def do_chat(self, step):
        (*whose, _), got = self.open_chat(step)
        if not got:
            return f"Nobody has written in {self.where(*whose)} yet."
        if step.get("sum") and len(got) > 6:
            asks = "\n".join(json.dumps(x, ensure_ascii=False) for x in got[-40:])
            return helper.ask(self.host, "These are the last messages in the live chat of a streamer, each with who wrote it. In at most two short spoken sentences, tell the streamer what the chat is about. "
                                               f"If somebody asks the streamer something, say who and what. No list.\n{asks}", lambda new: 0 < len(new) < 600)["final"].strip()
        self.host.quote(" ".join(f"{who}: {short(text)}{'' if text[-1:] in '.?!' else '.'}" for who, text in got[-5:]))         # other people's words, word for word

    def do_listen(self, step):
        to = str(step.get("to") or "questions").casefold()
        if to == "off":
            was, self.on = self.on, None
            return "Okay, I stopped reading your chat." if was else "I was not reading your chat."
        (own, site, channel, x), got = self.open_chat(step)
        self.check()                        # Stop may have arrived while the chat was opening
        self.on = mine = Site(all=to == "all", site=site, channel=channel or self.state.get("name") or "", hwnd=x.at["window_id"], had=got)
        threading.Thread(target=self.listen, args=(mine,), daemon=True).start()
        return f"Okay, I read you {self.where(own, site, channel) if mine.all else 'what ' + self.where(own, site, channel) + ' asks'}. Say stop reading chat to end it."

    def listen(self, mine):
        """Every two seconds, while that chat is showing. What comes in while he talks or is busy waits; of too much only the newest is read."""
        said, waits, lost, more = collections.deque(maxlen=300), [], 0, 0
        while not self.off.wait(.5 if waits else 2) and self.on is mine:
            try:
                now = self.seen(mine.hwnd, mine.site)
                new, mine.had, lost = fresh(mine.had, now), now or mine.had, 0
            except (Trouble, comtypes.COMError, OSError):
                lost += 1
                if lost == 5 and self.on is mine:       # never retire a replacement listener
                    self.on = None
                    self.host.say("Your chat is not showing any more, so I stopped reading it.")
                continue
            new = [x for x in new if x not in said and x[0].casefold() not in BOTS | {mine.channel.casefold()} and not x[1].startswith("!") and (mine.all or question(x[1], mine.channel))]
            said += new
            waits += new
            more, waits = more + max(0, len(waits) - 3), waits[-3:]
            if waits and self.on is mine and not self.host.engaged:
                self.host.quote((f"{more} more before that. " if more else "") + " ".join(f"{who}{':' if mine.all else ' asks:'} {short(text)}" for who, text in waits))
                waits, more = [], 0

    @staticmethod
    def box(x):
        """Where a message for the chat is typed: by what the sites call it, never just any box."""
        found = [r for r in x.body if r["role"] == "Edit" and r["enabled"] and BOX.search(f"{x.called(r)} {r['hint']}")]
        if len(found) != 1:
            raise Trouble("I can read that chat, but there is no box to write in. Are you signed in there?")
        return found[0]

    def do_say(self, step):
        text = bare(step.get("text") or "")
        if not text:
            raise Trouble("say what to write")
        if text[0] in "/.!\\":
            raise Trouble("that would be a command for the chat and not a message, so I leave it to you")
        (*whose, x), _ = self.open_chat(step)
        site, where, hwnd = SITES[whose[1]], self.where(*whose), x.at["window_id"]
        if len(text) > site.long:
            raise Trouble(f"that has {len(text)} characters, and the chat takes {site.long}")
        box = self.box(x.steady())
        address, target = x.url, box["id"]
        if talks(address) != tuple(whose[1:]):
            raise Trouble("the chat changed, so nothing was sent. Ask me again")
        if x.value_of(box):
            raise Trouble("there is something of yours in the box of the chat already, so I leave it alone")
        if not self.host.approve(f'Send "{text}" to {where}'):      # always, and to the letter
            raise No("you said no")

        def current():
            now = self.box(x.steady())
            if x.url != address or now["id"] != target:
                raise Trouble("the page or the box of the chat changed, so nothing was sent. Ask me again")
            return now

        self.check()
        if x.value_of(current()):
            raise Trouble("the box of the chat changed while I asked, so nothing was sent. Ask me again")
        had = self.seen(hwnd, whose[1])
        box = current()
        if x.value_of(box):
            raise Trouble("the box of the chat is no longer empty, so nothing was sent")
        self.check()
        x.set(box, text)
        box = current()
        if bare(x.value_of(box)) != text:
            raise Trouble("the box of the chat does not say exactly that, so nothing was sent. It is still in there")
        send = [r for r in x.body if r["role"] == "Button" and r["enabled"] and SEND.fullmatch(bare(r["label"])) and r["at"][0] >= box["at"][0] and box["at"][1] - 20 <= r["at"][1] < box["at"][3] + 90]
        self.check()
        x.click(send[0]) if len(send) == 1 else x.key("enter", stay=self.check)          # once
        undo.note(self.host, "other", f"I wrote {short(text, 60)!r} in {where}")
        if not undo.until(lambda: not x.value_of(box), 4):
            raise Trouble("the chat did not take it. It still stands in its box")

        def shows():
            try:
                return any(t == text or flat(t) == flat(text) != "" for _, t in fresh(had, self.seen(hwnd, whose[1])))
            except (Trouble, comtypes.COMError):        # the page is gone; what was sent is sent
                return False
        there = undo.until(shows, 4)
        self.came = f"Sent to {where}." if there else f"It went off, but I do not see it in {where} yet. The chat may be slowed down or only for followers."
        return self.came

    # ---- the rest of the steps ---------------------------------------------------------
    def do_info(self, step):
        title, category = (str(step.get(k) or "") for k in ("title", "category"))
        if not title and not category:
            raise Trouble("say the new title or category")
        return self.change(self.site(step), title, category)

    def do_look(self, step):
        site = self.site(step)
        self.came = f"Your {SITES[site].called} title is " + self.told_of(self.look(site)) + "."
        return self.came

    @staticmethod
    def told_of(seen):
        return (json.dumps(seen[0], ensure_ascii=False) if seen[0] else "empty") + (f", in {seen[1]}" if seen[1] else "")

    def do_check(self, step):
        self.note(check=bool(step.get("on")))
        return "Okay, when OBS goes live I tell you which title viewers see." if step.get("on") else "Okay, I do not look at your title when you go live."

    def serve(self, step, window=None):
        do = getattr(self, "do_" + str(step.get("act") or "").casefold(), None)
        if not do:
            raise Trouble(f"there is no {step.get('act')!r} for onair")
        self.came = ""
        return do(step)

    # ---- he goes live ------------------------------------------------------------------
    def began(self):
        """OBS went live a moment ago, by whatever button. Yesterday's title is what is forgotten most."""
        if self.state.get("site") in SITES and self.state.get("check", True) and not (self.looks and self.looks.is_alive()):
            self.looks = threading.Thread(target=self.first_look, args=(self.state["site"],), daemon=True)
            self.looks.start()

    def first_look(self, site):
        """It waits until nothing else is going on, and leaves his browser alone while he is in it."""
        try:
            free = lambda: not self.host.engaged and all(x.at["window_id"] != page.u.GetForegroundWindow() for x in self.browsers())
            for _ in range(60):                 # a game is starting: once a second is enough
                if self.off.is_set() or (now := free()):
                    break
                self.off.wait(1)
            if self.off.is_set() or not now or not any(page.tabs(x.at["window_id"]) for x in self.browsers()):
                return
            seen, game = self.look(site), obs.game() if gaming.games.at(page.u.GetForegroundWindow()) else ""
            a, b = joined(seen[1]), joined(game)
            other = a and b and a not in b and b not in a and not {x for x in flat(game).split() if len(x) > 3} & set(flat(seen[1]).split())
            self.host.push(t="note", text=f"Viewers on {SITES[site].called} see the title {self.told_of(seen)}." + (f" But {game} is running." if other else ""))
        except Exception as e:                  # nobody asked for this just now, so trouble with it is not worth a word
            self.host.log("note", text=f"title at the start of the stream: {e!r}"[:200])

    # ---- his words -----------------------------------------------------------------------
    def quick(self, said, window=None):
        if len(said) > 400 or not re.search(r"(?i)title|category|chat|stream|\bgame\b", said):
            return None
        said = END.sub("", START.sub("", " ".join(said.replace("\u2019", "'").split())))
        go, text = lambda act, **more: dict(do="onair", act=act, **more), flat(said)
        if m := LIVE.fullmatch(text):
            return go("check", on=not m["no"])
        if ASKS.fullmatch(text):
            return go("look")
        if HUSH.fullmatch(text) and self.on:
            return go("listen", to="off")
        if (m := next((m for p in PUT if (m := p.fullmatch(said))), None)) and (m.re is not PUT[1] or self.state.get("site") or SAYS.search(said)):       # "set the title to Budget, category Finance" can be any form
            new = {k: clean(v) for k, v in (("title", m.groupdict().get("t")), ("category", m["c"])) if v}
            return None if any(LOOSE.match(x) or MORE.search(x) for x in new.values()) else go("info", more=True, **new)        # more: a title has no clear end
        tell = TELL.fullmatch(said)
        where = said[:tell.start("a")] if tell and tell["a"] else said[tell.end("b"):] if tell else said         # "I might stream later" is the message, not the chat
        if not SAYS.search(where) and (not self.state.get("site") or str(getattr(window, "app", "") or "").casefold() in TALKS or TALKS_ON.search((getattr(window, "at", None) or {}).get("title", ""))):
            return None                         # "the chat" can be any other
        if m := LISTEN.fullmatch(text):
            return go("listen", to="all" if m["all"] else "questions")
        if m := READ.fullmatch(text):
            return go("chat", **(dict(sum=True) if m["sum"] or m["gist"] else {}))
        if tell and not MORE.search(said) and not LOOSE.match(tell["a"] or tell["b"]):
            # The same word can also be the entire message. Preserve the destination separately.
            sites = [s for s in SITES if re.search(rf"(?i)\b{s}\b", where)]
            if len(sites) > 1:
                return None
            return go("say", text=(tell["a"] or tell["b"]).strip("\"\u201c\u201d "), more=True, **(dict(site=sites[0]) if sites else {}))
        return None

    def around(self):
        said = f"{self.host.said or ''} {getattr(self.host, 'asked', '') or ''}"
        return self.STEPS if ABOUT.search(said) or self.state.get("site") and ANY_CHAT.search(said) else ""

    def told(self, s):
        return self.came.rstrip(".") or dict(info="Changed what viewers see", look="Looked at your title", chat="Read your chat", listen="Stopped reading your chat" if s.get("to") == "off" else "Reading your chat",
                                             say="Wrote in your chat").get(s.get("act"), "Noted")

    def stop(self):
        pass                                    # a job asks before every move whether he said stop. "Stop" ends one answer, "stop reading chat" ends the listening

    def close(self):
        self.off.set()

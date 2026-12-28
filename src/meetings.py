"""His video calls. "Mute me", "camera off" and "leave the call" press the right button in Zoom, Teams, Meet, Discord or Slack, whatever
window is in front, and what the button says afterwards is read back. Only that call is muted, so TerpPilot still hears "unmute me".

And whether he is in a call, live, recording or presenting: then what he did not ask for just now is written on the bar and kept, not said.

A button counts only when its whole name is one of those below. "Mute all" and "Mute Anna's microphone" are other buttons.
"""
import ctypes as c
import json
import re
import threading
import unicodedata
from contextlib import contextmanager

import comtypes

import native
import page
import pc
import privacy
import reflex
import tongue
import undo
import veil
from native import u, w
from system import OBS, procs, program, rect, until

APPS = {"zoom.exe": "Zoom", "ms-teams.exe": "Teams", "teams.exe": "Teams", "discord.exe": "Discord", "discordptb.exe": "Discord", "discordcanary.exe": "Discord", "slack.exe": "Slack"}
OTHERS = {"webex.exe": "Webex", "ciscocollabhost.exe": "Webex", "skype.exe": "Skype", "whatsapp.exe": "WhatsApp", "whatsapp.root.exe": "WhatsApp", "telegram.exe": "Telegram", "signal.exe": "Signal"}     # calls too, but their buttons are not known here
WEB = {**{x: x[:-4].capitalize() for x in reflex.BROWSERS}, "msedge.exe": "Edge", "firefox.exe": "Firefox"}
# the address of the page, and the title of its tab when another one is showing
SITES = [("Meet", r"https?://meet\.google\.com/\w", r"Meet(?: [-\u2013] .+)?$"), ("Teams", r"https?://teams\.(?:microsoft\.(?:com|us)|live\.com|cloud\.microsoft)(?:[/:?#]|$)", r".*\bMicrosoft Teams$"),
         ("Zoom", r"https?://(?:[\w-]+\.)*zoom\.us/(?:wc|j)/", r".*\bZoom\b"), ("Discord", r"https?://(?:\w+\.)?discord\.com/", r".*\bDiscord\b"), ("Slack", r"https?://app\.slack\.com/", r".*\bSlack$")]
USES = re.compile(r" [-\u2013] (?:Camera|Microphone)[\w ]* recording\b")        # Chrome and Edge write that behind the title of a tab

# What the buttons are called, without accents, in English, German, Spanish, French, Portuguese and Italian.
MIC, CAM = r"(?:mic|microphone|mikrofon|(?:el |le |o |il )?(?:micro|microfono|microfone|audio|son|som))", r"(?:camera|cam|video|kamera|(?:la |el |a |o |il )?(?:camara|camera|video|videocamera|fotocamera))"
NAMES = {key: re.compile(rule) for key, rule in {
    ("mic", True): rf"mute(?: (?:my )?{MIC}| me)?|turn off (?:my )?{MIC}|turn (?:my )?{MIC} off|stumm(?:schalten)?|{MIC} (?:deaktivieren|ausschalten|stummschalten)|(?:desactivar|silenciar|desactiver|couper|desativar|disattiva) {MIC}|silenciar",
    ("mic", False): rf"unmute(?: (?:my )?{MIC}| me)?|turn on (?:my )?{MIC}|turn (?:my )?{MIC} on|stummschaltung aufheben|{MIC} (?:aktivieren|einschalten)|(?:activar|reactivar|activer|reactiver|retablir|ativar|reativar|attiva|riattiva) {MIC}",
    ("cam", True): rf"turn off (?:my )?{CAM}|turn (?:my )?{CAM} off|stop (?:my )?video|{CAM} (?:deaktivieren|ausschalten|beenden|stoppen)|(?:desactivar|detener|desactiver|arreter|desativar|parar|interromper|disattiva|interrompi) {CAM}",
    ("cam", False): rf"turn on (?:my )?{CAM}|turn (?:my )?{CAM} on|start (?:my )?video|{CAM} (?:aktivieren|einschalten|starten)|(?:activar|iniciar|activer|demarrer|ativar|attiva|avvia) {CAM}",
    ("hand", True): r"lower (?:your |my )?hand|hand senken|bajar la mano|baisser la main|(?:abaixar|baixar) a mao|abbassa la mano",
    ("hand", False): r"raise (?:your |my )?hand|hand heben|(?:levantar|alzar) la mano|lever la main|levantar a mao|alza la mano",
    ("stay", None): r"just leave(?: the)? (?:call|meeting)|nur (?:den anruf|die besprechung) verlassen",        # beside "end it for everyone"
    ("leave", None): r"leave(?: (?:the )?(?:call|meeting|huddle))?|disconnect|hang up|(?:(?:den )?anruf |(?:die )?besprechung |(?:das )?meeting )?verlassen|auflegen|verbindung trennen"
                     r"|salir(?: de la (?:llamada|reunion))?|(?:abandonar|dejar) la (?:llamada|reunion)|colgar|desconectar|quitter(?: l.appel| la reunion)?|raccrocher|se deconnecter"
                     r"|sair(?: da (?:chamada|reuniao|ligacao))?|desligar|(?:abbandona|esci)(?: (?:la |dalla )?(?:chiamata|riunione))?|disconnetti",
    ("end", None): r"end|beenden|finalizar|terminer|encerrar|termina",              # what the host of a Zoom meeting has instead of Leave, with the choice behind it
    ("all", None): r"end (?:the )?(?:call|meeting)(?: for (?:all|everyone))?|(?:meeting|besprechung|anruf)(?: fur alle)? beenden|(?:finalizar|terminar) (?:la )?(?:llamada|reunion)(?: para todos)?"
                   r"|(?:terminer|mettre fin a) (?:l.appel|la reunion)(?: pour tous)?|encerrar (?:a )?(?:chamada|reuniao)(?: para todos)?|termina (?:la )?(?:chiamata|riunione)(?: per tutti)?",
    ("more", None): r"(?:more )?leave options|more options for leaving",            # Teams keeps "End meeting" behind it
    ("host", None): r"host controls|organisatorsteuerung|controles del anfitrion|commandes de l.organisateur|controles do anfitriao|controlli per l.organizzatore",
    ("join", None): r"join(?: now| meeting| call)?|ask to join|jetzt teilnehmen|teilnahme anfragen|unirse ahora|solicitar unirme|participer|participar agora|partecipa",
}.items()}
KEYS = re.compile(r"\s*[(\[][^()\[\]]*[)\]]\s*$|,? *\bcurrently .*$|,? *\b(?:alt|ctrl|strg|shift|maj|umschalt|cmd)\b ?\+.*$|[\s.,\u200e]+$")
THING = dict(mic="microphone", cam="camera", hand="hand")
IS = dict(mic=("muted", "on"), cam=("off", "on"), hand=("down", "up"))
REJOIN = {"rejoin", "rejoin meeting", "rejoin call", "wieder teilnehmen", "volver a unirse", "rejoindre \u00e0 nouveau", "participar novamente", "partecipa di nuovo"}
HUDDLE = {"join huddle", "join the huddle", "start huddle", "start a huddle"}
CHANNEL = re.compile(r"https://app\.slack\.com/client/T[A-Z0-9]+/[CG][A-Z0-9]+/?(?:\?[^#]*)?")

# ---- his words -------------------------------------------------------------
IN = r"(?: (?:in|on|for|from) (?:my |the )?(?:google |microsoft )?(zoom|teams|meet|discord|slack)(?: call| meeting| huddle)?| (?:in|on|for) (?:the|this|my) (?:call|meeting|huddle))?(?: (?:now|please|right now))?"
CALL = r"(?:(?:google |microsoft )?(zoom|teams|meet|discord|slack) )?(?:video )?(?:call|meeting|huddle|voice chat|voice channel)"
LENS = r"(?:(?:my |the )?(?:camera|cam|webcam)|my video)"
ASKS = [(re.compile(rf"(?:{x}){IN}"), act) for x, act in (
    (r"mute (?:me|myself)|(?:put|set) (?:me|myself) on mute|go on mute", "mute"), (r"unmute (?:me|myself)|take me off mute", "unmute"),
    (r"mute (?:my |the )?(?:mic|microphone)|turn (?:off (?:my|the) (?:mic|microphone)|(?:my|the) (?:mic|microphone) off)|(?:mic|microphone) off", "mute mic"),
    (r"unmute (?:my |the )?(?:mic|microphone)|turn (?:on my (?:mic|microphone)|my (?:mic|microphone) (?:back )?on)|(?:mic|microphone) on", "unmute mic"),
    (rf"(?:turn |switch )?{LENS} off|(?:turn off|switch off|shut off|kill|stop) {LENS}", "camera off"), (rf"(?:turn |switch )?{LENS} (?:back )?on|(?:turn on|switch on|start) {LENS}", "camera on"),
    (r"(?:raise|put up) my hand|put my hand up", "raise hand"), (r"(?:lower|put down|take down) my hand|(?:put|take) my hand down", "lower hand"),
    (r"am i (?:muted|unmuted|on mute)", "muted"), (r"(?:is )?my (?:mic|microphone) (?:muted|on|off)", "muted mic"), (rf"is {LENS} (?:on|off)|am i on camera|can they see me", "seen"))]
LEAVE = re.compile(rf"(?:leave|exit|quit|get out of|get me out of|drop out of) (?:(?:the|this|my) )?{CALL}(?: (?:now|please))?|leave (zoom)")      # "quit zoom" closes the program
END = re.compile(rf"(?:end|close|finish) (?:(?:the|this|my) )?{CALL} for (?:everyone|everybody|all)(?: of us)?(?: (?:now|please))?|(?:end|finish) (?:(?:the|this|my) )?(?:(zoom|teams|meet|discord|slack) )?(?:meeting|huddle)")
ALOUD = re.compile(r"(?:talk|speak|say it)(?: to me)? anyways?|you can (?:talk|speak) (?:in|during) (?:this|my) (?:calls?|meetings?)")
WRITE = re.compile(r"(?:do not|don't|stop) (?:talk|talking|speak|speaking) (?:in|during) (?:(?:the|this|my) )?(?:calls?|meetings?)|write (?:it )?instead of (?:talking|speaking)")
MISSED = re.compile(r"what(?: else)? (?:came in|did i miss|have i missed)(?: meanwhile| while i was (?:in the (?:call|meeting)|live|busy|away))?|read (?:me )?what came in")
# His own words for it. "Play the video" switches no camera on, "leave a comment" leaves no call, and "don't unmute me" is no order: those ask
OPENS = r"(?=.*\b(?:on|start|enable|activate|open)\b).*"
OWN = {"unmute": rf"\bunmute|\boff mute|{OPENS}\b(?:mic|microphone)\b", "camera on": rf"{OPENS}\b(?:camera|cam|webcam|my video)\b",
       "leave": r"\b(?:leave|exit|quit|out|off)\b.*\b(?:call|meeting|huddle|voice (?:chat|channel)|zoom|teams|meet|discord|slack)\b|\bhang up\b"}
NOT = re.compile(r"\b(?:not|never|dont|without)\b|n't\b", re.I)
DOES = {"mute": ("mic", False), "unmute": ("mic", True), "camera off": ("cam", False), "camera on": ("cam", True), "raise hand": ("hand", True), "lower hand": ("hand", False),
        "muted": ("mic", None), "seen": ("cam", None), "leave": ("leave", None), "end for all": ("all", None)}
SAY = {"mute": "mute me", "unmute": "unmute me", "raise hand": "raise my hand", "lower hand": "lower my hand", "muted": "am I muted", "seen": "is my camera on", "leave": "leave the call", "end for all": "end the call for everyone"}
DID = {"mute": "Muted you", "unmute": "Unmuted you", "camera off": "Camera is off", "camera on": "Camera is on", "raise hand": "Your hand is up", "lower hand": "Your hand is down", "leave": "Left the call", "end for all": "Ended the call"}
NUMBERS = {2: "Two", 3: "Three", 4: "Four", 5: "Five", 6: "Six"}


def flat(text):
    """Without capitals, accents, and the keys that stand behind many names."""
    text = "".join(x for x in unicodedata.normalize("NFKD", text or "") if not unicodedata.combining(x)).casefold().replace("\u2019", "'").strip()
    while (cut := KEYS.sub("", text)) != text:
        text = cut
    return " ".join(text.split())


def meant(name, toggle=None):
    """Which button this is, and whether that thing is on now: "Turn off microphone" is ("mic", True). Nothing for every other button."""
    said = flat(name)
    for (part, on), rule in NAMES.items():
        if rule.fullmatch(said):
            if m := re.search(r"\bcurrently (un)?muted\b", str(name).casefold()):
                on = bool(m[1])
            elif toggle == 1 and (part, on) in (("mic", True), ("hand", False)):        # Discord's "Mute" keeps its name and is pressed in
                on = not on
            return part, on
    if toggle in (0, 1):
        return ("mic", toggle == 1) if re.fullmatch(MIC, said) else ("cam", toggle == 1) if re.fullmatch(CAM, said) else None
    return None


def new(part, call, old):
    return [r for r in call.parts.get(part, []) if r[2] not in old]


def owner(hwnd):
    pid = w.DWORD()
    u.GetWindowThreadProcessId(w.HWND(hwnd), c.byref(pid))
    return pid.value


def selected(tabs):
    picked = [t["id"] for t in tabs if t["selected"]]
    return picked[0] if len(picked) == 1 else None


def same_room(before, after):
    """Only for a receipt. A Teams route, for example, can name its meeting in the query itself."""
    if before == after:
        return bool(before)
    room = r"(https://(?:meet\.google\.com/[a-z]{3}-[a-z]{4}-[a-z]{3}|(?:[\w-]+\.)*zoom\.us/wc/\d+(?:/join)?))/?(?:\?[^#]*)?"
    old, new = re.fullmatch(room, before), re.fullmatch(room, after)
    return bool(old and new and old[1] == new[1])


class Call:
    """One window, or one tab, with a call in it. parts: {part: [(is it on, element, name)]}."""

    def __init__(self, app, hwnd, pid, web, tab=None, tab_id=None):
        self.app, self.hwnd, self.pid, self.web, self.tab, self.parts = app, hwnd, pid, web, tab, {}
        self.url, self.tab_id, self.lost, self.after = "", tab_id, False, ""
        self.huddle = ()

    def look(self):
        a, self.parts, self.lost, self.after = page.client(), {}, False, ""
        try:
            top = a.ElementFromHandle(self.hwnd)
            for part in [page.awake(top, self.hwnd)] if self.web else [top] + [a.ElementFromHandle(h) for h in beside(self.pid, self.hwnd)]:          # the page he sees: in Firefox those of the tabs behind are in there as well
                if not part:
                    self.lost = True
                    continue
                found = part.FindAllBuildCache(4, buttons(a), a.wanted)
                controls, rejoin = False, []
                for i in range(found.Length if found else 0):
                    e = found.GetElement(i)
                    if hit := meant(e.CachedName, e.GetCachedPropertyValue(page.TOGGLE)):
                        controls = True         # a disabled Leave is not a receipt either
                        if e.CachedIsEnabled:
                            self.parts.setdefault(hit[0], []).append((hit[1], e, e.CachedName))
                    elif self.web:
                        name = (e.CachedName or "").strip().casefold()
                        if name in REJOIN or self.app == "Slack" and name in HUDDLE:
                            rejoin.append((name, e))
                if not controls and len(rejoin) == 1:
                    name, button = rejoin[0]
                    if button.CachedControlType == 50000 and button.CachedIsEnabled and not button.CurrentIsOffscreen:
                        if name in REJOIN or (self.huddle and self.huddle == tuple(button.GetCachedPropertyValue(page.RUNTIME) or ())
                                              and button.CurrentIsEnabled and (button.CurrentName or "").strip().casefold() == name):
                            self.after = page.address_of(part)
        except comtypes.COMError:                       # the window went away in the middle
            self.parts, self.lost = {}, True
        return self

    joined = property(lambda self: "mic" in self.parts and bool({"leave", "end"} & set(self.parts)))
    lobby = property(lambda self: "join" in self.parts and bool({"mic", "cam"} & set(self.parts)))

    def found(self, url=""):
        """Is there a call in it? A page describes itself only once somebody asks, so one without a single button gets a moment, once."""
        self.url = url
        if not self.look().parts and page.modern(self.hwnd) and (self.hwnd, self.pid) not in woken:
            woken.add((self.hwnd, self.pid))
            page.wake(self.hwnd)
            until(lambda: self.look().parts, .5, .05)
        return self.joined or self.lobby

    def check(self, leaving=False):
        """Same window and tab. Only after a press can the URL change, and then a blank page is still pending."""
        pid = owner(self.hwnd)
        if leaving and not self.web and not pid:
            return True                          # Zoom closes its own window on leaving
        if pid == self.pid and not self.lost:
            if not self.web:
                return True
            if self.tab_id is not None and selected(page.tabs(self.hwnd)) == self.tab_id:
                url = page.address(self.hwnd)
                if not leaving and url == self.url:
                    return True
                if leaving and same_room(self.url, url):
                    return self.after == url
        raise pc.Trouble("I lost sight of that call. Check it before you go on")

    def row(self, part):
        """The one button for this. A host's list of people has a "Mute" for each of them, so several are fine only where all are his own:
        Teams shows its buttons a second time in a small window when another one is in front."""
        rows = self.parts.get(part) or []
        rows = [r for r in rows if re.search(r"(?i)\bmy\b|\bme\b|\bmic\b|currently|\+|call|meeting|huddle", r[2])] or rows
        if part in THING and len(rows) > 1 and (self.app not in ("Discord", "Slack", "Teams") or len({r[0] for r in rows}) > 1):
            raise pc.Trouble(f"{self.app} shows {len(rows)} buttons called {rows[0][2]!r}, and I cannot tell which one is yours")
        return rows[0] if rows else None


woken = set()


def buttons(a):
    if not hasattr(a, "pressed"):
        rules = [a.CreatePropertyCondition(page.KIND, x) for x in (50000, 50002, 50011, 50031)]       # button, check box, menu item, split button
        for more in rules[1:]:
            rules[0] = a.CreateOrCondition(rules[0], more)
        a.pressed = rules[0]
    return a.pressed


def beside(pid, hwnd):
    """The other windows of a program, also those without a title: Zoom asks "end or leave" in one."""
    out = []

    def visit(h, _):
        its = w.DWORD()
        u.GetWindowThreadProcessId(w.HWND(h), c.byref(its))
        if its.value == pid and h != hwnd and u.IsWindowVisible(w.HWND(h)):
            out.append(h)
        return True
    u.EnumWindows(native.PROC(visit), 0)
    return out


def press(el, ready):
    """Works in the background: nothing comes to the front, and the pointer stays where it is."""
    for id, kind, do in ((10000, page.U.IUIAutomationInvokePattern, "Invoke"), (10015, page.U.IUIAutomationTogglePattern, "Toggle")):
        if p := el.GetCurrentPattern(id):
            try:
                invoke = getattr(p.QueryInterface(kind), do)
                ready()
                return invoke()
            except comtypes.COMError:
                raise pc.Trouble("the call did not answer when I pressed the button. Look at it before you go on")
    raise pc.Trouble("that button cannot be pressed from here")


def now(el):
    try:
        return meant(el.CurrentName, el.GetCurrentPropertyValue(page.TOGGLE))
    except comtypes.COMError:
        return None


def full(h):
    """A browser window without its frame that fills a screen."""
    from host import screens
    box = rect(h)
    return bool(box) and not u.GetWindowLongW(w.HWND(h), -16) & 0xC00000 and any(abs(box[0] - s["x"]) + abs(box[1] - s["y"]) + abs(box[2] - s["x"] - s["w"]) + abs(box[3] - s["y"] - s["h"]) < 9 for s in screens())


@contextmanager
def shown(call):
    """A call in a tab behind another one comes up for the moment it takes, and the tab he had goes back."""
    if not call.tab:
        yield
        return
    pick = lambda e: e.GetCurrentPattern(10010).QueryInterface(page.U.IUIAutomationSelectionItemPattern).Select()
    had = next((t["el"] for t in page.tabs(call.hwnd) if t["selected"]), None)
    pick(call.tab)
    try:
        yield
    finally:
        try:
            if had and owner(call.hwnd) == call.pid and selected(page.tabs(call.hwnd)) == call.tab_id:
                pick(had)
        except comtypes.COMError:                       # he closed it
            pass


class Meetings:
    DO, EVERY = {"call"}, 3             # seconds between two looks whether he is done, only while something waits for that
    PROMPT = '{"do":"call","act":"mute"}  his own video call. act: unmute, camera on, camera off, leave, end for all'

    outcome = ""

    def __init__(self, host):
        self.host, self.file, self.lock, self.off = host, host.data / "addons-data" / "meetings.json", threading.Lock(), threading.Event()
        self.kept, self.where, self.waiting = [], None, False       # kept: [text, exact, of, still] of what came in while he was busy. where: with what, as busy() says it
        try:
            self.aloud = [str(x) for x in json.loads(self.file.read_text("utf-8"))["aloud"]]
        except (OSError, ValueError, KeyError, TypeError):
            self.aloud = []                     # the programs in which it may talk anyway

    # ---- what the host calls ----------------------------------------------
    def quick(self, text, window):
        t = " ".join(text.split())
        if len(t) > 80:
            return None
        for rule, act in ASKS + [(LEAVE, "leave"), (END, "end for all")]:
            if m := rule.fullmatch(t):
                app = next((x for x in m.groups() if x), None)
                return dict(do="call", act=act, **(dict(app=app) if app else {}))
        if WRITE.fullmatch(t):
            return dict(do="call", act="write")
        if self.where and ALOUD.fullmatch(t):
            return dict(do="call", act="talk")
        if self.kept and MISSED.fullmatch(t):
            return dict(do="call", act="missed")

    def serve(self, step, window=None):
        self.outcome = ""
        step.pop("did", None)
        act, app = " ".join(str(step.get("act") or "").casefold().replace("_", " ").split()), str(step.get("app") or "")
        app = next((x for x, *_ in SITES if x.casefold() in app.casefold()), app)            # "google meet"
        if act in ("talk", "write", "missed"):
            if not self.host.said:              # another program neither hears what came in nor decides about it
                raise pc.Trouble("only the user can ask for that")
            if act != "write" and not (self.where if act == "talk" else self.untold()):
                return "Nothing was written instead of said."
            return getattr(self, act)()
        act, mic = act.removesuffix(" mic"), act.endswith(" mic")
        if act not in DOES:
            raise pc.Trouble(f"there is no {act!r} for a call; there is {', '.join(DOES)}")
        calls = self.calls(app)
        if not calls:
            at = self.busy()                # Zoom takes its buttons away while the mouse is somewhere else. Then the whole microphone is not what he means either
            hidden = at and at[0] == "call" and at[1] in APPS.values() and app in ("", at[1]) and f"You are in a call in {at[1]}, but I do not see its buttons, so I changed nothing. Move the mouse over it and say it again."
            if not hidden and mic and not app and "system" in self.host.addons:         # outside a call "mute my mic" means the microphone itself, as before
                return self.host.system.serve(dict(do="sys", act="mic", **({} if act == "muted" else dict(to=act))), window)
            return hidden or f"I see no {app + ' ' if app else ''}call that is on, so I changed nothing."
        names = list(dict.fromkeys(x.app for x in calls))
        if len(names) > 1:
            return f"You are in {len(calls)} calls, {', '.join(names[:-1])} and {names[-1]}. Say which one, for example: {SAY.get(act, act)} in {names[0]}."
        if len(calls) > 1:
            calls = [x for x in calls if window is not None and x.hwnd == window.at["window_id"] and not x.tab]
            if len(calls) != 1:
                return f"You are in more than one {names[0]} call. Bring the one you mean to the front and say it again."
        call, step["app"] = calls[0], names[0]          # told() names it
        if call.tab and (owner(call.hwnd) != call.pid or self.host.terppilot.halted):
            raise pc.Trouble("I stopped before switching tabs")
        with shown(call):
            if call.tab and not until(lambda: any(call.app == name and re.match(rule, url := page.address(call.hwnd)) and call.found(url) for name, rule, _ in SITES), 2, .05):      # any page can call itself Meet
                return "I see no call that is on, so I changed nothing."
            text = self.leave(call) if act == "leave" else self.end(call) if act == "end for all" else self.switch(call, act, *DOES[act])
        step["did"] = not text                          # read back, so told() may say it as a fact
        return text

    def told(self, step):
        act = str(step.get("act")).removesuffix(" mic")
        text = DID.get(act) if step.get("did") else {"missed": "What came in", "talk": "Talk in calls", "write": "Write in calls"}.get(act)
        return (text or act.capitalize()) + (f" in {step['app']}" if step.get("app") else "")

    def around(self):
        """For the planner, only while it is so."""
        at = self.busy()
        return self.said(at).replace("You are", "He is") + " right now." if at else ""

    def stop(self):
        """What came in stays."""

    def close(self):
        self.off.set()

    # ---- which call --------------------------------------------------------
    def windows(self):
        """(window, process, title, its program) of what may be looked at."""
        for h, pid, title in native.titles():
            if self.host.desktop.allowed(pid):
                exe = program(pid).casefold()
                if (exe in APPS or exe in WEB or exe in ("obs64.exe", "powerpnt.exe")) and not u.IsHungAppWindow(w.HWND(h)) and not privacy.names.shut(h):       # one that hangs would hold everything up for seconds
                    yield h, pid, title, exe

    def calls(self, app=""):
        """Every call he is in. One in a tab that is not showing counts by its title, and is looked at once it is chosen."""
        out, tabs, fits = [], [], lambda name: not app or app.casefold() == name.casefold()
        for h, pid, title, exe in self.windows():
            if exe in APPS and fits(name := APPS[exe]) and all(x.pid != pid for x in out):        # beside() already included the small window of this process, but another process can have its own call
                out += [x for x in [Call(name, h, pid, False)] if x.found()]
            elif exe in WEB:
                strip, url = page.tabs(h), page.address(h)
                out += [x for name, rule, _ in SITES if fits(name) and re.match(rule, url) for x in [Call(name, h, pid, True, tab_id=selected(strip))] if x.found(url)]
                for t in strip:
                    if not t["selected"] and t["label"] != "(private)":
                        uses = bool(USES.search(t["el"].CachedName or ""))
                        tabs += [(uses, Call(name, h, pid, True, t["el"], t["id"])) for name, _, rule in SITES if fits(name) and (uses or name == "Meet") and re.match(rule, t["label"])]
        return out + [x for uses, x in tabs if uses or not out]

    def other(self):
        """The name of a call he is in, for "hang up": that may mean this program or that one."""
        try:
            return next((x.app for x in self.calls() if x.joined or x.tab and USES.search(x.tab.CachedName or "")), "")
        except Exception as e:                  # whatever it is, it must not keep this program's microphone open
            self.host.log("note", text=f"calls: {e!r}"[:200])
            return ""

    # ---- the buttons ---------------------------------------------------------
    def press(self, call, row, state=None):
        """Check the exact action after finding its invoke pattern, including a second Leave or End."""
        _, el, label = row
        expected = state or meant(label)
        def ready():
            call.check()
            if not expected or not el.CurrentIsEnabled or now(el) != expected:
                raise pc.Trouble("the button changed, so I did not press it")
            if self.host.terppilot.halted:
                raise pc.Trouble("stopped")
        press(el, ready)

    def switch(self, call, act, part, on):
        row = call.row(part)
        if row is None:
            return f"I do not see a {THING[part]} button in {call.app}. Some calls hide their buttons until the mouse is over them."
        if on is None or row[0] == on:
            state = now(row[1])
            call.check()
            if not state or state[0] != part or on is not None and state[1] != on:
                raise pc.Trouble(f"the {THING[part]} button changed in {call.app}")
            if on is not None:
                undo.note(self.host, "other", "", undo.gone("That was like that before you asked, so I leave it."))
            return f"Your {THING[part]} is {IS[part][state[1]]}{'' if on is None else ' already'} in {call.app}."
        if act in OWN:                  # what lets others hear or see him needs his own words, or his yes
            self.his(call, act, f"Turn your {THING[part]} on in {call.app}")
        if not self.flip(call, part, on):
            undo.note(self.host, "other", "", undo.gone("That was like that before I pressed anything, so I leave it."))
            return f"Your {THING[part]} is {IS[part][on]} already in {call.app}."

        def back():
            again = next((x for x in self.calls(call.app) if x.hwnd == call.hwnd and x.pid == call.pid and x.url == call.url and x.tab_id == call.tab_id and not x.tab), None)
            if not again:
                raise undo.Gone("That call is not showing any more.")
            self.flip(again, part, False)
        # "undo that" may switch him off again, but never on: those words are too easily about something else
        undo.note(self.host, "other", f"your {THING[part]} in {call.app}", back if on else undo.gone(f"I leave your {THING[part]} as it is. Say it if you want it on."))

    def flip(self, call, part, on):
        """Pressed once, whatever comes of it. The button is asked what it is just before and after."""
        row = call.row(part)
        state = row and now(row[1])
        if not row or state != (part, row[0]):
            row = call.look().row(part)
            state = row and now(row[1])          # he may have muted himself while the new button was being drawn
        if not state or state[0] != part:
            raise pc.Trouble(f"the {THING[part]} button went away in {call.app}")
        if state[1] == on:
            call.check()
            return False
        self.press(call, row, state)

        def turned():
            if (at := now(row[1])) and at[0] == part:
                return at[1] == on
            again = call.look().parts.get(part)         # many pages put a new button in its place
            return bool(again) and all(r[0] == on for r in again)
        if not until(turned, 1.5, .02):
            raise pc.Trouble(f"I pressed {row[2]!r}, but {call.app} still shows your {THING[part]} {IS[part][not on]}. Look at the call before you go on")
        call.check()
        return True

    def yes(self, call, what):
        """Asks him, and the yes is for this very call: while he thought about it, its window may have come to show another one."""
        call.check()
        if not self.host.approve(what):
            raise pc.Declined("the user said no, so nothing was changed")
        if not call.look().parts:
            raise pc.Trouble("the call changed while I asked, so I pressed nothing")
        call.check()

    def his(self, call, act, what):
        """Only this request counts: host.said holds the ones before it as well, and is empty when another program asks."""
        said = tongue.en(self.host.said and self.host.terppilot.goal).replace("\u2019", "'")
        if NOT.search(said) or not re.search(OWN[act], said, re.I | re.S):
            self.yes(call, what)

    def departed(self, call):
        """Recheck every observation, including while the page or a confirmation is loading."""
        if self.host.terppilot.halted:
            raise pc.Trouble("stopped")
        gone = not call.look().joined
        verified = call.check(leaving=gone)
        if self.host.terppilot.halted:
            raise pc.Trouble("stopped")
        return gone and verified

    def confirm_exit(self, call, question=None):
        if not until(lambda: self.departed(call) or question and question(), 3, .04):
            raise pc.Trouble(f"I could not confirm that you left the {call.app} call. Check it before you go on")

    def leave(self, call):
        if not call.joined:
            return f"You have not joined that {call.app} call yet."
        if "leave" in call.parts:
            self.his(call, "leave", f"Leave the {call.app} call")
        else:
            self.yes(call, f"Leave the {call.app} meeting you are the host of, without ending it")
        if not call.joined:
            return f"That {call.app} call is over already."
        row, old = call.row("leave") or call.row("end"), {r[2] for rows in call.parts.values() for r in rows}
        # A Slack channel can also show other huddles. Only this very button switching back counts.
        if call.web and call.app == "Slack" and CHANNEL.fullmatch(call.url) and len(call.parts.get("leave", [])) == 1:
            _, button, name = row
            if name.strip().casefold() == "leave huddle" and button.CachedControlType == 50000 and button.CurrentName == name:
                call.huddle = tuple(button.GetCachedPropertyValue(page.RUNTIME) or ())
        self.press(call, row)
        # a host is asked whether to end it as well; only the button that leaves is pressed then
        stay = lambda: new("stay", call, old) or new("leave", call, old)
        self.confirm_exit(call, stay)
        if stay():
            self.press(call, stay()[0])
            self.confirm_exit(call)
        undo.note(self.host, "other", f"I left the {call.app} call")

    def end(self, call):
        """For everybody in it, so this always needs his yes."""
        no = f"{call.app} does not let you end it for everybody; only the host can. To leave it yourself, say: leave the call."
        door = lambda: call.joined and (call.row("all") or call.row("end") or call.row("more") or "host" in call.parts and call.row("leave"))
        if not door():
            return no
        self.yes(call, f"End the {call.app} call for everybody in it")
        if not door():
            raise pc.Trouble("the call changed while I asked, so I pressed nothing")
        if "all" not in call.parts:
            self.press(call, door())
            changed = until(lambda: self.departed(call) or "all" in call.parts, 3, .04)
            if "all" not in call.parts:
                if not changed:
                    if call.joined:
                        return no
                    raise pc.Trouble(f"I could not confirm that you left the {call.app} call. Check it before you go on")
                return f"You left the {call.app} call. I could not confirm that it ended for everyone."
        old = {r[2] for r in call.parts.get("end", [])}
        self.press(call, call.row("all"))
        self.confirm_exit(call, lambda: new("end", call, old))
        if sure := new("end", call, old):           # Teams asks once more itself, and that is what he said yes to
            self.press(call, sure[0])
            self.confirm_exit(call)
        undo.note(self.host, "other", f"I ended the {call.app} call")

    # ---- is he busy with others --------------------------------------------
    def busy(self):
        """("call", "Zoom"), ("live", "OBS"), ("recording", "OBS"), ("presenting", "PowerPoint"), or nothing. Asked only when it matters: no loop watches him."""
        try:
            if getattr(self.host.addons.get("gaming"), "on_air", False):       # it reads that in OBS's own log, also when OBS is in the tray
                return "live", "OBS"
            rows = list(self.windows())
            if what := self.obs([x[0] for x in rows if x[3] == "obs64.exe"]):
                return what, "OBS"
            if app := self.listening():
                return "call", app
            for h, _, title, exe in rows:
                if exe == "zoom.exe" and native.kind(h) == "ConfMultiTabContentWndClass":         # it may let go of the microphone while he is muted
                    return "call", "Zoom"
                if exe == "powerpnt.exe" and native.kind(h) == "screenClass":
                    return "presenting", "PowerPoint"
                if exe in WEB and re.search(r" - Google Slides\b", title) and full(h):
                    return "presenting", "Google Slides"
        except (OSError, comtypes.COMError) as e:       # better heard than lost
            self.host.log("note", text=f"busy: {e!r}"[:200])

    def listening(self):
        """The call program, or the browser, that has a microphone open. Windows is asked for its list; nothing is opened."""
        ears = self.ears()
        every = {p[0]: (p[1].casefold(), p[4]) for p in procs()} if ears else {}
        for pid in ears:
            line, first = [], every.get(pid, ("", 0))[0]
            while pid in every and pid not in line and every[pid][0] == first:         # a browser listens through a helper of its own name
                line.append(pid)
                pid = every[pid][1]
            if not all(map(self.host.desktop.allowed, line)):        # this program's own window is an Edge where its shell is missing
                continue
            exe = every[pid][0] if first == "msedgewebview2.exe" and pid in every else first       # and Teams through one that is called the same in every program
            if name := APPS.get(exe) or OTHERS.get(exe) or WEB.get(exe):
                return name

    @staticmethod
    def ears():
        """Which processes have a microphone open now."""
        page.client()
        from comtypes import CLSCTX_INPROC_SERVER, CoCreateInstance
        from pycaw.api.audiopolicy import IAudioSessionControl2, IAudioSessionManager2
        from pycaw.api.mmdeviceapi import IMMDeviceEnumerator
        from pycaw.constants import CLSID_MMDeviceEnumerator
        them, out = CoCreateInstance(CLSID_MMDeviceEnumerator, IMMDeviceEnumerator, CLSCTX_INPROC_SERVER).EnumAudioEndpoints(1, 1), []
        for i in range(them.GetCount()):
            some = them.Item(i).Activate(IAudioSessionManager2._iid_, CLSCTX_INPROC_SERVER, None).QueryInterface(IAudioSessionManager2).GetSessionEnumerator()
            for one in map(some.GetSession, range(some.GetCount())):
                if one.GetState() == 1:
                    out.append(one.QueryInterface(IAudioSessionControl2).GetProcessId())
        return out

    @staticmethod
    def obs(windows):
        for h in windows:
            a = page.client()
            for name, what in (("streamButton", "live"), ("recordButton", "recording")):
                e = a.ElementFromHandle(h).FindFirst(4, a.CreatePropertyCondition(page.AUTO, OBS + name))
                if e and (e.GetCurrentPropertyValue(page.TOGGLE) == 1 or re.match(r"Stop|Detener|Arr\u00eater|Parar|Interromp(?:i|er)\b|Ferma|Termina\b|.*beenden", e.CurrentName or "")):
                    return what

    @staticmethod
    def said(at):
        return dict(call=f"You are in a call in {at[1]}", live="You are live", recording="You are recording", presenting="You are presenting")[at[0]]

    # ---- written instead of said ---------------------------------------------
    def others(self):
        """With what he is busy so that others would hear it, unless he said "talk anyway" there."""
        at = self.busy()
        return at if at and at[1] not in self.aloud else None

    def keeps(self, item):
        """Does this still wait for him?"""
        return self.waiting and any(x is item for x in self.kept)

    @staticmethod
    def pending(of, still):
        """An answer can be heard elsewhere while an earlier item is being read."""
        return (not still or still()) and not (of and of.get("heard"))

    def untold(self):
        """What there still is to tell him. Not that an agent needs his yes, when he has stopped it meanwhile, and no answer that he has asked for and heard, or that his next call began with."""
        with self.lock:
            self.kept = [x for x in self.kept if self.pending(x[2], x[3])]
            return self.kept[:]

    def hold(self, text, exact=False, of=None, still=None):
        """What it became in the list when it is written instead of said, or nothing. Only while a call with TerpPilot is open: without one nothing is said anyway.
        still: whether it is so yet, for what may be over before he hears of it."""
        at = self.host.live and not getattr(self.host.s, "mode", "") and self.others()
        if not at or (still and not still()):
            return None
        with self.lock:
            first, self.where, item = not self.waiting, at, [text, exact, of, still]
            self.kept.append(item)
            if first:
                self.waiting = True
                threading.Thread(target=self.wait, daemon=True).start()
        self.host.push(t="saying", quiet=True, text=(f"{self.said(at)}, so I write it. " if first else "") + text)
        self.host.log("held", why=" ".join(at), text="(somebody else's words)" if exact else text)
        return item

    def wait(self):
        """Until he is done. Then one line, so that nothing that came in is lost."""
        clear = 0
        while clear < 2 and not self.off.wait(self.EVERY):       # twice, because a call may let go of the microphone for a moment
            clear = 0 if self.others() else clear + 1
        self.untold()
        with self.lock:
            self.waiting, some = False, self.kept[:]
            shy = some and some[0][1] and veil.why(self.host)       # somebody else's words are not for whoever sees his screen
            if len(some) == 1 and not shy:
                self.kept.clear()
        if len(some) == 1 and shy:
            self.host.say("Something came in meanwhile. Say \u201cwhat came in\u201d to hear it.")
        elif len(some) > 1:
            self.host.say(f"{NUMBERS.get(len(some), len(some))} things came in meanwhile. Say \u201cwhat came in\u201d to hear them.")
        elif some:
            self.say("Meanwhile this came in: " + some[0][0], *some[0][1:])

    def say(self, text, exact, of=None, still=None):
        if not self.pending(of, still):
            return False
        if exact:
            if still or of:
                return self.host.quote(text, secret=exact == "secret", before=lambda: self.pending(of, still))
            return self.host.quote(text, secret=exact == "secret")
        self.host.say(text, of=of)

    def missed(self):
        with self.lock:
            some, self.kept = self.kept, []
        if not self.host.live or getattr(self.host.s, "mode", ""):          # nobody says it. One after the other on the bar he would see the last one, and that only until "What came in" stands there
            if any(x[1] for x in some):             # somebody else's words: what comes of this is in no log
                self.host.private()
            text = "\n".join(x[0] for x in some)
            exact = "secret" if any(x[1] == "secret" for x in some) else any(x[1] for x in some)
            checks = [(x[2], x[3]) for x in some if x[2] or x[3]]
            if self.say(text, exact, still=(lambda: all(self.pending(*x) for x in checks)) if checks else None) is False:
                # Leave unrelated messages available for a fresh request.
                remaining = [x for x in some if self.pending(x[2], x[3])]
                with self.lock:
                    self.kept[:0] = remaining
                return
            self.outcome = text
            for x in some:
                if x[2]:
                    x[2]["heard"] = True
            return
        for item in some:
            self.say(*item)

    def talk(self):
        self.save(sorted({*self.aloud, self.where[1]}))
        return f"All right, I talk while you use {self.where[1]}. Say \u201cdon't talk during calls\u201d to change that."

    def write(self):
        self.save([])
        return "All right, I only write while you are in a call."

    def forget(self):
        """Everything about him is deleted: where it may talk as well, else the next save writes it down again."""
        self.aloud, self.kept = [], []

    def save(self, aloud):
        self.aloud = aloud
        try:
            pc.keep(self.file, json.dumps(dict(aloud=aloud)))
        except pc.Trouble as e:
            raise pc.Trouble(f"it holds until I am closed, but I could not write it down: {e}")

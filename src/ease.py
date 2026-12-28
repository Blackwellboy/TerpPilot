"""Windows' own help for eyes, ears and hands, by voice: Magnifier, Narrator, contrast, Sticky Keys and its sisters, the pointer, the blinking line, live captions.

What Windows lets programs change is changed with its own call, SystemParametersInfo, and read back. Magnifier, Narrator, the on-screen keyboard and live captions
are programs: they are started and ended the way Microsoft documents it for everybody, and "on" is only said when they are running. For text size, the size and
colour of the pointer and mono sound there is no such way, only values in the registry that Windows does not notice. So their page of the settings opens, and he is told.
He is asked first, unless he said it in so many words himself: a page or a model cannot change how he sees and types.
"""
import contextlib
import ctypes as c
import os
import re
import threading
from ctypes import wintypes as w

import access
import native
import psutil
import reflex
import tweaks
import undo
import words
from pc import Declined, Trouble

u, k = c.WinDLL("user32"), c.WinDLL("kernel32")
for f, args, back in ((u.SystemParametersInfoW, [w.UINT, w.UINT, c.c_void_p, w.UINT], w.BOOL), (u.GetDoubleClickTime, [], w.UINT), (k.LocalFree, [c.c_void_p], c.c_void_p)):
    f.argtypes, f.restype = args, back
KEEP = 3                                    # written into his profile, and every program is told
SLOW = 10                                   # seconds. The call comes back only when every window has heard of it, and one that hangs must not hold us up

shape = lambda name, *fields: type(name, (c.Structure,), dict(_fields_=[("size", c.c_uint32), *fields]))
dwords = lambda *names: [(n, c.c_uint32) for n in names]
Sticky, Toggle = shape("Sticky", *dwords("flags")), shape("Toggle", *dwords("flags"))
Filter = shape("Filter", *dwords("flags", "wait", "delay", "repeat", "bounce"))
Mouse = shape("Mouse", *dwords("flags", "most", "rise", "ctrl", "a", "b"))
Flash = shape("Flash", *dwords("flags", "text", "text_ms", "text_bits", "graf", "graf_ms", "graf_colour", "effect", "effect_ms"), ("dll", c.c_void_p), *dwords("ordinal"))
Contrast = shape("Contrast", *dwords("flags"), ("scheme", c.c_void_p))
Frames = shape("Frames", ("move", c.c_int))
KEYS = dict(sticky=(Sticky, 0x3A), filter=(Filter, 0x32), toggle=(Toggle, 0x34), mousekeys=(Mouse, 0x36))       # how to read it; one more is how to write it


# ---- Windows' own call ----------------------------------------------------------
def ask(action, data, size=0):
    if not u.SystemParametersInfoW(action, size, data, 0):
        raise Trouble("Windows does not tell me how that is set")


def tell(action, size, data):
    """Change it. Whether it took is read back by whoever asked, so a window that hangs costs time and nothing else."""
    t = threading.Thread(target=lambda: u.SystemParametersInfoW(action, size, data, KEEP), daemon=True)
    t.start()
    t.join(SLOW)


def held(kind, action):
    x = kind(size=c.sizeof(kind))
    ask(action, c.byref(x), x.size)
    return x


def number(action):
    n = c.c_int()
    ask(action, c.byref(n))
    return n.value


def scheme(x):
    """The name of the contrast theme that goes with it. Windows made room for it, and wants that back."""
    name = c.wstring_at(x.scheme) if x.scheme else None
    x.scheme and k.LocalFree(x.scheme)
    x.scheme = None
    return name


def keys(id):
    return held(*KEYS[id]).flags & 1


def set_keys(id, on):
    kind, action = KEYS[id]
    x = held(kind, action)
    x.flags = x.flags & ~1 | on
    if id == "sticky":                      # tweaks.py may have switched the question after five times Shift off, and Windows only learns that at the next sign-in
        kept = tweaks.look(r"Control Panel\Accessibility\StickyKeys", "Flags")
        if kept and str(kept[0]).isdigit():
            x.flags = x.flags & ~4 | int(kept[0]) & 4
    tell(action + 1, x.size, c.byref(x))


def contrast():
    x = held(Contrast, 0x42)
    scheme(x)
    return x.flags & 1


def set_contrast(on):
    x = held(Contrast, 0x42)
    name = scheme(x)
    room = c.create_unicode_buffer(name) if name else None
    x.flags, x.scheme, x.room = x.flags & ~1 | on, c.addressof(room) if room else None, room         # room goes along: Windows may still read it when we have stopped waiting
    tell(0x43, x.size, c.byref(x))


def flash():
    x = held(Flash, 0x40)
    return x.flags & 1, x.effect


def set_flash(to):
    x = held(Flash, 0x40)
    x.flags, x.effect, x.dll = x.flags & ~1 | to[0], to[1], None
    tell(0x41, x.size, c.byref(x))


def moving():
    return int(bool(number(0x1042))), int(bool(held(Frames, 0x48).move))


def set_moving(to):
    tell(0x1043, 0, to[0] or None)          # these are the value itself, no place where it stands
    x = Frames(size=c.sizeof(Frames), move=to[1])
    tell(0x49, x.size, c.byref(x))


# ---- the four that are programs, and the one that has only a shortcut -------------
WIN, CTRL = 0x5B, 0x11
APPS = dict(magnifier=("magnify.exe", (WIN, 0x1B)), narrator=("narrator.exe", (WIN, CTRL, 0x0D)), keyboard=("osk.exe", (WIN, CTRL, 0x4F)), captions=("livecaptions.exe", (WIN, CTRL, 0x4C)))       # the keys that end it
COLOURS = r"Software\Microsoft\ColorFiltering"


def press(*codes):
    import system
    system.System.press(*codes)


def runs(id):
    return int(any((p.info["name"] or "").casefold() == APPS[id][0] for p in psutil.process_iter(["name"])))


def set_runs(id, on):
    exe, keys_ = APPS[id]
    if runs(id) == on:
        return
    if on and id != "captions":
        native.launch(os.path.join(os.environ.get("SystemRoot") or "C:\\Windows", "System32", exe))
    else:
        press(*keys_)
    if not undo.until(lambda: runs(id) == on, 6, .1) and id == "magnifier" and not on:
        press(*keys_)                       # the first one only let go of a screen it was locked to
        undo.until(lambda: not runs(id), 3, .1)


def value(path, name, usual):
    try:
        had = tweaks.look(path, name)
    except OSError:
        return usual
    return had[0] if had and isinstance(had[0], int) else usual


def filtered():
    return int(bool(value(COLOURS, "Active", 0)))


def set_filtered(on):
    if filtered() != on:
        press(WIN, CTRL, 0x43)


# ---- all of them ------------------------------------------------------------------
class Thing:
    """title: as he hears it. read, write: how it is, and making it so. on, off: what these two mean for it."""

    def __init__(self, title, read, write, on=1, off=0, page="", more="", same=lambda a, b: a == b, wait=1.5):
        self.title, self.read, self.write, self.on, self.off, self.page, self.more, self.same, self.wait = title, read, write, on, off, page, more, same, wait

    def word(self, v):
        return "on" if (v[0] if isinstance(v, tuple) else v) else "off"


class Dial(Thing):
    """One with a number. step: how far "more" goes; unit: what is said behind it."""

    def __init__(self, title, read, write, low, high, step, unit, **more):
        super().__init__(title, read, write, **more)
        self.low, self.high, self.step, self.unit = low, high, step, unit

    def word(self, v):
        return f"{v}{self.unit}"


switch = lambda id, title, **more: Thing(title, lambda: keys(id), lambda on: set_keys(id, on), page="keyboard accessibility", **more)
app = lambda id, title, page, **more: Thing(title, lambda: runs(id), lambda on: set_runs(id, on), page=page, wait=.1, **more)
THINGS = dict(
    magnifier=app("magnifier", "Magnifier", "magnifier"),
    narrator=app("narrator", "Narrator", "narrator"),
    keyboard=app("keyboard", "the on-screen keyboard", "keyboard accessibility"),
    captions=app("captions", "live captions", "captions", more="The first time, Windows asks something in their window before they begin."),
    contrast=Thing("high contrast", contrast, set_contrast, page="high contrast", wait=8),
    filters=Thing("the colour filter", filtered, set_filtered, page="color filter", wait=3),
    sticky=switch("sticky", "Sticky Keys", more="Press Shift, Ctrl, Alt or the Windows key once, and it holds for the next key."),
    filter=switch("filter", "Filter Keys", more="It leaves out keys that are pressed by accident. If letters go missing, say turn off filter keys."),
    toggle=switch("toggle", "Toggle Keys", more="You hear a tone for Caps Lock, Num Lock and Scroll Lock."),
    mousekeys=switch("mousekeys", "Mouse Keys", more="The number pad moves the pointer, and 5 clicks."),
    flash=Thing("the flash on sounds", flash, set_flash, on=(1, 3), off=(0, 0), page="audio accessibility", more="The whole screen flashes when Windows makes its warning sound.", same=lambda a, b: a == b or not a[0] and not b[0]),
    trails=Thing("the pointer's trail", lambda: number(0x5E), lambda n: tell(0x5D, n, None), on=7, page="mouse pointer", same=lambda a, b: max(a, 1) == max(b, 1)),
    animations=Thing("Windows' animations", moving, set_moving, on=(1, 1), off=(0, 0), page="visual effects", more="Some programs notice it only when they are opened again."),
    speed=Dial("the pointer's speed", lambda: number(0x70), lambda n: tell(0x71, 0, n), 1, 20, 3, " of 20", page="mouse"),
    caret=Dial("the text cursor's thickness", lambda: number(0x2006), lambda n: tell(0x2007, 0, n), 1, 20, 3, " of 20", page="text cursor", more="Some programs show it only when they are opened again."),
    double=Dial("the time for a double click", u.GetDoubleClickTime, lambda n: tell(0x20, n, None), 200, 900, 200, " milliseconds", page="mouse"))
THINGS["trails"].word = lambda n: "on" if n > 1 else "off"
# What only Windows' own page can change. {}: how it stands now
PAGES = dict(text=("text size", "Windows changes the size of all text only on its own page, so I opened that. {}Move the slider there, then press Apply."),
             pointer=("mouse pointer", "Windows changes the size and colour of the pointer only on its own page, so I opened that."),
             mono=("audio accessibility", "Windows changes mono audio only on its own page, so I opened that. The switch is called Mono audio."),
             all=("display", "Making everything bigger is the scale on this page of the settings, so I opened it. Magnifier enlarges a part of the screen at once: say turn on the magnifier."))

# ---- his words --------------------------------------------------------------------
NAMES = dict(
    magnifier="(?:windows |screen )?magnifier|magnifying glass", narrator="(?:windows )?narrator", keyboard="on ?screen keyboard", captions="(?:windows )?live (?:captions?|captioning|subtitles)",
    contrast="(?:windows )?high contrast(?: mode| theme| colou?rs)?|contrast (?:mode|theme)", filters="colou?r ?(?:blind(?:ness)?(?: mode| filters?)?|filter(?:s|ing)?)", sticky="sticky ?keys?", filter="filter ?keys?", toggle="toggle ?keys?", mousekeys="mouse ?keys",
    flash="flash(?:es|ing)? (?:of |the )?(?:(?:my |the )?screen )?(?:on|for|with|at) (?:every |the )?(?:sounds?|alerts?)|visual (?:sound )?alerts|sound ?sentry|screen flash(?:es|ing)?(?: (?:on|for|with|at) (?:sounds?|alerts?))?",
    trails="(?:mouse |pointer |cursor )(?:pointer )?trails?", animations="(?:windows )?animations?(?: effects?)?", mono="mono (?:audio|sound)")
APP = r"(?:magnifier|narrator|keyboard|captions)"
YES, NO = r"(?:turn on|switch on|put on|enable|activate|i want|i need|use)", r"(?:turn off|switch off|disable|deactivate|stop|get rid of|i don't want|no more)"
UP, DOWN = r"(?:start|open|open up|show|show me|launch|run|bring up|give me|start up|put up)", r"(?:close|end|quit|exit|hide|shut down|put away)"         # said of a program, not of a switch
THE, END = r"(?:the |my )?", r"(?: (?:again|now|for me|too|back on|in windows(?: 1[01])?|on (?:my|this) (?:pc|computer|laptop)))*"
SWITCHES = [(id, *(re.compile(rule) for rule in (
    rf"(?:{YES}{'|' + UP if id in APPS else ''}) {THE}(?:{name}){END}{'|on ?screen keyboard' if id == 'keyboard' else ''}", rf"(?:{NO}{'|' + DOWN if id in APPS else ''}) {THE}(?:{name}){END}", rf"(?:(?:turn|switch|put) )?{THE}(?:{name}) (on|off){END}",
    rf"(?:is|are) {THE}(?:{name}) (?:turned |switched )?(?:on|off|running|open)(?: (?:now|right now|at the moment))?"))) for id, name in NAMES.items()]
MOUSE, SOME = r"(?:mouse(?: pointer| cursor| arrow)?|pointer|cursor)", r"(?:much |way |even |(?:a )?(?:little|bit|little bit|lot) )?"
BIG, COLOUR = r"(?:bigger|larger|smaller|huge|big|large|small)", r"(?:black|white|yellow|green|pink|red|blue|orange|purple|cyan|turquoise|another colou?r|a different colou?r)"
SIZES, EVERYWHERE = r"(?:bigger|larger|smaller)", r"(?:everywhere|in windows(?: 1[01])?|in (?:all|every) (?:apps?|programs?|windows?)|(?:on|across) (?:my|this|the whole) (?:pc|computer|laptop|system))"
CARET, THICK, THIN = r"(?:(?:text|typing|blinking) (?:cursor|line)|cursor|caret)", r"(?:thicker|wider|fatter)", r"(?:thinner|narrower)"
DOUBLE = r"double clicks?(?:ing)?"
# Each with what is meant: a thing and where to. "\1" is the number he said
SAID = [(re.compile(rule), what, to) for rule, what, to in (
    (rf"(?:make|have) {THE}{MOUSE} (?:go |move |run )?{SOME}(?:faster|quicker)|speed up {THE}{MOUSE}|speed {THE}{MOUSE} up|(?:faster|quicker) mouse(?: pointer| speed)?|(?:raise|increase|turn up) {THE}{MOUSE} speed", "speed", "more"),
    (rf"(?:make|have) {THE}{MOUSE} (?:go |move |run )?{SOME}slower|slow down {THE}{MOUSE}|slow {THE}{MOUSE} down|slower mouse(?: pointer| speed)?|(?:lower|decrease|reduce|turn down) {THE}{MOUSE} speed", "speed", "less"),
    (rf"(?:(?:set|put|change) )?{THE}{MOUSE} speed (?:to |at )?(\d+)(?: (?:of|out of) 20)?", "speed", r"\1"),
    (rf"make {THE}{CARET} {SOME}{THICK}|make {THE}text cursor {SOME}(?:bigger|larger)|{THICK} (?:text )?(?:cursor|caret)|bigger text cursor", "caret", "more"),
    (rf"make {THE}{CARET} {SOME}{THIN}|make {THE}text cursor {SOME}smaller|{THIN} (?:text )?(?:cursor|caret)", "caret", "less"),
    (rf"(?:(?:set|put|change) )?{THE}(?:text )?(?:cursor|caret) (?:thickness|width) (?:to |at )?(\d+)", "caret", r"\1"),
    (rf"make {THE}{DOUBLE}(?: speed)? {SOME}slower|slower {DOUBLE}(?: speed)?|(?:give me|i need) more time (?:to|for|for a) {DOUBLE}|slow down {THE}{DOUBLE}(?: speed)?", "double", "more"),
    (rf"make {THE}{DOUBLE}(?: speed)? {SOME}(?:faster|quicker)|(?:faster|quicker) {DOUBLE}(?: speed)?", "double", "less"),
    (rf"(?:(?:set|put|change) )?{THE}{DOUBLE} (?:time|speed) (?:to |at )?(\d+)(?: milliseconds| ms)?", "double", r"\1"),
    (rf"make {THE}{MOUSE} {SOME}(?:{BIG}|{COLOUR})|(?:{SIZES}|(?:a |give me a )(?:bigger|larger|smaller|big|large|huge|{COLOUR})) {MOUSE}|change {THE}(?:mouse(?: pointer| cursor)?|pointer)(?:s)? (?:size|colou?r)(?: to .+)?", "pointer", ""),
    (rf"(?:set|change|make|put) {THE}(?:windows )?text size (?:to |at )?(\d+)(?: ?%| percent)", "text", r"\1"),
    (rf"make {THE}(?:all (?:the )?)?text {SOME}{SIZES} {EVERYWHERE}|{SIZES} text {EVERYWHERE}|(?:change |increase |raise )?{THE}windows text size", "text", ""),
    (rf"make everything (?:on (?:the|my) (?:screen|pc|computer) )?{SOME}{SIZES}(?: {EVERYWHERE})?", "all", ""),
    (r"play (?:all )?(?:the )?sounds? in mono", "mono", ""), (rf"(?:make|let|have) {THE}screen flash (?:on|for|with|at|when there is|when there's) (?:a |every |an )?(?:sounds?|alerts?)|flash {THE}screen (?:on|for|with|at|when there is|when there's) (?:a |every |an )?(?:sounds?|alerts?)", "flash", "on"),
    (rf"(?:stop flashing|don't flash) {THE}screen(?: (?:on|for|with|at) (?:every )?(?:sounds?|alerts?))?", "flash", "off"),
    (rf"(?:zoom in|zoom in more|bigger) (?:with|in|on|using) (?:the )?magnifier|magnifier (?:zoom in|in|bigger|closer|up)|(?:the )?magnifier zoom in|make (?:the )?magnifier (?:bigger|stronger)", "magnifier", "in"),
    (rf"(?:zoom out|smaller) (?:with|in|on|using) (?:the )?magnifier|magnifier (?:zoom out|out|smaller|down)|make (?:the )?magnifier (?:smaller|weaker)", "magnifier", "out"),
    (r"(?:what|which) (?:accessibility|ease of access) (?:settings |features |things |options )?(?:are|is|do i have) (?:turned |switched )?on|(?:list|read) (?:the |my )?accessibility settings", "", "?"))]
ABOUT = re.compile(r"\b(?:magnif\w+|narrator|keyboard|live|contrast|colou?r\w*|sticky ?keys?|filter ?keys?|toggle ?keys?|mouse ?keys?|mouse|pointer|cursor|arrow|caret|line|flash\w*|visual|sentry|trails?|animations?|mono|double|text|everything|accessibility|access)\b")
LOOSE, WISH = {"animations", "contrast", "filters", "mono"}, re.compile(r"(?:i want|i need|use|stop|get rid of|i don't want|no more)\b")       # a page, a poster and a recording have these too: said this way they are Windows' own only if he says "Windows"
SLIDES = {"powerpnt.exe", "simpress.exe", "soffice.bin"}          # there the animations are those of his slides
HIDDEN = "If you mean the question after five times Shift, say turn off the sticky keys question."


class Ease:
    DO = {"ease"}
    SHORT = '''ease: Windows' magnifier, narrator, on-screen keyboard, live captions, high contrast, color filter, sticky, filter, toggle or mouse keys, animations. {"do":"ease","what":"magnifier","to":"on"} or "off". pointer speed, text cursor, double click: "more", "less".'''
    PROMPT = '''{"do":"ease","what":"magnifier","to":"on"}  Windows' own magnifier (or "in", "out"), narrator, on-screen keyboard, live captions, high contrast, color filter, sticky keys, filter keys, toggle keys, mouse keys, flash on sounds, pointer trail, animations: on, off. pointer speed, text cursor, double click: "more", "less" or a number. text size, mouse pointer, mono audio: opens their page'''

    def __init__(self, host):
        self.host = host

    def around(self):
        return ""

    def stop(self):
        pass

    def close(self):
        pass

    def told(self, step):
        return "Looked at Windows' accessibility settings" if step.get("to") == "?" else "Changed Windows' accessibility settings"

    # ---- what he says ------------------------------------------------------
    def quick(self, text, window):
        t = text.replace("onscreen", "on screen").replace("windows' ", "windows ")
        if len(t) > 90 or not ABOUT.search(t):
            return None
        if "animation" in t and str(getattr(window, "app", "") or "").casefold() in SLIDES:
            return None
        for id, on, off, turn, asks in SWITCHES:
            to = "on" if on.fullmatch(t) else "off" if off.fullmatch(t) else m[1] if (m := turn.fullmatch(t)) else "?" if asks.fullmatch(t) else ""
            if to and not (id in LOOSE and WISH.match(t) and "windows" not in t):
                return dict(do="ease", what=id, to=to, more=True)          # more: "turn on the narrator" may go on, "voice in the game"
        t = " ".join(words.numbers(t))
        return next((dict(do="ease", what=what, to=m.expand(to), more=True) for rule, what, to in SAID if (m := rule.fullmatch(t))), None)

    @staticmethod
    def find(what):
        """Which one the planner means. It writes the names of the PROMPT, mostly."""
        t = reflex.plain(what).removeprefix("the ")
        if t in THINGS or t in PAGES:
            return t
        for id, name in NAMES.items():
            if re.fullmatch(name, t):
                return id
        for rule, id in ((r"mono\b", "mono"), (r"(?:pointer|mouse|cursor) speed", "speed"), (r"text cursor|caret|cursor thickness", "caret"), (r"double click", "double"), (r"trail", "trails"), (r"text size|size of (?:the )?text", "text"), (r"scale", "all"),
                         (r"(?:mouse|pointer)(?: pointer| cursor)?(?: size| colou?r)?$", "pointer"), (r"animation", "animations"), (r"flash", "flash")):
            if re.search(rule, t):
                return id
        raise Trouble("ease has only: magnifier, narrator, on-screen keyboard, live captions, high contrast, color filter, sticky, filter, toggle and mouse keys, flash, trail, animations, pointer speed, text cursor, double click, text size, mouse pointer, mono audio")

    def his(self, step):
        """Did he say just this himself, in this request? A program that asks is not him, and neither is what a page says."""
        if getattr(self.host.terppilot, "guest", None):
            return False
        said = str(getattr(self.host, "order", "") or self.host.said or "")
        same = lambda x: x and (x["what"], x["to"]) == (step["what"], step["to"])
        return any(same(self.quick(reflex.plain(part), None)) for part in [said, *re.split(r"[.,;!?]+|\b(?:and|then)\b", said)] if part.strip())

    # ---- doing it ------------------------------------------------------------
    def serve(self, step, window):
        what, to = str(step.get("what") or ""), str(step.get("to") if step.get("to") is not None else "on").casefold().strip().removesuffix("%").strip()
        if to == "?" and not what:
            return self.listed()
        id = self.find(what)
        if id in PAGES:
            return self.page(id, to)
        thing = THINGS[id]
        if id == "captions" and tweaks.Tweaks.build() < 22621:
            raise Trouble("live captions came with Windows 11, version 22H2, and this PC has an older one")
        was = thing.read()
        if to == "?":
            return f"{undo.big(thing.title)}: {thing.word(was)}."
        if id == "magnifier" and to in ("in", "out"):
            return self.zoom(to, was)
        new, short = self.aim(thing, was, to)
        if thing.same(was, new):
            return self.already(id, thing, was, short)
        self.agreed(dict(what=id, to=to), thing, was, new)
        if id == "filters" and not value(COLOURS, "HotkeyEnabled", 0):
            self.open(thing.page)
            return "Windows lets me switch the colour filter only while its keyboard shortcut is allowed, and that is off. Its page is open: the switch is there, and so is the one for the shortcut."
        self.set(thing, new, was)

        def back(old):                          # some take longer than undo.py waits
            thing.write(old)
            undo.until(lambda: thing.same(thing.read(), old), thing.wait, .05)
        undo.setting(self.host, "setting", thing.title, was, thing.read, back, thing.same)
        return " ".join(x for x in (f"{undo.big(thing.title)}: {thing.word(thing.read())} now{short}.", thing.more if not isinstance(thing, Dial) and to != "off" or id in ("animations", "caret") else "", self.reader(id, to)) if x)

    @staticmethod
    def aim(thing, was, to):
        """The value he wants, and a word about it if it is the last one there is."""
        if not isinstance(thing, Dial):
            if to not in ("on", "off"):
                raise Trouble(f"{thing.title} can only be on or off")
            return (thing.on if to == "on" else thing.off), ""
        if to in ("more", "less"):
            new = min(thing.high, max(thing.low, was + (thing.step if to == "more" else -thing.step)))
            new = was if (new - was) * (1 if to == "more" else -1) < 0 else new          # it stands beyond what the settings page offers
            return new, ", and that is as far as it goes" if new in (thing.low, thing.high) else ""
        if not re.fullmatch(r"\d{1,4}", to) or not thing.low <= int(to) <= thing.high:
            raise Trouble(f"{thing.title} goes from {thing.low} to {thing.high}")
        return int(to), ""

    @staticmethod
    def already(id, thing, was, short):
        return f"{undo.big(thing.title)}: {thing.word(was)} already{short}." + (" " + HIDDEN if id == "sticky" and not was else "")

    def agreed(self, step, thing, was, new):
        if self.his(step):
            return
        L, item = self.host.terppilot, f"{undo.big(thing.title)}: {thing.word(was)} now, then {thing.word(new)}"
        if not (L.approve if getattr(L, "guest", None) else self.host.approve)("Change this Windows setting", item):
            raise Declined("the user said no, so nothing was changed")
        if thing.read() != was:
            raise Trouble("something else changed that while I asked, so I left it")

    def set(self, thing, new, was):
        """And read back. What Windows does not take is said, with its own page for it, and nothing stays half changed."""
        try:
            thing.write(new)
        except OSError as e:
            self.host.log("note", text=f"ease {thing.title}: {e!r}"[:200])
        if not undo.until(lambda: thing.same(thing.read(), new), thing.wait, .05):
            if not thing.same(thing.read(), was):       # one of two parts took
                with contextlib.suppress(OSError):
                    thing.write(was)
            raise Trouble(f"Windows did not change {thing.title}. Say open {thing.page} settings, and it can be done there")

    @staticmethod
    def reader(id, to):
        """Only one of us may talk, and access.py settles who. He should not wonder why it went quiet."""
        if id != "narrator" or access.wants["reader"] not in ("auto", "text"):
            return ""
        return "From now on it reads to you what I have to say, and I stay quiet." if to == "on" else ""

    def zoom(self, to, was):
        """Magnifier's own keys. Pressed while it is closed they would open it, so then that is what he is asked about and hears."""
        if not was and to == "out":
            raise Trouble("Magnifier is not on")
        if not self.his(dict(what="magnifier", to=to)):
            self.agreed(dict(what="magnifier", to=to), Thing("Magnifier", THINGS["magnifier"].read, None), was, 1)
        if not was:
            self.set(THINGS["magnifier"], 1, was)
            undo.setting(self.host, "setting", "Magnifier", was, THINGS["magnifier"].read, THINGS["magnifier"].write)
            return "Magnifier: on now. Say magnifier zoom in to go closer."
        level = lambda: value(r"Software\Microsoft\ScreenMagnifier", "Magnification", 0)
        before, keys_ = level(), {"in": 0xBB, "out": 0xBD}
        press(WIN, keys_[to])
        moved = undo.until(lambda: level() != before, 1)

        def back():
            if not runs("magnifier"):           # closed since, and zooming in would open it again
                raise undo.Gone("Magnifier is closed by now, so there is nothing to put back.")
            press(WIN, keys_["out" if to == "in" else "in"])
        if moved or before != (1600 if to == "in" else 100):         # at its end already, nothing happened that could go back
            undo.note(self.host, "setting", "Magnifier's zoom", back)
        return f"Magnifier: {level()} percent." if moved else f"I told Magnifier to zoom {to}. It does not tell me how far it is."

    # ---- Windows' own pages -----------------------------------------------------
    def page(self, id, to):
        at, say = PAGES[id]
        now = value(r"Software\Microsoft\Accessibility", "TextScaleFactor", 100)
        if id == "text" and to.isdigit() and not 100 <= int(to) <= 225:
            raise Trouble("Windows' text size goes from 100 to 225 percent")
        if to == "?":
            return f"Text size: {now} percent." if id == "text" else "Only Windows' own page shows that. " + self.page(id, "")
        self.open(at)
        return say.format(f"It stands at {now} percent. ")

    def open(self, name):
        import system
        (mine := self.host.owner("sys")) and mine.do_settings(dict(to=name), None) or mine or native.launch("ms-settings:" + system.PAGES[name])

    def listed(self):
        on, unknown = [], []
        for id, thing in THINGS.items():
            try:
                if not isinstance(thing, Dial) and id != "animations" and thing.word(thing.read()) == "on":
                    on.append(thing.title)
            except Trouble:
                unknown.append(thing.title)
        return (f"On now: {undo.listed(on) if len(on) < 4 else ', '.join(on)}." if on else "None of them is on.") + (f" Windows does not tell me about {undo.listed(unknown)}." if unknown else "")

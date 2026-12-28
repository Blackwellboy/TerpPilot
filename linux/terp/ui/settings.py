"""TerpPilot's window: what it does, what it did, and what it may do. The first start is a page of it too."""
from __future__ import annotations

import math
import time

from . import look
from .look import button, classes, icon, label, named, round_, switch, u

GO = "What you ask, that window's text, other windows' titles and your notes go to "
BRAINS = {
    "claude": ("Claude Code", "Your Claude plan, through Claude Code as you signed it in. Best for longer jobs. " + GO + "Anthropic."),
    "chatgpt": ("ChatGPT", "Your ChatGPT plan, through Codex. Best for longer jobs. " + GO + "OpenAI."),
    "server": ("Your own local model", "Ollama, LM Studio, llama.cpp, vLLM and the like, on this PC or in your network. Any service that speaks OpenAI's protocol works. " + GO + "the address you enter."),
    "anthropic": ("Claude API key", "Billed per use. " + GO + "Anthropic."),
}
PAGES = (("home", "Home", "home"), ("history", "History", "history"), ("routines", "Routines", "routines"), ("memory", "Memory", "memory"), None,
         ("brain", "Brain", "brain"), ("voice", "Voice", "mic"), ("screen", "Shortcut and screen", "screen"), ("private", "Never look at", "lock"), ("health", "Permissions", "health"), ("about", "About", "about"))
TRIES = ("Open the calculator", "Search YouTube for lofi", "Turn the volume to 30", "Firefox left, Files right", "Show numbers", "Tell me when this is done")
NAMES = dict(ctrl="Ctrl", alt="Alt", shift="Shift", super="Super", space="Space", enter="Enter", esc="Esc", tab="Tab")
LANGUAGES = [("", "Tell by itself"), ("en", "English"), ("de", "Deutsch"), ("es", "Español"), ("fr", "Français"), ("it", "Italiano"), ("nl", "Nederlands"), ("pl", "Polski"), ("pt", "Português"), ("sv", "Svenska"), ("tr", "Türkçe"), ("uk", "Українська"), ("ja", "日本語"), ("ko", "한국어"), ("zh", "中文")]
HOTKEYS = ("ctrl+alt+l", "ctrl+alt+space", "super+alt+l", "super+shift+space", "ctrl+shift+f9")


def keys(combo: str) -> str:
    return "+".join(NAMES.get(k, k.upper() if len(k) < 4 else k.capitalize()) for k in str(combo).lower().split("+"))


def day(at: float) -> str:
    t, n = time.localtime(at), time.localtime()
    ago = (time.mktime((n.tm_year, n.tm_mon, n.tm_mday, 12, 0, 0, 0, 0, -1)) - time.mktime((t.tm_year, t.tm_mon, t.tm_mday, 12, 0, 0, 0, 0, -1))) / 86400
    return "Today" if round(ago) == 0 else "Yesterday" if round(ago) == 1 else time.strftime("%A, %-d %B" if t.tm_year == n.tm_year else "%-d %B %Y", t)


_Box = None


def _box(**k):
    """GTK remembers of an empty box that its height does not depend on its width, also after text has come into it. This one always says that it does."""
    global _Box
    if _Box is None:
        class Box(look.Gtk.Box):
            def do_get_request_mode(self):
                return look.Gtk.SizeRequestMode.HEIGHT_FOR_WIDTH
        _Box = Box
    return _Box(**k)


def vbox(*kids, space: float = 0, **k):
    b = _box(orientation=look.Gtk.Orientation.VERTICAL, spacing=u(space), **k)
    for w in kids:
        b.pack_start(w, False, False, 0)
    return b


def hbox(*kids, space: float = 8, grow=None, **k):
    b = _box(spacing=u(space), **k)
    for w in kids:
        b.pack_start(w, w is grow, w is grow, 0)
    return b


def edge(w, top: float = 0, bottom: float = 0, left: float = 0, right: float = 0):
    w.set_margin_top(u(top))
    w.set_margin_bottom(u(bottom))
    w.set_margin_start(u(left))
    w.set_margin_end(u(right))
    return w


def heading(text: str, first: bool = False):
    w = edge(label(text, "heading"), 0 if first else 26, 10, 2)
    return named(w, text, role=look.role("HEADING"))


def block(*rows, padded: bool = True):
    """Rows in one quiet block, with hairlines between them."""
    b = classes(vbox(), "block")
    for i, r in enumerate(rows):
        if i:
            b.pack_start(classes(look.Gtk.Box(), "split"), False, False, 0)
        if padded:
            hold = classes(_box(), "inline")
            hold.pack_start(r, True, True, 0)
            r = hold
        b.pack_start(r, False, False, 0)
    return b


def line(title: str, about: str = "", *right, tone: str = ""):
    left = vbox(label(title, "name", wrap=True), space=3, valign=look.Gtk.Align.CENTER)
    if about:
        left.pack_start(label(about, "about", *([tone] if tone else []), wrap=True), False, False, 0)
    return hbox(left, *right, space=18, grow=left)


def entry(text: str = "", hint: str = "", name: str = "", secret: bool = False):
    e = look.Gtk.Entry(text=text, placeholder_text=hint)
    e.set_valign(look.Gtk.Align.CENTER)
    e.set_width_chars(8)
    look.hinted(e)
    if secret:
        e.set_visibility(False)
        e.set_input_purpose(look.Gtk.InputPurpose.PASSWORD)
    return named(e, name or hint)


def choose(choices: list, now, go, name: str):
    """choices: (id, words)"""
    c = look.Gtk.ComboBoxText()
    c.set_valign(look.Gtk.Align.CENTER)
    for i, t in choices:
        c.append(str(i), t)
    if now is not None and str(now) not in [str(i) for i, _ in choices]:
        c.append(str(now), str(now))
    c.set_active_id(str(now))
    c.connect("changed", lambda w: go(w.get_active_id()))
    c.connect("scroll-event", lambda w, e: (w.stop_emission_by_name("scroll-event"), False)[1])     # scrolling the page changes no setting
    for w in c.get_cells():
        w.set_property("ellipsize", look.Pango.EllipsizeMode.END)
        w.set_property("max-width-chars", 26)
    return named(c, name)


class Field:
    """The large bars on the first page. They move with the voice."""
    def __init__(self, tall: float):
        self.level, self.to, self.tick, self.alive = 0.0, 0.0, 0, False
        self.w = look.Gtk.DrawingArea()
        self.w.set_size_request(-1, u(tall))
        self.w.connect("draw", self._draw)
        self.w.connect("map", lambda *_: self.go())
        self.w.connect("unmap", lambda *_: self.halt())

    def hear(self, x):
        self.to = max(self.to, min(1, x))
        self.go()

    def go(self):
        if not self.tick and self.w.get_mapped() and (self.to > .01 or self.alive) and not look.still():
            self.tick = look.GLib.timeout_add(33, self._step)

    def halt(self):
        if self.tick:
            look.GLib.source_remove(self.tick)
            self.tick = 0

    def _step(self):
        self.level += (self.to - self.level) * .3
        self.to *= .9
        self.w.queue_draw()
        if self.level < .005 and not self.alive:
            self.tick = 0
            return False
        return True

    def _draw(self, w, cr):
        wide, tall, t = w.get_allocated_width(), w.get_allocated_height(), time.monotonic() if not look.still() else 3.0
        n = max(16, int(min(wide, u(620)) / u(12)))
        x0, base = wide / 2 - n * u(12) / 2, tall * .8
        for i in range(n):
            p = (i + .5) / n * 2 - 1
            hill = math.exp(-p * p * 5)
            wave = .5 + .5 * math.sin(i * 1.7 + t * 1.1) * math.sin(i * .63 - t * .7)
            h = max(u(4), tall * .74 * hill * (.12 + .5 * wave * (.45 + .55 * min(1, self.level * 1.6)) + .38 * self.level * (.5 + .5 * math.sin(t * 9 + i * 1.3))))
            a = .16 + .84 * hill
            x = x0 + i * u(12)
            for g, s in ((u(5), .05), (u(2.5), .09)):
                look.rounded(cr, x - g, base - h - g, u(5) + 2 * g, h + 2 * g, u(5))
                cr.set_source_rgba(*look.LIME, s * a)
                cr.fill()
            look.rounded(cr, x, base - h, u(5), h, u(2.5))
            cr.set_source_rgba(*look.LIME, .92 * a)
            cr.fill()
            look.rounded(cr, x, base + u(7), u(5), h * .2, u(2.5))
            cr.set_source_rgba(*look.LIME, .1 * a)
            cr.fill()


class Window:
    def __init__(self, host):
        self.host, self.page, self.turn, self.field, self.places, self.thin = host, "", 0, None, {}, False
        self.step = 0 if host.get("ready") else host.get("setup_step", 0)
        G = look.Gtk
        w = self.win = G.Window(title="TerpPilot")
        classes(w, "terp", "page")
        w.set_default_size(u(900), u(660))
        w.set_position(G.WindowPosition.CENTER)
        bar = G.HeaderBar(show_close_button=True, custom_title=G.Box())
        bar.set_decoration_layout(":minimize,maximize,close")
        bar.show_all()
        w.set_titlebar(bar)
        w.connect("delete-event", lambda *_: (w.hide(), self._leave(), True)[-1])
        w.connect("key-press-event", self._key)
        self.side = classes(vbox(space=2), "side")
        self.side.set_size_request(u(190), -1)
        self.mark = look.Mark(22)
        brand = label("TerpPilot", "brand")
        self.names = [brand]                        # what goes when there is little room, and leaves the pictures
        self.side.pack_start(edge(hbox(self.mark.w, brand, space=9), 6, 16, 8), False, False, 0)
        for p in PAGES:
            if p is None:
                self.side.pack_start(edge(classes(G.Box(), "split"), 8, 8, 0, 0), False, False, 0)
                continue
            id_, title, pic = p
            b = G.Button()
            b.pic = icon(pic, 16)
            t = label(title)
            self.names.append(t)
            b.add(hbox(b.pic, t, space=10))
            classes(b, "place")
            b.connect("clicked", lambda _w, i=id_: self.open(i))
            named(b, title, role=look.role("PAGE_TAB"))
            self.places[id_] = b
            self.side.pack_start(b, False, False, 0)
        self.hint = vbox(space=7)
        self.side.pack_end(edge(self.hint, 0, 6, 8), False, False, 0)
        self.scroll = G.ScrolledWindow(hscrollbar_policy=G.PolicyType.EXTERNAL, overlay_scrolling=False)
        self.scroll.set_min_content_width(120)   # no more than that: a tiling desktop cuts off what does not fit
        self.scroll.set_min_content_height(240)
        self.scroll.connect("size-allocate", lambda *_: look.GLib.idle_add(self._fit))
        self.all = G.Box()
        self.menu = G.ScrolledWindow(hscrollbar_policy=G.PolicyType.NEVER, vscrollbar_policy=G.PolicyType.AUTOMATIC)
        self.menu.add(self.side)
        self.side.set_focus_vadjustment(self.menu.get_vadjustment())
        self.all.pack_start(self.menu, False, False, 0)
        self.all.pack_start(self.scroll, True, True, 0)
        w.add(self.all)
        self.all.show_all()

    def _fit(self):
        """The page stays readable in a wide window, and whole in a narrow one."""
        thin = 1 < self.all.get_allocated_width() < u(690)
        if thin != self.thin:
            self.thin = thin
            for w in (*self.names, self.hint):
                w.set_visible(not thin)
            self.side.set_size_request(-1 if thin else u(190), -1)
            for id_, title, _ in filter(None, PAGES):
                self.places[id_].set_tooltip_text(title if thin else None)
        port = self.scroll.get_child()
        if not port or port.get_allocated_width() <= 1:
            return False
        wide = port.get_allocated_width()
        body = port.get_child()
        if self.page == "welcome":
            room = wide - body.get_margin_start() - body.get_margin_end()
            body.set_size_request(max(u(200), min(u(560), room)), -1)
        else:
            side = max(u(12 if thin else 40), (wide - u(680)) // 2)
            if port.get_child().get_margin_start() != side:
                port.get_child().set_margin_start(side)
                port.get_child().set_margin_end(side)
        return False

    def hear(self, x):
        self.mark.hear(x)
        if self.field:
            self.field.hear(x)

    def _leave(self):
        self.page = ""

    def _key(self, w, e):
        if look.Gdk.keyval_name(e.keyval) == "Escape" and self.page != "welcome":
            w.close()
            return True
        if look.Gdk.keyval_name(e.keyval) in ("w", "q") and e.state & look.Gdk.ModifierType.CONTROL_MASK:
            w.close()
            return True
        return False

    def open(self, page: str = "") -> None:
        page = page or self.page or ("home" if self.host.get("ready", False) else "welcome")
        page = dict(settings="brain", permissions="health", hotkey="screen").get(page, page)
        if page != "welcome" and page not in self.places:
            page = "home"
        if page == self.page == "welcome":
            self.win.present()                          # keep the step and any edits in progress
            return
        again = page == self.page
        self.page = page
        self.draw(again)
        self.win.show()
        self.win.present()

    def refresh(self, what: str = "") -> None:
        if self.page and self.win.get_visible() and (not what or what in (self.page, "routines", "notes", "private", "health") and dict(notes="memory").get(what, what) == self.page):
            f = self.win.get_focus()
            if not isinstance(f, look.Gtk.Entry) or not f.get_text():           # nothing that is being typed goes away
                self.draw(True)

    # ---- pages ----

    def draw(self, again: bool = False) -> None:
        self.turn += 1
        self.field = None
        for i, b in self.places.items():
            on = i == self.page
            (b.get_style_context().add_class if on else b.get_style_context().remove_class)("on")
            b.pic.colour = look.LIME if on else look.DIM
            b.pic.queue_draw()
        for w in self.hint.get_children():
            w.destroy()
        self.hint.pack_start(classes(label(keys(self.host.get("hotkey", "ctrl+alt+l"))), "key"), False, False, 0)
        self.hint.get_children()[0].set_halign(look.Gtk.Align.START)
        self.hint.pack_start(label("Tap to talk, or hold it while you speak.", "about", wrap=True, chars=20), False, False, 0)
        self.hint.show_all()
        self.hint.set_visible(not self.thin)
        self.menu.set_visible(self.page != "welcome")
        at = self.scroll.get_vadjustment().get_value() if again else 0
        old = self.scroll.get_child()
        if old:
            self.scroll.remove(old)
            old.destroy()
        body = getattr(self, "_" + self.page)()
        port = look.Gtk.Viewport(shadow_type=look.Gtk.ShadowType.NONE)
        port.add(body)
        body.set_focus_vadjustment(self.scroll.get_vadjustment())
        port.show_all()
        self.scroll.add(port)
        if self.page == "welcome":
            # Start at the introduction. Tab reaches the first visible control.
            self.win.set_focus(None)
        elif not again and self.page == "home":
            self.talk_box.grab_focus()
        elif not again:
            self.places[self.page].grab_focus()
        self._fit()
        self.scroll.get_vadjustment().set_value(0)
        if at:
            look.GLib.timeout_add(30, lambda: self.scroll.get_vadjustment().set_value(at))

    def _page(self, title: str, *right):
        """A page with a heading, the same everywhere."""
        b = vbox()
        t = named(label(title, "title"), title, role=look.role("HEADING"))
        b.pack_start(edge(hbox(t, *right, grow=t), 0, 22), False, False, 0)
        return edge(b, 14, 40, 40, 40)

    def _later(self, what: str, into, make) -> None:
        """Looks something up, and puts what comes of it into this box, if the page is still there."""
        turn = self.turn

        def then(got):
            if turn != self.turn or not self.page:
                return
            for w in into.get_children():
                w.destroy()
            for w in make(got):
                into.pack_start(w, False, False, 0)
            into.show_all()
        if what == "history" and getattr(self, "_clearing_history", False):
            then([])
        else:
            self.host.look(what, then)

    def _set(self, key: str):
        return lambda v: self.host.setting(key, v)

    def _empty(self, title: str, hint: str):
        return vbox(label(title, "name", wrap=True), label(hint, "about", wrap=True, chars=60), space=5)

    def _do(self, what: str, then=None, button_=None, **more) -> None:
        """Does it, and draws the page anew if it went well."""
        turn = self.turn
        if button_:
            button_.set_sensitive(False)

        def done(no):
            if turn != self.turn:
                return
            if button_:
                button_.set_sensitive(True)
            if then:
                then(no)
            elif not no:
                self.draw(True)
        self.host.do(what, done, **more)

    # home

    def _home(self):
        G = look.Gtk
        t = label("What should I do?", "title", "mid", x=.5, wrap=True)
        sub = label(f"Press {keys(self.host.get('hotkey', 'ctrl+alt+l'))} in any app and talk, or type it here", "talk", x=.5, wrap=True)
        self.field = Field(140)
        e = entry("", "Tell Terp what to do")
        classes(e, "bare")
        self.talk_box = e
        go = round_("mic", "Talk", lambda: None, "main", size=19)
        go.get_style_context().remove_class("round")
        go.set_size_request(u(40), u(40))
        edge(go)

        def send(*_):
            s = e.get_text().strip()
            if s:
                e.set_text("")
                self.host.submit(s)
            else:
                self.host.talk()

        def change(*_):
            some = bool(e.get_text().strip())
            go.pic.name_ = "up" if some else "mic"
            go.pic.queue_draw()
            named(go, "Send" if some else "Talk")
            go.set_tooltip_text("Send" if some else "Talk")
        go.connect("clicked", send)
        e.connect("activate", lambda *_: e.get_text().strip() and send())
        e.connect("changed", change)
        box = classes(hbox(e, go, grow=e), "bigentry")
        grid = G.Grid(column_homogeneous=True, column_spacing=u(4))
        for i, s in enumerate(TRIES):
            b = button(s, lambda s=s: self.host.submit(s), "row")
            b.get_child().set_xalign(0)
            b.get_child().set_line_wrap(True)
            grid.attach(b, i % 2, i // 2, 1, 1)
        b = vbox(t, sub, self.field.w, box, edge(label("Try saying", "heading"), 20, 8, 12), grid, space=0, valign=G.Align.CENTER)
        edge(sub, 10)
        edge(self.field.w, 0, 8)
        warn = vbox()
        self._later("health", warn, self._missing)
        b.pack_start(warn, False, False, 0)
        b.reorder_child(warn, 0)
        return edge(b, 0, 26, 40, 40)

    def _missing(self, rows):
        bad = next((r for r in rows or [] if r.get("needed") and not r.get("ok")), None)
        if not bad:
            return []
        return [edge(block(line(bad["name"], bad.get("about", "") or bad.get("fix", ""), button("Show", lambda: self.open("health"), "amber"))), 0, 26)]

    # brain

    def _brain(self):
        b = self._page("Brain")
        b.pack_start(edge(label("Short commands never need it. For longer ones, choose where the text of your window may go.", "about", wrap=True), 0, 14, 2), False, False, 0)
        b.pack_start(self._brains(), False, False, 0)
        return b

    def _brains(self, short: bool = False):
        hold, details = vbox(), vbox(space=10)
        turn = self.turn
        state = dict(rows=None, provider=None)

        def fill(rows):
            rows = [dict(r) for r in rows or [] if r.get("id")] or [dict(id=i) for i in BRAINS]
            state["rows"] = rows
            now, first, out = self.host.get("brain", "claude"), None, []
            off = dict(id="none", title="Short commands only", about="Turn off planning and keep your model settings.")
            for r in [*rows, off]:
                if short and r["id"] == "anthropic":
                    continue
                title, about = BRAINS.get(r["id"], (r["id"], ""))
                x = self._choice(r.get("title") or title, r.get("missing") or r.get("about") or about, r["id"] == now, bool(r.get("missing")), bool(r.get("private")), first, lambda i=r["id"]: pick(i))
                x.provider = r["id"]
                first = first or x.radio
                out.append(x)
            # Inventory changes the list and sign-in offer, not an in-progress edit.
            brain = next((r for r in rows if r["id"] == now), dict(id=now))
            if state["provider"] != now:
                self._brain_details(details, brain, short)
                state["provider"] = now
            elif brain.get("signed") is False and not getattr(details, "sign_in", None):
                self._sign_in(details, now)
            return [block(*out, padded=False)]

        def pick(i):
            self.host.setting("brain", i)
            redraw(state["rows"], i)

        def redraw(rows, target=None):
            if turn != self.turn or not self.page:
                return
            if target is None:
                target = getattr(self.win.get_focus(), "provider", None)
            for w in hold.get_children():
                w.destroy()
            for w in fill(rows):
                hold.pack_start(w, False, False, 0)
            hold.show_all()
            for choice in hold.get_children()[0].get_children():
                if target and getattr(choice, "provider", None) == target and choice.get_sensitive():
                    choice.grab_focus()
                    break
        for w in fill(None):
            hold.pack_start(w, False, False, 0)
        self.host.look("brains", redraw)
        return vbox(hold, details, space=14)

    def _choice(self, title, about, on, no, private, group, go):
        b = look.Gtk.Button()
        dot = look.Gtk.DrawingArea()
        dot.set_size_request(u(18), u(18))
        dot.set_valign(look.Gtk.Align.START)

        def draw(w, cr):
            s = w.get_allocated_width()
            cr.set_line_width(1.5)
            cr.set_source_rgb(*(look.LIME if on else look.OFF))
            cr.arc(s / 2, s / 2, s / 2 - 1, 0, 7)
            cr.stroke()
            if on:
                cr.arc(s / 2, s / 2, s / 2 - u(4.5), 0, 7)
                cr.fill()
        dot.connect("draw", draw)
        head = hbox(label(title, "name"), space=8)
        if private:
            head.pack_start(hbox(icon("lock", 12, look.LIME), label("Private", "lime", "small"), space=4), False, False, 0)
        words = vbox(head, label(about, "about", wrap=True), space=3)
        b.add(hbox(dot, words, space=13, grow=words))
        classes(b, "flat")
        b.set_sensitive(not no)
        b.connect("clicked", lambda *_: go())
        b.radio = b
        named(b, title + (", chosen" if on else ""), about, look.role("RADIO_BUTTON"))
        return b

    def _field(self, title, w, *more):
        t = label(title, "about")
        t.set_size_request(u(170), -1)
        row = hbox(t, w, *more, grow=w)
        def fit(_, area):
            vertical = area.width < u(430)
            row.set_orientation(look.Gtk.Orientation.VERTICAL if vertical else look.Gtk.Orientation.HORIZONTAL)
        row.connect("size-allocate", fit)
        return row

    def _typed(self, key: str, hint: str, name: str, default: str = ""):
        """A box for a setting. It is kept when the user leaves it or presses Enter, not at every letter."""
        e = entry(str(self.host.get(key, default) or ""), hint, name)

        def keep(*_):
            v = e.get_text().strip()
            if v != str(self.host.get(key, default) or ""):
                self.host.setting(key, v)
            return False
        e.connect("activate", keep)
        e.connect("focus-out-event", keep)
        e.keep = keep
        return e

    def _sign_in(self, box, k):
        name = "Codex" if k == "chatgpt" else "Claude Code"
        b = button("Sign in", None, "main")
        t = label(f"{name} is here, but signed out.", "about", wrap=True)

        def sign(*_):
            t.set_text("Finish in your browser. I am waiting.")
            self._do("sign_in", lambda no: t.set_text(no) if no else self.draw(True), b, brain=k)
        b.connect("clicked", sign)
        box.sign_in = hbox(t, b, grow=t)
        box.pack_start(box.sign_in, False, False, 0)
        box.reorder_child(box.sign_in, 0)
        box.sign_in.show_all()

    def _brain_details(self, box, brain: dict, short: bool) -> None:
        for w in box.get_children():
            w.destroy()
        k = brain["id"]
        if k == "none":
            return
        said = label("", "about", wrap=True)
        boxes = []

        def tell(no, good="It works."):
            for c in ("lime", "red"):
                said.get_style_context().remove_class(c)
            classes(said, "red" if no else "lime")
            said.set_text(no or good)

        def add(*rows):
            for r in rows:
                box.pack_start(r, False, False, 0)

        box.sign_in = None
        if brain.get("signed") is False:
            self._sign_in(box, k)
        if not short and k == "claude":
            boxes = [self._typed("claude_model", "The best one for steps", "Model for steps"), self._typed("claude_thinker", "The best one for hard questions", "Model for hard questions")]
        elif not short and k == "chatgpt":
            boxes = [self._typed("chatgpt_model", "Best available", "Model")]
        elif not short and k == "anthropic":
            add(self._secret("Key", "anthropic", tell))
            boxes = [self._typed("anthropic_model", "The best one for steps", "Model for steps"), self._typed("anthropic_thinker", "The best one for hard questions", "Model for hard questions")]
        elif k == "server":
            at = self._typed("server_address", "http://127.0.0.1:11434/v1", "Address", "http://127.0.0.1:11434/v1")
            model = self._typed("server_model", "Name of the model", "Model")
            find = button("Find models")

            revision = 0

            def changed(*_):
                nonlocal revision
                revision += 1

            def lookup(*_):
                at.keep()
                find.set_label("Looking")
                changed()     # also retire any earlier menu for the same address
                current = revision
                self._do("find_models", lambda got: found(got, current), find, address=at.get_text().strip())

            def found(got, current):
                if find.get_parent() is None:
                    return
                find.set_label("Find models")
                if current != revision:
                    return
                if not isinstance(got, dict) or not got.get("names"):
                    tell(got if isinstance(got, str) and got else "The server answers but has no model yet.")
                    return
                names = list(dict.fromkeys(n for n in got["names"] if isinstance(n, str) and n.isprintable()
                                           and n == n.strip() and 0 < len(n) <= 300))
                if not names:
                    tell("The server gave no usable model names.")
                    return
                if at.get_text().strip() != got["address"]:
                    at.set_text(got["address"])
                    at.keep()
                chosen = model.get_text().strip()
                if len(names) == 1 and (not chosen or chosen == names[0]):
                    if not chosen:
                        model.set_text(names[0])
                        model.keep()
                    tell("", "Found it.")
                    return
                # Keep the user's choice until they pick another one. Include
                # the server's full ID even below the first forty results.
                full = "models/" + chosen
                if chosen and chosen not in names and full in names:
                    names.remove(full)
                    names.insert(0, full)
                tell("", "Choose a model." if len(names) == 1 else f"Found {len(names)} models.")
                menu = look.Gtk.Menu()
                offered = revision

                def choose(_, name):
                    if offered == revision and find.get_parent() is not None:
                        model.set_text(name)
                        model.keep()

                for n in names[:40]:
                    i = look.Gtk.MenuItem(label=n)
                    i.connect("activate", choose, n)
                    menu.append(i)
                menu.show_all()
                menu.attach_to_widget(find)
                menu.connect("selection-done", lambda popup: popup.destroy())
                menu.popup_at_widget(find, look.Gdk.Gravity.SOUTH_EAST, look.Gdk.Gravity.NORTH_EAST, None)

            at.connect("changed", changed)
            model.connect("changed", changed)
            find.connect("clicked", lookup)
            add(self._field("Address", at), self._field("Model", model, find))
            if not short:
                add(self._secret("Key, if it needs one", "server", tell), self._check("server_sees", "It can look at pictures"), self._check("server_thinks", "Let it think before each step (slower, and better for some small models)"))
            else:
                add(said)
        for e in boxes:
            add(self._field(e.get_accessible().get_name(), e))
        if not short:
            b = button("Try this brain")
            b.connect("clicked", lambda *_: (b.set_label("Trying"), self._do("try_brain", lambda no: (b.set_label("Try this brain"), tell(no)), b)))
            add(edge(hbox(b, said, space=12, grow=said), 4))
        elif k != "server":
            add(said)
        box.show_all()

    def _check(self, key, text):
        c = look.Gtk.CheckButton(active=bool(self.host.get(key, False)))
        c.add(edge(label(text, "small", wrap=True), 0, 0, 6))
        c.connect("toggled", lambda w: self.host.setting(key, w.get_active()))
        return named(c, text)

    def _secret(self, title, slot, tell):
        """A key goes in, and never comes back out."""
        e, b = entry("", "Paste it here", title, True), button("Save")
        have = dict(yes=False)

        def know(got):
            have["yes"] = bool((got or {}).get(slot))
            e.set_placeholder_text("Saved" if have["yes"] else "Paste it here")
            b.set_label("Remove" if have["yes"] and not e.get_text() else "Save")
            b.set_sensitive(have["yes"] or bool(e.get_text().strip()))
        e.connect("changed", lambda *_: know({slot: have["yes"]}))

        def save(*_):
            v = e.get_text().strip()
            if not v and not have["yes"]:
                return

            def then(no):
                e.set_text("")
                tell(no, "Saved." if v else "Removed.")
                know({slot: bool(v) if not no else have["yes"]})
            self._do("set_key", then, slot=slot, value=v)
        b.connect("clicked", save)
        e.connect("activate", save)
        turn = self.turn
        self.host.look("key", lambda got: know(got) if turn == self.turn else None)
        know({})
        return self._field(title, e, b)

    # voice

    def _voice(self):
        b = self._page("Voice")
        loud, rows = self.host.get("speaks", True), []
        rows.append(line("Answer out loud", "The speaker button on the bar does the same.", switch(loud, lambda v: (self.host.setting("speaks", v), self.host._bar.refresh()), "Answer out loud")))
        for what, key, title, about in (("voices", "voice", "Voice", "How Terp sounds."), ("ears", "ears", "Speech recognition", "Your speech goes to the speech server you entered." if self.host.get("ears_address", "") else "Your speech becomes text on this PC. A larger model hears better and takes longer."), ("mics", "mic", "Microphone", "Open only while you talk to Terp, and for a sound check.")):
            hold = look.Gtk.Box(valign=look.Gtk.Align.CENTER)

            def make(got, key=key, title=title):
                c = [(x.get("id", ""), x.get("title") or x.get("id") or "") if isinstance(x, dict) else (x, x) for x in got or []]
                if not c:
                    return [label("The usual one", "about")]
                w = choose(c, self.host.get(key, c[0][0]) or c[0][0], lambda v: self.host.setting(key, v), title)
                if key != "voice":
                    return [w]
                return [hbox(round_("speaker", "Listen to it", lambda: self.host.do("sample", voice=w.get_active_id() or "")), w)]
            self._later(what, hold, make)
            rows.append(line(title, about, hold))
        rows.append(line("The language you speak", "Terp hears better when it need not guess.", choose(LANGUAGES, self.host.get("language", "") or "", self._set("language"), "The language you speak")))
        def set_level(v):
            if v and not getattr(much, "reflecting", False):
                self.host.setting("voice_level", int(v))
        much = choose([(n, f"{n}%") for n in (100, 80, 60, 40)], int(self.host.get("voice_level", 100) or 100), set_level, "How loud Terp speaks")
        rows.append(line("How loud Terp speaks", "Only Terp. Your speakers stay as they are. The desktop's own voice does not follow this.", much))
        rows.append(self._sound_check(much))
        rows.append(line("Talking over it stops it", "Turn this off if it still hears its own voice from your speakers.", switch(self.host.get("barge", True), self._set("barge"), "Talking over it stops it")))
        rows.append(line("Require manual approval", "Use the Yes button or terppilot yes in your own terminal. Spoken and typed replies can still decline.",
                         switch(self.host.get("manual_approval", False), self._set("manual_approval"), "Require manual approval")))
        rows.append(line("Small sounds", "When it begins to listen, and when a timer is up.", switch(self.host.get("sounds", True), self._set("sounds"), "Small sounds")))
        b.pack_start(block(*rows), False, False, 0)
        b.pack_start(edge(label("Say “stop” to end anything.", "about", wrap=True), 14, 0, 2), False, False, 0)
        return b

    def _sound_check(self, loudness=None):
        """loudness: the box on the same page that says how loud it speaks."""
        said = label("", "about", wrap=True)
        named(said, "Result of the sound check")
        back = button("Put it back", name="Put the microphone level back")
        go = button("Check", name="Start the sound check")
        for w in (said, back):
            w.set_no_show_all(True)

        def tell(got, else_=""):
            got = got if isinstance(got, dict) else dict(say=got)
            said.set_text(got.get("say") or else_)
            said.set_visible(True)
            if "back" in got:
                back.set_visible(got["back"])
            if loudness and "voice" in got:
                # A result is a receipt, never a new user change. The user
                # could have adjusted this control while the reply travelled.
                loudness.reflecting = True
                try:
                    loudness.set_active_id(str(self.host.get("voice_level", got["voice"])))
                finally:
                    loudness.reflecting = False

        def start():
            tell("Listening to my own voice. Please be quiet for a moment.")
            self._do("sound_check", lambda got: tell(got, "That did not work."), go)

        def undo():
            self._do("sound_back", lambda got: tell(dict(got, back=False) if isinstance(got, dict) else got, "All is as it was."), back)
        go.connect("clicked", lambda *_: start())
        back.connect("clicked", lambda *_: undo())
        turn = self.turn
        self.host.look("sound_before", lambda some: back.set_visible(bool(some)) if turn == self.turn else None)       # also when this page was left meanwhile
        return vbox(line("Sound check", "Terp says a few sentences, and turns the microphone down if it hears itself too loudly. That level counts in every app. If it must, it speaks softer too.", back, go), said)

    # shortcut and screen

    def _screen(self):
        b = self._page("Shortcut and screen")
        now = self.host.get("hotkey", "ctrl+alt+l")
        pick = choose([(k, keys(k)) for k in HOTKEYS] + [("own", "Another one")], now, lambda v: own(v), "Shortcut")

        def own(v):
            if v != "own":
                self.host.setting("hotkey", v)
                self.draw(True)
                return
            self._listen_for_keys(pick)
        rows = [line("Shortcut", "Works in every app. Tap to talk, or hold it while you speak.", pick)]
        b.pack_start(block(*rows), False, False, 0)
        b.pack_start(heading("On screen"), False, False, 0)
        put = bool(self.host.get("spots", {}))
        rows = [line("Show what Terp presses", "A pointer of its own glides to each control.", switch(self.host.get("pointer", True), self._set("pointer"), "Show what Terp presses")),
                line("Keep the bar on screen", "Otherwise it shows up when you talk.", switch(self.host.get("bar", False), self._bar_on, "Keep the bar on screen")),
                line("Place of the bar", "Where you dragged it." if put else "Drag the bar anywhere on the screen. It stays there.", *([button("Put it back", lambda: (self.host.setting("spots", {}), self.host._bar._screens(), self.draw(True)))] if put else [])),
                line("Pictures of windows", "For games, drawings and apps without readable buttons. The picture goes to the brain you chose.", switch(self.host.get("pictures", False), self._set("pictures"), "Pictures of windows")),
                line("Start when I log in", "", switch(self.host.get("login", False), self._set("login"), "Start when I log in"))]
        b.pack_start(block(*rows), False, False, 0)
        return b

    def _bar_on(self, on):
        self.host.setting("bar", on)
        if self.host._bar.state in ("hidden", "idle"):
            self.host._bar.show("idle" if on else "hidden")

    def _listen_for_keys(self, pick):
        """The next keys that are pressed in this window become the shortcut."""
        d = self._dialog("Press the new shortcut")
        say = label("Hold Ctrl, Alt or Super and press another key.", "about", wrap=True, chars=40)
        d.box.pack_start(say, False, False, 0)
        d.box.pack_start(hbox(button("Cancel", d.close), halign=look.Gtk.Align.END), False, False, 0)
        M = look.Gdk.ModifierType

        def key(_w, e):
            low = (look.Gdk.keyval_name(look.Gdk.keyval_to_lower(e.keyval)) or "").lower()
            sign = chr(look.Gdk.keyval_to_unicode(look.Gdk.keyval_to_lower(e.keyval)) or 32)
            low = sign if not sign.isspace() and sign.isprintable() and sign != "+" else low.replace("_", "") if low.startswith("page") else low
            if low in ("escape", "\x1b"):
                d.close()
                return True
            if low.startswith(("control", "alt", "shift", "super", "meta", "iso_", "hyper", "caps", "num_lock")):
                return False
            mods = [n for n, m in (("ctrl", M.CONTROL_MASK), ("alt", M.MOD1_MASK), ("shift", M.SHIFT_MASK), ("super", M.SUPER_MASK | M.MOD4_MASK)) if e.state & m]
            if not set(mods) - {"shift"} and not (low[:1] == "f" and low[1:].isdigit()):
                say.set_text("That key is needed for writing. Hold Ctrl, Alt or Super with it.")
                return True
            self.host.setting("hotkey", "+".join(mods + ["enter" if low == "return" else low]))
            d.close()
            return True
        d.connect("key-press-event", key)
        d.connect("destroy", lambda *_: self.page and self.draw(True))
        d.show_all()

    def _dialog(self, title: str):
        d = look.Gtk.Window(title=title, transient_for=self.win, modal=True, resizable=False, type_hint=look.Gdk.WindowTypeHint.DIALOG, window_position=look.Gtk.WindowPosition.CENTER_ON_PARENT)
        classes(d, "terp", "page")
        bar = look.Gtk.HeaderBar(show_close_button=False, custom_title=look.Gtk.Box())
        d.set_titlebar(bar)
        d.box = edge(vbox(label(title, "title", "less"), space=18), 0, 24, 24, 24)
        d.box.set_size_request(max(180, min(u(400), self.win.get_size()[0] - u(64))), -1)
        d.add(d.box)
        return d

    # private

    def _private(self):
        b = self._page("Never look at")
        hold = vbox()
        b.pack_start(hold, False, False, 0)

        def make(got):
            rows = []
            for p in got or []:
                p = p if isinstance(p, dict) else dict(name=str(p))
                name = str(p.get("name", ""))
                rows.append(line(name, p.get("about") or ("This site" if "." in name else "Every window and page with this in its name"), button("Allow again", lambda n=name: self._do("private_remove", name=n), "low", name=f"Look at {name} again")))
            e, add = entry("", "An app, a site or a name", "An app, a site or a name to stay out of"), button("Add")
            say = label("Or say “never look at Chase”. Terp then reads, pictures and presses nothing there. Password managers are always left alone, also their pages in a browser.", "about", wrap=True)
            add.set_sensitive(False)

            def go(*_):
                n = e.get_text().strip()
                if n:
                    self._do("private_add", lambda no: (say.set_text(no), classes(say, "red")) if no else (e.set_text(""), self.draw(True)), add, name=n)
            e.connect("changed", lambda *_: add.set_sensitive(bool(e.get_text().strip())))
            e.connect("activate", go)
            add.connect("clicked", go)
            return [block(*rows, vbox(hbox(e, add, grow=e), say, space=9))]
        for w in make([]):
            hold.pack_start(w, False, False, 0)
        self._later("private", hold, make)
        b.pack_start(edge(label("Terp asks before it sends, posts, deletes, buys or allows something, and before it types into a terminal. That is decided by its code, not by a model, and it can't be turned off.", "about", wrap=True), 14, 0, 2), False, False, 0)
        return b

    # history

    def _history(self):
        find = entry("", "Search")
        find.set_size_request(u(190), -1)
        b, hold = self._page("History", find), vbox()
        b.pack_start(hold, False, False, 0)
        state = dict(all=[], open=set())

        def fill():
            w = find.get_text().strip().lower()
            rows = [r for r in state["all"] if not w or w in (str(r.get("goal", "")) + " " + str(r.get("say", ""))).lower()]
            if not state["all"]:
                return [self._empty("Nothing asked yet", f"Press {keys(self.host.get('hotkey', 'ctrl+alt+l'))} and tell Terp to open something. What you ask, what it did and how long it took shows up here.")]
            if not rows:
                return [self._empty(f"Nothing with “{w}”", "Try a shorter word.")]
            out, last, some = [], None, []
            for r in rows[:300] + [None]:
                d = day(float(r.get("at") or 0)) if r else None
                if d != last and some:
                    out += [heading(last, not out), block(*some, padded=False)]
                    some = []
                last = d
                if r:
                    some.append(self._record(r, state["open"]))
            if not w:
                out.append(edge(hbox(button("Clear history", self._clear_history)), 24))
            return out

        keep = block(line("Keep a history", "What you ask and what came of it, on this PC only.", switch(self.host.get("history", True), self._set("history"), "Keep a history")))

        def show(got=None):
            if got is not None:
                state["all"] = [r for r in got if isinstance(r, dict)]
            return fill()

        def again(*_):
            for w in hold.get_children():
                w.destroy()
            for w in fill():
                hold.pack_start(w, False, False, 0)
            hold.show_all()
        find.connect("changed", again)
        b.pack_start(edge(keep, 24), False, False, 0)
        self._later("history", hold, lambda got: show(got or []))
        return b

    def _record(self, r: dict, open_: set):
        key, ms = (r.get("at"), r.get("goal")), int(r.get("ms") or 0)
        when = label(time.strftime("%H:%M", time.localtime(float(r.get("at") or 0))), "clock")
        when.set_size_request(u(52), -1)
        when.set_valign(look.Gtk.Align.START)
        goal, say = label(str(r.get("goal", "")), "name", wrap=True), label(str(r.get("say", "")), "about", wrap=True)
        tone = dict(done="", answer="", ask="", stopped="off", declined="off").get(r.get("status"), "red")
        if tone:
            classes(say, tone)
        took = hbox(space=4, valign=look.Gtk.Align.START)
        if r.get("used_model") is False:
            bolt = icon("bolt", 12, look.LIME)
            bolt.set_tooltip_text("Handled without a model")
            took.pack_start(bolt, False, False, 0)
        took.pack_start(label(f"{ms} ms" if ms < 100 else f"{ms / 1000:.1f} s", "clock"), False, False, 0)
        words = vbox(goal, say, space=3)
        b = look.Gtk.Button()
        b.add(hbox(when, words, took, space=14, grow=words))
        classes(b, "flat")
        named(b, str(r.get("goal", "")), str(r.get("say", "")))
        more = vbox(space=6)
        for i, s in enumerate(r.get("steps") or [], 1):
            n = label(str(i), "clock", x=1)
            n.set_size_request(u(16), -1)
            t = label(str(s), "about", wrap=True)
            more.pack_start(hbox(n, t, space=9, grow=t), False, False, 0)
        more.pack_start(edge(hbox(button("Do it again", lambda: self.host.do("run", text=str(r.get("goal", ""))), "low")), 6), False, False, 0)
        edge(more, 0, 14, 84, 18)
        more.show_all()
        more.set_no_show_all(True)

        def look_(on):
            for w in (goal, say):
                w.set_lines(-1 if on else 1)
                w.set_ellipsize(look.Pango.EllipsizeMode.NONE if on else look.Pango.EllipsizeMode.END)
            more.set_visible(on)
        look_(key in open_)

        def flip(*_):
            on = key not in open_
            (open_.add if on else open_.discard)(key)
            look_(on)
        b.connect("clicked", flip)
        return vbox(b, more)

    def _sure(self, title: str, about: str, yes: str, go):
        d = self._dialog(title)
        d.box.pack_start(label(about, "about", wrap=True, chars=44), False, False, 0)
        no = button("Cancel", d.close)
        d.box.pack_start(hbox(no, button(yes, lambda: (d.close(), go()), "amber"), halign=look.Gtk.Align.END), False, False, 0)
        d.connect("key-press-event", lambda _w, e: look.Gdk.keyval_name(e.keyval) == "Escape" and (d.close(), True)[1])
        d.show_all()
        no.grab_focus()

    def _clear_history(self):
        def done(no):
            self._clearing_history = False
            if self.page == "history":
                self.draw(True)
            if no:
                self.host.note(no)

        def clear():
            # Withdraw the old page and its callbacks even before the UI
            # worker starts. Once it answers, the app guards reads.
            self._clearing_history = True
            self.draw(True)
            self.host.do("history_clear", done)

        self._sure("Clear all of the history?", "This cannot be undone.", "Clear history", clear)

    # routines

    def _routines(self):
        new = button("New routine", lambda: self._edit(None))
        b, hold = self._page("Routines", new), vbox()
        b.pack_start(hold, False, False, 0)

        def make(got):
            if not got:
                classes(new, "main")
                return [self._empty("One phrase, several things", "Say “when I say stream mode, open OBS, mute the sound and turn on dark mode”. From then on, “stream mode” does all of it. Or make one here.")]
            rows = []
            for r in got:
                name = str(r.get("name", ""))
                rows.append(line(f"“{name[:1].upper() + name[1:]}”", ", then ".join(str(g) for g in r.get("goals") or []), hbox(round_("pencil", f"Change {name}", lambda r=r: self._edit(r)), button("Run", lambda n=name: self.host.do("run", text=n), name=f"Run {name}"))))
            return [block(*rows)]
        self._later("routine_edits", hold, make)
        return b

    def _edit(self, r):
        d = self._dialog("Change routine" if r else "New routine")
        name = entry(str(r["name"]) if r else "", "stream mode", "When I say")
        steps, say, hints = vbox(space=7), label("", "about", "red", wrap=True), ("open OBS", "mute the sound", "turn on dark mode")
        add, save = button("Add a step", None, "low"), button("Save", None, "main")
        boxes: list = []

        def check(*_):
            save.set_sensitive(bool(name.get_text().strip()) and any(e.get_text().strip() for e, _ in boxes))
            add.set_visible(len(boxes) < 12)
            for i, (e, m) in enumerate(boxes):
                m.set_visible(len(boxes) > 1)
                named(e, f"Step {i + 1}")

        def more(text=""):
            e = entry(text, hints[len(boxes) % 3])
            m = round_("minus", "Remove this step", lambda: (boxes.remove(pair), row.destroy(), check()))
            row, pair = hbox(e, m, space=6, grow=e), (e, m)
            boxes.append(pair)
            e.connect("changed", check)
            e.connect("activate", lambda *_: more() if boxes[-1] is pair and e.get_text().strip() and len(boxes) < 12 else None)
            steps.pack_start(row, False, False, 0)
            row.show_all()
            check()
            if d.get_visible():
                e.grab_focus()
        for g in (r.get("goals") if r else None) or [""]:
            more(str(g))
        add.connect("clicked", lambda *_: more())
        name.connect("changed", check)

        def done(no):
            if no:
                say.set_text(no)
                save.set_sensitive(True)
            else:
                d.close()
                self.draw(True)
        def save_edit(*_):
            save.set_sensitive(False)
            self.host.do("routine_save", done, name=name.get_text().strip(),
                         goals=[e.get_text().strip() for e, _ in boxes if e.get_text().strip()],
                         old=str(r["name"]) if r else "", original=r)
        save.connect("clicked", save_edit)
        gap = look.Gtk.Box()
        foot = hbox(gap, button("Cancel", d.close), save, grow=gap)
        if r:
            foot.pack_start(button("Delete routine", lambda: self.host.do("routine_remove", done, name=str(r["name"]), original=r)), False, False, 0)
            foot.reorder_child(foot.get_children()[-1], 0)
        for w in (vbox(label("When I say", "about"), name, space=7), vbox(label("Do this, in order", "about"), steps, hbox(add), space=7), say, foot):
            d.box.pack_start(w, False, False, 0)
        d.connect("key-press-event", lambda _w, e: look.Gdk.keyval_name(e.keyval) == "Escape" and (d.close(), True)[1])
        d.show_all()
        check()
        name.grab_focus()

    # memory

    def _memory(self):
        b, hold = self._page("Memory"), vbox()
        b.pack_start(hold, False, False, 0)

        def make(got):
            if not got:
                return [self._empty("Nothing remembered yet", "Say “remember that my mom's birthday is on the 4th of May”. Terp uses these notes for every request, and you can remove any of them here.")]
            rows = []
            for n in got:
                t = label(str(n), wrap=True, select=True)
                rows.append(hbox(t, button("Forget", lambda n=n: self._do("note_remove", text=str(n)), "low", name=f"Forget: {n}"), space=12, grow=t))
            return [block(*rows), edge(label("Kept on this PC. With each longer request they also go to the brain you chose.", "about", wrap=True), 14, 0, 2)]
        self._later("notes", hold, make)
        return b

    # permissions and health

    def _health(self):
        b, hold = self._page("Permissions", button("Look again", lambda: self.draw(True))), vbox()
        b.pack_start(hold, False, False, 0)
        hold.pack_start(label("Looking", "about"), False, False, 0)
        self._later("health", hold, lambda got: [self._checks(got)] if got else [self._empty("Nothing to show", "TerpPilot could not look at this PC. Start it again, or run terppilot doctor in a terminal.")])
        b.pack_start(heading("Other programs"), False, False, 0)
        b.pack_start(block(line("Let other agents use this PC", "Claude Code, Codex and the like may then look at your windows and work in them through Terp. What needs a yes is still asked here, on your screen.", switch(self.host.get("agents", False), self._set("agents"), "Let other agents use this PC"))), False, False, 0)
        b.pack_start(edge(label("Terp asks before it sends, posts, deletes, buys or allows something. Nothing on this page changes that.", "about", wrap=True), 14, 0, 2), False, False, 0)
        return b

    def _checks(self, rows):
        out = []
        for r in sorted(rows, key=lambda r: (bool(r.get("ok")), not r.get("needed"))):
            ok, need, name = r.get("ok"), r.get("needed", True), str(r.get("name", ""))
            words = str(r.get("about") or "")
            left = line(name, words)
            if not ok and r.get("fix"):
                left.get_children()[0].pack_start(label(str(r["fix"]), "small", *(["amber"] if need else []), wrap=True, select=True), False, False, 0)
            if ok:
                right = hbox(icon("check", 15, look.LIME), label("Fine", "small", "lime"), space=6)
            elif r.get("act"):
                right = button(str(r["act"]), None, *(["amber"] if need else []), name=f"{r['act']}: {name}")
                right.connect("clicked", lambda w, n=name: self._do("fix", lambda no: self.draw(True), w, name=n))
            else:
                right = label("Missing" if need else "Not needed", "small", "amber" if need else "dim")
            right.set_valign(look.Gtk.Align.CENTER)
            left.pack_start(right, False, False, 0)
            out.append(left)
        return block(*out)

    # about

    def _about(self):
        b, hold = self._page("About"), vbox()

        def make(got):
            got = got or {}
            rows = [line("TerpPilot for Linux", " ".join(["Version", str(got["version"])]) if got.get("version") else "")]
            if got.get("desktop") or got.get("hands"):
                rows.append(line("This desktop", ", ".join(str(got[k]) for k in ("desktop", "hands") if got.get(k))))
            link = look.Gtk.LinkButton(uri="https://github.com/OnlyTerp/TerpPilot", label="Open")
            link.set_valign(look.Gtk.Align.CENTER)
            rows.append(line("Source and help", "github.com/OnlyTerp/TerpPilot", link))
            rows.append(line("The first steps", "Shows once more how to start.", button("Show", lambda: (setattr(self, "step", 0), self.open("welcome")))))
            return [block(*rows)]
        for w in make({}):
            hold.pack_start(w, False, False, 0)
        self._later("about", hold, make)
        b.pack_start(hold, False, False, 0)
        b.pack_start(edge(label("Your settings, history and notes stay on this PC, in files that only you can read. Your speech becomes text here, unless you entered a speech server of your own. What goes out, and to whom, is written beside each brain.", "about", wrap=True), 14, 0, 2), False, False, 0)
        return b

    # the first start

    def _welcome(self):
        G, s = look.Gtk, self.step

        def title(t, sub):
            a = named(label(t, "title", "huge" if s == 0 else "mid", x=.5), t, role=look.role("HEADING"))
            a.set_justify(G.Justification.CENTER)
            a.set_line_wrap(True)
            c = label(sub, "talk", x=.5, wrap=True, chars=54)
            c.set_justify(G.Justification.CENTER)
            c.set_halign(G.Align.CENTER)
            return vbox(a, c, space=12)
        self.field = Field((190, 70, 40, 130)[s])
        self.field.alive = True
        parts = [self.field.w]
        if s == 0:
            parts.append(title("Talk to your PC.\nIt does the rest.", "Terp presses the real buttons in the apps you already have open. Your mouse mostly stays where it is."))
        elif s == 1:
            hold = vbox()
            hold.pack_start(label("Looking", "about", x=.5), False, False, 0)
            self._later("health", hold, lambda got: [self._checks(got)] if got else [])
            parts += [title("What it needs", "Fix what is amber now or later. The rest works without it."), hold]
        elif s == 2:
            parts += [title("Who does the thinking?", "Short commands never need it. For longer ones, choose where the text of your window may go."), self._brains(True)]
        elif self.host.get("ears") in ("none", "off"):
            parts.append(title("Type your first request", "Click Done, then type “open the calculator” on the Home page."))
        else:
            k = classes(label(keys(self.host.get("hotkey", "ctrl+alt+l")), x=.5), "key", "big")
            k.set_halign(G.Align.CENTER)
            parts += [title("Click Done, then tap this shortcut", "Say “open the calculator” or “set a timer for ten minutes”. Say “stop” to end anything."), edge(k, 8, 8)]
            if self.host.get("speaks", True) and self.host.get("ears", "") not in ("none", "off"):
                parts.append(block(self._sound_check()))

        def move(by):
            if s + by > 3:
                self.host.setting("ready", True)
                self.step = 0
                self.open("home")
                return
            self.step = s + by
            if not self.host.get("ready"):
                self.host.setting("setup_step", self.step)
            self.draw()
        self.next = button(("Get started", "Continue", "Continue", "Done")[s], lambda: move(1), "tall", "main")
        gap = G.Box()
        foot = hbox(button("Back", lambda: move(-1), "tall"), gap, self.next, grow=gap) if s else hbox(self.next, halign=G.Align.CENTER)
        b = vbox(*parts, edge(foot, 10), space=22, valign=G.Align.CENTER, halign=G.Align.CENTER)
        return edge(b, 4, 30, 30, 30)

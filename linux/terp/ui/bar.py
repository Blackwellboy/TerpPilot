"""The bar: one dark pill at the bottom of the screen, or where the user dragged it. It tells at a glance that you are heard and what is being done.
It never takes the keyboard, except while the user types in it or answers with the keyboard. Only for the main thread: Ui in __init__.py brings everything here."""
from __future__ import annotations

import time

from . import look
from .look import u
from ..app import BY_HAND, CLICK

WIDE, RIM_X, RIM_Y, TALL, GAP = 420, 50, 26, 560, 8          # the pill at its widest, the room around it for its shadow, the height of the stage it stands on, the least distance to an edge
STATES = ("hidden", "idle", "listening", "working", "asking", "done", "trouble", "typing")
MOODS = dict(hidden="off", idle="off", listening="on", working="working", asking="ask", done="done", trouble="broken", typing="off")


def spot_of(bar: tuple, area: tuple) -> dict:
    """Where the user put it: how far from the nearest edges. So it stays there on a screen of another size, and grows away from the edge. Both are x, y, w, h."""
    x, y, w, h = bar
    ax, ay, aw, ah = area
    mid = x + w / 2
    side = -1 if mid < ax + aw / 3 else 1 if mid > ax + aw * 2 / 3 else 0
    top = y + h / 2 < ay + ah / 2
    return dict(side=side, top=top, x=round(x - ax if side < 0 else ax + aw - x - w if side > 0 else mid - ax - aw / 2), y=round(y - ay if top else ay + ah - y - h))


def point_of(spot: dict, area: tuple, wide: float, gap: float = GAP) -> tuple[float, float]:
    """The point of the bar that never moves when it grows: a corner, or the middle of its lower or upper side. The bar at its widest fits from there."""
    ax, ay, aw, ah = area

    def fit(v, low, high):
        return max(low, min(high, v))
    side, x, y = spot.get("side", 0), float(spot.get("x", 0)), float(spot.get("y", 0))
    room, up, half = max(gap, aw - wide - gap), fit(y, gap, max(gap, ah - 64)), max(0, (aw - wide) / 2 - gap)
    across = ax + fit(x, gap, room) if side < 0 else ax + aw - fit(x, gap, room) if side > 0 else ax + aw / 2 + fit(x, -half, half)
    return across, ay + up if spot.get("top") else ay + ah - up


def good_spot(s) -> bool:
    return isinstance(s, dict) and all(isinstance(s.get(k, 0), (int, float)) for k in ("side", "x", "y"))


class Bar:
    def __init__(self, host):
        """host: Ui, with get(key, default), submit, stop, talk, setting, do, open_settings"""
        self.host = host
        G, D = look.Gtk, look.Gdk
        self.state, self.text, self.sub, self.goal, self.took, self.undo, self.muted, self.talks = "hidden", "", "", "", None, False, False, False
        self.steps, self.since, self.answer, self.asked_at, self.fix, self.page = [], 0.0, None, 0.0, "", ""
        self.near = self.has_keys = False
        self.under = ("hidden", {})                     # what to go back to when typing ends
        self.now, self.to, self.speed, self.fade, self.fade_to = [0.0] * 4, (0, 0, 0, 0), [0.0] * 4, 0.0, 0.0
        self.align, self.tick, self.last, self.leaving, self.going, self.clock = "top", 0, 0, 0, 0, 0
        self.origin, self.grab, self.moving, self.at, self.before, self.placed = (0, 0), None, False, None, None, False
        self.home, self.away, self.carried, self.free, self.area = (0, 0), (0, 0), False, True, None
        self.side, self.top, self.new = 0, False, 1.0

        w = self.win = G.Window(type=G.WindowType.TOPLEVEL)
        w.set_title("TerpPilot")
        w.set_decorated(False)
        w.set_resizable(False)
        w.set_app_paintable(True)
        look.classes(w, "terp", "bar")
        self._see_through()
        w.set_accept_focus(False)
        w.set_focus_on_map(False)
        w.set_skip_taskbar_hint(True)
        w.set_skip_pager_hint(True)
        if look.KIND == "layer":
            look.as_layer(w, "OVERLAY")
        else:
            w.set_type_hint(D.WindowTypeHint.NOTIFICATION if look.KIND == "x11" else D.WindowTypeHint.UTILITY)
            w.set_keep_above(True)
            w.stick()
        w.add_events(D.EventMask.ENTER_NOTIFY_MASK | D.EventMask.LEAVE_NOTIFY_MASK | D.EventMask.BUTTON_PRESS_MASK | D.EventMask.BUTTON_RELEASE_MASK | D.EventMask.POINTER_MOTION_MASK)
        self._build()
        w.connect("draw", self._draw)
        w.connect("enter-notify-event", self._enter)
        w.connect("leave-notify-event", self._leave)
        w.connect("button-press-event", self._press)
        w.connect("motion-notify-event", self._drag)
        w.connect("button-release-event", self._release)
        w.connect("key-press-event", self._key)
        w.connect("delete-event", lambda *_: True)
        w.connect("focus-out-event", self._lost)
        s = w.get_screen()
        s.connect("monitors-changed", lambda *_: look.GLib.timeout_add(300, self._screens))
        s.connect("composited-changed", lambda *_: (self._see_through(), self._feel(), w.queue_draw()))

    def _see_through(self) -> None:
        s = self.win.get_screen()
        self.glass = s.is_composited() or look.KIND != "x11"
        v = s.get_rgba_visual() if self.glass else s.get_system_visual()
        if v and not self.win.get_realized():
            self.win.set_visual(v)

    # ---- what is in it ----

    def _build(self) -> None:
        G, P = look.Gtk, look.Pango
        bar = self

        class Stage(G.Fixed):
            """As large as it is told to be. A Fixed grows with what is moved in it, and then the desktop pushes the window up."""
            def do_get_preferred_width(self): return (bar.stage_size[0],) * 2
            def do_get_preferred_height(self): return (bar.stage_size[1],) * 2
            def do_get_preferred_width_for_height(self, _h): return self.do_get_preferred_width()
            def do_get_preferred_height_for_width(self, _w): return self.do_get_preferred_height()
        self.stage = Stage()
        self.win.add(self.stage)
        self.box = G.Box(orientation=G.Orientation.VERTICAL)
        self.stage.put(self.box, 0, 0)
        self.mark = look.Mark()
        self.line = look.label("", "line", wrap=True)
        self.line.set_lines(2)
        self.line.set_ellipsize(P.EllipsizeMode.END)
        self.more = look.label("", "dim", "small")
        self.more.set_ellipsize(P.EllipsizeMode.END)
        self.more.set_max_width_chars(1)
        self.words_ = G.Box(orientation=G.Orientation.VERTICAL, spacing=1, valign=G.Align.CENTER)
        self.words_.pack_start(self.line, False, False, 0)
        self.words_.pack_start(self.more, False, False, 0)
        self.entry = G.Entry(placeholder_text="Tell Terp what to do", has_frame=False, valign=G.Align.CENTER)
        look.classes(self.entry, "bare")
        look.named(self.entry, "Tell Terp what to do")
        self.entry.connect("activate", lambda *_: self._send())
        look.hinted(self.entry)
        self.writing = ""                               # what an input method is still putting together: Enter belongs to it then
        self.entry.connect("preedit-changed", lambda _w, t: setattr(self, "writing", t))
        self.entry.connect("changed", lambda *_: self.b_send.set_sensitive(bool(self.entry.get_text().strip())))
        self.time = look.label("", "clock")
        self.b_undo = look.button("Undo", self._undo)
        self.b_stop = look.button("Stop", self.host.stop)
        self.b_send = look.button("Send", self._send, "main")
        self.b_talk = look.button("Talk", self.host.talk, "main")
        self.b_fix = look.button("Fix", self._fix, "main")
        self.row = G.Box(spacing=u(12))
        for w, grow in ((self.mark.w, False), (self.words_, True), (self.entry, True), (self.time, False), (self.b_undo, False), (self.b_fix, False), (self.b_stop, False), (self.b_send, False), (self.b_talk, False)):
            self.row.pack_start(w, grow, grow, 0)

        self.tools = G.Box(spacing=u(2), halign=G.Align.END)
        self.t_type = look.round_("keyboard", "Type instead", self.toggle_typing, size=17)
        self.t_open = look.round_("window", "Open TerpPilot", lambda: (self._settle_after_click(), self.host.open_settings("home")), size=17)
        self.t_voice = look.round_("speaker", "Stop answering out loud", self._voice, size=17)
        self.t_mic = look.round_("mic", "Mute the microphone", self._mute, size=17)
        self.t_end = look.button("End", self.host.talk, name="Stop listening")
        self.t_end.set_margin_start(u(4))
        for w in (self.t_type, self.t_open, self.t_voice, self.t_mic, self.t_end):
            self.tools.pack_start(w, False, False, 0)

        self.list = G.Box(orientation=G.Orientation.VERTICAL, spacing=u(5))

        self.asked = look.label("", wrap=True, select=True)
        self.asked.set_valign(G.Align.START)
        self.scroll = G.ScrolledWindow(hscrollbar_policy=G.PolicyType.NEVER, overlay_scrolling=False)
        self.scroll.add(self.asked)
        frame = look.classes(G.Box(), "asked")
        frame.pack_start(self.scroll, True, True, 0)
        self.long = look.label("Scroll to read all of it", "amber", "small")
        self.b_no = look.button("No, leave it", lambda: self.reply(False), "tall")
        self.b_yes = look.button("Yes, do it", lambda: self.reply(True), "tall", "amber")
        both = G.Box(spacing=u(8), homogeneous=True)
        both.pack_start(self.b_no, True, True, 0)
        both.pack_start(self.b_yes, True, True, 0)
        self.question = G.Box(orientation=G.Orientation.VERTICAL, spacing=u(10))
        look.named(self.question, "Question", role=look.role("ALERT"))
        self.question.pack_start(frame, False, False, 0)
        self.question.pack_start(self.long, False, False, 0)
        self.question.pack_start(both, False, False, 0)
        for m in ("start", "end", "bottom"):
            getattr(self.question, "set_margin_" + m)(u(14))
        for w in (self.tools, self.list, self.row, self.question):
            self.box.pack_start(w, False, False, 0)
        self.box.show_all()
        look.named(self.win, "TerpPilot")
        self.stage.show()

    def _undo(self):
        self.undo = False
        self.host.do("undo")
        self.refresh()

    def _fix(self):
        self.host.open_settings(self.page or "health")

    def _voice(self):
        self.host.setting("speaks", not self.host.get("speaks", True))
        self.refresh()

    def _mute(self):
        self.muted = not self.muted
        self.host.do("mute", on=self.muted)
        self.refresh()

    def _settle_after_click(self):
        self.near = False
        self.refresh()

    # ---- what it shows ----

    def show(self, state: str, force: bool = False, **more) -> None:
        if state not in STATES:
            state = "working" if state == "thinking" else "trouble" if state in ("fail", "error") else "done"
        if force:
            self.entry.set_text("")
        elif self.state == "asking" and state == "typing" and self.host.get("manual_approval", False):
            return
        elif self.state == "typing" and state in ("idle", "listening", "done") or self.state == "typing" and state == "hidden" and self.entry.get_text().strip():
            self.under = (state, more)                  # what the user is writing stays
            return
        if state != "asking":
            self._drop()
        if state == "typing" and self.state != "typing":
            self.under = (self.state if self.state in ("idle", "listening", "done") else "hidden", dict(text=self.text, took=self.took, undo=self.undo, muted=self.muted))
        was, self.state = self.state, state
        text = str(more.get("text") or "")
        self.took, self.undo, self.fix, self.page = more.get("took"), bool(more.get("undo")), str(more.get("fix") or ""), str(more.get("page") or "")
        self.talks = bool(more.get("speaking", False)) if state != "hidden" else False
        if "muted" in more or state in ("hidden", "idle"):
            self.muted = bool(more.get("muted"))
        self.sub = str(more.get("sub") or "")
        if state == "working":
            if was != "working" or more.get("goal"):
                self.steps = []
            if was not in ("working", "asking") or not self.since or more.get("goal"):
                self.since = time.monotonic()
            self.goal = str(more.get("goal") or (self.goal if was in ("working", "asking") else ""))
            text = text or (self.text if was == "working" else self.goal or "Working")
        elif state == "typing":
            if text:
                self.entry.set_text(text)
        elif state != "asking":
            self.steps = self.steps if state in ("done", "trouble") else []
        self.text = text
        self._keys(state == "typing" or state == "asking" and bool(more.get("keyboard")))
        if state == "typing":
            self.entry.grab_focus_without_selecting()
            self.entry.set_position(-1)
        if was != state:
            self.new = 0.0
            self.near = self.near and state != "hidden" and was != "hidden"
        self._plan_to_go(more.get("stay"))
        self._clock()
        self.refresh()
        if state in ("done", "trouble") or state == "asking":
            self._announce(self.text if state != "asking" else "Should I do this? " + self.asked.get_text())

    def ask(self, question: str, answer, keyboard: bool = False) -> None:
        self._drop()
        self.answer, self.asked_at = answer, time.monotonic()
        self.asked.set_text(question)
        self.scroll.get_vadjustment().set_value(0)
        sub = "Say yes or no" if self.under[0] == "listening" or self.state == "listening" else "Nothing happens until you answer"
        self.show("asking", text="Should I do this?", sub=BY_HAND if self.host.get("manual_approval", False) else sub, keyboard=keyboard)

    def reply(self, yes: bool, spoken: bool = False) -> None:
        """The user's answer. A click that was already on its way when the question came up does not count as a yes."""
        if not self.answer or yes and not spoken and time.monotonic() - self.asked_at < CLICK:
            return
        a, self.answer = self.answer, None
        self._keys(False)
        self.show("working" if yes else "done", text="" if yes else "Okay, I leave it", **(dict(stay=2) if not yes else {}))
        self.host.call(a, yes)

    def _drop(self) -> None:
        a, self.answer = self.answer, None
        if a:
            self.host.call(a, None)

    def words(self, text: str) -> None:
        if self.state == "typing":
            self.under = ("listening", dict(text=text))
        elif self.state in ("listening", "idle", "hidden", "done", "trouble"):
            if self.state != "listening":
                self.show("listening", text=text)
            elif text != self.text:
                self.text = text
                self.refresh()

    def step(self, text: str, ok=True) -> None:
        if self.steps and self.steps[-1][1] is None and (ok is not None or self.steps[-1][0] == text):
            self.steps[-1] = (text, ok)
        else:
            self.steps.append((text, ok))
        if self.state == "working":
            self.text = text
            self.refresh()

    def note(self, text: str) -> None:
        self.sub = text
        self.refresh()

    def speaking(self, on: bool) -> None:
        self.talks = on
        self._plan_to_go(None)
        self.refresh()

    def toggle_typing(self) -> None:
        if self.state == "typing":
            self.leave()
        else:
            self.show("typing")

    def leave(self) -> None:
        """Typing ends without sending."""
        state, more = self.under
        self._keys(False)
        self.state = "none"
        self.show("idle" if state == "hidden" and self.host.get("bar", False) else state, **more)

    def _send(self) -> None:
        t = self.entry.get_text().strip()
        if not t:
            return
        self.entry.set_text("")
        self._keys(False)
        self.state = "none"
        self.show("working", text=t, goal=t)
        self.host.submit(t)

    def _plan_to_go(self, stay) -> None:
        if self.going:
            look.GLib.source_remove(self.going)
            self.going = 0
        if self.state not in ("done", "trouble") or self.talks or stay == 0:
            return
        s = stay or min(16, (4 if self.state == "done" else 7) + len(self.text) / 16)

        def go():
            if self.near or self.moving:
                return True
            self.going = 0
            self.show("idle" if self.host.get("bar", False) else "hidden")
            return False
        self.going = look.GLib.timeout_add(int(s * 1000), go)

    def _clock(self) -> None:
        if self.state == "working" and not self.clock:
            def tick():
                if self.state != "working":
                    self.clock = 0
                    return False
                s = int(time.monotonic() - self.since)
                if s > 1 and self.time.get_text() != f"{s} s":
                    self.refresh()
                return True
            self.clock = look.GLib.timeout_add(250, tick)

    def _announce(self, text: str) -> None:
        try:
            self.win.get_accessible().emit("announcement", text)            # ATK 2.46 and newer: a screen reader says it
        except Exception:
            pass

    # ---- its size ----

    def refresh(self) -> None:
        st, L = self.state, look
        asking, typing, working = st == "asking", st == "typing", st == "working"
        shown = self.text or {"listening": "Muted" if self.muted else "Listening", "idle": "Terp"}.get(st, "")
        tiny = st == "listening" and not self.text and not self.near and not self.sub and not self.muted
        near = self.near and not asking and st != "hidden"
        self.mark.set("off" if st == "listening" and self.muted else "on" if st == "done" else MOODS.get(st, "off"), self.talks)
        above = near and not self.top
        self.tools.set_visible(near)
        steps = self.steps[-5:] if near and working and len(self.steps) > 1 else []
        was = self.list.get_visible() or self.tools.get_visible()
        self._steps(steps)
        self.words_.set_visible(not tiny and not typing)
        self.entry.set_visible(typing)
        self.question.set_visible(asking)
        s = int(time.monotonic() - self.since) if working else 0
        took = "" if self.took is None or asking or st not in ("done", "trouble") else f"{self.took * 1000:.0f} ms" if self.took < .1 else f"{self.took:.1f} s"
        clock = f"{s} s" if s > 1 else took
        self.time.set_text(clock)
        self.time.set_visible(bool(clock) and not tiny)
        self.b_undo.set_visible(self.undo and st == "done")
        self.b_stop.set_visible(working or self.talks and not asking and not typing)
        self.b_send.set_visible(typing)
        self.b_send.set_sensitive(bool(self.entry.get_text().strip()))
        self.b_talk.set_visible(st == "idle")
        self.b_fix.set_visible(st == "trouble" and bool(self.fix))
        self.b_fix.set_label(self.fix or "Fix")
        self.t_mic.set_visible(st == "listening")
        self.t_end.set_visible(st == "listening")
        self._pic(self.t_mic, "muted" if self.muted else "mic", "Unmute the microphone" if self.muted else "Mute the microphone", self.muted)
        loud = self.host.get("speaks", True)
        self._pic(self.t_voice, "speaker" if loud else "silent", "Stop answering out loud" if loud else "Answer out loud", not loud)
        self._pic(self.t_type, "keyboard", "Type instead", typing)
        self.more.set_text(self.sub)
        self.more.set_visible(bool(self.sub))
        L.named(self.line, shown)
        ctx = self.line.get_style_context()
        (ctx.add_class if st in ("idle",) or not self.text else ctx.remove_class)("dim")

        ends = [w for w in (self.b_undo, self.b_stop, self.b_send, self.b_talk, self.b_fix) if w.get_visible()]
        self.row.set_margin_start(u(17))
        self.row.set_margin_end(u(17) if tiny else u(10) if ends else u(20))
        self.row.set_size_request(-1, u(44 if tiny else 56))
        self.words_.set_margin_top(u(8))
        self.words_.set_margin_bottom(u(8))
        self.tools.set_margin_top(u(9 if above else 0))
        self.tools.set_margin_bottom(u(0 if above else 9))
        self.tools.set_margin_end(u(10))
        self.tools.set_margin_start(u(10))
        # The tools and the steps stand on the side away from the edge, so that the row stays under the mouse.
        for i, w in enumerate((self.tools, self.list, self.row, self.question) if not self.top else (self.row, self.question, self.list, self.tools)):
            self.box.reorder_child(w, i)
        self._fit(shown, tiny, asking or typing or bool(steps), ends + ([self.time] if clock and not tiny else []))
        if st == "hidden":
            self.fade_to = 0.0
            if self.fade <= 0:
                self.win.hide()
            else:
                self._run()
            return
        w = self.box.get_preferred_width()[1]
        h = self.box.get_preferred_height_for_width(w)[1]
        self.box.set_size_request(w, -1)
        if self.new >= 1 and (near or was):
            self.align = "bottom" if not self.top else "top"
        elif self.new < 1:
            self.align = "top" if not self.top else "bottom"
        self._place(w, h)

    def _fit(self, shown: str, tiny: bool, full: bool, others: list) -> None:
        """As wide as its words, up to two lines."""
        self.box.set_size_request(u(WIDE) if full else -1, -1)
        if tiny or not self.words_.get_visible():
            return
        rest = u(17) + u(26) + self.row.get_margin_end() + u(12) + sum(w.get_preferred_width()[1] + u(12) for w in others)
        room = u(WIDE) - rest
        lay = self.line.create_pango_layout(shown)
        wide = lay.get_pixel_size()[0] + 2
        if wide > room:
            lay.set_width(room * look.Pango.SCALE)
            lay.set_wrap(look.Pango.WrapMode.WORD_CHAR)
            if self.state == "listening" and lay.get_line_count() > 2:           # what was said last matters most
                parts = shown.split(" ")
                low, high = 0, len(parts)
                while low < high:
                    mid = (low + high) // 2
                    lay.set_text("…" + " ".join(parts[mid:]), -1)
                    low, high = (low, mid) if lay.get_line_count() <= 2 else (mid + 1, high)
                shown = "…" + " ".join(parts[low:]) if low < len(parts) else "…" + shown[-60:]
                lay.set_text(shown, -1)
            wide = min(room, lay.get_pixel_size()[0] + 2) if lay.get_line_count() <= 2 else room
        self.line.set_lines(1 if self.sub else 2)
        if self.line.get_text() != shown:
            self.line.set_text(shown)
        if self.sub:
            wide = max(wide, min(room, self.more.create_pango_layout(self.sub).get_pixel_size()[0] + 2))
        self.words_.set_size_request(max(wide, room if full else 0), -1)
        if self.state == "asking":
            lay = self.asked.create_pango_layout(self.asked.get_text())
            lay.set_wrap(look.Pango.WrapMode.WORD_CHAR)
            lay.set_width((u(WIDE) - 2 * u(28) - u(12)) * look.Pango.SCALE)
            tall = lay.get_pixel_size()[1] + 2
            self.scroll.set_size_request(-1, min(u(230), max(u(20), tall)))
            self.scroll.set_policy(look.Gtk.PolicyType.NEVER, look.Gtk.PolicyType.ALWAYS if tall > u(230) else look.Gtk.PolicyType.EXTERNAL)
            self.long.set_visible(tall > u(230))

    def _pic(self, b, name: str, text: str, on: bool) -> None:
        if b.pic.name_ != name or b.get_tooltip_text() != text:
            b.pic.name_ = name
            b.set_tooltip_text(text)
            look.named(b, text)
            b.pic.queue_draw()
        (b.get_style_context().add_class if on else b.get_style_context().remove_class)("on")

    def _steps(self, steps: list) -> None:
        for w in self.list.get_children():
            w.destroy()
        for t, ok in steps[:-1]:
            row = look.Gtk.Box(spacing=u(10))
            row.pack_start(look.icon("check" if ok else "dots" if ok is None else "cross", 14, look.LIME if ok else look.DIM if ok is None else look.RED), False, False, 0)
            t_ = look.label(t, "dim", "step")
            t_.set_ellipsize(look.Pango.EllipsizeMode.END)
            t_.set_max_width_chars(1)
            row.pack_start(t_, True, True, 0)
            self.list.pack_start(row, False, False, 0)
        self.list.show_all()
        self.list.set_visible(len(steps) > 1)
        self.list.set_margin_start(u(23))
        self.list.set_margin_end(u(20))
        self.list.set_margin_top(u(8))
        self.list.set_margin_bottom(u(2 if not self.top else 8))

    # ---- its place ----

    def _monitors(self) -> dict:
        d, out = look.Gdk.Display.get_default(), {}
        for i in range(d.get_n_monitors()):
            m = d.get_monitor(i)
            name = " ".join(x for x in (m.get_manufacturer(), m.get_model()) if x) or f"screen {i + 1}"
            out[name if name not in out else f"{name} {i + 1}"] = m
        return out

    def _where(self) -> tuple[str, object, dict]:
        """Which screen, and where on it."""
        all_ = self._monitors()
        spots = self.host.get("spots", {}) or {}
        last = spots.get("last") if isinstance(spots, dict) else None
        name = None
        if look.KIND == "x11":
            d = look.Gdk.Display.get_default()
            _, x, y = d.get_default_seat().get_pointer().get_position()
            here = d.get_monitor_at_point(x, y)
            name = next((n for n, m in all_.items() if m == here), None)
        elif last in all_:
            name = last
        name = name or next((n for n, m in all_.items() if m.is_primary()), next(iter(all_), ""))
        spot = spots.get(name) if isinstance(spots, dict) else None
        return name, all_.get(name), spot if good_spot(spot) else {}

    def _area(self, m) -> tuple:
        r = m.get_workarea() if look.KIND == "x11" else m.get_geometry()
        return (r.x, r.y, r.width, r.height) if look.KIND == "x11" else (0, 0, r.width, r.height)

    @property
    def stage_size(self) -> tuple[int, int]:
        return u(WIDE + 2 * RIM_X), u(TALL)

    def _put(self) -> None:
        """The stage goes to its screen and place."""
        name, m, spot = self._where()
        if not m:
            return
        self.at, self.placed = name, True
        area, (sw, sh) = self._area(m), self.stage_size
        self.area = area
        self.side, self.top = spot.get("side", 0), bool(spot.get("top"))
        x, y = point_of(spot, area, u(WIDE), u(GAP)) if spot else (area[0] + area[2] / 2, area[1] + area[3] - u(RIM_Y))
        self.origin = (round(x - (u(RIM_X) if self.side < 0 else sw - u(RIM_X) if self.side > 0 else sw / 2)), round(y - u(RIM_Y) if self.top else y + u(RIM_Y) - sh))
        self.free = not spot
        self._move(m)

    def _move(self, m=None) -> None:
        x, y = self.origin
        if look.KIND != "layer":
            if look.KIND == "x11":
                self.win.move(x, y)
            return
        from gi.repository import GtkLayerShell as L
        if m is not None and (not self.free or len(self._monitors()) == 1):
            if L.get_monitor(self.win) != m:
                L.set_monitor(self.win, m)
        m = m or L.get_monitor(self.win) or next(iter(self._monitors().values()))
        h = m.get_geometry().height
        L.set_anchor(self.win, L.Edge.LEFT, not self.free)              # without it, it stands in the middle of whichever screen the desktop picks
        L.set_anchor(self.win, L.Edge.TOP, self.top)
        L.set_anchor(self.win, L.Edge.BOTTOM, not self.top)
        L.set_margin(self.win, L.Edge.LEFT, 0 if self.free else x)
        L.set_margin(self.win, L.Edge.TOP, y if self.top else 0)
        L.set_margin(self.win, L.Edge.BOTTOM, 0 if self.top else h - y - self.stage_size[1])

    def _screens(self) -> bool:
        if self.win.get_visible():
            self._put()
            self.refresh()
        return False

    def _target(self, w: float, h: float) -> tuple:
        sw, sh = self.stage_size
        x = u(RIM_X) if self.side < 0 else sw - u(RIM_X) - w if self.side > 0 else (sw - w) / 2
        return round(x), u(RIM_Y) if self.top else sh - u(RIM_Y) - h, w, h

    def _place(self, w: int, h: int) -> None:
        fresh = not self.win.get_visible() or not self.placed
        if fresh:
            self.stage.set_size_request(*self.stage_size)
            self.win.set_size_request(*self.stage_size)
            self._put()
        elif not self.moving and self.at in (m := self._monitors()) and self._area(m[self.at]) != self.area:       # a panel came or went
            self._put()
        to = self._target(w, h)
        if fresh:
            self.now, self.speed = [float(v) for v in to], [0.0] * 4
            self.new, self.fade = 1.0, 0.0
        self.to, self.fade_to = to, 1.0
        self.box.set_opacity(1)
        if fresh:
            self.win.show()
            self._move()
        self._feel()
        self._run()

    def _run(self) -> None:
        if look.still():
            self.now, self.speed, self.fade, self.new = [float(v) for v in self.to], [0.0] * 4, self.fade_to, 1.0
            self._arrange()
            if not self.fade:
                self.win.hide()
            return
        if not self.tick:
            self.last = 0
            self.tick = self.win.add_tick_callback(self._step)
            look.GLib.timeout_add(700, self._sure)

    def _sure(self) -> bool:
        """A desktop that draws nothing (a locked screen, another workspace) gives no ticks. Then it is put where it belongs at once."""
        if self.tick and look.GLib.get_monotonic_time() - self.last > 400000:
            self.win.remove_tick_callback(self.tick)
            self.tick = 0
            self.now, self.speed, self.fade, self.new = [float(v) for v in self.to], [0.0] * 4, self.fade_to, 1.0
            self._arrange()
            if not self.fade:
                self.win.hide()
            return False
        return bool(self.tick)

    def _step(self, _w, clock) -> bool:
        t = clock.get_frame_time()
        dt = min(.05, (t - self.last) / 1e6) if self.last and self.last < t else .016
        self.last = look.GLib.get_monotonic_time() if t <= 0 else t
        moving = False
        for i in range(4):                              # a spring without a bounce
            for _ in range(4):
                d = self.to[i] - self.now[i]
                self.speed[i] += (d * 420 - self.speed[i] * 38) * dt / 4
                self.now[i] += self.speed[i] * dt / 4
            if abs(self.to[i] - self.now[i]) < .3 and abs(self.speed[i]) < 8:
                self.now[i], self.speed[i] = float(self.to[i]), 0.0
            else:
                moving = True
        self.fade += max(-dt / .16, min(dt / .14, self.fade_to - self.fade))
        self.new = min(1.0, self.new + dt / .2)
        self._arrange()
        if self.fade_to == 0 and self.fade <= .001:
            self.fade, self.tick = 0.0, 0
            self.win.hide()
            return False
        if not moving and self.new >= 1 and abs(self.fade - self.fade_to) < .001:
            self.tick = 0
            self._feel()
            return False
        return True

    def _arrange(self) -> None:
        x, y, w, h = self.now
        tw, th = self.to[2], self.to[3]
        bx = x if self.side < 0 else x + w - tw if self.side > 0 else x + (w - tw) / 2
        self.stage.move(self.box, round(bx), round(y if self.align == "top" else y + h - th))
        self.box.set_opacity(max(0.0, min(1.0, self.fade * self.new)))
        self.win.queue_draw()

    def _feel(self) -> None:
        """Only the pill takes the mouse. What is around it belongs to the window under it."""
        gw = self.win.get_window()
        if not gw:
            return
        x, y, w, h = [round(v) for v in self.to]
        gw.input_shape_combine_region(look.cairo.Region(look.cairo.RectangleInt(x, y, w, h)), 0, 0)
        self._cut()

    def _cut(self) -> None:
        """Without a compositor there is no see-through: then the window itself gets the shape of the pill."""
        gw = self.win.get_window()
        if self.glass:
            gw.shape_combine_region(None, 0, 0) if look.KIND == "x11" else None
            return
        c, (sw, sh) = look.cairo, self.stage_size
        s = c.ImageSurface(c.FORMAT_A1, sw, sh)
        cr = c.Context(s)
        look.rounded(cr, *[round(v) for v in self.now], self._radius())
        cr.fill()
        s.flush()
        gw.shape_combine_region(look.Gdk.cairo_region_create_from_surface(s), 0, 0)

    def _radius(self) -> float:
        return min(self.now[3] / 2, u(28))

    def _inside(self, area: tuple) -> bool:
        (x, y, w, h), r = self.now, self._radius() - 2
        left, top, right, low = x + 2 + r, y + 2 + r, x + w - 2 - r, y + h - 2 - r
        return all((max(left - px, 0, px - right)) ** 2 + (max(top - py, 0, py - low)) ** 2 <= r * r for px in area[::2] for py in area[1::2])

    def _draw(self, _w, cr) -> bool:
        c = look.cairo
        x, y, w, h = self.now
        cr.set_operator(c.OPERATOR_SOURCE)
        if self.carried:
            cr.set_source_rgba(0, 0, 0, 0)
            cr.paint()
            return True
        if self.glass and self._inside(cr.clip_extents()):          # only the five bars move: no edge and no shadow to draw
            cr.set_source_rgba(*look.SOLID, .955 * self.fade)
            cr.paint()
            cr.set_operator(c.OPERATOR_OVER)
            return False
        cr.set_source_rgba(*(look.SOLID + (0 if self.glass else 1,)))
        cr.paint()
        cr.set_operator(c.OPERATOR_OVER)
        r, f = self._radius(), self.fade
        if self.glass:
            n = 18
            for i in range(n):                          # a soft shadow, from many faint ones
                g = u(24) * (1 - i / n) - u(4)
                cr.set_source_rgba(0, 0, 0, (.004 + .042 * i / n) * f)
                look.rounded(cr, x - g, y - g + u(6), w + 2 * g, h + 2 * g, r + g)
                cr.fill()
        else:
            self._cut()
        cr.set_source_rgba(*look.SOLID, .955 * f if self.glass else 1)
        look.rounded(cr, x, y, w, h, r)
        cr.fill()
        amber = self.state == "asking"
        t = 1.5 if amber else 1
        cr.set_line_width(t)
        cr.set_source_rgba(*(look.AMBER + (f,) if amber else look.RED + (.55 * f,) if self.state == "trouble" else (1, 1, 1, .15 * f)))
        look.rounded(cr, x + t / 2, y + t / 2, w - t, h - t, r - t / 2)
        cr.stroke()
        look.rounded(cr, x, y, w, h, r)
        cr.clip()
        return False

    # ---- the mouse ----

    def _enter(self, _w, _e) -> bool:
        if self.leaving:
            look.GLib.source_remove(self.leaving)
            self.leaving = 0
        if not self.near and self.state not in ("hidden", "asking"):
            self.near = True
            self.refresh()
        return False

    def _leave(self, _w, e) -> bool:
        if e.detail == look.Gdk.NotifyType.INFERIOR or self.grab or self.leaving:
            return False

        def gone():
            self.leaving = 0
            if self.near:
                self.near = False
                self.refresh()
            return False
        self.leaving = look.GLib.timeout_add(350, gone)
        return False

    def _press(self, _w, e) -> bool:
        if e.button == 1 and e.type == look.Gdk.EventType.BUTTON_PRESS:
            self.grab = (e.x_root, e.y_root, e.x, e.y, self.origin)
        return False

    def _drag(self, _w, e) -> bool:
        if not self.grab or look.KIND == "wayland":
            return False
        rx, ry, gx, gy, (ox, oy) = self.grab
        x11 = look.KIND == "x11"
        dx, dy = (e.x_root - rx, e.y_root - ry) if x11 else (e.x - gx, e.y - gy)
        if not self.moving:
            if dx * dx + dy * dy < 25:
                return False
            self.moving = True
            if not x11:
                # Desktops disagree on what the mouse's place in a window means while the window moves. So this one stays where it is, unseen, and its picture is carried.
                g = self._mine().get_geometry()
                self.home = (g.x + (round((g.width - self.stage_size[0]) / 2) if self.free else self.origin[0]), g.y + self.origin[1])
                self.host._overlay.carry(self._picture(), *self.home)
                look.GLib.timeout_add(50, self._vanish)
        if x11:
            self.origin = (round(ox + dx), round(oy + dy))
            self._move()
        else:
            self.away = (round(dx), round(dy))
            self.host._overlay.carry(None, self.home[0] + dx, self.home[1] + dy)
        return True

    def _picture(self):
        k = self.win.get_scale_factor()
        sw, sh = self.stage_size
        s = look.cairo.ImageSurface(look.cairo.FORMAT_ARGB32, sw * k, sh * k)
        s.set_device_scale(k, k)
        self.win.draw(look.cairo.Context(s))
        return s

    def _vanish(self) -> bool:
        self.carried = self.moving
        self.win.queue_draw()
        return False

    def _mine(self):
        """The screen it is on now."""
        d, gw = look.Gdk.Display.get_default(), self.win.get_window()
        return (d.get_monitor_at_window(gw) if gw else None) or d.get_monitor(0)

    def _release(self, _w, _e) -> bool:
        if not self.grab:
            return False
        self.grab = None
        if self.moving:
            self.moving = False
            self._drop_here()
            return True
        return False

    def _drop_here(self) -> None:
        all_, x11 = self._monitors(), look.KIND == "x11"
        px, py, w, h = self.to
        ox, oy = self.origin if x11 else (self.home[0] + self.away[0], self.home[1] + self.away[1])
        # Without the tools: they go when the mouse does, and stand on the other side at the top of the screen.
        low = min(h, self.row.get_allocated_height())
        x, y, h = ox + px, oy + py + (0 if self.top else h - low), low

        def far(m):
            r = m.get_geometry()
            cx, cy = x + w / 2, y + h / 2
            return max(r.x - cx, 0, cx - r.x - r.width) ** 2 + max(r.y - cy, 0, cy - r.y - r.height) ** 2
        name, m = min(all_.items(), key=lambda p: far(p[1]))
        area = self._area(m)
        if not x11:
            r = m.get_geometry()
            x, y = x - r.x, y - r.y
        spots = dict(self.host.get("spots", {}) or {})
        spots[name] = spot_of((x, y, w, h), area)
        spots["last"] = name
        self.host.setting("spots", spots)
        self._put()
        self.refresh()
        self.now, self.speed = [float(v) for v in self.to], [0.0] * 4
        self.carried = False
        self._arrange()
        if not x11:
            look.GLib.timeout_add(90, self.host._overlay.drop)

    # ---- the keyboard ----

    def _keys(self, on: bool) -> None:
        if on == self.has_keys:
            return
        self.has_keys = on
        if look.KIND == "layer":
            from gi.repository import GtkLayerShell as L
            L.set_keyboard_mode(self.win, L.KeyboardMode.EXCLUSIVE if on else L.KeyboardMode.NONE)
            return
        if on:
            self.before = self._active()
        self.win.set_accept_focus(on)
        if on:
            look.GLib.idle_add(self._take, priority=look.GLib.PRIORITY_DEFAULT)         # before anything is drawn: the user types already
        elif self.before and look.KIND == "x11":
            try:
                from gi.repository import GdkX11
                self.before.focus(GdkX11.x11_get_server_time(self.win.get_window()))       # back to where the user was
            except Exception:
                pass
            self.before = None

    def _active(self):
        try:
            a = self.win.get_screen().get_active_window()
            return None if a is None or a == self.win.get_window() else a
        except Exception:
            return None

    def _take(self) -> bool:
        gw = self.win.get_window()
        if self.has_keys and gw:
            t = 0
            if look.KIND == "x11":
                from gi.repository import GdkX11
                t = GdkX11.x11_get_server_time(gw)
            self.win.present_with_time(t)
            gw.focus(t)
        return False

    def keyboard(self) -> None:
        if self.state == "asking":
            self._keys(True)
            self.b_no.grab_focus()

    def _lost(self, *_a) -> bool:
        """The user clicked into another window while typing here. The text waits, the keyboard is theirs."""
        if self.state == "typing" and self.has_keys and look.KIND != "layer" and self.win.get_visible():
            def look_again():
                if self.state == "typing" and not self.win.is_active():
                    self.before = None
                    self.has_keys = False
                    self.win.set_accept_focus(False)
                    self.leave()
                return False
            look.GLib.timeout_add(150, look_again)
        return False

    def _key(self, _w, e) -> bool:
        name = look.Gdk.keyval_name(e.keyval) or ""
        plain = not e.state & (look.Gdk.ModifierType.CONTROL_MASK | look.Gdk.ModifierType.MOD1_MASK | look.Gdk.ModifierType.SUPER_MASK)
        enter = name in ("Return", "KP_Enter", "ISO_Enter")
        if self.state == "asking" and enter and self.win.get_focus() in (self.b_yes, self.b_no):
            self.reply(self.win.get_focus() is self.b_yes)
            return True
        if self.state == "typing" and enter and not self.writing:
            self._send()
            return True
        if self.state == "asking" and plain:
            if name in ("Escape", "n", "N"):
                self.reply(False)
                return True
            if name in ("y", "Y"):
                self.reply(True)
                return True
        elif self.state == "typing" and name == "Escape":
            self.leave()
            return True
        return False

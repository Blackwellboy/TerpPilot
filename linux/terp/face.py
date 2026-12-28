"""Between the program and its window: what app.py says is shown by ui/, and what is clicked there goes back. Also the names of the settings, which the window calls differently."""
from __future__ import annotations

import logging
import threading
import time
from typing import Any, Callable

from . import __version__, login
from .core import Down, Halt, Trouble
from .app import Assistant, sentence, trace

log = logging.getLogger("terp")
FETCH = "download:"


class Names:
    """The settings as the window reads them."""

    def __init__(self, settings: Any, key: Callable[[], str] = lambda: ""):
        self.real, self.key = settings, key

    def get(self, name: str, default: Any = None) -> Any:
        if name == "login":                                                             # the file that does it is what counts
            return login.is_on()
        return name == "hotkey" and self.key() or self.real.get(name, default)          # the key that works: the chosen one may be taken

    def set(self, name: str, value: Any) -> None:
        self.real.set(**{name: value})


class Face:
    def __init__(self, app: Assistant, quiet: bool = False, ui: Any = None):
        self.app, self.names, self.quiet = app, Names(app.settings, lambda: app.parts.keys.combo if app.parts.keys else ""), quiet
        if ui is None:
            from .ui import Ui
            ui = Ui(self.names, look=self.look, do=self.do)
        self.ui, self.up = ui, True
        self.checking, self.before = threading.Lock(), None     # the sound check, and the microphone and the loudness of the voice before the last one
        self.asked = 0.0
        self.now: tuple = ()
        self.loud = self.speaking = False
        ui.on_submit, ui.on_stop, ui.on_talk, ui.on_quit = app.said, app.stop, app.toggle, app.quit
        ui.on_open = lambda: app.show("home")
        ui.on_setting = self.setting
        ui.on_require_manual = app.require_manual
        app.watch(self.sync)
        app.on_event(self.event)
        app.on_show(self.show)
        app.on_level(lambda x: self.ui.level(x))
        app.on_quit(ui.quit)

    def run(self) -> None:
        try:
            if self.app.needs_setup:
                self.ui.first_start()
            elif not self.quiet:
                self.ui.open_settings("home")
            elif self.names.get("bar"):
                self.ui.show("idle")
            self.ui.run()
        finally:
            self.up = False
            if not self.app.closing:                        # the window ended by itself: with it goes the program
                self.app.quit()

    # ---- the program tells ----

    def show(self, page: str) -> None:
        if page == "type":
            if self.app.state()["phase"] == "holding" and self.app.manual_approval.is_set():
                return                                    # keep the approval buttons available
            self.ui.show("typing")
        elif page == "settings":
            self.ui.open_settings("brain")              # the tray's Settings entry, even before Done
        elif page in ("brain", "voice", "screen", "private", "history", "routines", "memory", "health", "about"):
            self.ui.open_settings(page)
        elif self.app.needs_setup:
            self.ui.first_start()                       # Talk or a second launch before Done
        else:
            self.ui.open_settings("home")

    def sync(self) -> None:
        s = self.app.state()
        ui, phase, line = self.ui, s["phase"], s["line"]
        if s["speaking"] != self.speaking:
            self.speaking = s["speaking"]
            ui.speaking(self.speaking)
        if phase == "holding":
            if s["asked"] != self.asked:
                self.asked, self.now = s["asked"], ("holding",)
                ui.ask(s["question"], lambda yes, asked=s["asked"]: None if yes is None else self.app.answer(yes, asked))
                if s["sub"]:
                    ui.note(s["sub"])
            elif s["sub"] and s["sub"] != self.sub:         # "Please say yes or no"
                ui.note(s["sub"])
            self.sub = s["sub"]
            return
        if phase == "working":
            now: tuple = ("working", s["since"])
            if now != self.now:
                ui.show("working", goal=line if s["yours"] else "", text="" if s["yours"] else line)
            elif not s["yours"] and line and line != self.said:
                ui.step(line)
            if s["sub"] and s["sub"] != self.sub:
                ui.note(s["sub"])
        elif phase == "listening" and (s["yours"] or not line or line in ("Listening", "Muted")):
            now = ("listening", s["muted"])
            text = line if s["yours"] else ""
            if now != self.now:
                ui.show("listening", text=text, muted=s["muted"])
            elif text != self.said:
                ui.words(text)
        elif line:
            now = ("told", line, s["failed"], s["undoable"])
            if now[:3] != self.now[:3]:
                if s["failed"]:
                    ui.show("trouble", text=line)
                else:
                    ui.show("done", text=line, took=float(s["took"].split()[0]) if s["took"] else None, undo=s["undoable"], speaking=s["speaking"])
            text = ""
        else:
            now = ("off",)
            if now != self.now and self.now and self.now[0] != "told" or self.now and self.now[0] == "told" and self.names.get("bar"):
                ui.show("idle" if self.names.get("bar") else "hidden")         # what was told goes away by itself
        self.now, self.sub = now, s["sub"]
        self.said = line if phase != "listening" or s["yours"] else ""

    sub = said = ""

    def event(self, what: str, more: dict) -> None:
        ui = self.ui
        if what == "touch":
            ui.touch(more.get("frame"), amber=bool(more.get("amber")))
        elif what in ("released", "rest"):
            ui.release()
        elif what == "mark":
            ui.mark(more.get("frame"), str(more.get("text") or ""))
        elif what == "unmark":
            ui.unmark()
        elif what == "numbers":
            ui.numbers(more.get("frames") or [])
        elif what == "clear":
            ui.release(), ui.unmark(), ui.numbers([])
        elif what == "answered":
            ui.answered(bool(more.get("yes")))
        if what == "history":
            if more.get("failed_clear"):
                message = "I couldn't clear the history. Please try again."
                if self.app.state().get("phase") == "holding":
                    ui.note(message)
                else:
                    ui.show("trouble", text=message)
            ui.refresh("history")

    # ---- the window tells ----

    def setting(self, key: str, value: Any) -> None:
        if str(value).startswith(FETCH):
            threading.Thread(target=self.fetch, args=(key, value[len(FETCH):]), daemon=True).start()
            return
        try:
            if key == "login":
                login.set_on(bool(value))
            self.names.set(key, value)
        except Trouble as e:
            if key == "manual_approval" and self.app.state()["phase"] == "holding":
                self.ui.note(sentence(e))               # replacing the bar would discard the answer buttons
            else:
                self.ui.show("trouble", text=sentence(e))
            self.ui.refresh()                           # the switch goes back to what is true
            return
        if key == "login" and value and login.hint():
            self.ui.show("done", text=login.hint(), stay=20)

    def look(self, what: str) -> Any:
        app, sv = self.app, self.app.parts.services
        if what == "history":
            return app.history()
        if what == "routines":
            return [dict(name=r.name, goals=list(r.goals)) for r in sv.routines.all()]
        if what == "routine_edits":
            # The name alone may belong to a different routine by Save or Delete.
            return [dict(id=r.id, name=r.name, goals=list(r.goals)) for r in sv.routines.all()]
        if what == "notes":
            return [str(getattr(n, "text", n)) for n in sv.notes.all()]
        if what == "private":
            return list(sv.closed.list())
        if what == "brains":
            return self.brains()
        if what == "health":
            return self.health()
        if what == "voices":
            from .voice import tongue
            return [dict(id="", title="The best one here")] + [dict(id=v, title=self.title(tongue, v)) for v in tongue.voices()] + self.others(tongue, tongue.voices())
        if what == "ears":
            from .voice import ears
            here = ears.installed()
            return [dict(id="", title="What suits this PC" if here else "None yet: choose one to download")] + [dict(id=e, title=self.title(ears, e)) for e in here] + self.others(ears, here) + [dict(id="off", title="None: I only type")]
        if what == "sound_before":
            return bool(self.before)
        if what == "mics":
            from .voice import mic
            return [dict(id="", title="The one the system uses")] + [dict(id=m.name, title=m.title) for m in mic.devices()]
        if what == "key":
            from .brains import keys
            return dict(anthropic=bool(keys.key_where(self.slot("anthropic"))), server=bool(keys.key_where(self.slot("server"))))
        if what == "about":
            t = app.parts.told()
            return dict(version=__version__, desktop=t["desktop"], hands=t["hands"])
        return None

    @staticmethod
    def title(module: Any, name: str) -> str:
        got = module.CHOICES.get(name)
        return got[0] if isinstance(got, (tuple, list)) else str(got or name)

    @staticmethod
    def others(module: Any, here: list[str]) -> list[dict]:
        """Those that would have to be downloaded first. Choosing one does it, and the size stands beside it."""
        return [dict(id=FETCH + n, title=f"{c[0]} (downloads {round(c[1] / 1e6)} MB)") for n, c in module.CHOICES.items() if n not in here]

    def fetch(self, key: str, name: str) -> None:
        """On a thread of its own: it takes minutes."""
        from .voice import models
        told = 0.0

        def progress(done: int, total: int) -> None:
            nonlocal told
            if time.monotonic() - told > .5:
                told = time.monotonic()
                self.ui.show("working", goal="Downloading", text=f"{round(100 * done / max(total, 1))} percent of {round(total / 1e6)} MB")
        try:
            if key == "ears" and not models.have("vad"):
                models.fetch("vad")
            models.fetch(name, progress)
            self.names.set(key, name)
            self.app.parts.restart_voice()
            self.ui.show("done", text="It is here, and I use it from now on.")
        except Exception as e:
            log.error("fetch: %s", trace(e))
            self.ui.show("trouble", text=sentence(e) if isinstance(e, Trouble) else "The download did not work. Is the PC online?")
        self.ui.refresh()

    def slot(self, slot: str) -> str:
        """The name of the key, never the key."""
        s = self.app.settings
        return s.get("anthropic_key") or "ANTHROPIC_API_KEY" if slot == "anthropic" else s.get("server_key") or "TERPPILOT_SERVER_KEY"

    def brains(self) -> list[dict]:
        from . import brains
        from .wiring import brain_settings
        s = self.app.settings
        got = brains.status()                  # list the choices even when planning is switched off
        rows = []
        for i in ("claude", "chatgpt"):
            g = got[i]
            rows.append(dict(id=i, missing="" if g["installed"] else g["say"], signed=None if g["state"] == "unknown" else g["state"] in ("in", "key")))
        rows.append(dict(id="server", missing="", private=not brains.leaves(brain_settings(dict(s.all() if hasattr(s, "all") else s, brain="server", thinker="")))))
        rows.append(dict(id="anthropic", missing=""))
        return rows

    def health(self) -> list[dict]:
        rows = []
        try:
            from . import doctor
            rows = [dict(name=r["name"], ok=r["ok"], needed=r["needed"], about=r.get("detail") or r.get("about") or "", fix=r["fix"], act="") for r in doctor.check()]
        except Exception as e:
            log.error("health: %s", trace(e))
        names = dict(pilot="Doing things", desktop="Windows", voice="Talking", keys="Shortcut", services="Timers and notes", window="Window")
        s = self.app.state()
        rows.append(dict(name="The key that works now", ok=bool(s["shortcut"]), needed=False, about=" ".join(x for x in (s["shortcut"], s["shortcut_note"]) if x), fix="", act=""))
        return [dict(name=names.get(p, p), ok=False, needed=p != "voice", about=sentence(why), fix="", act="") for p, why in list(self.app.parts.problems.items())] + rows

    def do(self, what: str, **more: Any) -> Any:
        """ "" if it went well, else a sentence."""
        try:
            return self._do(what, more) or ""
        except Trouble as e:
            return sentence(e)
        except Exception as e:
            if isinstance(e, Down):
                return sentence(e)
            log.error("window %s: %s", what, trace(e))
            return "That did not work."

    def _do(self, what: str, m: dict[str, Any]) -> Any:
        app, sv = self.app, self.app.parts.services
        if what == "run":
            app.request(str(m["text"]))
        elif what == "undo":
            app.undo()
        elif what == "mute":
            app.mute(None if m.get("on") is None else bool(m["on"]))
        elif what == "private_add":
            sv.closed.add(m["name"], find=sv.app) if callable(getattr(sv, "app", None)) else sv.closed.add(m["name"])
            app.refresh()
        elif what == "private_remove":
            sv.closed.remove(m["name"])
            app.refresh()
        elif what == "history_clear":
            app.clear_history()
        elif what == "routine_save":
            sv.routines.add(m["name"], m["goals"], old=m.get("old") or "", original=m.get("original"))
            app.refresh()
        elif what == "routine_remove":
            sv.routines.drop(m["name"], original=m.get("original"))
            app.refresh()
        elif what == "note_remove":
            sv.notes.remove(m["text"])
            app.refresh()
        elif what == "sample":
            v = app.parts.voice
            if not v:
                return app.parts.why("voice") or "There is no voice here."
            v.hush()
            from .wiring import voice_settings
            v.change(**dict(voice_settings(app.settings), voice_name=str(m.get("voice") or "")))
            v.say("Hi, this is how I sound.")
        elif what == "sound_check":
            return self.sound_check()
        elif what == "sound_back":
            return self.sound_back()
        elif what == "set_key":
            from .brains import keys
            slot = self.slot(m["slot"])
            keys.key_set(slot, m["value"]) if m.get("value") else keys.key_drop(slot)
            if m["slot"] == "server":
                app.settings.set(server_key=slot if m.get("value") else "")
            app.parts.brains.reset()
        elif what == "find_models":
            from . import brains
            from .brains import keys
            at, found = brains.models(m["address"], keys.key_get(self.slot("server")) if keys.key_where(self.slot("server")) else "")
            # The settings page may have changed while the server answered.
            # Let that page decide whether this address still belongs to it.
            return dict(address=at, names=[x["id"] for x in found]) if found else "There is a server, but no model on it."
        elif what == "sign_in":
            from . import brains
            if not brains.sign_in(m["brain"]):
                return "Nobody is signed in yet. Try again."
            app.parts.brains.reset()
        elif what == "try_brain":
            return self.try_brain()
        elif what == "fix":
            return "Run in a terminal: terppilot doctor"
        else:
            return "That is not possible here."
        return ""

    def sound_back(self) -> dict | str:
        if not self.checking.acquire(blocking=False):
            return "Please wait for the current sound check to finish."
        try:
            if not self.before:
                return ""
            if self.app.open or self.app.closing or self.app._nobody():
                return "Please finish the call and unlock the screen before putting the level back."
            source, original, applied = self.before
            source.back()
            if applied != original:
                self.app.settings.set_if({"voice_level": applied}, voice_level=original)
            self.before = None
            return dict(voice=self.app.settings.get("voice_level", 100))
        finally:
            self.checking.release()

    def sound_check(self) -> dict | str:
        """Only commit a check that still owns the microphone, voice and cancellation ticket."""
        from .voice import check
        app, v = self.app, self.app.parts.voice
        if not v:
            return app.parts.why("voice") or "There is no voice here."
        if app.open:
            return "Hang up first, then try again."
        if not self.checking.acquire(blocking=False):
            return "It is running already."
        ticket = source = None
        returned = False
        try:
            ticket = app.begin_sound_check()
            mic, voice = app.settings.get("mic", ""), app.settings.get("voice_level", 100)
            applied = voice

            def busy():
                return (ticket.is_set() or app.open or app.busy or app.locked or app.closing or app.over.is_set()
                        or v is not app.parts.voice or v.speaking or v.pending or app.settings.get("mic", "") != mic)

            if app._nobody() or busy():
                raise Halt()
            end = time.monotonic() + 30
            while not v.tongue.up.wait(.05):
                if busy():
                    raise Halt()
                if time.monotonic() >= end:
                    return "The voice is still starting. Please try again later."
            source = check.Source(mic)
            got = check.run(v.tongue.engine, source, voice, stopped=busy)
            returned = True
            if busy() or app.settings.get("voice_level", 100) != voice:
                raise Halt()
            if got.voice != voice:
                app.settings.set_if(dict(mic=mic, voice_level=voice), voice_level=got.voice)
                applied = got.voice
            if busy():
                raise Halt()
            app.end_sound_check(ticket, commit=True)
            if got.changed:
                self.before = source, voice, applied
            return dict(say=got.say, back=bool(self.before), voice=got.voice)
        except Exception as e:
            # check.run handles its own rollback. A later cancellation or a
            # failed settings write means the successful result also needs one.
            if source is not None and (source.changed or applied != voice):
                if returned:
                    try:
                        source.back()
                    except (Down, Trouble) as failure:
                        e = failure
                    if applied != voice:
                        try:
                            app.settings.set_if(dict(voice_level=applied), voice_level=voice)
                            applied = voice
                        except Trouble as failure:
                            e = failure
                if source.changed or applied != voice:
                    self.before = source, voice, applied
                    return dict(say="I couldn’t put the sound settings back. Please check them or try Put it back.", back=True)
            if isinstance(e, Halt):
                return "The sound check stopped. I kept no changes."
            if isinstance(e, (Down, Trouble)):
                return sentence(e)
            raise
        finally:
            if ticket is not None:
                app.end_sound_check(ticket)
            self.checking.release()

    def try_brain(self) -> str:
        """Does it answer? With a brain of its own, so that a job that runs is not disturbed."""
        b = self.app.parts._brain(True, False)
        late = threading.Timer(60, b.close)
        late.daemon = True
        late.start()
        began = time.monotonic()
        try:
            answer = b.ask("Reply with the word ready only.").strip()
            if not answer:
                return "It answered with nothing."
            if not b.ended or answer.casefold() not in ("ready", "ready.", "ready!"):
                return "It replied, but did not return the expected word “ready”. Check the model and its settings."
            return ""
        except Exception as e:
            return "It did not answer within a minute." if time.monotonic() - began > 59 else sentence(e)
        finally:
            late.cancel()
            b.close()

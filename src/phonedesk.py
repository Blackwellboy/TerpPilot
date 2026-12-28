"""What a phone that he paired may do here, and what not. phones.py is the door, with its codes and its locks; this is the side that acts.

- What it asks for goes the way of what he types. So whatever needs a yes is asked, on the card on this PC. Nothing in this file can say yes:
  it only ever gives a no, and words that are an answer are not taken from a phone.
- It ends its own request and no other. What he does at the PC himself goes on.
- It hears of its own request alone: no other steps, and no questions of other programs.
- A picture of the window in front leaves out what other programs may not see either, see outside.py. It is written down nowhere.
"""
import base64
import io
import re
import threading
import time

import numpy as np

import ears
import native
import outside
import privacy
import handover
import reflex
import silent
import tongue
import undo
import words
from pilot import Stop

STARTING = "TerpPilot is still starting. Try again in a moment"
LOCKED = "The PC is locked. Unlock it first"
HERE = "If something waits for your yes, give it on the PC. If not, say the whole request, such as: send the mail to Ada"
NO = "Press No below the question. Without a question there is nothing to answer"
PRIVATE = "That window is private"
AGREES = re.compile(r"(?i)\W*(?:y|ye|yess+|yes|ja|jo|oui|d['\u2019 ]?accord|s[i\u00ed\u00ec]|sim|dale|vale|alright|all right|sounds good|(?:allow|approve|accept|confirm)(?: (?:it|that|this))?)\W*")       # in any language, whichever he chose
UPDATES = re.compile(r"(?i)\W*(?:please )?(?:update|upgrade) (?:yourself|terppilot)(?: now| please)*\W*")
LONGEST, SIDE = 300, 1600       # seconds a new phone waits for his answer; the longer side of a picture
TURN = 30                       # seconds a phone's request waits at most for him to finish his sentence at the PC


class Desk:
    def __init__(self, session, server):
        self.s, self.server, self.lock = session, server, threading.Lock()
        self.text, self.back, self.shown, self.turned = "", None, "", ""         # its request as it was sent, and the way back for what comes of it; which question of that request it has seen, and which part of his
        self.closed, self.asking = False, set()                 # the questions about new phones that are open

    # ---- a new phone --------------------------------------------------------
    def let(self, name, number):
        """He is asked on the card whether this phone may come in. Only a click or the approval key counts: whoever is in the room could say yes, and the number has to be compared."""
        s, gone = self.s, threading.Event()
        if s is None or self.closed or self.locked():
            return False
        late = threading.Timer(LONGEST, gone.set)
        late.daemon = True
        self.asking.add(gone)
        if self.closed:                         # switched off since the look above: close() has not seen this one
            gone.set()
        late.start()
        try:
            return s.wanted(f'Let the phone "{called(name)}" give me orders', f"It shows {str(number)[:3]}. Press Allow only if your own phone shows that number now", gone=gone, press=True) is True and not self.closed and not gone.is_set()
        finally:
            late.cancel()
            self.asking.discard(gone)

    # ---- its request --------------------------------------------------------
    def refuses(self, text):
        """Why these words are not taken from a phone, or nothing. Looked at before anything keeps them."""
        s, said = self.s, " ".join(str(text).split())
        if privacy.CALENDAR.search(said) or s and (agenda := s.host.addons.get("agenda")) and agenda.pasted(said):
            return "That is the private address of a calendar. Paste it on the PC, in the settings"       # a phone's words go into the log, and this must not
        if words.is_stop(said) or words.stops_all(said):
            return "Press Stop to end what you asked for here. What runs on the PC is ended there"
        if AGREES.fullmatch(said):
            return HERE
        if words.verdict(said) is True or words.only_answer(said) and undo.asked(reflex.plain(said)) is None:          # "undo that" looks like an answer, and is a request of its own
            return NO if words.verdict(said) is False else HERE
        waits = s and (turn := s.host.addons.get("handover")) and turn.busy()
        if waits and any(tongue.through(x) or handover.DONE.fullmatch(reflex.plain(x)) for x in (said, *tongue.parts(said))):          # "done": only somebody at the PC can know. Handover.serve() looks once more
            return "Something waits for you at the PC. Say that there"
        if UPDATES.fullmatch(said):
            return "Ask for that at the PC"
        if words.is_goodbye(said) or words.mode(said) or silent.wish(said) is not None:          # quiet, hold on, I'm back, type what I say, silent mode: about a call or a box here, and a phone has neither
            return "That is about how I listen at the PC, so say it there"
        return ""

    def ask(self, text, name, job=None):
        """One request, as if he had typed it. Gives what came of it, once it is over."""
        s = self.s
        if why := STARTING if s is None else LOCKED if self.locked() else self.refuses(text):
            return dict(status="declined", say=why)
        with self.lock:
            if job and job.halted:              # Stop may have arrived before there was an Errand to call off
                return dict(status="stopped", say="Stopped before it began.")
            if self.closed or self.back:
                return dict(status="busy", say="Another request from a phone still runs")
            back = self.back = s.Errand()
            back.phone, back.phone_job = called(name), job
            self.text, self.shown, self.turned = text, "", ""
        try:
            self.waits(s, back)
            if back.off or job and job.halted:
                return dict(status="stopped", say="Stopped before it began.")
            s.log("phone", name=called(name))
            r = s.errand(text.strip(), still=lambda: not self.locked() and not (job and job.halted) and self.begins(s), waits=True, back=back)
            if r.get("say") and r["status"] != "done" and (s.mode or s.state != "live") and back.begun:         # as for what he types: "the second one" has to mean something
                s.recent = (s.recent + [("assistant", r["say"])])[-8:]
            return dict(status=str(r["status"]), say=tongue.say(privacy.scrub(str(r.get("say") or ""))))
        finally:
            with self.lock:
                self.text, self.back, self.shown = "", None, ""

    @staticmethod
    def waits(s, back):
        """He may be in the middle of a sentence, or dictating into a box: a request from elsewhere would drop the one and disturb the other."""
        end = time.monotonic() + TURN
        while not back.off and not (back.phone_job and back.phone_job.halted) and (s.dictation.on or time.monotonic() < end and (s.head or s.trying)):
            time.sleep(.05)

    @staticmethod
    def begins(s):
        """Right before it runs. Some questions are asked without a card, as after "undo everything", and the next words answer them: not when those come from a phone."""
        if past := getattr(s.terppilot, "past", None):
            past.asked = None
        return True

    def stop(self, job=None):
        """Its own request ends, also one that is still in line. Never session.stop(), which ends what he does himself."""
        with self.lock:
            s, back = self.s, self.back
            if job is not None and getattr(back, "phone_job", None) is not job:
                return
        if s and back:
            s.call_off(back)

    def mine(self):
        """Is what the PC works on right now the phone's?"""
        s, back = self.s, self.back
        return bool(s and back and back.begun and s.job and s.job[3] is back)

    def no(self, of):
        """A no to the question that its own request brought up. For a yes there is nothing here."""
        s = self.s
        p = s and s.pending
        if not p or not of or p["card"]["of"] != of or not p["job"] or not self.mine() or p["done"].is_set():
            return False
        s.answer(False, "phone", p)
        return True

    def saw(self, m):
        """Every message for the windows comes by here, from any thread. Only what belongs to the phone's request goes on, and without what no log would keep either."""
        kind, back = m.get("t"), self.back
        if kind not in ("working", "step", "hold", "held", "turn") or not back:
            return
        line, s = getattr(self.server, "phones", None), self.s
        if not line or not (self.mine() or kind == "held" and self.shown) or self.back is not back:
            return
        # A new request may have started by the time a message is scrubbed.
        owner = getattr(back, "phone_job", None)
        send = line.saw if owner is None else lambda msg: line.saw(msg, owner)
        if kind == "working":
            send(dict(t="working", text=self.text))
        elif kind == "step":
            # Progress stays in the phone's job after the answer. Ordinary
            # clipboard words need not look like a password to scrub().
            text = privacy.GONE if getattr(s, "hush", False) else privacy.scrub(str(m.get("text") or ""))
            send(dict(t="step", text=text, ok=bool(m.get("ok")), doing=m.get("doing"), do=m.get("do")))
        elif kind == "turn":                    # a password or a code that he has to type himself
            text = m.get("text") or ""
            was, self.turned = self.turned, privacy.GONE if text and getattr(s, "hush", False) else privacy.scrub(text)
            self.turned and self.turned != was and send(dict(t="step", text=f"{self.turned} (at the PC)", ok=True))
        elif kind == "hold" and (p := s.pending) and p["job"] and p["card"]["of"] == m.get("of"):      # not one that another program or an agent asks meanwhile
            self.shown = m["of"]
            send(dict(t="hold", what=privacy.scrub(str(m.get("what") or "")), item=privacy.scrub(str(m.get("item") or "")), of=m["of"]))
        elif kind == "held" and self.shown:
            self.shown = ""
            send(dict(t="held"))

    # ---- its microphone and its eyes ----------------------------------------
    def hears(self):
        """Has this PC ears of its own? A server that is his ears elsewhere does not count: a phone's sound goes no further than here."""
        model = self.s and self.s.ears.model
        return bool(model) and not getattr(model, "lacks", False)

    def words(self, pcm):
        """What was said, by the speech model on this PC, whichever ears he chose for himself. The sound is nowhere but in memory."""
        model = ears.own(self.s.ears.model) if self.hears() else None
        if model is None or len(pcm) < 2:
            return ""
        return ears.read(model, np.frombuffer(pcm[:len(pcm) // 2 * 2], "<i2").astype(np.float32) / 32768)

    def picture(self):
        """The window in front, once: (jpeg, its title), or why not."""
        from PIL import Image                   # here, because it is the only thing that needs it, and few ask for one
        s = self.s
        if s is None:
            return STARTING
        if self.locked():
            return LOCKED
        try:
            window = s.desktop.current()
            if window is None:
                return "No window is open in front"
            if why := self.shut(window):
                return why
            window.look()                       # reads its address too: a site on his list, or a page with passwords, is known by that
            if why := self.shut(window):
                return why
            shot = native.photo(s.hands, window.at, SIDE)
            window.look()                       # he can have gone to another tab meanwhile
            if why := self.shut(window):
                return why
            if self.locked():
                return LOCKED
            title = next((x["title"] for x in s.desktop.windows() if x["window_id"] == window.at["window_id"]), "")
        except Stop as e:
            return PRIVATE if "private" in str(e).casefold() else "That window cannot be read just now"
        if not shot:
            return "That window cannot be pictured"
        image, out = Image.open(io.BytesIO(base64.b64decode(shot))).convert("RGB"), io.BytesIO()
        image.thumbnail((SIDE, SIDE))
        image.save(out, "JPEG", quality=80)
        return out.getvalue(), privacy.scrub(words.shown(title))[:120]

    def shut(self, window):
        """Why this window is not shown, or nothing. The same as for other programs: not ours, no password manager, nothing on his private list."""
        d, hwnd = self.s.desktop, window.at["window_id"]
        x = next((x for x in d.windows() if x["window_id"] == hwnd), None)
        if x is None:
            return "That window is closed"
        url = getattr(window, "url", "") or None
        if not d.allowed(window.at["pid"]) or outside.PRIVATE.search(f"{x['app_name']} {x['title']} {getattr(window, 'title', '')}") or privacy.names.shut(hwnd, url):
            return PRIVATE
        return ""

    def locked(self):
        return native.locked() is not False

    def close(self):
        """The switch is off: its request ends, and a question about a new phone goes away without a yes."""
        self.closed = True
        for gone in list(self.asking):
            gone.set()
        self.stop()


def called(name):
    """A phone says itself how it is called, so that is only letters, and few."""
    return " ".join(re.sub(r"[^\w .+-]", " ", words.plain(str(name or ""))).split())[:24] or "without a name"

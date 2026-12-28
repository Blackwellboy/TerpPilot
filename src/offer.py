"""Windows speaks German, and TerpPilot starts in English: somebody new may think that it knows nothing else. So it offers his language,
in his language, in one line over the bar. Once, and only to somebody new: nothing changes before he clicks, and while he does not, all of it goes on in English.

Speaking other languages with this PC's own ears needs another speech model. The offer then says how big it is, and only his click fetches it.

    python src/offer.py --load small        fetches that model, nothing else. This is what the click starts
"""
import ctypes
import os
import subprocess
import sys
import threading

import light
import parts
import tongue


def windows():
    """The language of Windows itself, if it is one of ours: "de". Not the one of the dates or the keyboard, which many people set to something else."""
    try:
        mine = ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF
    except (AttributeError, OSError):
        return ""
    return next((c for c, d in tongue.ALL.items() if d["windows"] == mine and d.get("bar")), "")


def model():
    """The speech model that another language needs: like the one for English that the setup brought, large only where that one is large."""
    e = parts.shown()["ears"]
    if e["use"] in ("small", "tiny"):
        return e["use"]
    try:
        light.whisper().download_model("distil-large-v3", local_files_only=True)
    except Exception:                       # not here
        return "small"
    return "small" if e["device"] == "cpu" else "large-v3-turbo"


def size(name):
    import configure
    return configure.WEIGHT[name]


class Offer:
    """The line over the bar. state: "" nothing, "asks", "loads" or "failed"."""

    def __init__(self, server):
        self.server, self.state, self.code, self.need, self.job, self.lock = server, "", "", "", None, threading.Lock()
        self.begun = False

    def begin(self, new):
        """new: he is here for the first time. Or he had said yes, and closed the program before the model was here. Once per run: a start that fails is tried again, and that neither asks again nor fetches twice."""
        if self.begun:
            return
        self.begun = True
        code = self.server.settings["coming"]
        if code in tongue.ALL:
            self.code = code
            return self.go() if self.lacks() else self.done()
        self.code = windows() if new else ""
        hears = self.lacks() if self.code else None         # the first look loads the speech library, and that takes seconds
        with self.lock:
            if not self.code or hears and parts.shown()["ears"]["use"] == "off" or self.server.settings["language"] != "en":
                return
            self.state = "asks"
        self.show()

    def lacks(self):
        self.need = model() if self.server.other_ears() is False else ""
        return bool(self.need)

    def clicked(self, yes):
        """His click. No is an answer as well: it is never asked again. While the model is on its way it calls that off."""
        with self.lock:
            was, self.state = self.state, ""
            if was not in ("asks", "failed", "loads") or yes and was == "loads":
                self.state = was
                return
        if not yes:
            if self.job:
                self.job.kill()
            self.server.set(coming="")         # with that the file has a language, English
            return self.show()
        self.go() if self.need else self.done()

    def go(self):
        """Fetches the model. Meanwhile all of it goes on in English."""
        self.state = "loads"
        self.server.set(coming=self.code)      # closed before it is here: the next start goes on with it
        self.show()
        threading.Thread(target=self.load, daemon=True).start()

    def load(self):
        try:
            self.job = subprocess.Popen([sys.executable, __file__, "--load", self.need], env={k: v for k, v in (os.environ | parts.way_out()).items() if k != "HF_HUB_OFFLINE"},
                                        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
            while self.job.poll() is None:
                if self.server.closed.wait(.5) or self.state != "loads":           # closed, or called off, maybe before this program ran. What is here already stays
                    return self.job.kill()
        except OSError:
            pass
        with self.lock:
            if self.state != "loads":           # he called it off
                return
            here = self.server.other_ears() is not False
            self.state = "" if here else "failed"
        self.done() if here else self.show()

    def done(self):
        with self.server.choices.starts:        # not while the call is half built: it would come up with the ears of the old language
            self.server.set(language=self.code, coming="")

    def over(self):
        """He chose a language on the settings page, so there is nothing left to ask."""
        self.state = ""

    def show(self):
        self.server.push(**self.told())

    def told(self):
        """What the bar gets: its own lines in the language that is in force, and the offer."""
        say, big = lambda text: tongue.bar(text, self.code), size(self.need) if self.need else ""
        text = dict(asks="Shall we speak English?", loads=f"Downloading {big}. English until then.", failed="That did not work. Check the internet connection.").get(self.state, "")
        return dict(t="tongue", lines=tongue.ALL[tongue.code]["bar"] if tongue.ALL.get(tongue.code, {}).get("bar") else {},
                    offer=dict(of=self.code, text=say(text), more=say(f"That downloads {big} once.") if big and self.state == "asks" else "", yes={"asks": say("Yes, download" if big else "Yes"), "failed": say("Try again")}.get(self.state, ""), no="English") if text else None)


if __name__ == "__main__":
    import configure
    if sys.argv[1:2] != ["--load"] or sys.argv[2:3] == [] or sys.argv[2] not in configure.WEIGHT:
        sys.exit("python src/offer.py --load small")
    os.environ.update(HF_HUB_DISABLE_SYMLINKS_WARNING="1", HF_HUB_DISABLE_TELEMETRY="1")
    from faster_whisper import download_model
    download_model(sys.argv[2])

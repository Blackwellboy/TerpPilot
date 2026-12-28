"""Works any media player through Windows' own media controls, also one that is out of sight.

TerpPilot pauses and skips whatever is playing by itself. This adds what it cannot: naming the player, jumping, shuffle, repeat, and what is on.
"""
import json
import queue
import re
import subprocess
import threading

APPS = dict(spotify="Spotify", chrome="Chrome", msedge="Edge", firefox="Firefox", brave="Brave", opera="Opera", vlc="VLC", zunemusic="Media Player", applemusic="Apple Music", itunes="iTunes", tidal="TIDAL")
APPS["308046b0af4a39cb"] = "Firefox"            # what Firefox calls itself there
NAMES = r"spotify|chrome|edge|firefox|brave|opera|vlc|apple music|itunes|tidal"
NUMBERS = dict(five=5, ten=10, fifteen=15, twenty=20, thirty=30, forty=40, sixty=60, ninety=90, one=1, two=2, three=3, a=1)
N = rf"(\d+|{'|'.join(NUMBERS)})"
DONE = dict(play="Playing", pause="Paused", next="Skipped to the next one", previous="Went back one")


def called(id):
    """"Spotify.exe" and "SpotifyAB.SpotifyMusic_zpdnekdrzrea0!Spotify" are both Spotify."""
    low = id.casefold()
    return next((name for key, name in APPS.items() if key in low), re.sub(r"\.exe$", "", id.split("!")[-1], flags=re.I))


def clock(seconds):
    s = max(0, int(seconds))
    return f"{s // 3600}:{s // 60 % 60:02}:{s % 60:02}" if s >= 3600 else f"{s // 60}:{s % 60:02}"


class Addon:
    DO = {"player"}
    PROMPT = """
    {"do":"player","act":"now"}                  what is playing, in every player. The user is told by itself
    {"do":"player","act":"pause","app":"Spotify"}  play, pause, next, previous in a player the user names. Without a name use pc
    {"do":"player","act":"jump","by":-30}        seconds back or ahead in what is playing; "to":130 goes to 2:10
    {"do":"player","act":"shuffle","on":true}    also "repeat" with "to": one, all, off
    "app" fits all of them. End with done and no expect: it is checked for you.
    """

    def __init__(self, host):
        self.host, self.p, self.lines, self.lock = host, None, None, threading.Lock()
        self.script = host.here + "/media.ps1"

    def ask(self, **q):
        """One question to the helper. It is started at the first one and then stays warm."""
        with self.lock:
            new = self.p is None or self.p.poll() is not None
            if new:
                self.p = subprocess.Popen(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", self.script],
                                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
                self.lines = lines = queue.Queue()
                threading.Thread(target=lambda out=self.p.stdout: [lines.put(x) for x in out], daemon=True).start()
            try:
                self.p.stdin.write(json.dumps(q).encode() + b"\n")
                self.p.stdin.flush()
                r = json.loads(self.lines.get(timeout=15 if new else 6))
            except (OSError, ValueError, queue.Empty):
                self.p.kill()
                raise RuntimeError("Windows' media controls did not answer")
        if not r["ok"]:
            raise RuntimeError(r["why"])
        return r["players"]

    def pick(self, name):
        """The player that is meant: the named one, or else the one that is playing."""
        players = self.ask(act="list")
        if name:
            # a browser has one entry for each tab that plays, so the playing one comes first
            fits = sorted((p for p in players if str(name).casefold() in called(p["id"]).casefold()), key=lambda p: not p["playing"])
            if not fits:
                raise RuntimeError(f"{name} is not playing anything" + (f". There is {', '.join(sorted({called(p['id']) for p in players}))}" if players else ""))
            return fits[0]
        if not players:
            raise RuntimeError("nothing is playing on this PC")
        return next((p for p in players if p["playing"]), players[0])

    def serve(self, step, window):
        act = str(step.get("act") or "now")
        if act == "now":
            return " ".join(self.line(p) for p in self.ask(act="list")) or "Nothing is playing."
        p = self.pick(step.get("app"))
        name = called(p["id"])
        if act in DONE:
            self.ask(act=act, at=p["n"], id=p["id"])
        elif act == "jump":
            if not p["seek"]:
                raise RuntimeError(f"{name} does not let anybody jump in this one")
            want = float(step["to"]) if step.get("to") is not None else p["now"] + float(step.get("by") or 0)
            now, = self.ask(act="jump", at=p["n"], id=p["id"], to=max(0, min(want, p["length"] - 1)))
            return f"{name} is at {clock(now['now'])}."
        elif act == "shuffle":
            if not p["shuffles"]:
                raise RuntimeError(f"{name} has no shuffle that Windows can reach right now")
            self.ask(act="shuffle", at=p["n"], id=p["id"], on=step.get("on") is not False)
        elif act == "repeat":
            to = str(step.get("to") or "one")
            if to not in ("one", "all", "off"):
                raise RuntimeError("repeat can be one, all or off")
            if not p["repeats"]:
                raise RuntimeError(f"{name} has no repeat that Windows can reach right now")
            self.ask(act="repeat", at=p["n"], id=p["id"], to=dict(one=1, all=2, off=0)[to])
        else:
            raise RuntimeError(f"a player cannot {act}")

    def line(self, p):
        what = p["title"] + (f" by {p['by']}" if p["by"] else "") if p["title"] else "something without a name"
        at = f", {clock(p['now'])} of {clock(p['length'])}" if p["length"] else ""
        return f"{called(p['id'])}: {what}{at}{'' if p['playing'] else ', paused'}."

    def quick(self, text, window):
        if re.fullmatch(r"(?:what(?:'s| is) (?:this|that) (?:song|track)|what (?:song|track) is (?:this|that|playing)|what(?:'s| is) (?:this |that )?(?:playing|song called)(?: right now| now)?|who (?:sings|is singing) (?:this|that))", text):
            return dict(do="player", act="now")
        m = re.fullmatch(rf"(pause|resume|unpause) ({NAMES})", text)
        if m:
            return dict(do="player", act="pause" if m[1] == "pause" else "play", app=m[2])
        m = re.fullmatch(rf"(?:(?:go|jump|skip) (back|ahead|forward)|(rewind|fast forward))(?: by)? {N} (second|minute)s? (?:in|on) ({NAMES})", text)
        if m:                                   # without a name it is TerpPilot's own: it moves the video in front
            n = (int(m[3]) if m[3].isdigit() else NUMBERS[m[3]]) * (60 if m[4] == "minute" else 1)
            return dict(do="player", act="jump", by=-n if (m[1] or m[2]) in ("back", "rewind") else n, app=m[5])
        m = re.fullmatch(rf"(?:turn )?shuffle (on|off)(?: (?:in|on) ({NAMES}))?|turn (on|off) shuffle(?: (?:in|on) ({NAMES}))?", text)
        if m:
            app = m[2] or m[4]
            return dict(do="player", act="shuffle", on=(m[1] or m[3]) == "on", **(dict(app=app) if app else {}))
        return None

    def way_back(self, step):
        return {} if str(step.get("act") or "now") == "now" else None       # what only looks leaves "undo that" to what was done before it

    def told(self, step):
        act, app = step.get("act"), called(str(step["app"])) if step.get("app") else ""
        if act in DONE:
            return DONE[act] + (f" {app}" if act in ("play", "pause") and app else f" in {app}" if app else "")
        if act == "shuffle":
            return "Shuffle " + ("off" if step.get("on") is False else "on")
        return dict(repeat=f"Repeat {step.get('to') or 'one'}", jump="Jumped").get(act, "Looked at what is playing")

    def close(self):
        if self.p:
            self.p.kill()

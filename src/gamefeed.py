"""How he is doing in a game, from the game itself: health, money, score, when he is back. Counter-Strike 2, Dota 2 and League of Legends.

Each of the three has a door for this, made by its maker. Counter-Strike and Dota send their state to an address that stands in a small file in their folder;
"connect Counter-Strike" puts it there, after his yes. League answers at an address on this PC while a match runs, and is only asked when he asks.
Nothing of the game is touched, and only what it already shows him is told: his own numbers and the score. Nothing about where others are or what they have.
Names never get in here, because other people choose those. The numbers stay in memory, the last ones only.
"""
import json
import os
import re
import socket
import ssl
import threading
import time
import urllib.request
import winreg
from http.client import HTTPException
from pathlib import Path
from urllib.parse import urlsplit

import gaming
import native
import outside
import privacy
import undo
from pilot import Unsure
from media import spoken
from pc import Trouble, keep
from reflex import number

PORT = 47615                                    # where app.py listens, unless it wrote down another one
FRESH = 25                                      # seconds. A game that has nothing new still sends every ten
LEAGUE_ON = False                               # League of Legends too. The public version has this off: Riot wants to be asked before a tool for its players goes out
GAMES = {"cs2.exe": "cs", "dota2.exe": "dota"} | ({"league of legends.exe": "lol"} if LEAGUE_ON else {})
NAME = dict(cs="Counter-Strike", dota="Dota", lol="League")
PLACE = dict(cs=("Counter-Strike Global Offensive", "game/csgo/cfg"), dota=("dota 2 beta", "game/dota/cfg"))
WANTS = dict(cs="provider map round player_id player_state player_match_stats player_weapons", dota="provider map player hero abilities")
AFTER = dict(cs="Restart Counter-Strike once, then ask me for your health or your money.", dota="In Steam, put -gamestateintegration into the launch options of Dota. Then start it again.")
FILE, OURS = "gamestate_integration_terppilot.cfg", '"TerpPilot"'

# ---- what he says --------------------------------------------------------------
THINGS = dict(health="health|hp|life|hit points", armor="armou?r", money="money|cash|gold|dollars", mana="mana", ammo="ammo|bullets?", kills="kills?", deaths="deaths?", assists="assists?",
              kda="k d a|kda|k d", farm="last hits?|cs|creeps?|farm|minions?")
THING = "(?:" + "|".join(THINGS.values()) + ")"
IS = r"(?:'s| is|s)"
HAVE = re.compile(rf"(?:how (?:much|many)|(?:what(?:{IS}| are)|how{IS}) my) {THING}(?:(?: and)?(?: my)? {THING})*(?P<whole> (?:do|have) i (?:have|got|get))?(?: (?:at|left|now|right now|remaining|so far))*")
ASKS = dict(
    score=rf"(?:what{IS} )?the score(?: now)?|who{IS} (?:winning|leading|ahead)|are we (?:winning|losing|leading|ahead|behind)|(?:what|which) round (?:is (?:it|this)|are we (?:in|on))(?: now)?",
    kda=rf"what{IS} my score|how am i doing",
    respawn=rf"when (?:do|will|can) i (?:respawn|spawn)(?: again)?|how long (?:until|till?|before) (?:i (?:respawn|spawn)|i(?:'m| am) back)|how long am i dead(?: for)?|(?:what{IS} )?my respawn(?: time| timer)?|am i dead",
    bomb=r"(?:is|was) the bomb (?:planted|down|defused)(?: yet)?|did (?:they|we) plant(?: the bomb)?",
    clock=rf"how long (?:is|has) (?:this|the) (?:game|match)(?: been)?(?: going| running)?(?: on)?(?: for)?|what{IS} the game (?:time|clock)|what minute (?:is it|are we (?:in|at))",
    level=rf"what level am i|what{IS} my level",
    ult=rf"(?:when{IS}|is|how long (?:until|till?)) my (?:ult|ulti|ultimate)(?:{IS})? (?:back up|back|up|ready)(?: again| yet)?",
    buyback=r"(?:can i|do i have) buy ?back(?: now)?|how much is (?:my )?buy ?back")
ASKS = {k: re.compile(v) for k, v in ASKS.items()}
AMOUNT = r"(?P<n>\d+ \d ?k|\d+ ?k|\d{1,3}(?: \d{3})+|\d+|[a-z]+(?: [a-z]+)? (?:thousand|hundred)(?: [a-z]+ hundred)?)"
TELL = re.compile(r"(?:(?:tell|warn|ping|remind) me|let me know) (?:when|once|as soon as) (?:"
                  r"(?P<alive>i(?:'m| am) (?:back|alive|back up)(?: again)?|i (?:respawn|spawn)(?: again)?)|(?P<round>(?:the )?(?:next |new )?round (?:starts|begins))|"
                  rf"(?P<bomb>(?:the )?bomb is (?:planted|down)|they plant(?: the bomb)?)|(?P<money>i(?:'ve| have)?(?: got| have)? {AMOUNT}(?P<unit> gold| dollars| bucks)?)|"
                  rf"(?P<ult>my (?:ult|ulti|ultimate){IS} (?:back up|back|up|ready)(?: again)?)|(?P<start>(?:the|my) (?:game|match) (?:starts|begins|has started))|"
                  r"(?P<over>(?:the|my|this) (?:game|match)(?:'s| is) (?:over|done)|(?:the|my|this) (?:game|match) (?:ends|has ended)))")
QUIT = re.compile(r"(?:stop (?:waiting|watching|telling me)|don't tell me|no need to tell me)(?: any ?more| when .+| about .+| for .+)?")
CONNECT = re.compile(r"(?P<how>connect|link|disconnect|unlink) (?:to |with )?(?:my |this |the )?(?P<game>counter ?strike(?: (?:2|two))?|cs ?(?:2|go)?|dota(?: (?:2|two))?|league(?: of legends)?|game)")
WAITS = dict(alive="you are back", round="the next round starts", bomb="the bomb is planted", money="you have {:,}", ult="your ultimate is ready", start="the match starts", over="the match is over")


def amount(text):
    """4 000, 4 5k (that was 4.5k), four thousand five hundred."""
    if m := re.fullmatch(r"(\d+)(?: (\d))? ?k", text):
        return int(m[1]) * 1000 + int(m[2] or 0) * 100
    if text[:1].isdigit():
        return int(text.replace(" ", ""))
    n = 0
    for word, unit in re.findall(r"(\S+(?: \S+)?) (thousand|hundred)", text):
        if (x := 1 if word == "a" else number(word)) is None:
            return None
        n += x * (1000 if unit == "thousand" else 100)
    return n


# ---- what the games send --------------------------------------------------------
def part(d, *names):
    for n in names:
        d = d.get(n) if isinstance(d, dict) else None
    return d if isinstance(d, dict) else {}


def num(x):
    """What comes from outside is a whole number or nothing."""
    return int(x) if type(x) in (int, float) and abs(x) < 1e9 else None


def nums(d, **names):
    return {k: num(d.get(v)) for k, v in names.items()}


def cs(d, was):
    """Counter-Strike 2. While he is dead it sends the player he looks at, so his own numbers are those from before."""
    m, me, r = part(d, "map"), part(d, "player"), part(d, "round")
    if not m:
        return {}
    s, stats, his = part(me, "state"), part(me, "match_stats"), me.get("steamid") and me.get("steamid") == part(d, "provider").get("steamid")
    a, b = num(part(m, "team_ct").get("score")), num(part(m, "team_t").get("score"))
    now = dict(map=m.get("name"), phase=r.get("phase"), started=m.get("phase") in ("live", "intermission"), over=m.get("phase") == "gameover",
               round=None if None in (a, b) or not r or m.get("mode") == "deathmatch" else a + b + (r.get("phase") != "over"), bomb=str(r.get("bomb")))
    if his and s:
        gun = next((x for x in part(me, "weapons").values() if isinstance(x, dict) and x.get("state") in ("active", "reloading")), {})
        now["mine"] = dict(nums(s, health="health", armor="armor", money="money"), helmet=s.get("helmet") is True, side=me.get("team"),
                           **nums(stats, kills="kills", deaths="deaths", assists="assists"), **nums(gun, clip="ammo_clip", spare="ammo_reserve"))
        now["alive"] = None if now["mine"]["health"] is None else now["mine"]["health"] > 0          # nothing said about it is not dead
    elif was.get("map") == now["map"] and was.get("mine"):
        now["mine"], now["alive"], now["late"] = was["mine"], False, True
    side = part(now, "mine").get("side")
    now["us"], now["them"] = (a, b) if side == "CT" else (b, a) if side == "T" else (None, None)
    now["won"] = None if now["us"] is None or a == b else now["us"] > now["them"]
    return now


def dota(d, was):
    m, me, h = part(d, "map"), part(d, "player"), part(d, "hero")
    if not m:
        return {}
    side, state = me.get("team_name"), str(m.get("game_state"))
    now = dict(started=state.endswith(("_PRE_GAME", "_GAME_IN_PROGRESS")), over=state.endswith("_POST_GAME"), clock=num(m.get("clock_time")), still=m.get("paused") is True)
    if side not in ("radiant", "dire"):         # somebody who only watches gets ten players and no side
        return now
    now["us"], now["them"] = (num(m.get(x + "_score")) for x in (side, "dire" if side == "radiant" else "radiant"))
    now["won"] = m["win_team"] == side if m.get("win_team") in ("radiant", "dire") else None
    if num(h.get("max_health")):                # before he has a hero there is none
        ult = next((x for x in part(d, "abilities").values() if isinstance(x, dict) and x.get("ultimate") is True), None)
        now["mine"] = dict(nums(h, health="health", most="max_health", mana="mana", mana_most="max_mana", level="level", buyback="buyback_cost", buyback_wait="buyback_cooldown"),
                           **nums(me, money="gold", kills="kills", deaths="deaths", assists="assists", farm="last_hits"), ult=ult and dict(nums(ult, level="level", wait="cooldown"), can=ult.get("can_cast") is True))
        now["alive"], now["back"] = h.get("alive") if isinstance(h.get("alive"), bool) else None, num(h.get("respawn_seconds"))
    return now


def lol(d, was=None):
    g, me, every = part(d, "gameData"), part(d, "activePlayer"), [p for p in (d.get("allPlayers") if isinstance(d, dict) else None) or [] if isinstance(p, dict)]
    if not g:
        return {}
    events, clock = [e for e in part(d, "events").get("Events") or [] if isinstance(e, dict)], num(g.get("gameTime"))
    end = next((e for e in events if e.get("EventName") == "GameEnd"), None)
    now = dict(started=bool(clock), over=bool(end), clock=clock, won=dict(Win=True, Lose=False).get(end.get("Result")) if end else None)
    key = next((k for k in ("riotId", "summonerName") if me.get(k)), None)
    he = [p for p in every if key and p.get(key) == me[key]]
    if len(he) == 1 and (stats := part(me, "championStats")):
        he, kills = he[0], lambda ours: sum(num(part(p, "scores").get("kills")) or 0 for p in every if (p.get("team") == he.get("team")) == ours)
        now["us"], now["them"] = kills(True), kills(False)
        now["mine"] = dict(nums(stats, health="currentHealth", most="maxHealth"), **nums(stats, mana="resourceValue", mana_most="resourceMax") if stats.get("resourceType") == "MANA" else {},
                           **nums(me, money="currentGold", level="level"), **nums(part(he, "scores"), kills="kills", deaths="deaths", assists="assists", farm="creepScore"))
        now["alive"], now["back"] = he.get("isDead") is not True, num(he.get("respawnTimer"))
    return now


READ = dict(cs=cs, dota=dota, lol=lol)


# ---- how it is said --------------------------------------------------------------
def listed(x):
    return ", ".join(x[:-1]) + " and " * (len(x) > 1) + x[-1]


def many(n, one):
    return f"{n:,} {one}{'s' * (n != 1)}"


def has(game, m, what):
    """One thing he has, or None if this game does not tell it."""
    n = m.get(what)
    if what == "kda":
        return None if None in (every := [has(game, m, x) for x in ("kills", "deaths", "assists")]) else listed(every)
    if what == "ammo":
        return None if m.get("clip") is None else f"{m['clip']} in the magazine and {m['spare'] or 0} more"
    if n is None:
        return None
    if what in ("health", "mana"):
        most = m.get("most" if what == "health" else "mana_most")
        return f"{n:,} of {most:,} {what}" if most else f"{n:,} {what}"
    if what == "armor":
        return f"{n} armor" + " and a helmet" * m["helmet"] if n else "no armor"
    if what == "money":
        return many(n, "dollar") if game == "cs" else f"{n:,} gold"
    if what == "farm":
        return many(n, "last hit") if game == "dota" else f"about {many(n, 'minion')}"         # League counts these in tens here
    return many(n, what[:-1])


def answer(game, s, asks):
    """One short sentence with the numbers as they are now, or None when the game does not tell."""
    m, age = s.get("mine"), 0 if s.get("still") else time.monotonic() - s["at"]
    if asks == ["score"]:
        us, them, no = s.get("us"), s.get("them"), s.get("round")
        if None in (us, them) or game == "cs" and no is None:
            return None
        if game != "cs":                        # who has more kills is not who is winning
            return f"Your team has {many(us, 'kill')}, the other one {them}."
        return (f"It is {us} all" if us == them else f"You lead {us} to {them}" if us > them else f"You are behind, {us} to {them}") + (f", in round {no}." if s.get("phase") != "over" else ".")
    if asks == ["bomb"]:
        return None if game != "cs" or s.get("round") is None else {"planted": "Yes, the bomb is planted.", "defused": "The bomb was defused.", "exploded": "The bomb went off."}.get(s.get("bomb"), "No, the bomb is not planted.")
    if asks == ["clock"]:
        t = s.get("clock")
        return None if t is None else f"It has been going for {spoken(t + int(age))}." if t >= 0 else f"It begins in {spoken(max(1, -t - int(age)))}."
    if not m:
        return None
    if asks == ["level"]:
        return None if m.get("level") is None else f"You are level {m['level']}."
    if asks == ["ult"]:
        if not (ult := m.get("ult")) or ult["wait"] is None:
            return None
        wait = round(ult["wait"] - age)
        return "You have not learned your ultimate yet." if not ult["level"] else f"Your ultimate is ready in {spoken(wait)}." if wait > 0 else "Your ultimate is ready." if ult["can"] else "Your ultimate is off cooldown, but you cannot cast it right now."
    if asks == ["buyback"]:
        cost, wait, gold = m.get("buyback"), m.get("buyback_wait"), m.get("money")
        if None in (cost, wait, gold):
            return None
        wait = round(wait - age)
        return f"No, not for another {spoken(wait)}." if wait > 0 else f"{'Yes' if gold >= cost else 'No'}, it costs {cost:,} and you have {gold:,}."
    if asks == ["respawn"] or "health" in asks and s["alive"] is False:
        if s["alive"] is None:
            return None
        if s["alive"]:
            return "You are alive."
        return "You are dead" + (f", for another {spoken(max(1, round(s['back'] - age)))}." if s.get("back") is not None else " until the next round." if s.get("round") else ".")
    got = [has(game, m, x) for x in asks]
    return None if not got or None in got else f"{'When you died you had' if s.get('late') else 'You have'} {listed(got)}."


class Gamefeed:
    DO, PROMPT = {"gamefeed"}, ""               # nothing for the planner to learn: in such a game it is given the numbers, see around()
    LEAGUE = "https://127.0.0.1:2999/liveclientdata/allgamedata"

    def __init__(self, host, steam=None):
        self.host, self.steam, self.last, self.shut, self.hint, self.hinted = host, steam or self.libraries, {}, 0, "", set()
        self.tells, self.lock, self.off, self.thread = [], threading.Lock(), threading.Event(), None
        way = ssl.create_default_context()      # League signs its own certificate, and this never leaves the PC
        way.check_hostname, way.verify_mode = False, ssl.CERT_NONE
        self.web = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPSHandler(context=way))

    # ---- what comes in
    def message(self, d):
        """A game sends how it stands. Called from the window's connection, so nothing may wait here. Gives the number of the answer."""
        if not outside.fits(f"Bearer {part(d, 'auth').get('token')}", Path(self.host.data), "games.key"):
            return 401                          # every program on this PC can send something here
        game = {730: "cs", 570: "dota"}.get(num(part(d, "provider").get("appid")))
        if not game:
            return 400
        self.last[game] = dict(READ[game](d, self.last.get(game) or {}), at=time.monotonic())
        return 200

    def state(self, game):
        """How it stands there now, with nothing but the time in it when there is no match. None: the game says nothing."""
        now = time.monotonic()
        if game == "lol" and now >= self.shut:
            try:
                if "lol" not in self.last:      # nobody there while a match loads: Windows takes two seconds to say so, and an open door answers at once
                    socket.create_connection((urlsplit(self.LEAGUE).hostname, urlsplit(self.LEAGUE).port), .1).close()
                with self.web.open(self.LEAGUE, timeout=.6) as r:
                    self.last["lol"] = dict(lol(json.loads(r.read(1 << 21))), at=time.monotonic())
            except (OSError, ValueError, TypeError, HTTPException):       # no match is running, or it is still loading
                self.last.pop("lol", None)
                self.shut = now + 1
        s = self.last.get(game)
        return s if s and now - s["at"] < FRESH else None

    # ---- which game
    def front(self):
        hwnd = self.host.desktop.front
        return GAMES.get(privacy.program(gaming.owner(hwnd)).casefold()) if hwnd and not privacy.names.shut(hwnd) else None

    def open(self):
        """The game in front, or one that is open behind another window, and the file it was started from."""
        every = [(h, f, GAMES[n]) for h, pid, _ in native.titles() if (n := (f := privacy.file(pid)).rsplit("\\", 1)[-1].casefold()) in GAMES and not privacy.names.shut(h)]
        return next(((game, f) for h, f, game in sorted(every, key=lambda x: x[0] != self.host.desktop.front)), (None, ""))

    # ---- what he says
    def quick(self, text, window=None):
        if m := CONNECT.fullmatch(text):
            game = dict(c="cs", d="dota", l="lol").get(m["game"][0]) or self.open()[0]
            return privacy.Sure(do="gamefeed", act="disconnect" if m["how"] in ("disconnect", "unlink") else "connect", game=game, more=True) if game in GAMES.values() else None
        if self.tells and QUIT.fullmatch(text):
            return dict(do="gamefeed", act="quit")
        if m := TELL.fullmatch(text):           # also said over another window: he waits there until it goes on
            what, game = next(k for k in WAITS if m[k]), self.open()[0]
            n = amount(m["n"]) if what == "money" else None
            if not game or what == "money" and (not n or not m["unit"] and game != self.front()):
                return None
            return dict(do="gamefeed", act="tell", game=game, what=what, n=n, more=bool(n and not m["unit"])) if game == "lol" or self.state(game) else self.missing(game)
        words = re.findall(rf"\b{THING}\b", text) if (m := HAVE.fullmatch(text)) else []
        asks = [k for k, p in THINGS.items() if any(re.fullmatch(p, x) for x in words)] or [k for k, p in ASKS.items() if p.fullmatch(text)]
        if not asks or not (game := self.front() or (asks[0] in ("respawn", "bomb") and self.open()[0])):         # those two he also asks from another window
            return None
        if game != "lol":                       # that one is asked when it is his turn
            if not (s := self.state(game)):
                return self.missing(game)
            if not answer(game, s, asks):
                return None                     # the picture has to do, as before
        return dict(do="gamefeed", act="ask", game=game, asks=asks, more=bool(m and not m["whole"] and " my " not in text))

    def missing(self, game):
        self.hint = game

    def noted(self, goal, r):
        """He asked for something that the game could tell by itself. He reads that once, on the bar, some time after his answer."""
        game, self.hint = self.hint, ""
        if game and game not in self.hinted:
            self.hinted.add(game)
            say = f"{NAME[game]} is connected, but tells me nothing yet. {AFTER[game]}" if self.connected(game) else f"Say \"connect {NAME[game]}\" once, and it tells me that itself, at once"
            t = threading.Timer(6, lambda: self.off.is_set() or self.host.push(t="note", text=say))
            t.daemon = True
            t.start()

    # ---- the work
    def serve(self, step, window):
        act, game = step.get("act"), step.get("game")
        if act in ("connect", "disconnect"):
            if not isinstance(step, privacy.Sure):
                raise Trouble("only the user connects a game")
            return getattr(self, act)(game)
        if act == "quit":
            with self.lock:
                self.tells = []
            return "Okay, I am not waiting for that any more."
        if game not in NAME:
            raise Trouble("I do not know that game")
        s = self.state(game)
        if act == "tell":
            return self.tell(game, s, step["what"], step.get("n"))
        said = s and answer(game, s, step.get("asks") or [])
        if not said:
            raise Unsure(f"{NAME[game]} does not tell that")        # then it is looked up in the picture
        return said

    def told(self, step):
        return dict(connect="Connected the game", disconnect="Disconnected the game", tell="Waiting for that in the game").get(step.get("act"), "Asked the game")

    def around(self):
        """In such a game: all it says, in the same sentences. For every other way of asking."""
        if not (game := self.front()) or not (s := self.state(game)):
            return ""
        every = [x for x in THINGS if x not in ("kills", "deaths", "assists") and has(game, s.get("mine") or {}, x)]
        his = [every] if s.get("alive") is not False else [["respawn"], [x for x in every if x != "health"]]
        said = " ".join(filter(None, (answer(game, s, x) for x in his + [["score"], ["bomb"], ["clock"], ["level"], ["ult"], ["buyback"]])))
        return f"{NAME[game]} itself says, right now: {said} Answer from that; a picture is only for what is not in it." if said else ""

    # ---- "tell me when I respawn"
    def came(self, t, s):
        """Is it so now? Then what he is told."""
        what, m = t["what"], s.get("mine") or {}
        if what == "over":
            return s.get("over") and "The match is over" + {True: ", you won.", False: ", you lost."}.get(s.get("won"), ".")
        if what == "start":
            return s.get("started") and "The match has started."
        if what == "round":
            return s.get("phase") in ("freezetime", "live") and (s.get("round") or 0) > t["base"] and f"Round {s['round']} starts."
        if what == "bomb":
            return s.get("bomb") == "planted" and "The bomb is planted."
        if what == "alive":
            return s.get("alive") and "You are back."
        if what == "money":
            return not s.get("late") and (m.get("money") or 0) >= t["n"] and f"You have {has(t['game'], m, 'money')}."
        return (ult := m.get("ult")) and ult["level"] and ult["wait"] == 0 and "Your ultimate is ready."

    def tell(self, game, s, what, n=None):
        if what not in WAITS or what in ("round", "bomb") and game != "cs" or what == "ult" and game != "dota" or what == "money" and type(n) is not int:
            raise Trouble(f"{NAME[game]} does not tell me that")
        if s is None and what != "start":
            raise Trouble(f"{NAME[game]} tells me nothing right now")
        t = dict(game=game, what=what, n=n, base=(s or {}).get("round") or 0, seen=time.monotonic(), on=bool(s and s.get("started")), until=WAITS[what].format(n))
        if s and (now := "You are alive." if what == "alive" and s.get("alive") else self.came(t, s)):
            return now
        with self.lock:
            self.tells = [x for x in self.tells if (x["game"], x["what"]) != (game, what)] + [t]
            if not self.thread:
                self.thread = threading.Thread(target=self.wait, daemon=True)
                self.thread.start()
        return f"Okay, I tell you when {t['until']}{'' if game == self.front() else ' in ' + NAME[game]}."

    def wait(self):
        """Only while he waits for something. Counter-Strike and Dota have sent it already, League is asked once a second."""
        while not self.off.wait(1 if any(t["game"] == "lol" for t in self.tells) else .2):
            for t in self.tells:
                try:
                    self.look(t)
                except Exception as e:
                    self.host.log("note", text=f"gamefeed: {e!r}"[:200])
                    self.drop(t)
            with self.lock:
                if not self.tells:
                    self.thread = None
                    return

    def look(self, t):
        s, now, over = self.state(t["game"]), time.monotonic(), t["what"] == "over"
        if s:
            t["seen"], t["on"] = now, t["on"] or bool(s.get("started"))
        if said := s and self.came(t, s):
            return self.drop(t) and self.tells_him(said)        # first off the list, so that it is said once
        left = t["on"] and s and (s.get("over") or "started" not in s)
        if (left or now - t["seen"] > (600 if t["what"] == "start" else 60)) and self.drop(t):          # he left the match, or closed the game
            self.tells_him("The match is over.") if over and left else self.host.push(t="note", text=f"{NAME[t['game']]} is not in that match any more, so I stopped waiting until {t['until']}")

    def tells_him(self, said):
        """While a question waits for his yes it is only written: his "okay" to it would pass for the answer."""
        self.host.push(t="note", text=said) if self.host.waiting else self.host.say(said)

    def drop(self, t):
        with self.lock:
            had, self.tells = any(x is t for x in self.tells), [x for x in self.tells if x is not t]
        return had

    # ---- the file in the game's folder
    @staticmethod
    def libraries():
        """Steam's folders, from Steam's own list."""
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
                steam = Path(winreg.QueryValueEx(key, "SteamPath")[0])
            return [steam, *(Path(x.replace("\\\\", "\\")) for x in re.findall(r'"path"\s+"([^"]+)"', (steam / "steamapps/libraryfolders.vdf").read_text("utf-8", "replace")))]
        except OSError:
            return []

    def place(self, game):
        """Where its file belongs, or None."""
        (running, file), (folder, cfg) = self.open(), PLACE[game]
        roots = ([Path(file).parents[3]] if running == game and len(Path(file).parents) > 3 else []) + [x / "steamapps/common" / folder for x in self.steam()]
        at = next((x / cfg for x in roots if (x / cfg).is_dir()), None)
        return at and (at / "gamestate_integration" if game == "dota" else at) / FILE

    def port(self):
        try:
            return int((Path(self.host.data) / "port").read_text("utf-8"))
        except (OSError, ValueError):
            return PORT

    def written(self, game):
        lines = lambda pairs: "".join(f'  "{k}" "{v}"\n' for k, v in pairs)
        return (f'{OURS}\n{{\n "uri" "http://127.0.0.1:{self.port()}/game"\n "timeout" "1.1"\n "buffer" "0.1"\n "throttle" "0.5"\n "heartbeat" "10.0"\n "auth"\n {{\n'
                + lines([("token", outside.key(Path(self.host.data), True, "games.key"))]) + ' }\n "data"\n {\n' + lines((x, 1) for x in WANTS[game].split()) + " }\n}\n")

    @staticmethod
    def there(at):
        try:
            return at.read_text("utf-8", "replace")
        except FileNotFoundError:
            return ""

    @staticmethod
    def stamp(at):
        """A replacement with the same text still belongs to whoever put it there."""
        try:
            with at.open("rb") as f:
                data = f.read()
                info = os.fstat(f.fileno())
            return info.st_dev, info.st_ino, info.st_mtime_ns, hash(data)
        except FileNotFoundError:
            return None

    def connected(self, game):
        """Does its file have the key and the address of now? Windows can give the usual port away, and then he connects it once more."""
        try:
            key = outside.key(Path(self.host.data), name="games.key")
            return bool(key and (at := self.place(game)) and key in (text := self.there(at)) and f":{self.port()}/" in text)
        except OSError:
            return False

    def connect(self, game):
        if game == "lol":
            return "League needs nothing for that. Just ask me while you play."
        gold = "money" if game == "cs" else "gold"
        if not (at := self.place(game)):
            raise Trouble(f"I cannot find {NAME[game]} on this PC. Start it, then say that again")
        if self.connected(game):
            return f"{NAME[game]} is connected." if self.state(game) else f"{NAME[game]} is connected already. {AFTER[game]}"
        before = self.stamp(at)
        if (was := self.there(at)) and not was.startswith(OURS):
            raise Trouble(f"there is another {at.name} already, and it is not mine")
        if not self.host.approve(f"Put one small file into {NAME[game]}'s folder, so that the game tells me your health, {gold} and score", str(at)):
            return "Okay, I leave it as it is."
        text = self.written(game)
        if self.place(game) != at or self.stamp(at) != before:
            raise Trouble("the game file changed while I waited, so I left it alone")
        try:
            keep(at, text)
        except Trouble as e:
            raise Trouble(f"{e}, in the folder of {NAME[game]}")
        written = self.stamp(at)
        if not written or self.there(at) != text:
            raise Trouble("the file is not there as I wrote it")
        undo.note(self.host, "other", f"{NAME[game]} is disconnected.", lambda: self.disconnect(game, (at, written)) and None)
        return f"Done. {AFTER[game]}"

    def disconnect(self, game, written=None):
        """Takes out the file that it put there, and no other."""
        if game == "lol":
            return "There is nothing of mine in League. I only ask it when you ask me."
        at = self.place(game)
        text = self.there(at) if at else ""
        if written and (not at or (at, self.stamp(at)) != written):
            raise undo.Left(f"The file for {NAME[game]} has changed since, so I left it.")
        if not text.startswith(OURS):
            return f"{NAME[game]} is not connected."
        try:
            at.unlink()
        except OSError:
            raise Trouble(f"{at.name} cannot be taken out right now")
        self.last.pop(game, None)
        return f"Okay, {NAME[game]} is disconnected."

    def stop(self):
        pass                                    # what he waits for goes on

    def close(self):
        self.off.set()

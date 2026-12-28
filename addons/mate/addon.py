"""A Minecraft teammate you talk to. The body in body/ plays by itself; this hands it goals and says what came of them.

The body lives in a made-up practice world, or in a private Minecraft server on this PC once world.json in this add-on's own data folder names one:
    {"port": 25571, "version": "26.1.2", "parts": "C:/somewhere/node_modules"}      parts: where mineflayer is, which does not come with TerpPilot
It goes to no other computer: body/real.js only knows this one."""
import json
import queue
import re
import threading
import time
from pathlib import Path

from . import state
from .link import Link

GOALS = ("get", "craft", "smelt", "give", "store", "take", "go", "come", "follow", "stay", "guard", "fight", "shelter", "sleep", "eat", "light", "find", "leave", "house", "night", "build", "copy", "raze", "remake", "change")
THING = ("get", "craft", "smelt", "give", "store", "take", "find")         # these need to know what
DOING = dict(get="Getting {n} {what}", craft="Making {n} {what}", smelt="Smelting {what}", give="Bringing you {what}", store="Putting {what} away", take="Taking {what}", go="Going there", come="Coming to you",
             follow="Following you", stay="Waiting here", guard="Standing guard", fight="Fighting", shelter="Building a shelter", sleep="Going to sleep", eat="Eating", light="Putting up a torch", find="Looking for {what}", house="Building a house for us", night="Getting us ready for the night",
             build="Building", copy="Building that once more", raze="Tearing it down", remake="Rebuilding it", change="Changing it")
BUILDS = GOALS[-5:]
HOW = ("higher", "lower", "wider", "narrower", "longer", "shorter", "left", "right", "closer", "further", "there", "here", "not there", "on")          # how a building is to be different
WANT = dict(wall="Build the wall", bridge="Build the bridge", parts="Build it", copy="Build it once more", mirror="Build the other side", raze="Tear that down", remake="Rebuild that")
BUILT = dict(wall="The wall is up", bridge="The bridge is there", mirror="The other side is done", raze="It is gone", remake="It is rebuilt")
REST = dict(foreign="something stands there that is not mine", stood="somebody stands there", gone="you took them away again", reach="I could not get to them")
ALL = ("smelt", "store")                # without a number: all it has
SAY = dict(night="get us ready for the night", house="build a house", guard="guard you", take="take things out of a chest", store="put things away", build="build", copy="build", raze="build", remake="build", change="build")
DONE = dict(come="I am with you", go="I am there", shelter="Walled in, nothing gets to me", eat="I ate something", light="The torch is up", sleep="Good morning")
STAGE = dict(home="On my way back to you", house="I am building us a house", aside="You are standing where the wall goes, step aside")          # of a long goal, as it gets there
MISSING = dict(raw_iron="iron", meat="meat", wool="wool for beds", bed="wood for beds", beds="room for beds", door="wood for a door")
DANGER = dict(creeper="A creeper, I am running", lava="Lava, I am getting out", air="Almost out of air, going up", hurt="Badly hurt, I am taking cover", nobed="I have no bed, so the night will not pass", dark="It is dark, I wall myself in until morning")
WHY = {"no way there": "there is no way to it", "it hung": "it hung three times", "stuck": "I got stuck", "has none of it": "I have none", "there is none near": "there is none near", "has nothing to eat": "I have nothing to eat", "has no torch": "I have no torch",
       "has nothing to build with": "I have no blocks", "does not know what that is": "I do not know what that is", "does not know where that is": "I do not know where", "does not know how": "I do not know how", "no room for a table": "no room for a table",
       "no world there": "there is no Minecraft world open on this PC", "the world is gone": "the world was closed", "he is not near": "I do not see you", "cannot be baked": "that does not go in a furnace", "no chest there": "I see no chest there", "two chests there": "there are two chests, stand right at the one you mean", "it is not in there": "there is nothing I may take", "the chest is full": "the chest is full",
       "has no bed": "I have no bed", "he is in the water": "you are in the water, it would sink. Come ashore", "it fell out of reach": "I threw it to you and it fell where neither of us gets it", "it is not night": "it is not night yet", "no animal near": "I found no animal that belongs to nobody", "no place for a house": "there is no good place for a house near you",
       "does not see what he means": "I do not see what you mean, look at it", "does not see where he looks": "I do not see where you look, look at the ground there", "nothing to change": "there is nothing I could change like that", "too big": "that is too big, 48 blocks across and 1500 in all is the most",
       "there is nothing to bridge": "I see nothing to bridge in front of you", "no other side": "I see no other side", "no place for it": "there is no good place for it there", "nothing there": "there is nothing I may take away", "it is like that already": "it is like that already",
       "both sides are the same": "both sides are the same already", "does not understand the plan": "the plan made no sense", "he named no place": "you named no other place"}
DEATH = {"a creeper": "a creeper", "an arrow": "an arrow", "lava": "lava", "fire": "fire", "a fall": "a fall", "water": "no air", "hunger": "hunger", "sand": "falling sand"}
GONE = dict(missing="Your teammate needs Node.js, and it is not on this PC.", ended="Your teammate broke off, so nobody is in the world now.",
            silent="Your teammate stopped answering, so I ended it.", deaf="Your teammate did not stop, so I ended it.")
ANGRY = ("creeper", "skeleton", "zombie", "spider")
WORDS = "no one two three four five six seven eight nine ten eleven twelve".split()
LEFT = 900              # so many seconds after its last goal nobody counts as being with it any more: a call must not stay open tomorrow because it still stands there
PAUSE = 45              # seconds between two reports. Danger, a death and the end of a goal do not wait for it
HEAD, TAIL = r"(?:(?:hey|ok|okay|please|terp|buddy|mate|teammate|now|and) )*", r"(?: (?:please|now|for now|buddy|mate|teammate|for me|a bit|a second|a minute))*"
SAYS = [(re.compile(HEAD + f"(?:{said})" + TAIL), act) for act, said in (
    ("come", r"come (?:on )?back(?: here| to me)?|come (?:over )?here|come to me"), ("follow", r"follow me|come with me"), ("night", r"(?:get|make) us ready for (?:the )?night"), ("guard", r"guard me|watch my back|cover me"), ("stay", r"(?:wait|stay|stand) (?:right )?(?:there|here)|stay put"),
    ("how", r"how(?: is|'s|s) it going(?: out there| down there)?|how are you doing(?: out there| down there)?"))]


N = r"(?:(?P<n>a|one|two|three|four|five|six|seven|eight|nine|ten|\d{1,2}) (?:more )?(?:(?:blocks?|steps?) )?|(?:a (?:bit|little) |even |much |some )*(?:more )?)?"
STEER = [(re.compile(HEAD + r"(?:no |wait |but )*" + said + TAIL), how) for said, how in (
    (rf"(?!even \w+$)(?:(?:make|build) (?:it|that) )?{N}(?P<how>higher|taller|lower|wider|broader|narrower|longer|shorter)", ""), (rf"(?!(?:left|right)(?: please| now)?$)(?:(?:move|put|build) (?:it|that) )?{N}(?:further )?(?:to (?:the|your) )?(?P<how>left|right)", ""), (rf"(?:(?:move|put) (?:it|that) )?{N}(?P<how>closer|nearer|further away|farther away|further back|back a bit)", ""),
    (r"(?:not (?:there|here)|(?:that is|that's) the wrong place|(?:the )?wrong place|somewhere else)", "not there"), (r"(?:(?:put|build|move) (?:it|that) )?(?:right |over |rather )+there", "there"), (r"(?:(?:put|build|move) (?:it|that) )(?:right |over )?(?:here|there)", ""))]
SAME = dict(taller="higher", broader="wider", nearer="closer")


def many(n):
    n = state.num(n)
    return WORDS[n] if 0 <= n < len(WORDS) else str(n)


class Addon:
    DO, WHOLE = {"mate"}, True          # "wait there" is not "wait"
    PROMPT = """
    {"do":"mate","act":"get","what":"iron","n":10,"world":"mine"}   the user's Minecraft teammate, a player of its own, gets so many. It works on by itself and tells him the outcome
    {"do":"mate","act":"look"}   what it has, sees and does, for you to read. "how": one sentence for him
    {"do":"mate","act":"night","world":"mine"}   "get us ready for the night": tools, food, beds and a house, all in this one step
    {"do":"mate","act":"build","shape":"wall","high":3,"of":"cobblestone","world":"mine"}   from where he stands to where he looks, or "long". "shape":"bridge": over what is in front of him, "wide"
    {"do":"mate","act":"build","parts":[{"walls":[0,0,0,6,3,5],"of":"cobblestone"},{"door":[3,0,0]},{"roof":[0,4,0,6,7,5],"of":"spruce_planks"}]}   anything else, where he looks, corner to corner: x to his right, y up, z away. Also box, line, air (a window)
    copy: what he looked at, once more where he looks now, or with "mirror":true on its other side. raze it. remake its "part" roof, walls, floor or all, "of" something. change the last one: "how" higher, wider, longer, left, closer, there, on ..., "n"
    "act" is one of get, craft, smelt, give, store, take, find (with "what"), go (with x, y, z), come, follow, guard, stay, house (for both), shelter (itself), sleep, eat, light, leave. Names as in the game, in English; "food" is anything cooked.
    store, take: its own chest, or with "chest":"his" the one he stands at, only when he says so.
    "world":"practice" only when he asks for practice: that one is made up. "world":"mine" is the private Minecraft server on his PC, no other.
    One step a request, then done without expect. Never for the game's own window or questions about Minecraft.
    """

    def __init__(self, host):
        self.host, self.link = host, Link(["node", host.here + "/body/main.js"], self.heard, lambda why: self.report(GONE[why], True))
        self.last, self.at, self.told_at, self.lines, self.mouth = ("", 0.0), -LEFT, -PAUSE, queue.Queue(), None      # at: when it last had to do with him
        self.paused, self.asking, self.built = False, 0, -LEFT          # built: when it last had to do with a building

    # ---- what TerpPilot asks ------------------------------------------------
    def serve(self, step, window):
        act, what = str(step.get("act") or "").casefold(), state.name(step["what"]) if step.get("what") else ""
        here = self.link.out is not None
        if act in ("look", "how", "leave") and not here:
            raise RuntimeError("your Minecraft teammate is not in a world right now")
        self.at = time.monotonic()
        if act == "look":
            return state.text(self.link.state, self.last[0], time.monotonic() - self.last[1])
        if act == "how":
            return self.how()
        if act == "leave":
            self.link.leave()
            return "Your teammate has left."
        if act not in GOALS:
            raise RuntimeError(f"your teammate does not know how to {state.name(act)}")
        world = str(step.get("world")).casefold()
        practice = world == "practice"
        if not here:
            self.link.extra = [] if practice else self.mine()
        elif practice and self.link.extra or world == "mine" and not self.link.extra and (self.host.data / "world.json").is_file():       # without that file there is only the one world he can mean
            raise RuntimeError(f"your teammate is still in {'your own Minecraft' if practice else 'the practice'} world, so it did nothing. If you mean {'the practice world' if practice else 'your own'}, it has to leave there first")
        if self.link.can and act not in self.link.can:
            raise RuntimeError(f"your teammate cannot {SAY.get(act, act)} yet" + " in the practice world" * (self.link.state.get("world") == "pretend"))
        if act in ("take", "store") and what in ("everything", "all"):
            raise RuntimeError("your teammate empties no chest. Say what it should take, and how many" if act == "take" else "your teammate puts away one kind of thing at a time. Say which")
        if act in THING and not what:
            raise RuntimeError(f"say what your teammate should {act}")
        n = max(1, min(64, state.num(step.get("n", 64 if act in ALL else 1))))
        self.last = self.host.said, time.monotonic()
        if act in BUILDS:
            return self.site(act, step)
        self.link.send("goal", do=act, what=what, n=n, **({"chest": "his"} if step.get("chest") == "his" else {}), **{k: state.num(step[k], 30_000_000) for k in "xyz" if k in step})
        return DOING[act].format(n=many(n), what=what) + ("." if here else " in the practice world." if practice else " in your world.")

    def site(self, act, step):
        """Something to build. Where, the body sees for itself: from his feet, from his eyes, from what stands there."""
        how, parts = str(step.get("how")).casefold(), step.get("parts")
        if act == "change" and how not in HOW:
            raise RuntimeError(f"say how it should be different: {', '.join(HOW)}")
        if act == "build" and not (step.get("shape") in ("wall", "bridge") or isinstance(parts, list) and 0 < len(parts) <= 60 and all(isinstance(p, dict) for p in parts)):
            raise RuntimeError('your teammate builds a "shape", wall or bridge, or "parts", at most 60')
        if act == "remake" and not step.get("of"):
            raise RuntimeError("say what it should be made of")
        goal, more = self.link.goal, {k: state.num(step[k]) for k in ("high", "wide", "long", "n") if k in step}
        if act == "change" and goal and goal["do"] in BUILDS and self.link.tell(goal["id"], how=how, n=max(1, more.get("n", 1))):
            self.paused = how == "not there" or self.paused and how in HOW[:6]          # "higher" does not say where
            return "All right."
        self.paused = False
        more |= {k: state.name(step[k]) for k in ("of", "part") if step.get(k)} | {k: step[k] for k in ("shape",) if step.get(k) in ("wall", "bridge")} | (dict(parts=parts) if parts and act == "build" else {})
        self.link.send("goal", do=act, what="", **{"n": 1, **more}, **(dict(mirror=True) if step.get("mirror") is True else {}), **(dict(how=how) if act == "change" else {}))
        return DOING[act] + "."

    def steer(self, text):
        """"Higher", "not there", "a bit to the left": while it builds, asks, or has just finished. Any other time these words are not for it."""
        goal = self.link.goal
        if not (goal and goal["do"] in BUILDS or time.monotonic() - self.built < 60):
            return None
        if self.paused and re.fullmatch(HEAD + "(?:there|here|go on|like that)" + TAIL, text):
            return dict(do="mate", act="change", how="here" if "here" in text.split() else "there" if "there" in text.split() else "on")
        for said, how in STEER:
            if m := said.fullmatch(text):
                found = m.groupdict()
                how = how or SAME.get(found.get("how"), (found.get("how") or ("here" if "here" in text.split() else "there")).replace("farther", "further"))
                n = found.get("n") or "1"
                return dict(do="mate", act="change", how="further" if "further" in how or "back" in how else how, n=int(n) if n.isdigit() else WORDS.index(n) if n in WORDS else 1)
        return None

    def mine(self):
        """Where his own world is, for the body. Only a port of this PC: a server's address has no place in there."""
        try:
            m = json.loads((self.host.data / "world.json").read_text("utf-8"))
            port, version, parts = int(m["port"]), str(m["version"]), Path(m["parts"])
        except FileNotFoundError:
            raise RuntimeError("your teammate does not know your Minecraft world yet. It joins a private server on this PC, and that has to be set up first. The practice world works right away") from None
        except (OSError, ValueError, KeyError, TypeError):
            raise RuntimeError("world.json, which says where your Minecraft world is, cannot be read") from None
        if not (1024 <= port <= 65535 and re.fullmatch(r"\d+(\.\d+){1,2}", version)):
            raise RuntimeError("the port or the version in world.json is wrong")
        if not (parts / "mineflayer" / "package.json").is_file():
            raise RuntimeError("your teammate needs mineflayer for a real world, and it is not where world.json says")
        return ["--port", str(port), "--version", version, "--parts", str(parts)]

    def quick(self, text, window):
        if not self.link.there:
            return None
        text = " ".join(re.sub(r"[^\w']", " ", text.casefold().replace("\u2019", "'")).split())
        act = next((act for said, act in SAYS if said.fullmatch(text)), None)
        if self.asking and act == "how":
            return None                 # the question would be gone
        return dict(do="mate", act=act) if act and (act != "how" or self.there()) else None if act else self.steer(text)       # "how is it going" is asked for many reasons

    def way_back(self, step):
        """What only looks leaves "undo that" to what was done before it."""
        return {} if step.get("act") in ("look", "how") else None

    def told(self, step):
        n = f"{state.num(step['n'])} " if step.get("n") else ""
        return f"Teammate: {state.name(step.get('act'))} {n}{state.name(step['what']) if step.get('what') else ''}".strip()

    def around(self):
        return state.line(self.link.state, self.link.goal) if self.link.there else ""

    def there(self):
        return self.link.there and (self.busy() or time.monotonic() - self.at < LEFT)

    def busy(self):
        """Following counts as well: "stop" ends it. Waiting is what it does after a stop anyway."""
        goal = self.link.goal
        return bool(goal) and goal["do"] != "stay"

    def stop(self):
        """Also called when he stops something else. Then there is nothing to halt here, and nothing to say about it."""
        if self.busy():
            self.at = time.monotonic()
            self.link.send("halt")

    def close(self):
        self.lines.put(None)
        self.link.leave(wait=3)

    # ---- what he hears --------------------------------------------------------
    def how(self):
        goal, me = self.link.goal, state.part(self.link.state, "me")
        doing = "Standing still"
        if goal:
            have = self.has(goal["what"])
            doing = f"{many(have).capitalize()} of {many(goal['n'])} {goal['what']}" if goal["do"] == "get" else DOING[goal["do"]].format(n=many(goal["n"]), what=goal["what"])
        near = next((r["name"] for r in state.rows(self.link.state, "mobs") if r.get("sees") and r.get("name") in ANGRY), "")
        return f"{doing}, health {state.num(me.get('hp'), 20)} of 20{f', a {near} is near' if near else ''}." if me else "It is just coming in."

    def has(self, what):
        return state.num(state.part(self.link.state, "bag").get(state.item(what)))

    def heard(self, m, goal):
        """An event of the goal that is running. Its words are ours: of the body's only what stands in the lists above is said."""
        kind, self.at, goal = m.get("is"), time.monotonic() if goal else self.at, goal or dict(do="", what="", n=0)
        act, what, n, have = goal["do"], goal["what"], goal["n"], self.has(goal["what"])
        if act in BUILDS and kind in ("stage", "done", "failed") and self.building(m, goal, kind):
            pass
        elif kind == "halted":
            self.report("Standing still.", True)
        elif kind == "danger" and m.get("what") in DANGER:
            self.report(DANGER[m["what"]] + "!", True, 8)
        elif kind == "died":
            self.report(f"I died: {DEATH.get(m.get('why'), 'I do not know of what')}. What I had is gone.", True)
        elif kind == "stage" and m.get("what") in STAGE:
            self.report(STAGE[m["what"]] + ".", m["what"] == "aside", 20)
        elif kind == "stage" and m.get("what") == "ready":
            self.report(f"The house is up{self.where(m)}. Come in.", True, 60)
        elif kind == "progress":
            self.report(f"{many(have).capitalize()} of {many(n)} {what} so far.", False, 20)
        elif kind == "failed" or kind == "done" and act in ("get", "craft") and have < n and not re.search("pickaxe|sword", what):       # it says done, and the bag says no
            why = WHY.get(m.get("why")) or (f"I cannot {SAY.get(act, act)} yet" if re.match("cannot ", str(m.get("why"))) else "nothing I need for it is near" if str(m.get("why")).startswith("no ") else "it did not work")
            self.report(f"Only {many(have)} {what}: {why}." if act == "get" and have else f"I gave up: {why}.", True)
        elif kind == "done" and act == "night":
            self.report(self.evening(m), True)
        elif kind == "done":
            met = {k: state.num(v) for k, v in state.part(m, "met").items() if k in ANGRY}
            who, k = (next(iter(met)) if len(met) == 1 else "attacker"), sum(met.values())
            on_the_way = f", {many(k)} {who}{'s' * (k != 1)} on the way" if k else ""
            say = (f"Got {many(n)} {what}" if act == "get" else f"Made {many(n)} {what}" if act == "craft" else f"Here you are, {many(m.get('n'))} {what}" + (". It lies on the ground in front of you" if m.get("lies") else "") if act == "give" else
                   f"There is {what} {many(m.get('far'))} blocks from me" if act == "find" else
                   f"{dict(smelt='Baked', store='Put away', take='Took')[act]} {many(m.get('n'))} {what}" if act in ("smelt", "store", "take") else f"The house is up{self.where(m)}" + ", but it is not closed yet" * (m.get("safe") is False) if act == "house" else DONE.get(act, "Done"))
            self.report(say + on_the_way * (act in ("get", "go", "come")) + ".", True)

    def building(self, m, goal, kind):
        """What it has to say about something it builds. False if it is nothing of that."""
        what, n, miss, self.built = m.get("what"), state.num(m.get("n")), state.num(m.get("miss")), time.monotonic()
        if what == "ask":
            threading.Thread(target=self.ask, args=(m, goal["id"]), daemon=True).start()
        elif what == "where":
            self.report("Where then? Look there and say: over there.", True, 20)
        elif what == "aside":
            self.report("Somebody stands where a block goes. If it is you, step aside.", True, 20)
        elif what == "cannot":
            self.paused = m.get("off") is True
            self.report(f"No: {WHY.get(m.get('why'), 'that does not work')}.", True, 20)
        elif what == "fetch":
            self.report(f"I am {n} {state.name(m.get('of'))} short, I am getting them.".replace("_", " "), True, 20)
        elif kind == "failed" and m.get("why") == "he said no":
            self.report("All right, I leave it.", True, 20)
        elif kind == "done" or (kind == "failed" and m.get("why") == "has nothing to build with" and n == 0 and miss > 0):
            of = " and ".join(state.name(x) for x in m["of"][:3]).replace("_", " ") if isinstance(m.get("of"), list) else ""
            why = f"I found no more {of or 'of it'}" if m.get("why") in ("material", "has nothing to build with") else REST.get(m.get("why"), REST["reach"])
            more = " Stairs, torches, chests and the like I could not copy as they are." * (state.num(m.get("left")) > 0) + " I left the chests and beds where they are." * (state.num(m.get("kept")) > 0)
            self.report((f"{n} of {n + miss} blocks are done. For the rest: {why}." if miss else f"{BUILT.get(m.get('kind'), 'It is built')}, {n} blocks.") + more, True)
        else:
            return False
        return True

    def ask(self, m, id):
        """The corners stand there, or he looks at what is to go: is that what he meant? Only his yes to this one plan counts, and the body looks at its number again."""
        n, w, d, h = (state.num(m.get(k)) for k in "nwdh")
        of, far, way = f" of {state.name(m['of'])}".replace("_", " ") if m.get("of") else "", state.num(m.get("far")), state.WAY.get(m.get("dir"))
        size = f"{w} long, {d} wide, {h} high, {n} blocks{of}" + (f", {far} blocks {way} of you" if way else "") + ("" if m.get("kind") in ("raze", "remake", "bridge", "mirror") else ". I set its corners")
        self.asking, yes = self.asking + 1, False
        try:
            yes = self.host.approve(f"{WANT.get(m.get('kind'), 'Build it')}: {size}") is True
        finally:
            self.asking -= 1
            self.link.tell(id, yes=yes, rev=state.num(m.get("rev")))

    def where(self, m):
        """From him to the house."""
        way = state.WAY.get(m.get("dir"))
        return f", {many(m.get('far'))} blocks {way} of you" if way else ""

    def evening(self, m):
        """What came of "get us ready for the night": what he has now, and what there was not."""
        gave, miss = state.part(m, "gave"), [MISSING[x] for x in m.get("miss") or () if x in MISSING] if isinstance(m.get("miss"), list) else []
        got = [name for k, name in (("iron_sword", "an iron sword"), ("iron_pickaxe", "an iron pickaxe"), ("food", "food")) if state.num(gave.get(k))]
        kept = (" The rest is with me, come and get it." if got else " Your things are with me, come and get them.") if m.get("kept") else ""
        if m.get("lies") is True:
            kept += " Some of it lies on the ground in front of you."
        ready = "Ready for the night. " if m.get("safe") is True else "The house is not closed, so we are not safe yet. "
        beds = state.num(m.get("beds"))
        return (ready + (f"You have {', '.join(got[:-1])}{' and ' * (len(got) > 1)}{got[-1]}." if got else "I could give you nothing.") + kept + (" There is only one bed." if beds == 1 else " There is no bed, so we sit the night out." if m.get("beds") == 0 else "") + (f" I did not find {' or '.join(miss[:3])}." if miss else "")).strip()

    def report(self, text, must, fresh=300):
        """fresh: after so many seconds it is no news any more."""
        now = time.monotonic()
        if not must and now - self.told_at < PAUSE:
            return
        self.told_at = now
        if self.mouth is None:
            self.mouth = threading.Thread(target=self.speak, daemon=True)
            self.mouth.start()
        self.lines.put((text, now + fresh))

    def speak(self):
        """Never while a question of TerpPilot waits for his yes: "okay" to a report must not pass for the answer to it."""
        while line := self.lines.get():
            while self.host.waiting and time.monotonic() < line[1]:
                time.sleep(.1)
            if time.monotonic() < line[1]:
                self.host.say(line[0])

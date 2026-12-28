"""The few plain lines a diagram is written in, and how they are read. What they can say is told in craft/guide.md."""
import difflib
import json
import re
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).parent / "craft"
TONES = dict(green="lime", yellow="amber", gold="amber", purple="violet", gray="grey", black="ink", white="ink", neutral="ink", cyan="teal", magenta="pink")
TONE = {"lime", "amber", "red", "blue", "violet", "grey", "teal", "pink", "orange", "ink"}
BOXES = {"card", "data", "ask", "note", "stat", "code", "say", "list", "icon", "text", "node", "level", "at", "dot", "art"}
HOLDERS = {"row", "col", "grid", "zone", "layers", "versus", "steps", "cycle", "hub", "timeline", "tree", "sequence", "funnel", "pyramid", "matrix", "chart", "graph"}
FREE = {"title", "sub", "key", "yes", "no", "item", "callout", "path", "tag", "who", "fn"}
SAME = dict(box="card", database="data", db="data", decision="ask", sticky="note", bubble="say", quote="say", number="stat", group="zone", column="col", columns="row", flow="row", process="steps", loop="cycle", mindmap="hub",
            compare="versus", vs="versus", subtitle="sub", takeaway="key", bullet="item", step="card", point="dot", actor="who", leaf="node", image="art", drawing="art", label="text", stack="layers", layer="zone", person="icon", plot="graph", function="fn")
FLAGS = {"big", "dash", "plain", "row", "col", "in", "out", "fill", "bar", "line", "right", "left", "above", "below", "both", "star", "pie"}
ICONS = dict(robot="bot", person="user", people="users", computer="monitor", pc="monitor", ai="sparkles", idea="lightbulb", money="banknote", time="clock", warning="triangle-alert", alert="triangle-alert", gear="settings", email="mail",
             chat="message-circle", message="message-circle", web="globe", internet="globe", browser="app-window", document="file-text", doc="file-text", chart="chart-line", graph="chart-line", home="house", edit="pencil", microphone="mic",
             speaker="volume-2", voice="audio-lines", sound="volume-2", photo="image", picture="image", phone="smartphone", db="database", storage="database", security="shield", stop="octagon-x", question="circle-help", ok="circle-check",
             yes="circle-check", tick="check", cross="x", fire="flame", speed="gauge", fast="zap", tools="wrench", tool="wrench", mouse="mouse-pointer-click", loop="repeat", growth="trending-up", api="plug", memory="memory-stick", chip="cpu",
             gpu="cpu", shop="store", buy="shopping-cart", sell="tag", deploy="rocket", launch="rocket", world="earth", food="utensils", water="droplet", plant="sprout", eyes="eye", screen="monitor", yesno="circle-help", tree="tree-pine")


@lru_cache(None)
def stock(name):
    return json.loads((HERE / f"{name}.json").read_text("utf-8"))


@lru_cache(None)
def icon(name):
    """An icon by its Lucide name, or a logo as brand:name. Gives which of the two, and its outlines on a sheet of 24. The nearest one if there is no such name."""
    name = str(name).casefold().strip().replace("_", "-").replace(" ", "-")
    if name.startswith(("brand:", "logo:")):
        logo = stock("logos").get(re.sub(r"[^a-z0-9]", "", name.split(":", 1)[1]))
        return ("logo", [logo]) if logo else None
    all_ = stock("icons")
    name = name if name in all_ else ICONS.get(name, name)
    if name not in all_:
        parts = set(name.split("-"))
        near = sorted((k for k in all_ if parts & set(k.split("-"))), key=lambda k: (-len(parts & set(k.split("-"))), len(k))) or difflib.get_close_matches(name, all_, 1, .78)
        if not near:
            return None
        name = near[0]
    return "icon", all_[name]


def known(name):
    name = name.casefold()
    return name in stock("icons") or name in ICONS or name.startswith("brand:")


def clean_tone(t):
    t = TONES.get(t, t)
    return t if t in TONE else None


class Node:
    """One line of the script and what stands under it."""

    def __init__(self, kind, name="", title="", lines=(), icon=None, tone=None, flags=(), words=(), number=None):
        self.kind, self.id, self.title, self.lines, self.icon, self.tone, self.flags, self.words, self.number = kind, name, title, list(lines), icon, tone, set(flags), list(words), number
        self.kids, self.x, self.y, self.w, self.h, self.up, self.over, self.shade = [], 0, 0, 0, 0, True, None, None

    big = property(lambda self: "big" in self.flags)
    box = property(lambda self: (self.x, self.y, self.x + self.w, self.y + self.h))

    def all(self):
        yield self
        for k in self.kids:
            yield from k.all()


ARROW = re.compile(r"^([\w][\w.\-]*(?:\s*,\s*[\w][\w.\-]*)*)\s*(<?(?:-->|->|=>|==>|--|→|-\.->))\s*([\w][\w.\-]*(?:\s*,\s*[\w][\w.\-]*)*)\s*(?::\s*(.*))?$")


def shape(kind, v):
    """A circle, an oval, a rectangle or a line of a drawing as the outline it is: easier to get right than a path."""
    if kind == "circle" and len(v) > 2 or kind == "oval" and len(v) > 3:
        x, y, a, b = (v + v[2:3])[:4]
        return f"M{x - a} {y} a{a} {b} 0 1 0 {2 * a} 0 a{a} {b} 0 1 0 {-2 * a} 0 Z"
    if kind == "rect" and len(v) > 3:
        x, y, a, b, r = (v + [0])[:5]
        r = max(0, min(r, a / 2, b / 2))
        turn = lambda dx, dy: f"q{dx[0]} {dx[1]} {dy[0]} {dy[1]}" if r else ""
        return f"M{x + r} {y} h{a - 2 * r} {turn((r, 0), (r, r))} v{b - 2 * r} {turn((0, r), (-r, r))} h{2 * r - a} {turn((-r, 0), (-r, -r))} v{2 * r - b} {turn((0, -r), (r, -r))} Z"
    return "M" + " L".join(f"{a} {b}" for a, b in zip(v[::2], v[1::2])) if kind == "line" and len(v) > 3 else ""


def tidy(s):
    s = " ".join(re.sub(r"\*\*|__|`", "", str(s)).replace("\\n", " ").split())
    return s


def amount(text):
    """The number that is written there, or None for a date or a version. 1,234,567 and 1.234.567 are the same, and half of the world writes 3,5."""
    text = re.sub(r"[$+]", "", text).rstrip(".,")
    for a, b in ((",", r"\."), (r"\.", ",")):
        if re.fullmatch(rf"-?\d+(?:{a}\d{{3}}){{2,}}(?:{b}\d+)?", text) or re.fullmatch(rf"-?\d+{a}\d{{3}}{b}\d+", text):
            return float(re.sub(a, "", text).replace(",", "."))
    if re.fullmatch(r"-?\d+,\d+", text) and not re.search(r"[1-9]\d*,\d{3}$", text):           # 0,125 is an eighth
        return float(text.replace(",", "."))
    try:
        return float(text.replace(",", ""))
    except ValueError:
        return None


def read(script):
    """The tree, the arrows and the words around it. Forgiving: a line that makes no sense is left out."""
    top, arrows, extra = Node("col", "all"), [], dict(title="", sub="", key="", callouts=[])
    path, seen = [(-1, top)], set()
    called = {v.casefold() for raw in str(script).splitlines() for m in [ARROW.match(raw.strip())] if m for v in re.split(r"\s*,\s*", m[1] + "," + m[3])} | {m.casefold() for m in re.findall(r"(?m)^\s*callout ([\w.\-]+)", str(script))}
    for raw in str(script).replace("\t", "  ").splitlines():
        line = raw.strip()
        if not line or line.startswith(("```", "//", "#")):
            continue
        deep = len(raw) - len(raw.lstrip())
        line = re.sub(r"^[-*•] +", "", line)
        while path[-1][0] >= deep:
            path.pop()
        on = path[-1][1]
        if m := ARROW.match(line):
            label, number = tidy(m[4] or ""), None
            if n := re.match(r"(?:\(|#)?(\d{1,2})(?:\)|[.:])?(?:\s+(?=[^\d\s%])|$)(.*)$", label):
                label, number = n[2], int(n[1])
            for a in re.split(r"\s*,\s*", m[1]):
                for b in re.split(r"\s*,\s*", m[3]):
                    if on.kind == "sequence":
                        on.kids.append(Node("send", title=label, lines=[tidy(m[4] or "")], words=[a, b], number=number, flags=["dash"] if m[2] in ("-->", "<-->") else []))
                    else:
                        arrows.append(dict(a=a, b=b, text=label, said=tidy(m[4] or ""), n=number, dash=m[2].lstrip("<") in ("-->", "-.->"), fat="=" in m[2], both="<" in m[2], head=m[2] != "--"))
            continue
        head, colon, rest = line.partition(": ") if ": " in line else (line[:-1], ":", "") if line.endswith(":") else line.partition(":")     # not the colon in brand:youtube or 9:30
        if not rest and re.search(r"\b(?:brand|logo)$", head) or re.search(r"\b(?:brand|logo)$|\d$", head) and ": " not in line and not line.endswith(":"):
            head, colon, rest = line, "", ""
        words = head.split()
        kind = words[0].casefold() if words else ""
        kind = SAME.get(kind, kind)
        plain = line[len(words[0]):].lstrip(": ") if words else ""
        if kind in ("title", "sub", "key"):
            extra[kind] = tidy(plain)
            continue
        if on.kind == "chart":
            m = re.match(r"(.*)(?<=[\s:|=])([-+]?\$?\d[\d.,]*)\s*([^\d\s*]{0,6})((?:\s+[a-z*]+|\s*\*)*)\s*$", line.replace('"', ""))       # the last number is the value
            if m and (value := amount(m[2])) is not None:
                tail, unit = (m[3] + " " + m[4]).casefold().split(), m[3]
                unit = "" if clean_tone(unit.casefold()) or unit.casefold() in ("star", "big") else unit            # "400 lime" is a colour, "400 kg" is not
                on.kids.append(Node("value", title=tidy(m[1]).strip(" :|="), words=[value, unit, "$" if "$" in m[2] else ""], flags=["star"] if "*" in m[4] or "star" in tail or "big" in tail else [], tone=next((clean_tone(t) for t in tail if clean_tone(t)), None)))
            continue
        if on.kind == "art" and kind in ("circle", "oval", "rect", "line"):
            outline = shape(kind, [float(t) for t in re.findall(r"(?<![\w.])-?\d+(?:\.\d+)?", plain)])
            on.kids += [Node("path", title=outline, tone=next((clean_tone(t) for t in re.findall(r"[a-z]+", plain) if clean_tone(t)), None), flags=[f for f in re.findall(r"[a-z]+", plain) if f in FLAGS])] if outline else []
            continue
        if kind in ("yes", "no", "item"):
            on.kids.append(Node(kind, title=tidy(plain)))
            continue
        if kind == "path":
            on.kids.append(Node("path", title=rest.strip(), tone=next((clean_tone(t) for t in words[1:] if clean_tone(t)), None), flags=[f for f in words[1:] if f in FLAGS]))
            continue
        if kind == "text" and not colon:
            rest, words = plain, words[:1]
        elif kind not in BOXES | HOLDERS | FREE:
            if not colon and on is not top and on.kind in BOXES - {"node"}:         # a bare line under something with a box is one more line of its text
                on.lines.append(tidy(line))
                continue
            kind = "node" if on.kind in ("tree", "node") else "card"
            rest, words = (rest, [kind] + words) if colon and len(words) < 5 else (line, [kind])
        elif not colon and kind not in HOLDERS | {"art"} and len(words) > 1 and not known(words[1]):
            rest, words = plain, words[:1]
        parts = [tidy(p) for p in re.split(r"\s*\|\s*", rest.strip())]
        n = Node(kind, title=parts[0], lines=[p for p in parts[1:] if p and p.casefold() not in FLAGS], flags=[p.casefold() for p in parts[1:] if p.casefold() in FLAGS])
        first, others = words[1].casefold() if len(words) > 1 else "", [v.casefold() for v in words[2:]]
        named = kind == "callout" or kind in BOXES - {"at", "stat", "dot", "art"} | {"zone", "who"} and (              # a thing may be called "red" or "out"
            (first in FLAGS or clean_tone(first)) and (first in called or clean_tone(first) and any(clean_tone(v) for v in others)) or first in FLAGS - {"big", "dash", "plain"} and not (kind == "zone" and first in ("row", "col")))
        for i, t in enumerate(words[1:]):
            t = t.strip(",()[]")
            low = t.casefold()
            if named and i == 0:                                        # and the first word of a callout is always what it points at
                n.words.append(t)
                n.flags |= {low} & {"in", "both"}
            elif low in FLAGS:
                n.flags.add(low)
            elif low in ("focus", "main", "hero"):
                n.flags.add("big")
            elif clean_tone(low) and n.tone is None:
                n.tone = clean_tone(low)
            elif re.fullmatch(r"#?\d{1,2}\.?", low) and kind not in ("dot", "tag", "art", "at", "grid", "stat", "graph"):
                n.number = int(re.sub(r"\D", "", low))
            else:
                n.words.append(t)
        if kind in ("at", "stat", "dot"):                               # the other words belong to the date, the number or the place
            i = next((i for i in range(len(n.words) - 1, 0, -1) if known(n.words[i])), None)
            n.icon = n.words.pop(i) if i is not None else None
            n.words = [t.replace("_", " ") for t in n.words]           # "at Week_1" is Week 1
        elif kind not in ("callout", "tag", "art", "grid", "graph", "fn") and n.words:
            n.id = n.words[0]
            n.icon = next((v for v in n.words[1:] if v not in ("-", "none")), None)
            if n.icon is None and known(n.id) and (n.id.startswith("brand:") or kind == "icon"):
                n.icon = n.id
        if kind == "callout":
            extra["callouts"].append(n)
            continue
        if n.icon is None and kind in ("cycle", "hub", "tree") and known(n.id):
            n.icon = n.id
        base = n.id or re.sub(r"\W+", "_", n.title.casefold())[:24] or kind
        n.id, i = base, 2
        while n.id in seen:
            n.id, i = f"{base}{i}", i + 1
        seen.add(n.id)
        on.kids.append(n)
        path.append((deep, n))
    if (nums := {e["n"] for e in arrows if e["n"]}) and nums != set(range(1, len(nums) + 1)):      # "38 years later" was no step number after all
        arrows = [dict(e, text=e["said"], n=None) for e in arrows]
    for s in (n for n in top.all() if n.kind == "sequence"):
        nums = {k.number for k in s.kids if k.kind == "send" and k.number}
        for k in s.kids:
            if k.kind == "send":
                k.title, k.number, k.lines = (k.title, k.number, []) if nums == set(range(1, len(nums) + 1)) else (k.lines[0], None, [])
    for h in top.all():                                                 # "card sun: Sunlight" beside things with icons means the sun as well
        some = [k for k in h.kids if k.kind in ("card", "data", "node", "who", "zone")]
        if any(k.icon for k in some):
            for k in some:
                k.icon = k.icon or (k.id if len(k.id) > 2 and known(k.id) else None)
    while len(top.kids) == 1 and top.kids[0].kind in ("row", "col"):
        top = top.kids[0]
    return top, arrows, extra


ENTIRE = {"chart", "graph", "art", "matrix", "funnel", "pyramid", "plot", "function", "image", "drawing"}        # these say nothing until all of them is there


def so_far(text):
    """What can be drawn of a script that is still being written: whole lines only, no form that is only half there and no holder that is still empty."""
    rows = [r for r in text[:text.rfind("\n") + 1].split("\n") if r.strip()]
    deep, kind = lambda r: len(r) - len(r.lstrip()), lambda r: re.match(r"\W*(\w*)", r)[1].casefold()
    low = 99
    for i in range(len(rows) - 1, -1, -1):          # what the last line stands in, from the inside out
        if deep(rows[i]) < low:
            low = deep(rows[i])
            if kind(rows[i]) in ENTIRE:
                rows = rows[:i]
    while rows and SAME.get(kind(rows[-1]), kind(rows[-1])) in HOLDERS:
        rows.pop()
    return "\n".join(rows)

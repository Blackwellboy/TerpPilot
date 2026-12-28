"""What the teammate knows, as a short text the planner reads, and as the one line that comes with every request.

What the body sends is data: only numbers, and names made of plain letters, get into the text."""
import re

LIMIT = 1500
ITEM = dict(iron="raw_iron", iron_ore="raw_iron", coal_ore="coal", wood="log", logs="log", stone="cobblestone", table="crafting_table", pickaxe="stone_pickaxe", sword="stone_sword", sticks="stick", torches="torch",
            ingot="iron_ingot", ingots="iron_ingot", iron_ingots="iron_ingot", beef="meat", porkchop="meat", mutton="meat", chicken="meat", rabbit="meat", raw_meat="meat", steak="food", bread="food", apple="food", meal="food", cooked_meat="food", beds="bed", doors="door")
ITEM.update({f"{how}_{m}": k for how, k in (("raw", "meat"), ("cooked", "food")) for m in ("beef", "porkchop", "mutton", "chicken", "rabbit")})
WAY = dict(N="north", NE="northeast", E="east", SE="southeast", S="south", SW="southwest", W="west", NW="northwest")
WAYS = set(WAY)


def item(what):
    """The name it has in the bag."""
    w = re.sub(r"[^a-z_]", "", str(what or "").casefold().strip().replace(" ", "_"))[:30]
    w = re.sub(r"^(?:dark_)?[a-z]+_(?=(?:logs?|planks|wool|bed|door)$)", "", w)           # "oak_log": it takes any wood there is
    return ITEM.get(w, w)


def num(x, most=9999):
    try:
        return int(max(-most, min(most, float(x))))
    except (TypeError, ValueError, OverflowError):
        return 0


def name(x):
    return re.sub(r"[^a-z_ ]", "", str(x or "").casefold())[:30].strip() or "something"


def part(s, key):
    return s[key] if isinstance(s.get(key), dict) else {}


def rows(s, key):
    """The nearest first."""
    return sorted((r for r in s.get(key) or () if isinstance(r, dict)), key=lambda r: num(r.get("far")))[:40] if isinstance(s.get(key), (list, tuple)) else []


def way(r):
    return f"{num(r.get('far'))} m" + (f" {r['dir']}" if r.get("dir") in WAYS else "")


def clock(m):
    return f"{num(m) // 60 % 24:02}:{num(m) % 60:02}"


def job(s, goal=None):
    j = part(s, "job") or goal or {}
    if not j:
        return "standing still" if s.get("halted") else "none"
    what = f"{name(j.get('do'))} {name(j['what']) if j.get('what') else ''}".strip()
    return what + (f" {num(j.get('n'))}, have {num(j.get('have'))}" if j.get("do") in ("get", "craft") else "")


def text(s, said="", ago=0):
    """All of it, never over 1,500 letters. What is furthest away goes first."""
    me, him, j = part(s, "me"), part(s, "him"), part(s, "job")
    dark = f"{num(s.get('dark'))} min to dark" if s.get("dark") else "dark"
    hand = f"{name(me['hand'])} {num(me.get('left'), 100)}%" if me.get("hand") else "empty"
    fixed = [
        ("a made-up practice world, not Minecraft itself. " if s.get("world") == "pretend" else "") + f"day {num(s.get('day'))} {clock(s.get('clock'))}, {dark}, light {num(s.get('light'), 15)}",
        f"me {num(me.get('x'))} {num(me.get('y'))} {num(me.get('z'))}, hp {num(me.get('hp'), 20)}/20, food {num(me.get('food'), 20)}, air {'ok' if num(me.get('air')) > 8 else num(me.get('air'))}, hand {hand}" + ", on fire" * bool(me.get("fire")),
        f"him {way(him)}, hp {num(him.get('hp'), 20)}" + (f", last said {num(ago)} s ago: \"{' '.join(str(said).split())[:120]}\"" if said else ""),
        f"job: {job(s)}" + (f". now: {name(j.get('now'))}. {num(j.get('took'))} s on it, {num(j.get('fails'))} failures" if j else "")]
    spot = lambda r: name(r.get("name")) + (f" {num(r['n'])} at" if r.get("n") else "") + f" {way(r)}" + " sees me" * bool(r.get("sees"))
    seen = {k: rows(s, k) for k in ("blocks", "mobs", "places")}
    bag = sorted(((name(k), num(v)) for k, v in part(s, "bag").items()), key=lambda x: -x[1])[:40]
    lately = [name(x) for x in (s.get("lately") or [])[-5:]] if isinstance(s.get("lately"), list) else []
    while True:
        out = "\n".join(fixed + [f"bag: {', '.join(f'{k} {n}' for k, n in bag) or 'empty'}. {num(s.get('free'), 36)} free",
                                 *(f"{k}: " + ", ".join(map(spot, v)) for k, v in seen.items() if v),
                                 *(["lately: " + ", ".join(lately)] if lately else [])])
        far = max((v for v in seen.values() if v), key=lambda v: num(v[-1].get("far")), default=None)
        if len(out) <= LIMIT:
            return out
        (far or bag or lately).pop()


def line(s, goal=None):
    """For around(): what any request may need to know."""
    me, mobs = part(s, "me"), [r for r in rows(s, "mobs") if r.get("sees")][:2]
    return (f"Minecraft teammate{', in a made-up practice world' if s.get('world') == 'pretend' else ''}: job {job(s, goal)}, hp {num(me.get('hp'), 20)}/20, food {num(me.get('food'), 20)}"
            + "".join(f", {name(r.get('name'))} {way(r)}" for r in mobs) + ". For it: mate")[:299]

"""How well does it understand what people really say? 40 requests for each area of life, written by 20 Claude agents that had not seen the program's rules.

    python lab/everyday_test.py                 the table, and no worse than lab/everyday/score.json
    python lab/everyday_test.py show [area ...]  every request that came out wrong, or slower than it could be. "show all": those done at once as well, to read what the judge let through
    python lab/everyday_test.py keep             writes the new score down

No model is asked and nothing is done: the real session runs with stand-ins for hands, screen and planner, as in said_test.py. Each request ends as one of these:

    at once    the right kind of thing, without waiting for a model
    planner    handed to the model. Right for what needs thought, and only slower for the rest
    WRONG      something was done at once, and it was not what he meant. This is the number that must go down
    lost       nothing was done and nobody was asked

What the model then makes of a request is not measured here; lab/bench.py and lab/sentences_test.py do that. The labels are opinions of careful readers, so a rule that is made only
to please one row makes the number worth less. See docs/BENCHMARK.md."""
import collections, json, re, sys, zlib
from pathlib import Path
HERE = Path(__file__).resolve().parent / "everyday"; SCORE = HERE / "score.json"
WORDS = sys.argv[1:]; sys.argv[1:] = []

# what each family may come to, as named() writes it: the part, and what it was to do. "pc" alone would let "louder" pass for "close this window"
FAMILY = dict(
    tab="tab|far tab|go|web|open|pc close tab", page="page (?:back|forward|reload)|web", click="click|item|web|tab", search="go|web", scroll="scroll|roll|pace|web|down to", app="open|tab|go", window="move|full|unfull|close|min|pc (?:minimize|maximize)|sys (?:snap|arrange|desktop|top|layout|display|space|force_close)",
    sound="pc (?:volume|louder|quieter|mute|unmute)|sys (?:app|output)", media=r"pc (?!volume|louder|quieter|mute|unmute|close|minimize|maximize)\w+|play|item|listen|hearsay", timer="timer|habit|rung", clock="narrate|agenda", list="list", memory="remember|recall|privacy|forget", weather="weather", agenda="agenda",
    files="sys (?:find|file|tidy|put_back|shot|copy|read|record|clipboard)|chore|space|media|saved", system=r"sys (?!find|file|tidy|put_back|shot|snap|arrange)\w+|tweak|fix|program|space|meter|java|gaming|open", call="call|sys mic", read=r"listen|page(?! back| forward| reload)|narrate", draw="draw", agent="agent|work",
    mode="mode|silent|goodbye", dictate="type|mode dictate", undo="undo|sys (?:undo|put_back)|draw", routine="habit|teach|skill", game="gamefeed|gaming|react", help="hello|guide|numbers", stop="stop|rung|silent|mode hush", think="(?!)")
# A deed with an opposite, and the words in the note of the label (or, when that names no direction, in the request) that ask for it
TOWARDS = {"pc louder": r"\braises?\b|\blouder|more volume|(?:turn \w+|volume) up", "pc quieter": r"\blower|\bquieter|(?:turn \w+|volume) down", "pc mute": r"\bmutes?\b|\bmuted|silence", "pc unmute": r"\bunmute|back on", "pc pause": r"\bpaus(?:es?|ing)\b", "pc play": r"\bresume|\breplay|\bplay\b", "pc next": r"\bnext\b",
           "pc previous": r"\bprevious|song before", "pc back": r"\bback(?:wards?)?\b|\brewind|\bstart\b", "pc ahead": r"\bahead|\bforward", "scroll scrolled down": r"\bdown", "scroll scrolled up": r"\bup\b", "scroll scrolled to the bottom": r"\bend\b|\bbottom", "scroll scrolled to the top": r"\btop\b", "page back": r"\bback", "page forward": r"\bforward", "page reload": r"\breload|\brefresh",
           "pc minimize": r"\bminimi[sz]e", "pc maximize|full": r"\bmaximi[sz]e|full screen", "pc close tab|close": r"\bclos|\bshut",
           "move|sys (?:snap|arrange)": r"\bsnap|\bmoves?\b", "sys desktop": r"\bdesktop", "mode hush": r"\bquiet", "mode hold": r"\bpaus(?:es?|ing)\b|\bwait\b|\bhold\b", "mode off": r"\bends", "goodbye": r"\bgoodbye|\bends the call"}
# and the notes that ask for something else in the same family
AGAINST = {"go|open|tab": r"\bcloses?\b", "list add": r"\b(?:removes|empties|reads|asks)\b", "list (?!add)": r"\badd", "remember": r"\bdeletes|\brecalls|\basks (?!to remember)", "forget|recall": r"\b(?:stores?|to remember)\b", "timer set": r"\b(?:cancels|extends|moves|remaining)\b|\basks (?!for an alarm)",
           "mode (?:hush|hold)": r"\bends\b"}
SLIP = re.compile(r"\b(?:no wait|wait no|i mean|i meant|sorry not|no sorry|euh non)\b")          # "flights to Lisbon, no wait, Porto": that is not to be looked up as it stands
AREAS = [p for p in sorted(HERE.glob("*.json")) if p != SCORE]


def rows():
    for p in AREAS:
        for r in json.loads(p.read_text("utf-8")): yield p.stem, r


def named(did, step, split):
    """Each deed with what it was to do: "pc volume 30", "sys snap"."""
    left, out = list(step), []
    for d in did:
        x = next((x for x in left if (x.get("do") if isinstance(x, dict) else split.get(x[0], x[0])) == d), None)
        if x is not None: left.remove(x)
        out.append(f"{d} {'' if x is None else x.get('act') or '' if isinstance(x, dict) else x[1]}".strip())
    return out


def towards(r, deed):
    """Not the opposite of what he asked for."""
    note = re.split(r"\bnot\b", r.get("why", "").casefold())[0]; said = r.get("say", "").casefold(); asks = lambda text: [k for k, p in TOWARDS.items() if re.search(p, text)]
    ways = asks(note) or asks(said); mine = [k for k in TOWARDS if re.match(rf"(?:{k})\b", deed)]
    return not (mine and ways and mine[0] not in ways) and not any(re.match(rf"(?:{k})\b", deed) and re.search(p, note) for k, p in AGAINST.items())


def verdict(r, did, asked, text):
    """One of the four, from what was written down. did: see named(). text: all of it, with numbers and names."""
    if not did: return "planner" if asked else "lost"
    text, has = text.casefold(), str(r.get("has", "")).casefold(); fits = all(re.match(rf"(?:{FAMILY[r['want']]})(?!\w)", d) and towards(r, d) for d in did)
    if asked: return "planner" if fits or r["want"] == "think" else "WRONG"          # the first half is done and the model has the rest. For what needs thought nobody has written down which half that may be: it is counted as begun
    if has and not re.search(rf"(?<!\d){re.escape(has)}(?!\d)" if has.isdigit() else re.escape(has), text): return "WRONG"           # 2 is not 20
    return "at once" if fits and (r["want"] == "timer" or not SLIP.search(re.sub(r"\W+", " ", text))) else "WRONG"          # a reminder is read by himself, slip and all


def handed(say, step):
    """Was a long request only cut into its parts? Each of them then runs as a request of its own, so nothing is decided yet. Not if a word of his got lost on the way."""
    parts = next((x["steps"] for x in step if isinstance(x, dict) and (x.get("do"), x.get("act")) == ("habit", "long")), None); low = lambda x: re.findall(r"\w+", x.casefold())
    return bool(parts) and not set(low(say)) - set(low(json.dumps(parts, ensure_ascii=False))) - {"and", "then", "after", "that", "also", "please", "first", "finally"}


def clock(step):
    """When a timer rings, the way a label may say it: 16:00 is 4:00 as well."""
    return " ".join(f"{int(h) % 12 or 12}:{m}" for h, m in re.findall(r"(\d\d?):(\d\d)", str(step.get("at", ""))))


def itself():
    """Does the judge know right from wrong?"""
    ok = [verdict(dict(want=want, why=why, has=has), did, asked, text) == how for want, why, has, did, asked, text, how in (
        ("think", "", "", ["habit long"], False, "habit long", "WRONG"), ("think", "", "", ["sys theme"], True, "", "planner"),
        ("sound", "", "30", ["pc volume 30"], False, "volume 30", "at once"), ("sound", "", "30", ["pc volume 13"], False, "volume 13", "WRONG"), ("sound", "", "2", ["pc volume 20"], False, "volume 20", "WRONG"), ("think", "", "", ["pc mute"], False, "", "WRONG"), ("think", "", "", [], True, "", "planner"), ("timer", "", "", [], False, "", "lost"),
        ("tab", "close it", "", ["pc close tab"], False, "", "at once"), ("tab", "close it", "", ["open notepad"], False, "", "WRONG"), ("tab", "", "", ["pc next"], False, "", "WRONG"), ("window", "", "", ["pc louder"], False, "", "WRONG"), ("stop", "", "", ["stop"], False, "", "at once"), ("stop", "", "", [], False, "", "lost"), ("mode", "quiet mode", "", ["mode hush"], False, "", "at once"),
        ("mode", "ends the waiting", "", ["mode hold"], False, "", "WRONG"), ("sound", "Lower the volume", "", ["pc quieter"], False, "", "at once"), ("sound", "Lower the volume", "", ["pc louder"], False, "", "WRONG"), ("sound", "Mute the sound", "", ["pc unmute"], False, "", "WRONG"), ("sound", "sound back on", "", ["pc mute"], False, "", "WRONG"),
        ("sound", "", "", ["pc mute", "close x"], False, "", "WRONG"), ("call", "Mute the microphone", "", ["pc mute"], False, "", "WRONG"), ("timer", "Cancels an alarm", "", ["timer set"], False, "", "WRONG"), ("tab", "", "", ["pc mute"], True, "", "WRONG"), ("search", "", "porto", ["go x"], False, "flights to lisbon no wait to porto", "WRONG"))]
    long = [dict(do="habit", act="long", steps=["open my notes", "mute it", "write down three ideas"])]; ok += [handed("Open my notes, mute it and write down three ideas", long), not handed("Open my notes, mute it and write down three ideas for Ana", long), not handed("mute it", [dict(do="habit", act="run")])]
    bad = [f"{a}: {r}" for a, r in rows() if r.get("want") not in FAMILY or not str(r.get("say", "")).strip()]
    said = collections.Counter(re.sub(r"\W+", " ", r["say"].casefold()).strip() for _, r in rows()); bad += [f"twice: {k}" for k, n in said.items() if n > 1]
    return all(ok), bad


def main():
    fine, bad = itself(); print("PASS" if fine else "FAIL", "the judge knows right from wrong"); print("FAIL" if bad else "PASS", f"{sum(1 for _ in rows())} requests in {len(AREAS)} areas can be read", *bad[:9], sep="\n      " if bad else " ")
    if not fine or bad: return 1
    import said_test as said
    look, at = said.reflex.find, []
    def find(*a, **k):
        if (r := look(*a, **k)) and r.kind == "timer": at[:] = [json.dumps(r.value, default=str), clock(r.value)]           # said_test.py writes down only that one was set
        return r
    said.reflex.find = find; said.MOMENT["\1"] = "social", said.running          # a stop is one only while something runs
    s = said.world(follow=True); table, wrong, slow, begun, right = collections.defaultdict(collections.Counter), [], [], [], []
    for area, r in rows():
        page = r.get("page", "social"); at.clear(); did, asked, _ = said.say(s, r["say"], "\1" if r["want"] == "stop" else "\0", page if page in said.PAGES else "social")
        deeds = named(did, said.STEP, said.SPLIT); steps = " ".join([json.dumps(said.STEP, default=str, ensure_ascii=False), *deeds, *at])
        if handed(r["say"], said.STEP): deeds, asked = [d for d in deeds if d != "habit long"], True
        how = verdict(r, deeds, bool(asked), steps); table[area][how] += 1; table[area]["plain"] += r["want"] != "think"; table[area]["think"] += r["want"] == "think"; table[area]["too early"] += r["want"] == "think" and how == "WRONG"
        if how == "at once": right.append((area, r, how, steps))
        if did and asked and how == "planner": begun.append((area, r, "begun", steps))
        if how in ("WRONG", "lost"): wrong.append((area, r, how, steps))
        elif how == "planner" and r["want"] != "think": slow.append((area, r, how, ""))
    total = sum(table.values(), collections.Counter())
    print(f"\n{'':22}{'at once':>9}{'planner':>9}{'WRONG':>9}{'lost':>9}    of")
    for a, c in [*sorted(table.items()), ("all", total)]: print(f"{a:22}{c['at once']:9}{c['planner']:9}{c['WRONG']:9}{c['lost']:9}{c['plain'] + c['think']:6}")
    print(f"\nplain commands done at once: {total['at once']} of {total['plain']}, {100 * total['at once'] / max(total['plain'], 1):.1f} %.  needed thought and were acted on without any: {total['too early']} of {total['think']}.  begun at once, and the model has the rest: {len(begun)}, not judged")
    if "show" in WORDS:
        for area, r, how, steps in wrong + begun + slow + right * ("all" in WORDS):
            if not {*WORDS} - {"show", "all"} or area in WORDS: print(f"{how:8}{area:16}{r['want']:9}{r['say']}   {steps[:170]}")
    now = dict(requests=total["plain"] + total["think"], labels=zlib.crc32(json.dumps([r for _, r in rows()]).encode()), at_once=total["at once"], wrong=total["WRONG"], lost=total["lost"], wrong_rows=sorted(r["say"] for _, r, _, _ in wrong))
    if "keep" in WORDS: SCORE.write_text(json.dumps(now, indent=1, ensure_ascii=False) + "\n", "utf-8"); print("written down"); return 0
    old = json.loads(SCORE.read_text("utf-8")) if SCORE.is_file() else None
    if not old or old.get("labels") != now["labels"]: print("FAIL the requests or their labels are not those of the score: python lab/everyday_test.py keep"); return 1
    new = [x for x in now["wrong_rows"] if x not in old["wrong_rows"]]
    print("FAIL" if new else "PASS", "nothing that was right has become wrong", *new, sep="\n      " if new else " ")
    fewer = now["at_once"] < old["at_once"] - 5; print("FAIL" if fewer else "PASS", f"at once: {now['at_once']}, and {old['at_once']} when the score was written down")
    if len(now["wrong_rows"]) < len(old["wrong_rows"]): print("      better than the score. Write it down: python lab/everyday_test.py keep")
    return int(bool(new) or fewer)


if __name__ == "__main__":
    import os
    code = main(); sys.stdout.flush(); os._exit(code)

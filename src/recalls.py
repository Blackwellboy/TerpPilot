"""What it knows about one thing, what it learned from him, and forgetting either, on top of memory.py. No model, and nothing is kept here.

"What do you know about my dog?" is answered from his notes only when they are clearly about his dog. "What do you know about dogs?" is a question like any other,
also when a note has that word in it. In doubt nothing is said here, and the brain takes it. Several notes go only after a yes to a card that shows each of them.
"""
import re

import undo
import words
from pc import Trouble

THE = r"(?:my|our|his|her|their|(?:the )?user's)"           # how a note says whose: mostly in his words, now and then in a planner's
TOPIC = r"(?:about|on) (?P<t>.+)"
YOU = r"(?:you(?: have|'ve)? )"
# "Told you" and "your notes" can only be his notes. With "you know" and "you remember" he has to say whose: "the French Revolution" is no note.
TOLD = re.compile(rf"(?:do you (?:still )?(?:know|remember) )?(?:(?:what|which)(?: things| all| else)? (?:did|have) i (?:ever )?(?:tell|told) you|what i(?: have|'ve)? told you|(?:did|have) i (?:ever )?(?:tell|told) you (?:anything|something)|"
                  rf"(?:what|which) notes do you have|what do you have (?:saved|noted|written down|(?:saved )?in your (?:notes|memory))|what (?:do|does|is in) your (?:notes|memory)(?: say)?|(?:read|show|tell) me (?:all )?(?:of )?(?:the|your) notes?(?: you have)?) {TOPIC}")
KNOW = re.compile(rf"(?:what (?:all |else )?(?:do|did) you (?:still )?(?:know|remember|have)|(?:tell|show|read) me (?:what|everything|all) (?:that )?{YOU}(?:know|remember|have|noted|saved)|do you (?:still )?(?:know|remember)(?: anything| something)?|"
                  rf"what have you (?:got )?(?:noted|saved|stored|remembered)|what did i say|do you (?:still )?remember what i said) about (?P<t>.+)")
FACT = re.compile(r"(?:do you (?:still )?(?:know|remember)|did i (?:ever )?tell you|have i (?:ever )?told you|(?:can you )?remind me(?= (?:what|who|where) )) (?:(?:what|who|where(?= i )) )?(?P<t>(?:the name of )?(?:my|our) .+|i (?:live|work))")
NAME = re.compile(r"(?:what(?:'s| is)|what was) (?P<t>(?:my|our) .+(?:'s name| called)|the name of (?:my|our) .+)")
CALLED = re.compile(r"(?:my|our) (.+?)(?:'s name|'s called| is called| called)(?: is)?|the name of (?:my|our) (.+)")
# "Everything": all of them are meant. "What I said about my dog" is one saying, and which one the brain asks.
RID = r"(?:forget|delete|erase|remove|clear|wipe)"
EVERY = re.compile(rf"(?:(?:forget (?:everything|all|anything)|{RID} (?:(?:everything|all|anything) (?:that )?(?:{YOU}(?:ever )?(?:know|remember|noted|saved|learned|have (?:saved|noted))|i(?: have|'ve)? (?:ever )?told you)|what (?:{YOU}(?:know|remember|noted|saved|have (?:saved|noted)))))|"
                   rf"{RID} (?:all )?(?:of )?(?:your notes|the notes you have)|forget (?:all )?the notes) (?:about|on) (?P<t>.+?)(?: from (?:your |the )?memory)?")
OWN = re.compile(r"(?:my|our|i|the name of (?:my|our)) ")
VAGUE = re.compile(r"\b(?:this|these|those|that|here|it|he|she|they|him|them|one|ones|last|latest|next|page|tab|window|document|file|mail|message|today|yesterday|tonight|tomorrow|now|and|or|but|instead|not|no|then)\b")

FROM = r"(?: (?:from|by) (?:me|working with me|watching (?:me|how i .+)|how i .+|what i (?:do|did)))"
LEARNED = re.compile(rf"what (?:all )?(?:did you (?:learn|pick up)|have you (?:learned|learnt|picked up))(?: so far)?(?:{FROM}| from (?:all )?my corrections)(?: so far)?|what have you taught yourself|(?:tell|show) me what you(?: have|'ve)? (?:learned|learnt|picked up)(?:{FROM}| from my corrections)?|"
                     r"what (?:have|did) i (?:ever )?correct(?:ed)?(?: you (?:on|about))?(?: so far)?|(?:what|which) corrections (?:have i made|did i make|do you (?:know|remember|have))|how often (?:have|did) i correct(?:ed)? you|"
                     r"(?:tell|show|read) me (?:all )?(?:the |my |your )?(?:corrections you (?:know|remember|have|learned)|quick ways(?: you (?:know|remember|have|learned))?)|(?:what|which) (?:(?:quick ways|shortcuts) (?:have you learned|did you learn)|quick ways do you (?:know|have|remember))")
AWAY = r"(?:forget|unlearn|clear|erase|delete|reset|wipe)"
STAY = r"(?:,? (?:but|and) (?:keep|leave) (?:my|the|your) notes)?"
UNLEARN = {"all": re.compile(rf"{AWAY} (?:everything|all|what|whatever) (?:that )?{YOU}(?:learned|learnt|picked up)(?: so far)?{FROM}?{STAY}"),
           "meant": re.compile(rf"{AWAY} (?:everything|all|what|whatever) (?:that )?{YOU}(?:learned|learnt) from (?:all )?my corrections{STAY}|(?:forget|unlearn) (?:all )?(?:of )?my corrections{STAY}|{AWAY} (?:all )?(?:of )?(?:my|the) corrections you (?:know|remember|have|learned){STAY}"),
           "ways": re.compile(rf"{AWAY} (?:all )?(?:of )?(?:the|your) (?:quick ways(?: {YOU}(?:learned|know|remember))?|(?:ways|shortcuts) {YOU}(?:learned|learnt)(?: to do things)?){STAY}")}


TENS = "|".join(k for k, v in words.DIGITS.items() if len(v) == 2 and v[1] == "0" and v != "10")
ONES = "|".join(k for k, v in words.DIGITS.items() if len(v) == 1 and v != "0")
NUM_PAIR = re.compile(rf"(?<!\d )(?<!\d)\b({TENS})[\s-]+({ONES})\b(?! ?\d)")
NUM_WORD = re.compile(r"(?<!\d )(?<!\d)\b(" + "|".join(words.DIGITS) + r")\b(?! ?\d)")


def same(word):
    """A word of his the way about() has it, or nothing if it says nothing."""
    return next(iter(words.about(word)), "")


def digits(text):
    """Number words as digits, keeping dots so version 2.0 stays apart from 2.0.1."""
    text = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", text.casefold().replace("’", "'"))
    text = NUM_PAIR.sub(lambda m: str(int(words.DIGITS[m[1]]) + int(words.DIGITS[m[2]])), text)
    return NUM_WORD.sub(lambda m: words.DIGITS[m[1]], text)


def tags(text):
    """Single letters paired with their subject, even when about() drops them."""
    raw = [w.removesuffix("'s") for w in words.clean(text)]
    out = []
    for i, w in enumerate(raw):
        if len(w) != 1 or not w.isalpha():
            continue
        if i and (same(raw[i - 1]) or raw[i - 1] == "in" and w not in ("a", "i")):
            out.append((raw[i - 1], w))
        elif i and raw[i - 1] in ("my", "our") and i + 1 < len(raw) and same(raw[i + 1]):
            out.append((w, raw[i + 1]))
    return out


def label_rules(topic, raw):
    """Bind the letter to the same subject, not a later 'plan a trip' in a note about plan B."""
    out = []
    for a, b in tags(topic):
        rule = re.compile(rf"\b{re.escape(a)}[\s_-]+([\w+#-]+)")
        # plain() drops signs and expands C++ into words. Keep the actual
        # spelling of a signed label from this utterance when available.
        hit = rule.search(raw.casefold())
        if hit and re.fullmatch(rf"{re.escape(b)}(?:[+#]+|-\d+)", hit[1]):
            b = hit[1]
        out.append((rule, b))
    return out


def matches_labels(rules, note):
    return all((hit := rule.search(note)) and hit[1] == label for rule, label in rules)


def labelled(topic, note, raw=""):
    """Do the letter and the number of what he named stand in this note as well?"""
    n, t = digits(OWN.sub("", topic)), note.casefold().replace("’", "'")
    return matches_labels(label_rules(topic, raw), t) and (not re.search(r"\d", n) or words.same_numbers(n, digits(t)))


def mine(topic):
    """"Me and my dog" is about the dog. Gives what is left, and whether he said that it is his."""
    bare = re.sub(r"^(?:me|myself) and |,? and (?:me|myself)$", "", topic)
    return bare, bare != topic or bool(OWN.match(bare))


def clear(m, topic, his, raw=""):
    """The notes that are about this and nothing else, oldest first. His: "my dog", so a note that only has the word is not enough: "I like hot dogs"."""
    from memory import FACT as SAYS, topic as called            # here, because it needs this file
    notes, asked = m.notes.all(), CALLED.fullmatch(topic)
    possible = lambda w, t: w in t or w.isdigit() or "++" in t and w in words.pluses(t) or w.endswith("y") and w[:-1] + "ie" in t
    if asked:
        sub = asked[1] or asked[2]
        who, sub_tags, num_sub = {same(x) for x in sub.split()} - {""}, tags(sub), digits(sub)
        has_num = bool(re.search(r"\d", num_sub))
        notes = [n for n in notes if all(possible(w, n.casefold()) for w in who)]          # most are about something else, and topic() is slow
        named = lambda n: (c := called(n)) and c[0] == 0 and {same(x) for x in c[1].split()} - {""} == who and tags(c[1]) == sub_tags and (not has_num or words.same_numbers(num_sub, digits(c[1])))
        rules = label_rules(sub, raw)
        return [n for n in notes if who and matches_labels(rules, n.casefold()) and named(n)]
    if topic in ("my name", "our name"):
        return [n for n in notes if called(n) and called(n)[0] == 1 and re.search(r"\b(?i:name is|call me|called) [A-Z][\w'-]*(?:[ .]{1,2}[A-Z][\w'-]*)*\.?$", n)]
    if m_ := re.fullmatch(r"(?:where )?(?:i (live|work)|my (work|job))", topic):
        # "I work for Harbor" names an employer. "I live for jazz" is not a residence.
        live = m_[1] == "live"
        phrase = r"lives? (?:in|at|on|with|near)" if live else r"works? (?:in|at|for|as|on|from|with|near)"
        does = re.compile(rf"(?:i|we|(?:the )?user|he|she) (?:(?:now|also|still|mostly|usually|currently) )?{phrase}\b" + ("" if live else rf"|{THE} (?:work|job)\b"), re.I)
        return [n for n in notes if does.match(n.replace("’", "'"))]
    want, order = words.about(topic), [x for x in map(same, topic.split()) if x]
    if not want or not order:
        return []
    marked, num_topic = label_rules(topic, raw), digits(OWN.sub("", topic))
    has_num = bool(re.search(r"\d", num_topic))
    fits = lambda n, t: want <= words.about(n) and matches_labels(marked, t) and (not has_num or words.same_numbers(num_topic, digits(t)))
    low = [(n, n.casefold().replace("’", "'")) for n in notes]
    low = [(n, t) for n, t in low if all(possible(w, t) for w in want)]          # most notes are about something else, and that is seen quickly
    head = next((x for x in order if not x.isdigit()), order[0])
    if not his:
        no = re.compile(rf"\b(?:\w+n't|not|never) {re.escape(head)}")          # "my mouse doesn't work" says nothing about work
        return [n for n, t in low if fits(n, t) and not no.search(t)]
    thing = re.sub("y$", "(?:y|ie)", re.escape(head)) + r"(?:'s|s'|s|es)?"
    whose = re.compile(rf"\b{THE} (?:([\w-]+) )?{thing}(?![\w'])|^the {thing}(?![\w'])|\b(?:i|we|i've|user|he|she) (?:have|has|had|got|own|owns|drive|drives) (?:got )?(?:an? |two |three )?(?:([\w-]+) )?{thing}(?![\w'])")
    sure = [n for n, t in low if fits(n, t) and any(not SAYS.search(x[1] or "") for x in whose.finditer(t))]
    if len(want) + len(marked) > 1:
        return sure
    names = {w for n in sure if (c := called(n)) and c[0] == 0 and want == words.about(c[1]) and not tags(c[1]) and (w := re.sub(r"^.*?(?:name is|called|named) ", "", n, flags=re.I).strip(" .").casefold()) and len(w.split()) < 4}
    # "Rex is allergic to chicken" is about the dog as well, once a note says that this is his name. But not "My boss is called Rex"
    more = [n for n in notes if n not in sure and any(re.match(rf"{re.escape(w)}(?:'s| (?:is|was|has|had|can|can't|likes|loves|hates|needs|wants|prefers|eats|goes|lives|works|plays|never|always|doesn't|isn't))\b", n.casefold().replace("’", "'")) for w in names)]
    return [n for n in notes if n in sure or n in more]


def quick(m, text, raw=""):
    """The step for his words, or nothing. "more": such a sentence may go on, so the ears wait for it."""
    if LEARNED.fullmatch(text):
        return dict(do="recall", look="learned", more=True)
    if kind := next((k for k in ("meant", "ways", "all") if UNLEARN[k].fullmatch(text)), None):
        return dict(do="forget", look="learned", what=kind, note=text, more=True)
    ask = TOLD.fullmatch(text) or KNOW.fullmatch(text) or FACT.fullmatch(text) or NAME.fullmatch(text)
    drop = None if ask else EVERY.fullmatch(text)
    if not ask and not drop:
        return None
    topic, his = mine((ask or drop)["t"])
    if topic in ("me", "myself"):               # "read me your notes about me" is all of them. To forget all of them has a rule of its own
        return dict(do="recall") if ask else None
    if topic == "us" or VAGUE.search(topic) or len(topic.split()) > 6 or words.has_order(topic) or not his and (topic.startswith("the ") if drop else ask.re is not TOLD):
        return None
    hits = clear(m, topic, bool(OWN.match(topic)), raw)
    if not hits or CALLED.fullmatch(topic) and len(hits) > 1:         # two names for one dog: the brain sorts it out
        return None
    return dict(do="forget" if drop else "recall", look="topic", note=topic, notes=hits, more=True)


def serve(m, step):
    return {"recall": tell, "forget": drop}[step["do"]](m, step)


def told(step):
    """What stands on the bar for it, once it is over."""
    return step.get("shown") or ("What I learned from you" if step.get("look") == "learned" else "What I know about that")


def many(n, thing, some=None):
    return f"{n} {thing if n == 1 else some or thing + 's'}"


def tell(m, step):
    from memory import turned
    if step["look"] == "topic":
        notes = [n for n in m.notes.all() if n in (step.get("notes") or ())]
        if not notes:
            raise Trouble("there is no such note")
        return " ".join(map(turned, notes[-6:])) + (f" And {many(len(notes) - 6, 'more thing')}. All of it is in the panel, under Memory." if len(notes) > 6 else "")
    with m.lock:
        meant, ways = list(m.meant), sorted(m.ways.values(), key=lambda x: -x["last"])
    if not meant and not ways:
        return "Nothing yet. I learn when you correct me, and when something you asked for worked."
    out = []
    if meant:
        out.append(f"You corrected me {'once' if len(meant) == 1 else 'twice' if len(meant) == 2 else f'{len(meant)} times'}{'' if len(meant) < 4 else ', lately'}: " + "; ".join(f"after \"{x['said'][:80].rstrip('.!? ')}\" you said \"{x['then'][:80].rstrip('.!? ')}\"" for x in meant[-3:]) + ".")
    if ways:
        out.append(f"I know {many(len(ways), 'quick way')}{', such as for' if len(ways) > 3 else ' for'} " + both([f"\"{x['said'][:60].rstrip('.!? ')}\"" for x in ways[:3]]) + ".")
    return " ".join(out) + (" All of it is in the panel, under Memory." if len(meant) > 3 or len(ways) > 3 else "")


def both(things):
    return things[0] if len(things) == 1 else ", ".join(things[:-1]) + " and " + things[-1]


def drop(m, step):
    """Nothing goes before he said yes to a card with all of it on it. The brain may write such a step as well, so his own words are looked at once more."""
    said = m.host.order or ""                   # not what he said before: "forget it, never mind" a minute ago is no such order
    if not re.search(rf"(?i)\b{AWAY}\b|\bremove\b", said):
        raise Trouble("he did not ask for that, so it stays")
    return unlearn(m, step) if step["look"] == "learned" else several(m, step)


def several(m, step):
    from memory import turned
    notes = [n for n in m.notes.all(True) if n in (step.get("notes") or ())]
    if not notes:
        raise Trouble("there is no such note")
    about = turned(str(step.get("note") or "that"))[:80].rstrip(".")
    about = about[:1].lower() + about[1:]
    if not m.host.approve(f"Forget this note about {about}" if len(notes) == 1 else f"Forget these {len(notes)} notes about {about}", many=notes):
        step["shown"] = "Kept what I know about that"
        return "Okay, I kept " + ("it." if len(notes) == 1 else "them.")
    here = m.notes.all(True)
    gone = [n for n in notes if n in here]              # he may have changed one in the panel while the card was up
    if not gone:
        step["shown"] = "Nothing of that is left to forget"
        return "There is nothing of that left to forget."
    m.change(step, [], gone)
    m.host.know("They want this forgotten, so do not use it any more: " + "; ".join(gone)[:1500])
    step["shown"] = "Forgot: " + "; ".join(gone)
    return f"Forgot {many(len(gone), 'note')} about {about}."


def unlearn(m, step):
    what = step.get("what") if step.get("what") in UNLEARN else "all"
    with m.lock:
        meant, ways = (list(m.meant) if what != "ways" else []), (dict(m.ways) if what != "meant" else {})
    names = both([x for x in (meant and many(len(meant), "correction"), ways and many(len(ways), "quick way")) if x] or ["nothing"])
    if not meant and not ways and m.unread:
        step["shown"] = "Nothing forgotten"
        return f"I could not read {m.path.name} when I started, so I cannot forget what is in it. Close the program that holds it, start me again and say it once more."
    if not meant and not ways and m.stuck:      # said again, because another program held the file
        with m.lock:
            m.save()
        m.writing.join(5)
        gone = not (m.stuck or m.writing.is_alive())
        step["shown"] = "Forgot what I learned" if gone else "Not deleted yet"
        return f"Now it is gone from {m.path.name} as well." if gone else f"{m.path.name} is still held by another program, so it still stands in there. Say it again in a moment."
    if not meant and not ways:
        step["shown"] = "Nothing of that to forget"
        return "There is nothing of that to forget. What you told me to remember is still there." if m.notes.all() else "There is nothing of that to forget."
    if not m.host.approve("Forget what I learned from you", ". ".join([f"Corrections: {len(meant)}"] * bool(meant) + [f"Quick ways: {len(ways)}"] * bool(ways) + ["What you told me to remember stays"])):
        step["shown"] = "Kept what I learned"
        return "Okay, I kept it."
    with m.lock:
        m.meant, m.ways, m.last = [x for x in m.meant if x not in meant], {k: x for k, x in m.ways.items() if k not in ways}, None
        m.save()

    def back():
        with m.lock:
            new = {x["said"] for x in m.meant}
            m.meant, m.ways = [x for x in meant if x["said"] not in new] + m.meant, {**ways, **m.ways}
            m.save()
    undo.note(m.host, "note", f"I know {names} again.", back)
    m.writing.join(5)
    step["shown"] = f"Forgot {names}"
    return f"Forgot {names}. Your notes are still there." + (f" But {m.path.name} is held by another program, so it still stands in there. Say it again in a moment." if m.stuck or m.writing.is_alive() else "")


def clicked(m, d):
    """"Forget all of this" in the panel, after its second click. It names each thing he saw, so nothing goes that came in meanwhile."""
    what, ids = d.get("what"), {x for x in d.get("ids") or () if isinstance(x, str)}
    if what == "notes":
        had = m.notes.all(True)
        if gone := [n for n in had if n in ids]:
            m.notes.save([n for n in had if n not in ids], expected=had)
            m.host.know("They want this forgotten, so do not use it any more: " + "; ".join(gone)[:1500])
    elif what in ("meant", "ways"):
        m.meant, m.ways = [x for x in m.meant if what != "meant" or x["said"] not in ids], {k: x for k, x in m.ways.items() if what != "ways" or k not in ids}
        m.save()

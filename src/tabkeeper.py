"""Browser tabs by voice, without a model: how many there are and which, and closing many at once: a site's, the others, those to one side, the doubles.

What will be closed stands on the card by name and waits for one yes. After it only those very tabs go: each is looked up again right before,
and one that shows something else by then, is pinned or is in a call stays. A page that asks whether to leave it stays open as well, and he hears which one.
"""
import contextlib
import re
import time
from collections import namedtuple

import gaming
import page as pages
import pc
import pilot
import privacy
import reflex
import sent
import undo
import words
from page import comtypes                   # through there, because it first says how this program uses threads
from pc import Trouble
from pilot import Unsure

undo.QUIET["tabs"] = None                   # what can go back is noted here, tab by tab

# ---- his words ----------------------------------------------------------------
NEW = re.compile(r"(?:(?:(?:can|could|would) you )?(?:please,? )?open (?:up )?(?:a )?(?:new|fresh|blank)|new) "
                 r"(?:(?:google )?chrome tab|tab(?: in (?:google )?chrome)?)(?:,? please)?[.!?]*")


def new_tab(said):
    """Keep the browser he named. plain() takes off 'in Chrome', and the quotes round a title."""
    text = " ".join(said.casefold().split())
    if NEW.fullmatch(text):
        return "chrome.exe" if "chrome" in text else ""


SHUT = r"(?:close|shut|kill|get rid of)(?: out)?(?: of)?"
ALLOF = r"(?:(?:all|both|every|any|each)(?: single)?(?: of)? )?(?:(?:the|my|these|those) )?"
EXCEPT = r" (?:except(?: for)?|but(?: not)?|besides|apart from|other than|excluding) (?P<but>.+)"
LEFT_OUT = rf"(?:{EXCEPT})?"
KIND = r"(?:(?:open|browser|chrome|edge) )?"
OTHERS = re.compile(rf"{SHUT} (?:(?:all|any|every)(?: of)? )?(?:(?:the|my|those) )?(?:other|rest of (?:the|my)) (?:(?P<one>{KIND}tab)|{KIND}tabs){LEFT_OUT}")
ONLY = re.compile(r"(?:only|just) (?:keep|leave) this(?: one)? tab(?: open)?|(?:keep|leave) (?:only|just) this(?: one)? tab(?: open)?")
BUT = re.compile(rf"{SHUT} (?P<what>all(?: of)?(?: (?:the|my))? {KIND}tabs|(?:the|my) {KIND}tabs|every(?: single)? {KIND}tab|{KIND}tabs|everything|all)(?:{EXCEPT}| (?:that|which) (?:isn't|is not|aren't|are not) (?P<not>.+))")
SIDE = re.compile(rf"{SHUT} (?:everything|{ALLOF}(?:other )?{KIND}tabs?)(?: (?:that|which) are)? (?:(?:to|on) (?:the |its |my )?(?P<a>right|left)(?: side)?|(?P<b>right|left|below|above|under|after|before))(?P<of>(?: of)? (?:this|the current|my)(?: one| {KIND}tab)(?: here)?)?")
TWICE = re.compile(rf"{SHUT} {ALLOF}(?:duplicate|duplicated|double|doubled|repeated|identical) {KIND}tabs?|{SHUT} {ALLOF}{KIND}tabs? (?:(?:that|which) (?:are|is) )?(?:duplicates|duplicated|doubled|(?:open )?(?:twice|more than once)|(?:i have|i've got) (?:open )?twice)|"
                   r"(?:de ?dupe|deduplicate) (?:the |my |all my )?(?:open )?tabs")
NAMED = re.compile(rf"{SHUT} (?P<all>(?:(?:all|both|every|any|each)(?: single)?(?: of)? )?)(?:(?:the|my|these|those) )?(?P<name>.+?) (?P<tab>tabs?){LEFT_OUT}")
ABOUT = re.compile(rf"{SHUT} {ALLOF}{KIND}tabs (?:from|with|about) (?P<name>.+?){LEFT_OUT}")
HAVE = r"(?: (?:do (?:i|we)(?: \w+ly)? have|have (?:i|we) got|i have|i've got|are there|there are|are(?: \w+ly)?(?= (?:open|up|running))))"
MANY = re.compile(rf"(?:tell me )?how many (?:(?P<name>.+?) )??{KIND}tabs{HAVE}(?: still| currently)?(?: open(?:ed)?| up| running)?|count (?:all )?(?:the|my) {KIND}tabs")
WHICH = re.compile(rf"(?:tell me |list |read me |read out )?(?:what|which) (?:(?P<name>.+?) )??{KIND}tabs{HAVE}(?: still| currently)? (?:open(?:ed)?|up|running)|what are (?:all )?(?:the|my) open tabs|(?:list|name|read(?: me| out)?) (?:all )?(?:of )?(?:the|my) {KIND}tabs(?: (?:that are|i have) open)?")
CLOSED = r"(?: (?:that )?(?:i|you|we)(?: (?:just|accidentally|had|last))* (?:closed|shut)(?: (?:just now|last|by accident|by mistake|accidentally))?)"
AGAIN = re.compile(rf"(?:re ?open|restore|bring back|get back|unclose)(?: (?:the|that|my))?(?: (?:last|recently|previously))?(?: closed)? tab{CLOSED}?|open (?:the|that|my)(?: last)?(?: closed)? tab{CLOSED}? again|"
                   rf"open (?:the|that|my) (?:last|recently|just) closed tab|open (?:the|that) tab{CLOSED}|(?:bring|get) (?:the|that|my)(?: last)?(?: closed)? tab{CLOSED}? back|i (?:didn't|did not) mean to close (?:that|the) tab")
BATCH = re.compile(rf"(?:re ?open|restore|bring back|get back) (?:all )?(?:(?:the|those|my) )?(?:closed )?tabs{CLOSED}?|open (?:all )?(?:the|those) tabs{CLOSED}? again|(?:bring|get) (?:all )?(?:the|those|my) tabs back")
WIDE = re.compile(r" (?:in|across|from|on|of) (?:all|every|each)(?: of)?(?: (?:my|the))?(?: open)?(?: (?:browser|chrome|edge))? windows?$")
HERE = re.compile(r" (?:in|of|from) (?:this|the current|the|my) (?:browser(?: window)?|chrome window|edge window|window)$")
ONPAGE = re.compile(r"\bon (?:this|that|the) (?:page|site|website|screen)\b")        # reflex.plain leaves that out, and guitar tabs on a site are no tabs of the browser
THIS = re.compile(r"(?:this|the current|that)(?: one| tab)?|(?:the )?(?:one|tab) (?:i'm|i am) (?:on|in|at)")
# Which ones that is, a title does not say. The planner can tell, or ask him
VAGUE = set("first last old older oldest new newer newest recent next previous unused useless unneeded inactive active idle extra unnecessary necessary needed important unimportant other others rest same current open closed one two three four five six seven eight nine ten few some "
            "loading loud noisy playing music muted silent pinned grouped group sleeping frozen private incognito background random stupid annoying boring dumb damn fucking shopping work news social media school study research video videos game games gaming ad ads spam "
            "right left top bottom middle this that these those it them everything anything all both every any each side sides behind visible hidden more most less wrong bad good big heavy slow broken dead empty blank tab tabs window windows browser chrome edge page pages site sites website websites "
            "excel notepad terminal explorer i you we he she they don't doesn't not never no isn't aren't except but besides without or if when until after before than unless instead using use need want were was have had from with about to of in".split())
EMPTY = re.compile(r"(?i)new (?:private |inprivate |incognito )?tab|new incognito tab|about:blank|neuer tab|nouvel onglet|nueva pesta\u00f1a|nuova scheda|nova guia|nieuw tabblad|nowa karta")
DOES = re.compile(r"(?:go|open|close|click|play|search|scroll|switch|show|tell|read|find|write|send|start|stop|pause|refresh|reload|mute|make|put|take|give|check|look|see|keep|save|leave|bookmark|move)\b")

APPS = dict(chrome="chrome.exe", edge="msedge.exe")


def browsers(text):
    return {APPS[x] for x in re.findall(r"\b(?:chrome|edge)\b", text.casefold())}

# ---- what a tab says ------------------------------------------------------------
CALL = re.compile(r"(?i) [-\u2013] (?:camera|microphone|camera and microphone|screen|tab|desktop|window)[\w ]* (?:recording|sharing|shared)\b|^Meet [-\u2013] \S")
PINNED = re.compile(r" [-\u2013] Pinned\b")
ENDS = re.compile(r"\s+[-\u2013\u2014|\u00b7\u2022:/]\s+|:\s+|\s*\|\s*")
MAILS = re.compile(r"(?i)(?:g|hot|proton ?|yahoo ?|zoho ?|fast|icloud ?|web)?mail|(?:microsoft )?outlook(?: web app)?|e-?mail|inbox(?: \([\d.,+]+\))?")
SECRET = "(private)"
Plan = namedtuple("Plan", "close stay private sure")        # stay: (tab, why). sure: is it plain from their names that these are meant

LEAVE = re.compile(r"(?i)\bleave (?:this )?(?:site|page|app)\b|changes (?:that )?(?:you(?:'ve| have)? made )?(?:may|might) not be saved|website verlassen|seite verlassen|nicht gespeichert|quitter (?:le|ce) site|enregistr\u00e9es|salir del sitio|abandonar|guard(?:en|ado)|uscire dal sito|salvate|sair do site|salvas|site verlaten|opgeslagen")
STAY = re.compile(r"(?i)cancel|stay(?: on (?:this )?page)?|abbrechen|annuler|cancelar|annulla|annuleren|anuluj")
ASKING = "it asks first, because changes may not be saved"
LOOK = 20                                   # seconds for looking into tabs that have the same title


def names_in(text, stay=False):
    """"My mail and this one": ["mail", "this"]. Nothing when one of them is no name, but more of a sentence. stay: these are the ones to keep, so a "not" changes nothing."""
    out = []
    if not stay and re.search(r"\b(?:not|non|never)\b", text):       # "the Reddit and not the YouTube tabs"
        return None
    for part in re.split(r" and | or | nor ", " " + text + " "):
        part = re.sub(r"^(?:(?:for|the|my|all|both|of|any|and|also|not) )+", "", part.strip() + " ").strip()
        if THIS.fullmatch(part) or part in ("one i'm on", "current one", "current tab", "current"):
            out.append("this")
            continue
        part = re.sub(r"(?:'s)?(?: (?:tabs?|page|site|website|one|ones))?$", "", part)
        known = part in reflex.SITES or part in reflex.HOMES or part in reflex.PLACES
        if not part or part.split()[-1] in reflex.UNFINISHED or len(part.split()) > 4 or not known and (DOES.match(part) or set(part.split()) & VAGUE or set(part.split()) <= reflex.SMALL):
            return None
        out.append(part)
    return list(dict.fromkeys(out))


def asked(text):
    """The step for his words, or nothing. text: as reflex.plain gives it."""
    if "tab" not in text and "this one" not in text or len(text) > 110:
        return None
    said, wide = WIDE.sub("", text), False
    if said != text:
        wide = dict(where="all")
    said, wide = HERE.sub("", said), wide or {}
    if m := MANY.fullmatch(said) or WHICH.fullmatch(said):
        names = names_in(m["name"]) if m["name"] else []
        return None if names is None or "this" in names else dict(do="tabs", act="count" if m.re is MANY else "list", **(dict(which=names) if names else {}), **wide)
    if AGAIN.fullmatch(said):
        return dict(do="tabs", act="open again", more=True)
    if BATCH.fullmatch(said):
        return dict(do="tabs", act="open again", all=True, more=True)
    # more: "close the YouTube tabs" may go on with "except this one", so his usual pause is waited for
    shut = lambda which, but=(), **more: dict(do="tabs", act="close", which=which, **(dict(but=list(but)) if but else {}), **more, more=True)
    if ONLY.fullmatch(said):
        return shut("others")
    if TWICE.fullmatch(said):
        return shut("duplicates")               # in every window he has: only within each, so it is not offered
    if m := SIDE.fullmatch(said):
        way = m["a"] or m["b"]
        one = re.search(r" tab\b", re.split(r" (?:to|on|right|left|below|above|under|after|before)\b", m[0])[0]) and not re.search(r"\b(?:all|any|every|each|both)\b", m[0])       # "close the tab on the right" with three there: which one?
        return None if wide or m["b"] and not m["of"] else shut("left" if way in ("left", "above", "before") else "right", **(dict(one=True) if one else {}))
    m = OTHERS.fullmatch(said) or BUT.fullmatch(said)
    if m:
        rest = m["but"] or m.re is BUT and m["not"]
        but = names_in(rest, True) if rest else []
        if but is None or wide:
            return None
        if m.re is OTHERS:
            return shut("others", but, **(dict(one=True) if m["one"] and not re.search(r"\b(?:all|any|every)\b", m[0]) else {}))
        if "tab" not in m["what"] and "this" not in but:        # "close everything except Discord" is about windows
            return None
        return shut("all but", but, **({} if "tab" in m["what"] else dict(ask=True)))
    m = NAMED.fullmatch(said) or ABOUT.fullmatch(said)
    if m:
        if m.re is NAMED and m["tab"] == "tab" and not m["all"]:
            return None                         # one tab by its name: reflex.py
        if m.re is NAMED and m["name"] in ("empty", "blank"):
            return None if wide or m["but"] else shut("empty")
        which, but = names_in(m["name"]), names_in(m["but"], True) if m["but"] else []
        return shut(which, but, **wide) if which and but is not None and "this" not in which else None
    return None


# ---- which tabs ---------------------------------------------------------------
def title(tab):
    return reflex.bare(words.shown(tab["label"]))


def short(tab, most=60):
    return undo.short(title(tab), most) or "a tab without a name"


def why_kept(tab, named):
    """Why this one is not closed with the others, or nothing. named: he said whose tabs, so sound is no reason."""
    raw = tab["raw"]
    if CALL.search(raw):
        return "a call or a recording is going on"
    if PINNED.search(raw):
        return "pinned"
    return "it plays sound" if tab["loud"] and not named else ""


def fits(name, label):
    """Is this a tab of that site? 2: its title says so in the place where sites put their name. 1: the words are only somewhere in it."""
    want = " ".join(x for x in words.clean(name) if x not in ("the", "my", "a"))
    if not want:
        return 0
    plain, ends = " ".join(label.split()), [x for x in ENDS.split(reflex.bare(" ".join(label.split()))) if x]
    if want in ("mail", "mails", "email", "emails", "e mail", "e mails", "inbox"):
        return 2 if any(MAILS.fullmatch(x.strip()) for x in ends[:1] + ends[-1:]) else 1 if re.search(r"(?i)\b(?:e-?)?mails?\b|\binbox\b", plain) else 0
    bare, joined = reflex.bare(plain), want.replace(" ", "")
    if " " not in bare and "." in bare:         # still loading: its address stands there
        return 2 if joined in re.sub(r"^\w+://|[/?#].*", "", bare).casefold().split(".")[:-1] else 0
    site = lambda x: "".join(words.clean(re.sub(r"\.(?:co\.|com\.)?[a-z]{2,4}$", "", x.strip().casefold())))
    if joined in map(site, ends[-1:]):
        return 2
    if joined in map(site, ends[:1] + ends[1:][-2:]):       # "YouTube - Wikipedia" is Wikipedia's
        return 1 if any(ends[-1].casefold() == x for x in (*reflex.SITES, *reflex.HOMES)) else 2
    rule = reflex.SITES.get(want, "")
    if rule and (hit := re.search(rule, bare)):
        # a rule for the end of a title knows it, if a part of the title begins there: not "Why I left YouTube". Others find the word anywhere
        return 2 if re.search(r": r/\S+$", bare) and hit[0].lstrip().startswith(": ") or rule.endswith("$") and (hit[0].startswith("/") or bare[hit.start():] == ends[-1]) else 1
    if len(want) < 3:                           # "x" is in many a title
        return 0
    same = lambda a, b: a == b or min(len(a), len(b)) > 3 and a.rstrip("s") == b.rstrip("s")
    has = words.clean(bare)
    return 1 if all(any(same(x, y) for y in has) for x in want.split()) else 0


def certain(name, label):
    """Does the title leave no doubt? A site's name stands last, or first as an address. "YouTube: a history | The Paper" only begins with it."""
    bare = reflex.bare(" ".join(label.split()))
    ends = [x for x in ENDS.split(bare) if x]
    if fits(name, label) < 2:
        return False
    return len(ends) < 2 or fits(name, ends[-1]) == 2 or bool(re.search(r"\w\.[a-z]{2,4}$", ends[0].casefold())) and fits(name, ends[0]) == 2 or \
        bool((rule := reflex.SITES.get(" ".join(words.clean(name)))) and (hit := re.search(rule, bare)) and (hit[0].lstrip().startswith(": ") or hit.end() == len(bare)))


def in_order(tabs):
    """From left to right as he sees them, or from the top down where they stand in a column. Windows lists them in the order they were made after one was moved."""
    if len(tabs) < 2 or any(t["at"][2] <= t["at"][0] for t in tabs):
        return list(tabs)                       # some do not say where they are
    column = len({t["at"][0] for t in tabs}) < len({t["at"][1] for t in tabs})
    return sorted(tabs, key=lambda t: t["at"][1] if column else t["at"][0])


def named_in(tabs, names, loose=False):
    """(the tabs of these names, whether each is sure, the names that no tab has). loose: for what stays, every tab that may be meant counts."""
    hits, sure, none = [], True, []
    for name in names:
        marks = [(fits(name, t["label"]), t) for t in tabs if t["label"] != SECRET]
        most = max((n for n, _ in marks), default=0)
        if not most:
            none.append(name)
        sure = sure and most == 2 and all(certain(name, t["label"]) for n, t in marks if n == most)
        hits += [t for n, t in marks if n and (loose or n == most) and t not in hits]
    return hits, sure, none


def plan(tabs, which, but=()):
    """What goes and what stays. which: "others", "right", "left", "all but", "empty", a list of names, or of the numbers of tabs."""
    tabs = in_order(tabs)
    here = next((n for n, t in enumerate(tabs) if t["selected"]), None)
    if here is None and (which in ("others", "right", "left") or "this" in but):
        raise Trouble("I cannot tell which tab is showing")
    kept, _, none = named_in(tabs, [x for x in but if x != "this"], True)
    if none:
        raise Trouble(f"No open tab here is called {none[0]}, so I closed nothing")
    kept, sure, named, stay = [t["id"] for t in kept], True, isinstance(which, (list, tuple)), []
    if "this" in but or which == "others":
        kept.append(tabs[here]["id"])
    if named and all(isinstance(x, int) for x in which):
        meant = [t for t in tabs if t["id"] in which]
        if len(meant) < len(set(which)):
            raise Trouble("some of these tabs are not there any more; look first")
    elif named:
        meant, sure, none = named_in(tabs, which)
        if none:
            raise Unsure(f"no open tab here is called {none[0]}")
        stay = [(t, "only mentions it") for t in tabs if t not in meant and t["id"] not in kept and t["label"] != SECRET and any(fits(x, t["label"]) for x in which)]
    else:
        meant = dict(right=tabs[(here or 0) + 1:], left=tabs[:here or 0], empty=[t for t in tabs if EMPTY.fullmatch(title(t))]).get(which, tabs)
    meant = [t for t in meant if t["id"] not in kept]
    private = [t for t in meant if t["label"] == SECRET]          # these are his alone: neither named nor pressed
    close = [t for t in meant if t not in private]
    stay = [(t, why) for t in close if (why := why_kept(t, named))] + stay
    close = [t for t in close if not why_kept(t, named)]
    if close and len(close) == len(tabs):       # with its last tab the window would go as well
        last = tabs[here] if here is not None else tabs[-1]
        close.remove(last)
        stay.append((last, "without it the window would close"))
    return Plan(close, stay, len(private), sure)


def twins(tabs):
    """Groups of tabs with the very same title. That alone proves nothing: three new documents are all called "Untitled"."""
    groups = {}
    for t in in_order(tabs):
        if t["label"] not in ("", SECRET) and not CALL.search(t["raw"]):
            groups.setdefault(title(t), []).append(t)
    return [g for g in groups.values() if len(g) > 1]


def doubles(tabs, address):
    """Of tabs with the same title those that show the same address as well, but for one of each. address: number of a tab -> where it was seen to be. What did not say it stays."""
    close, stay = [], []
    for group in twins(tabs):
        same = {}
        for t in group:
            if at := address.get(t["id"]):
                same.setdefault(at.rstrip("/"), []).append(t)
            else:
                stay.append((t, "same title, but I could not see its address"))
        for some in same.values():
            # the one he is looking at stays, or else one that may not be closed, or the first
            best = next((t for t in some if t["selected"]), None) or next((t for t in some if why_kept(t, False)), some[0])
            for t in some:
                if t is not best:
                    why = why_kept(t, False)
                    stay.append((t, why)) if why else close.append(t)
    return Plan(close, stay, 0, True)


# ---- what he sees and hears ------------------------------------------------------
def tabs_(n, kind=""):
    return f"{n} {kind + ' ' if kind else ''}tab{'' if n == 1 else 's'}"


def card(found, double=False):
    """The question and its lines."""
    n = len(found.close)
    what = f"Close {'these' if n > 1 else 'this'} {tabs_(n, 'duplicate') if double else tabs_(n) if n > 1 else 'tab'}"
    lines = [f"{i}. {short(t, 90)}" + (" (plays sound)" if t["loud"] else "") for i, t in enumerate(found.close, 1)]
    return what + ("; one of each stays" if double else ""), lines + [f"Stays open: {short(t)} ({why})" for t, why in found.stay[:12]] + ([f"{len(found.stay) - 12} more stay open"] if len(found.stay) > 12 else []) + \
        ([f"{tabs_(found.private, 'private')} {'stays' if found.private == 1 else 'stay'} open"] if found.private else [])


def report(done, left, private=0, stopped=""):
    """What was closed, and what was not and why. left: (name, why)."""
    out = f"Closed {'it: ' if len(done) == 1 else tabs_(len(done)) + (': ' if len(done) < 5 else '')}{', '.join(done) if len(done) < 5 else ''}." if done else "I closed nothing."
    out = f"{stopped} {out}" if stopped else out
    why = {}
    for name, reason in left:
        why.setdefault(reason, []).append(name)
    for reason, some in why.items():
        out += f" Left open: {', '.join(some) if len(some) < 4 else tabs_(len(some))}, {reason}."
    return out + (f" {tabs_(private, 'private').capitalize()} stayed open." if private else "")


def listing(tabs, most=8):
    """The names, short enough to be said. Where many are of one site, the site and how many."""
    open_, private = [t for t in tabs if t["label"] != SECRET], sum(t["label"] == SECRET for t in tabs)
    end = lambda t: (ENDS.split(title(t)) or [""])[-1] if len(ENDS.split(title(t))) > 1 else ""
    sites = {}
    for t in open_:
        sites.setdefault(end(t), []).append(t)
    many = {x: some for x, some in sites.items() if x and len(some) > 1} if len(open_) > most else {}
    out = [f"{len(some)} on {undo.short(x, 30)}" for x, some in sorted(many.items(), key=lambda k: -len(k[1]))]
    single = [t for t in open_ if end(t) not in many]
    room = max(3, most - len(out))
    out += [short(t, 50) for t in single[:room]] + ([f"{len(single) - room} more"] if len(single) > room else []) + ([f"{private} private"] if private else [])
    return "; ".join(out)


def staying(rows):
    """(does the browser ask whether to leave the page, its button that stays there). Words of the page itself do not count."""
    own = [r for r in rows if not r.get("web") and r["role"] != "TabItem"]
    if not any(LEAVE.search(r["label"] or "") for r in own):
        return False, None
    return True, next((r for r in own if r["role"] == "Button" and STAY.fullmatch((r["label"] or "").strip())), None)


class Tabkeeper:
    DO, WHOLE = {"tabs"}, True                  # quick() gets his words as they came
    PROMPT = """
    {"do":"tabs","act":"close","which":"YouTube"}   closes several tabs, asks for the yes itself. which: a site, "others", "right", "left", "duplicates", "all but", or tab ids [14,16]. "but":["mail","this"]: these stay. Also "act":"list", "count", "open again" (the tab closed last). "where":"all" only if he says all windows."""
    SHORT = '''tabs: {"do":"tabs","act":"close","which":"YouTube"} or "others", "duplicates". Asks by itself.'''

    def __init__(self, host):
        self.host, self.done, self.moved = host, 0, False

    def check(self):
        self.host.terppilot.check()

    def quick(self, said, window):
        low = said.casefold()
        if "tab" not in low and "this one" not in low or ONPAGE.search(low):
            return None
        browser = hasattr(window, "tap") and str(window.app).casefold() in reflex.BROWSERS
        target = new_tab(low)
        if target is not None and (browser or target):
            return dict(do="tabs", act="new", browser=target, more=True)  # wait for "and search for ..."
        if not browser:
            return None
        step = asked(reflex.plain(said))
        if step and step["act"] == "open again" and self.mine():
            return dict(do="undo", what="tab")  # the last one closed here: that way back also looks whether he closed one himself since
        if step and step["act"] != "open again" and (named := browsers(low)):
            app, front = named.pop(), str(window.app).casefold()
            if named or app != front and step["act"] == "close" and "where" not in step:
                return None                     # tabs of a browser that is not in front
            step["app"] = app
            if app != front:
                step["where"] = "all"
        return None if step and step.get("all") else step

    def mine(self):
        past = undo.past(self.host)
        return bool(past and past.jobs("tab"))

    def serve(self, step, window):
        act = str(step.get("act") or "").replace("_", " ")
        if act == "new":
            target = new_tab(reflex.smooth(self.host.terppilot.goal))
            # None means no permission. An empty string means the current browser.
            if target is None or target != step.get("browser", ""):
                raise Unsure("opening a tab was only part of the request")
            return self.fresh(window, target)
        if window is None or not hasattr(window, "tap"):
            raise Trouble("there is no browser in front")
        if act in ("close", "count", "list"):
            # A planner step can lose the browser or arrive with a different window.
            goal = getattr(self.host.terppilot, "goal", "") or ""
            named, app = browsers(goal), step.get("app")
            if len(named) > 1 or named and app and str(app) not in named:
                raise Trouble("I cannot tell which browser to use.")
            if named:
                app = named.pop()
                step = dict(step, app=app)
                if act == "close" and step.get("where") == "all" and not WIDE.search(reflex.plain(goal)):
                    raise Trouble("I cannot tell which windows to use.")
            if app and str(window.app).casefold() != app:
                which = self.which(step)
                if step.get("where") != "all" or act == "close" and (isinstance(which, str) or which and isinstance(which[0], int)):
                    raise Trouble("That is not the browser you named.")
        if act in ("count", "list"):
            return self.tell(step, window, act == "list")
        if act == "open again":
            return self.again(window)
        if act != "close":
            raise Trouble(f"there is no tabs step {act!r}")
        return self.close_many(step, window)

    def fresh(self, page, target):
        """One window, one key. A late or missing readback is never a reason to try another window."""
        elsewhere = target == "chrome.exe" and str(getattr(page, "app", "")).casefold() != target
        if elsewhere:
            desk = self.host.desktop
            choices = [x for x in desk.windows() if x["app_name"].casefold() == target and not gaming.closed(x["window_id"]) and not sent.BOOK.shut(x["window_id"])]
            if len(choices) != 1:
                raise Trouble("Bring the Chrome window you want to the front first.")
            x = choices[0]
            if gaming.owner(x["window_id"]) != x["pid"] or privacy.program(x["pid"]).casefold() != target:
                raise Trouble("That Chrome window changed.")
            self.check()
            page = desk.front_of(x)
            if page.at["window_id"] != x["window_id"] or page.at["pid"] != x["pid"]:
                raise Trouble("That Chrome window changed.")
        if not hasattr(page, "tap") or page.app.casefold() not in reflex.BROWSERS or target and page.app.casefold() != target:
            raise Trouble("There is no matching browser window here.")
        hwnd, pid, app = page.at["window_id"], page.at["pid"], page.app.casefold()

        def same():
            if shut := gaming.closed(hwnd):
                raise Trouble(shut)
            if (elsewhere and sent.BOOK.shut(hwnd)) or privacy.program(pid).casefold() != app or gaming.owner(hwnd) != pid:
                raise Trouble("That browser window changed.")
            self.check()

        same()
        before = {t["id"]: t["selected"] for t in pages.tabs(hwnd)}
        if list(before.values()).count(True) != 1:
            raise Trouble("I couldn't see the current tab in this browser.")

        def stay():
            if {t["id"]: t["selected"] for t in pages.tabs(hwnd)} != before:
                raise Trouble("The tabs changed, so I left them alone.")
            same()

        def opened():
            same()
            now = {t["id"]: t["selected"] for t in pages.tabs(hwnd)}
            return len(now) == len(before) + 1 and before.keys() < now.keys() and {i for i in now if now[i]} == now.keys() - before.keys()

        page.chord("ctrl+t", stay=stay)
        if not undo.until(opened, 2):
            raise Trouble("I couldn't confirm a new tab, so I didn't try again.")
        if elsewhere:
            self.host.terppilot.window = page
        return "Opened a new tab."

    # ---- looking ------------------------------------------------------------
    def tabs(self, page):
        """The tabs as they are now, each with all that the browser says about it."""
        return [dict(t, raw=(t["el"].CachedName or "") if t["label"] != SECRET else "", loud=t["label"] != SECRET and pages.makes_sound(t["el"])) for t in pages.tabs(page.at["window_id"])]

    def windows(self, step, page):
        if step.get("where") != "all":
            return [page]
        desk, app = self.host.desktop, step.get("app")          # app: the browser he named
        apps = {app} if app else reflex.BROWSERS
        return [page] * (not app or str(page.app).casefold() == app) + [desk.at(x) for x in desk.windows() if x["app_name"].casefold() in apps and x["window_id"] != page.at["window_id"]]

    def seen(self, page):
        tabs = self.tabs(page)
        if not tabs:
            raise Trouble("the tabs are hidden while this is full screen" if pc.covers(page.at["window_id"]) else "this window shows no tabs")
        return tabs

    def tell(self, step, page, names):
        all_, app = self.windows(step, page), next((x.title() + " " for x in APPS if APPS[x] == step.get("app")), "")
        if not all_:
            return f"No {app}window is open."
        found = [dict(t, label=SECRET) if shut else t for p in all_ for shut in [gaming.closed(p.at["window_id"])] for t in in_order(self.seen(p) if p is page else self.tabs(p))]
        which = self.which(step)
        if which and not isinstance(which, str):
            (found, sure, _), kind = named_in(found, which), " and ".join(dict(youtube="YouTube", github="GitHub", x="X").get(x, x.title()) for x in which)
        else:
            kind, sure = "", True
        n, where = len(found), f"in {len(all_)} {app}windows" if len(all_) > 1 else "in this window" if all_[0] is page else f"in {app}".strip()
        if not n:
            return f"No {kind} tab is open {where}."
        if not sure and any(max(fits(x, t["label"]) for x in which) < 2 for t in found):       # a paper that writes about YouTube is no YouTube tab
            return f"{tabs_(n)} {where} {'has' if n == 1 else 'have'} {kind} in the title: {listing(found)}."
        private = sum(t["label"] == SECRET for t in found)
        return f"{tabs_(n, kind)} {'is' if n == 1 else 'are'} open {where}" + (f": {listing(found)}." if (names or kind) and n > private else f", {private} of them private." if private else ".")

    @staticmethod
    def which(step):
        """What the step says, in one form. The planner writes a word or a list, and numbers now and then as text."""
        which = step.get("which") or step.get("id")
        if isinstance(which, str) and which.replace("_", " ").casefold() in ("others", "right", "left", "duplicates", "all but", "empty"):
            return which.replace("_", " ").casefold()
        some = which if isinstance(which, list) else [] if which is None else [which]
        return [int(x) for x in some] if some and all(str(x).isdigit() for x in some) else [str(x) for x in some]

    # ---- closing --------------------------------------------------------------
    def close_many(self, step, page):
        which, but = self.which(step), step.get("but") or []
        but = ["this" if THIS.fullmatch(str(x).casefold()) else str(x) for x in (but if isinstance(but, list) else [but])]
        if not which or which == "all but" and not but or "this" in which:
            raise Trouble("say which tabs; to close all of them, close the window")
        if shut := gaming.closed(page.at["window_id"]):
            raise Trouble(shut)
        if (not step.get("app") or str(page.app).casefold() == step["app"]) and not self.tabs(page) and pc.covers(page.at["window_id"]):
            page.leave_full()                   # a full screen video hides them
        if isinstance(which, str) or isinstance(which[0], int):
            pages_ = [page]
        else:
            pages_ = [p for p in self.windows(step, page) if p is page or not gaming.closed(p.at["window_id"])]
            if not pages_:
                raise Trouble("no window of that browser is open, so I closed nothing")
        double, found = which == "duplicates", {}
        if double:
            known = self.seen(page)
            groups = twins(known)
            found[0] = doubles(known, self.addresses(page, [t for g in groups for t in g]) if groups else {})
            if not found[0].close:
                stay = found[0].stay
                return "No tab is open twice." + (" Some have the same title, but they show different pages." if groups and not stay else report([], [(short(t), why) for t, why in stay]).removeprefix("I closed nothing."))
        elif len(pages_) == 1:
            found[0] = plan(self.seen(pages_[0]), which, but)
        else:                                   # it is enough that one of the windows has them
            all_ = [self.seen(p) if p is page else self.tabs(p) for p in pages_]
            has = lambda tabs, name, loose=False: bool(named_in(tabs, [name], loose)[0])
            for name, loose in [(x, False) for x in which] + [(x, True) for x in but if x != "this"]:
                if not any(has(tabs, name, loose) for tabs in all_):
                    raise Trouble(f"No open tab in any window is called {name}, so I closed nothing") if loose else Unsure(f"no open tab is called {name}")
            level = lambda tabs, x: max((fits(x, t["label"]) for t in tabs if t["label"] != SECRET), default=0)
            best = {x: max(level(tabs, x) for tabs in all_) for x in which}        # where one window has the site itself, a mere mention in another one is not meant
            for n, tabs in enumerate(all_):
                if here := [x for x in which if level(tabs, x) == best[x]]:
                    found[n] = plan(tabs, here, [x for x in but if (pages_[n] is page if x == "this" else has(tabs, x, True))])
        whole = Plan([t for f in found.values() for t in f.close], [x for f in found.values() for x in f.stay], sum(f.private for f in found.values()), all(f.sure for f in found.values()))
        if not whole.close:
            return report([], [(short(t), why) for t, why in whole.stay], whole.private) if whole.stay or whole.private else "There is no other tab to close." if which in ("others", "all but") else f"There is no tab to the {which}." if which in ("right", "left") else "There is nothing to close."
        if step.get("one") and len(whole.close) > 1:
            kind = f"tabs to the {which}" if which in ("right", "left") else "other tabs"
            raise Trouble(f"There are {len(whole.close)} {kind}. Say which one, or say all the {kind}")
        if len(whole.close) > 1 or not whole.sure or step.get("ask"):
            self.ask(*card(whole, double))
        return self.run([(pages_[n], f.close) for n, f in found.items() if f.close], whole, not isinstance(which, str))

    def ask(self, what, lines):
        """Blocks until he answered. The clock does not count this against the request."""
        L = self.host.terppilot
        L.check()
        since = time.perf_counter()
        yes = self.host.approve(what, "", many=lines)
        L.waited += time.perf_counter() - since
        L.check()
        if not yes:
            raise pilot.No(what)

    def run(self, piles, found, named):
        L, done, left, off = self.host.terppilot, [], [(short(t), why) for t, why in found.stay], ""
        L.report = ""
        try:
            for page, close in piles:
                was, gone = next((t["id"] for t in self.tabs(page) if t["selected"]), None), []
                self.moved = False
                for t in [t for t in close if t["id"] == was and not t["selected"]]:        # he went there while the question was open
                    left.append((short(t), "you are looking at it now"))
                    close = [x for x in close if x is not t]
                try:
                    for t in sorted(close, key=lambda t: t["id"] == was):       # the one showing last, or the browser would show one after the other
                        self.check()
                        on = {x["id"]: x["selected"] for x in self.tabs(page)}
                        if on.get(t["id"]) and t["id"] != was and was in on and not self.moved:       # he went there while the others were closing
                            left.append((short(t), "you are looking at it now"))
                        elif why := self.shut(page, t, named):
                            self.moved = self.moved or why == ASKING        # the browser brings that one to the front
                            left.append((short(t), why))
                        else:
                            gone.append(title(t))
                            done.append(short(t))
                finally:
                    self.remembered(page, gone, was)
        except pilot.Halt:
            L.report = report(done, left, found.private, "Stopped.")
            raise
        except (Trouble, pilot.Stop, comtypes.COMError) as e:
            off = "the window changed while I was closing them" if isinstance(e, comtypes.COMError) else str(e).rstrip(".")
            if not done:
                raise Trouble(off)
        self.done = len(done)
        return report(done, left, found.private) + (f" Then I stopped: {off}." if off else "")

    def shut(self, page, tab, named):
        """Close this very tab. Gives why it stays open, or nothing. Any other tab going away instead ends it all."""
        now = {t["id"]: t for t in self.tabs(page)}
        t = now.get(tab["id"])
        if not now:
            raise Trouble("the tabs cannot be seen any more")
        if not t:
            return "it was gone already"
        if t["label"] == SECRET or title(t) != title(tab):
            return "it shows something else now"
        if why := why_kept(t, named or tab["loud"]):
            return why
        if len(now) < 2:
            return "without it the window would close"
        x = self.cross(t)
        if not x:                               # tabs that have little room show it only on the one in front
            if not t["selected"]:
                self.show(page, t)
            x = self.cross(t)
        if x:
            self.press(page, x)
        elif page.glance().vivaldi:
            page.chord("ctrl+w")
        else:
            return "it has no close button"
        end, look = time.perf_counter() + 2.5, time.perf_counter() + .3
        while time.perf_counter() < end:
            time.sleep(.04)
            ids = {x["id"] for x in pages.tabs(page.at["window_id"])}
            if ids and tab["id"] not in ids:    # an empty answer is only a window that is just drawing itself
                return ""
            if time.perf_counter() > look:
                look = time.perf_counter() + .3
                if self.asks(page):
                    return ASKING
        if self.asks(page):
            return ASKING
        if ids and set(now) - ids:
            raise Trouble("another tab went away meanwhile")
        return "it did not close"

    def cross(self, tab):
        """Its close button. One that plays sound can have a button for that as well."""
        found = tab["el"].FindAll(4, pages.client().CreatePropertyCondition(pages.KIND, 50000))
        all_ = [found.GetElement(i) for i in range(found.Length)]
        return next((x for x in all_ if "close" in f"{x.CurrentClassName} {x.CurrentName}".casefold()), all_[0] if len(all_) == 1 and not re.search(r"(?i)alert|audio|mute|sound|speaker", f"{all_[0].CurrentClassName} {all_[0].CurrentName}") else None)

    def press(self, page, x):
        """A plain click, once the row of tabs stands still: they slide together when one goes, and another one's button could lie there."""
        spot, end = pages.box_of(x), time.perf_counter() + 1.5
        while time.perf_counter() < end:
            time.sleep(.05)
            was, spot = spot, pages.box_of(x)
            if was == spot:
                break
        else:
            raise Trouble("the row of tabs does not stand still")
        self.check()
        if spot[2] > spot[0]:
            page.tap((spot[0] + spot[2]) // 2, (spot[1] + spot[3]) // 2)
        else:
            page.stir()
            x.GetCurrentPattern(10000).QueryInterface(pages.U.IUIAutomationInvokePattern).Invoke()

    def show(self, page, tab):
        self.moved = True                       # what is in front from here on may be there because of this
        page.click(tab)
        if not undo.until(lambda: any(t["selected"] and t["id"] == tab["id"] for t in pages.tabs(page.at["window_id"])), 2):
            raise Trouble(f"the tab {short(tab)!r} did not come up")

    def asks(self, page):
        """Does the browser ask whether to leave the page? Then the answer is to stay: what he wrote there is his."""
        try:
            asked_, stay = staying(page.steady().body)
        except pilot.Stop:
            return False
        if not asked_ or not stay and not page.asks:
            return False
        if not stay:
            raise Trouble("a page asks whether to leave it, and that is yours to answer")
        page.click(stay)
        if not undo.until(lambda: not staying(page.steady().body)[0], 2):
            raise Trouble("a page asks whether to leave it, and that is yours to answer")
        return True

    # ---- are they the same page -------------------------------------------------
    def addresses(self, page, some):
        """Where these tabs are, number -> address: each is shown for a moment, because only the one in front says it. Then back to his own."""
        out, end = {}, time.perf_counter() + LOOK
        here = next((t for t in self.tabs(page) if t["selected"]), None)
        last = None
        some = sorted(some, key=lambda t: not t["selected"])
        try:
            if here and here["id"] not in [t["id"] for t in some]:
                with contextlib.suppress(pilot.Stop, comtypes.COMError):
                    last = self.address(page, None)[1]
            for t in some:
                self.check()
                if time.perf_counter() > end:
                    break
                try:
                    if not t["selected"]:
                        self.show(page, t)
                    at, last = self.address(page, last)
                    if any(x["selected"] and x["id"] == t["id"] for x in self.tabs(page)):         # else he went to another one meanwhile, and that was its address
                        out[t["id"]] = at
                except pilot.Private:           # its title did not say that he keeps it private, so it is not named either
                    t["label"] = SECRET
                except (Trouble, pilot.Stop, comtypes.COMError):
                    pass
        finally:
            if here and any(t["id"] == here["id"] and not t["selected"] for t in self.tabs(page)):
                page.click(here)
        return out

    def address(self, page, last):
        """The address of the page that is showing, and which page that is. For a moment after a change the one before still answers,
        and with the same title nobody could tell them apart: so it has to be another page than the last, and say the same twice."""
        was, end, shut = None, time.perf_counter() + 2.5, None
        while time.perf_counter() < end:
            try:
                page.steady()
                shut = None
            except pilot.Private as e:          # that may still be the one before, too
                shut = e
                time.sleep(.06)
                continue
            now = page.doc and (page.url, tuple(page.doc.GetCurrentPropertyValue(pages.RUNTIME) or ()))
            if now and now[0] and now[1] and now[1] != last:
                if now == was:
                    return now
                was = now
            time.sleep(.06)
        if shut:
            raise shut
        return "", last

    # ---- and back ---------------------------------------------------------------
    def remembered(self, page, gone, was):
        """Write down how these come back, and bring him back to the tab he was on."""
        now = pages.tabs(page.at["window_id"])
        if gone and any(t["id"] == was and not t["selected"] for t in now):
            page.click(next(t for t in now if t["id"] == was))
        if not gone:
            return
        left, n = {t["id"] for t in now}, len(gone)

        def back():
            before = pages.tabs(page.at["window_id"])
            if left - {t["id"] for t in before}:        # the browser brings back what was closed last, and that is his
                raise undo.Left("You closed another tab since, so I cannot tell which one would come back.")
            front = next((t for t in before if t["selected"]), None)
            while gone:
                self.check()
                came = self.bring(page)
                if not came:
                    raise Trouble(f"the browser did not bring {'it' if n == 1 else f'{len(gone)} of {n}'} back")
                left.add(came["id"])
                if not self.same(page, came, gone[-1]):
                    raise undo.Left(f"The browser brought back another tab, {short(came)}, so I stopped there.")
                gone.pop()
            if front and n > 1:
                page.click(front)
        undo.note(self.host, "tab", "the tab I closed" if n == 1 else f"the {n} tabs I closed", back)

    def bring(self, page):
        """The tab that was closed last, once it is there again, or nothing."""
        ids = {t["id"] for t in pages.tabs(page.at["window_id"])}
        page.chord("ctrl+shift+t")
        end = time.perf_counter() + 3
        while ids and time.perf_counter() < end:
            time.sleep(.04)
            if new := next((t for t in self.tabs(page) if t["id"] not in ids), None):
                return new
        return None

    def same(self, page, tab, name):
        """Is this the one that was called that? It may say "New Tab" or its address until it is up."""
        def says():
            t = next((t for t in pages.tabs(page.at["window_id"]) if t["id"] == tab["id"]), tab)
            tab.update(label=t["label"])
            return title(t) == name
        return undo.until(says, 2.5)

    def again(self, page):
        if self.mine():
            return self.host.terppilot.take_back(dict(do="undo", what="tab"), page)
        if shut := gaming.closed(page.at["window_id"]):
            raise Trouble(shut)
        self.seen(page)
        self.check()
        came = self.bring(page)
        if not came:
            raise Trouble("No closed tab came back in this window")
        undo.until(lambda: self.settled(page, came), 1.5)

        def back():
            now = next((t for t in self.tabs(page) if t["id"] == came["id"]), None)
            if not now:
                raise undo.Gone("That tab is closed already.")
            if title(now) != title(came):
                raise undo.Left("That tab shows something else now, so it stays.")
            if why := self.shut(page, now, True):
                raise undo.Left(f"That tab stays open: {why}.")
        undo.note(self.host, "other", "Closed that tab again.", back)
        return "A private tab is open again." if came["label"] == SECRET else f"Open again: {short(came)}."

    def settled(self, page, tab):
        """Has it got its name? Until then its address or nothing stands there."""
        t = next((t for t in pages.tabs(page.at["window_id"]) if t["id"] == tab["id"]), tab)
        tab.update(label=t["label"])
        return " " in t["label"] and not EMPTY.fullmatch(title(t))

    # ---- the rest of what an add-on has -------------------------------------------
    def around(self):
        return ""

    def told(self, step):
        return f"Closed {tabs_(self.done)}" if step.get("act") == "close" else "Looked at the tabs"

    def stop(self):
        pass                                    # it asks before every move whether he said stop

    def close(self):
        pass

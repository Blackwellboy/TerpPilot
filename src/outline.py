"""Lists, check boxes and headings, said aloud while dictating.

  made()     "Numbered list. Buy milk. Next item, call the bank. End list." as lines with their numbers. Rules only, and read again and again as the text grows
  laid()     the same lines as this box can take them: Markdown where that is read, plain lines elsewhere, one readable sentence where there is only one line

Between the two a list is always written the same way: "1. ", "- ", "- [ ] ", a tab and "- " for a point below a point, "# " to "### " for a heading. So the text itself says whether they are
in a list, and nothing has to be remembered from one reading to the next. What is said in passing ("he is number one", "the bullet point is weak") stays as it was said.
"""
from lazy import re

import tongue

ONES = "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()
FIRSTS = "first second third fourth fifth sixth seventh eighth ninth tenth".split()
COUNT = {w: n for n, w in enumerate(ONES, 1)}
ORDER = {w: n for n, w in enumerate(FIRSTS, 1)} | {f"{n}{'st' if n == 1 else 'nd' if n == 2 else 'rd' if n == 3 else 'th'}": n for n in range(1, 11)}
MARK = r"\t?(?:- \[ \]|-|\d{1,3}\.)"
ITEM = re.compile(rf"({MARK})(?: +|$)(.*)", re.S)
HEAD = re.compile(r"(#{1,3}) (.+)")
WAITS = {"number", "numbered", "bulleted", "list", "heading", "sub", "indent", "item", "to-do", "todo", "checkbox", "first"}        # the last word of a live reading may be half a command

# ---- what is only talk about lists ----------------------------------------------
# With one of these in front it is a thing they talk about: "the next item", "a nice bullet point", "end of the list" after "at the".
DET = set("a an the this that these those our my your his her their its one whole word brand in per each every no any some which what another to of for from with about on at by near before after until than or as is are was were be".split())
ADJ = set("first second third fourth fifth last final only same other extra nice good great new old single short long little big small weak strong main key previous above following very real actual".split())
BEING = set("is isn't was wasn't are aren't were has hasn't had would will won't should shouldn't could can can't cannot must might may does doesn't did didn't needs seems looks says said sounds means".split())
TALK = BEING | set("of for from with without on in at to by and or but that which who as than please support format formatting style button view above below".split())
# "Number one wants to ..." is about somebody, and "number one priority" about a rank.
RANK = BEING | set("""of for from in on at to by and or but than vs versus because if since when while please maybe of beats beat wants gets got goes went comes came wins won lost lose loses knows thinks makes made gave gives takes took
    priority priorities reason reasons rule question song thing things choice pick spot place team player fan enemy seller hit draft seed source cause goal issue problem most best worst rated ranked selling way lane line bus road room gate""".split())
NTH = BEING | set("of time times floor half place class name day week month year person people one ones thing things part quarter aid hand lady grade round step edition world street avenue and or to in on at from".split())
AWAY = BEING | set("""home to out back into in for towards toward north south east west northeast northwest southeast southwest over up down off there here straight on away abroad overseas downtown uptown upstairs downstairs inside outside
    nowhere somewhere now soon tomorrow today tonight by past through across along around left right of and or that which miles mile kilometers kilometres km hundred thousand blocks block streets floors doors hours minutes days weeks points degrees ways way more people cars from with""".split())
word = lambda text: (re.match(r"\W*([\w'\u2019-]*)", text)[1] or "").casefold().replace("\u2019", "'")

NEXT = re.compile(r"\b(?:next|new) (?:list )?(?:item|bullet(?: point)?)\b|\bnext (?:point|number)\b|\banother bullet(?: point)?\b", re.I)
POINT = re.compile(r"\b(?:(?:next|new) )?bullet[ -]?point\b(?! (?:marks?|lists?|managers?|characters?|always)\b)", re.I)
SUB = re.compile(r"\b(?:(?:next|new) )?sub[ -]?(?:bullet(?: point)?|point|item)\b|\bindent(?:ed)?(?: bullet(?: point)?)?\b", re.I)
BOX = re.compile(r"\b(?:next )?(?:to[ -]?do item|check ?box(?: item)?)\b", re.I)
OPEN = re.compile(r"\b(?:(?:start|begin|make|new) )?(?:a )?(?P<kind>number(?:ed)? list|bullet(?:ed|ted)?(?: point)? list|check ?list|to[ -]?do list)\b", re.I)
END = re.compile(r"\bend (?:of )?(?:the )?(?:(?:number(?:ed)?|bullet(?:ed|ted)?(?: point)?|check|to[ -]?do) ?)?list\b", re.I)
START = re.compile(r"\b(?:first (?:item|bullet(?: point)?|point)|item (?:one|1))\b", re.I)
NUMBER = re.compile(r"(?:\bnumber |(?<![\w&#])#)(" + "|".join(sorted(ONES, key=len, reverse=True)) + r"|\d{1,2})\b(?![./:-]\d|-\w|'| (?:hundred|thousand|million|dozen))", re.I)
NTHS = re.compile(r"\b(" + "|".join(ORDER) + r")(?:ly)?(?: of all)?\b(?!['-]\w)", re.I)
TITLE = re.compile(r"\bheading(?: (?:level )?(?P<n>one|two|three|[123]))?(?=[,.:]? \S)", re.I)
ANY = re.compile(r"bullet|\blist|\bitem|\bindent|\bsub[ -]?point|\bcheck ?box|\bnumber (?:one|1)\b|#\d|\bfirst|\b1st\b|\bheading|\bnext (?:point|number)|(?:^|\n)(?:" + MARK + r"|#{1,3}) ", re.I)
ANNOUNCED = re.compile(rf"\b(?P<n>{'|'.join(ONES[1:10])}|[2-9]|several|some|a few|a couple of|many|the following|these) (?:[\w'-]+ ){{0,3}}?(?:things?|points?|steps?|reasons?|items?|questions?|tasks?|topics?|ideas?|goals?|requests?|issues?|problems?|changes?|options?|notes?|rules?|parts?|jobs?|chores?|errands?)\b[^.!?:\n]{{0,60}}[:,.]?$", re.I)
HERE_IS = re.compile(r"\b(?:here(?:'s| is| are)|as follows|we need|you need|to do|to buy|shopping list|groceries|agenda)\b[^.!?:\n]{0,40}\.$", re.I)
GREETS = re.compile(r"^(?:dear|hi|hello|hey|good (?:morning|afternoon|evening))\b[^,.!?]{0,40}$", re.I)
# Where a sentence ends inside a line, and where it only looks so.
STOP = re.compile(r"(?<=[.!?])\s+(?=\S)")
SHORT = re.compile(r"(?:^|[\s(])(?:dr|mr|mrs|ms|st|prof|vs|etc|e\.g|i\.e|no|approx|inc|ltd|jr|sr|[a-z]|(?:[a-z]\.)+[a-z])\.$|^\d{1,3}\.$", re.I)
WHO = r"(?:i|we|you|he|she|it|they|this|that|there|who|the \w+(?: \w+)?|(?:my|our|your|his|her|their) \w+(?: \w+)?|[A-Z][a-z]+)"
SENTENCE = re.compile(rf"^(?!(?:to|please|always|never|then) )(?:{WHO}(?:'(?:s|re|ll|ve|m|d) \S+| (?:is|isn't|are|aren't|was|wasn't|were|will|won't|would|can|can't|cannot|could|should|must|may|might|has|have|had|do|does|doesn't|don't|did|didn't|need|needs|want|wants|think|like|looks|works) ))", re.I)

ASKS = re.compile(r"(?:where|when|who|why|how|what|which) (?:is|are|was|were|will|would|can|could|should|has|have|do|does|did)\b", re.I)


def ends(text):
    """Where its first sentence ends and another one begins, or None. "Dr. Smith" is one."""
    return next((m for m in STOP.finditer(text) if not SHORT.search(text[:m.start()])), None)


def marker(text, m):
    """Is this break behind "1." no end of a sentence, but the number of an item?"""
    return bool(re.search(r"(?:^|\n)\d{1,3}\.$", text[:m.start()])) and "\n" not in m[0]


def kept(text):
    """The new lines and the mark that a text begins with, if its first line is an item already."""
    return re.match(r"\n*(?:\t?-(?: \[ \])?(?=\s|$)\s*)?", text)[0]


def opens(text, sure=False):
    """The words, or the mark, that begin an item at the front of this text. sure: a number without a pause behind it is one as well."""
    m = re.match(rf"\n*(?:{MARK}(?= )|(?:(?:and|then) )?(?:{NEXT.pattern}|{POINT.pattern}|{SUB.pattern}|{NUMBER.pattern}|{BOX.pattern}|{END.pattern}))[,.:]?", text, re.I)
    return m[0] if m and (m[0][-1] in "-.:,]" or (sure or not NUMBER.search(m[0])) and word(text[m.end():]) not in RANK | TALK) else ""


def latest(text):
    """Where the last item begins in a sentence that has more than one of them, or 0."""
    counted = list(numbered(text))
    if not opens(text) and 0 not in counted:
        return 0
    return max([m.start() for rule in (NEXT, POINT, SUB, BOX) for m in rule.finditer(text) if not passing(text, m.start()) and opens(text[m.start():])] + counted, default=0)


def within(text):
    """Is an item the last thing in it, said or written?"""
    line = re.split(r"\n|(?<=[.!?]) ", text.rstrip())[-1]
    return bool(ITEM.fullmatch(text.rstrip().rsplit("\n", 1)[-1]) or opens(line))


def edge(text, at):
    """What stands right before a command: (where the text before it ends, the mark there). The mark is "" in the middle of a sentence. The "and" of ", and next item" belongs to the command."""
    m = re.search(r"(?:^|(?<=[,;:.!?\n]))[ \t]*(?:(?:and|then|and then) *,? *)?$", text[:at], re.I)
    return (m.start(), text[m.start() - 1] if m.start() else "\n") if m else (len(text[:at].rstrip()), "")


def passing(text, at):
    """In the middle of a sentence: are they talking about an item, not making one?"""
    before = re.findall(r"[\w'\u2019-]+", re.split(r"[,;:.!?\n]", text[:at])[-1].casefold())[-1:]
    return bool(before) and before[0] in DET | ADJ


class Lines:
    """The text as it is built up, line by line."""

    def __init__(self, text=""):
        self.text = text

    def at(self):
        """The item this is in: (its mark, what stands there already), or None. One new line behind an item is still in the list; an empty line is not."""
        lines = self.text.split("\n")
        line = lines[-1] if lines[-1].strip() or len(lines) < 2 else lines[-2]
        m = ITEM.fullmatch(line)
        return m and (m[1], m[2].strip())

    def count(self):
        """The number of the last item at the left edge, if this list has numbers."""
        for line in reversed(self.text.split("\n\n")[-1].split("\n")):
            m = ITEM.fullmatch(line)
            if m and m[1][0] != "\t":
                return int(m[1][:-1]) if m[1][0].isdigit() else 0
        return 0

    def main(self):
        """The mark of the last item at the left edge."""
        return next((m[1] for line in reversed(self.text.split("\n\n")[-1].split("\n")) if (m := ITEM.fullmatch(line)) and m[1][0] != "\t"), "-")

    def item(self, mark):
        """A new item. The line before the list gets a colon, unless it is a sentence of its own or a greeting."""
        here, text = self.at(), self.text.rstrip(" ")
        if here and not here[1]:                    # "Bullet list. Bullet point milk": the item is there already, and only its mark may be another
            self.text = text[:text.rfind("\n") + 1] + mark + " "
            return
        body, line = text.rstrip(" ,;"), text.rstrip(" ,;").rsplit("\n", 1)[-1]
        if here:
            text = body
        elif line and not HEAD.fullmatch(line):
            if text.endswith(",") and GREETS.search(line):
                text = body + ","
            elif line[-1] == "." and any(rule.search(re.split(r"(?<=[.!?])\s+", line)[-1]) for rule in (ANNOUNCED, HERE_IS)):
                text = body[:-1] + ":"
            else:
                text = body + (":" if line[-1] not in ".!?:" else "")
        self.text = text + ("\n" if text and not text.endswith("\n") else "") + mark + " "


def told(text, m):
    """Does this command stand between two pauses?"""
    return edge(text, m.start())[1] not in ("", ",") and text[m.end():m.end() + 1] in tuple(",.:\n")


def value(said):
    """The number of "two" or "2", and 0 for "several"."""
    return COUNT.get(said.casefold()) or (int(said) if said.isdigit() else 0)


def numbered(text):
    """"Number one, milk, number two, eggs": the places where a list surely begins, and the numbers there. It takes two of them in a row with something behind each."""
    out, seen = {}, list(NUMBER.finditer(text))
    for i, one in enumerate(seen):
        if one.start() in out or value(one[1]) != 1 or not edge(text, one.start())[1] or not after(text, one):
            continue
        if text[:one.start()].rstrip()[-1:] == "," and word(re.split(r"[.!?]\s+|\n", text[:one.start()])[-1]) in ("in", "on", "at", "for", "with", "as", "when", "if", "since", "while"):       # "In football, number one, the goalkeeper, wears green"
            continue
        found = [one]
        for m in seen[i + 1:]:
            if value(m[1]) == len(found) + 1 and after(text, m) and (edge(text, m.start())[1] or not passing(text, m.start()) and not re.search(r"\b(?:and|but|not|then) $", text[:m.start()], re.I)):
                found.append(m)
        items = [len(re.findall(r"\w+", text[a.end():b.start() if b else len(text)])) for a, b in zip(found, found[1:] + [None])]
        plain = not any(text[m.end():m.end() + 1] in (",", ".", ":") or m is not one and edge(text, m.start())[1] for m in found)
        if len(found) > 1 and min(items) >= (2 if plain and len(found) < 3 else 1):
            out |= {m.start(): (m.end(), n) for n, m in enumerate(found, 1)}
    return out


def after(text, m, not_these=RANK):
    """Can what comes behind this number be an item?"""
    rest = text[m.end():]
    first = word(rest)
    return bool(first) and not re.match(r"[,.:]?\s*(?:number \w+|#\d+)\b", rest, re.I) and first not in (not_these if rest[:1] not in (",", ".", ":") else {"and", "or", "but", "because", "please", "maybe", "of", "if", "which", "not"})


def ordered(text):
    """"Three things: first, the roof, second, the door, third, the bill": only behind such an announcement, in this order, each with a pause before it."""
    out, seen = {}, list(NTHS.finditer(text))
    for i, one in enumerate(seen):
        cut, mark = edge(text, one.start())
        said = mark in (":", ",") and ANNOUNCED.search(re.split(r"[.!?]\s+|\n", text[:cut])[-1])
        if not said or one.start() in out or ORDER[one[1].casefold()] != 1 or not after(text, one, NTH):
            continue
        found = [one]
        for m in seen[i + 1:]:
            if ORDER[m[1].casefold()] == len(found) + 1 and edge(text, m.start())[1] and after(text, m, NTH):
                found.append(m)
        n = value(said["n"])
        if len(found) > 1 and (len(found) == n or len(found) > 2 and not n or mark == ":" and all(text[m.end():m.end() + 1] in (",", ":") for m in found)) and not (n and len(found) > n):
            out |= {m.start(): (m.end(), k) for k, m in enumerate(found, 1)}
    return out


def made(text, on=True):
    """What was said about lines and lists is done. A text without such words comes back as it is. on: False when they want no lists: then only "bullet point" is left of it."""
    if not ANY.search(text):
        return text
    sure = numbered(text) | ordered(text) if on else {}
    found = sorted([(m.start(), -m.end(), what, m) for what, rule in (("next", NEXT), ("point", POINT), ("sub", SUB), ("box", BOX), ("open", OPEN), ("end", END), ("start", START), ("number", NUMBER), ("nth", NTHS), ("title", TITLE)) if on or what == "point" for m in rule.finditer(text)], key=lambda x: x[:2])
    out, at = Lines(), 0
    for i, (start, _, what, m) in enumerate(found):
        if start < at:
            continue
        cut, mark = edge(text, start)
        cut, end = max(cut, at), m.end()
        rest = text[end:]
        here = Lines(out.text + text[at:cut])
        inside, loose = here.at(), bool(mark) or not passing(text, start)
        pause, noun = rest[:1] in tuple(",.:\n"), word(rest) in TALK and rest[:1] not in tuple(",.:")
        later = lambda *whats: any(w in whats and s >= end for s, _, w, _ in found[i + 1:])
        if what in ("number", "nth"):
            if start in sure:
                end, n = sure[start]
            else:                                       # the list was begun in an earlier sentence
                n = ORDER[m[1].casefold()] * (rest[:1] == "," and bool(mark)) if what == "nth" else value(m[1])
                if not (n and inside and inside[0][-1] == "." and (n == here.count() + 1 or n == here.count() and not inside[1]) and (mark or loose and not re.search(r"\b(?:and|but|not) $", text[:start], re.I)) and after(text, m)):
                    continue
            new = f"{n}."
        elif what == "title":
            rest = text[end:].lstrip(" ,.:")
            line = re.split(r"\n", rest)[0]
            size = ends(line)
            size = size.start() if size else len(line)
            if mark in ("", ",", ";") or not line[:size].strip():
                continue
            follows = "\n" in rest[size:size + 2] or any(s - end <= size + 3 and w in ("open", "point") for s, _, w, _ in found[i + 1:])
            if re.match(r"[\d,.]+ (?:miles?|met(?:er|re)s?|kilomet(?:er|re)s?|km|feet|yards|blocks|degrees)\b", rest):          # "heading 200 miles west"
                continue
            if not (pause or word(rest) not in AWAY and len(line[:size].split()) < 11 and (m["n"] or follows)):
                continue
            text_ = here.text.rstrip(" ")
            out.text = text_ + ("\n" if text_ and not text_.endswith("\n") else "") + "#" * value(m["n"] or "one") + " "
            at = len(text) - len(rest)
            continue
        elif what == "end":
            if not inside or not loose or not mark and "the" in m[0].casefold().split() or word(rest) in BEING | {"price", "prices", "season"} and not pause:
                continue
            here.text = re.sub(rf"(?:^|\n){MARK}$", "", here.text.rstrip(" ,;\n"))          # "next item, end list": that one never came
            out.text = here.text + "\n\n" * bool(here.text)
            at = len(text) - len(rest.lstrip(" ,.:;!\n"))
            continue
        elif what == "open":
            proof = later("next", "point", "end", "sub") or later("start")
            kind = m["kind"].casefold()
            if not loose or m[0].casefold().startswith("a ") or not mark or noun or word(rest) in ("and", "or", "please", "which", "that") or not rest.strip(" .,:\n"):
                continue
            if not proof and not (kind.startswith(("num", "bul")) and told(text, m)):       # "Shopping list. Milk." and "to-do list" are titles as often
                continue
            if inside and inside[1]:
                here.text = here.text.rstrip(" ,;\n") + "\n\n"
            new = "1." if kind.startswith("num") else "-" if kind.startswith("bul") else "- [ ]"
        elif what == "start":
            if not inside or inside[1]:
                continue
            new = inside[0]
        elif what == "sub":
            if not inside or not loose or noun or "indent" in m[0].casefold() and " " not in m[0].strip() and not (mark and pause):
                continue
            new = "\t-" if inside[1] or here.text.strip().count("\n") else inside[0]           # nothing stands above it that it could belong to
        elif what == "box":
            again = inside and inside[0] == "- [ ]"
            noun = noun or word(rest) in ("list", "lists")
            two = sum(w == "box" and bool(edge(text, s)[1]) for s, _, w, _ in found) > 1
            if not loose or noun or word(rest) in COUNT or "next" not in m[0].casefold() and re.match(r"\s*\d+(?:[.,;:!?](?!\d)|\s*$| (?:and|or) (?!a half|a quarter|three quarters))", rest) or not rest.strip(" .,:") or not (again or mark and (two or told(text, m) or "do" in m[0].casefold() and mark != ",")):
                continue
            new = "- [ ]"
        else:                                           # the next item, or a bullet point
            noun = noun or re.match(rf" (?:{'|'.join(ONES)}|\d+(?![.,:]\d))(?:[.,;:!?]|$| (?:and|or|on|in|{'|'.join(BEING)})\b| to (?:(?:{'|'.join(ONES)}|\d+)(?:[.,;:!?]|$| (?:{'|'.join(BEING)})\b)|(?!{'|'.join(ONES)}|\d)))", rest, re.I)        # "bullet point three is wrong"
            if not loose or noun or word(rest) == "number" and not pause or what == "next" and not inside and not POINT.search(m[0]):
                continue
            new = here.main() if inside and (what == "next" or inside[0] != "-" and "next" in m[0].casefold()) else "-"
            if new[0].isdigit():
                new = f"{here.count() + bool(inside[1] or inside[0][0] == chr(9))}."
        if not mark and inside:
            here.text = re.sub(r" and$", "", here.text)         # "milk and next item, eggs"
        here.item(new)
        out, at = here, len(text) - len(text[end:].lstrip(" ,.:;"))
    return neat(out.text + text[at:])


def capital(text):
    """With a capital, unless its first word is written in a way of its own: iPhone, example.com."""
    first = text.split(" ", 1)[0].rstrip(",.!?:;")
    return text if not first or not first.islower() or re.search(r"[./@_\\]", first) else text[0].upper() + text[1:]


def unstopped(body):
    """A few words need no full stop, a sentence does."""
    return body[:-1] if body.endswith(".") and not body.endswith("..") and not ends(body) and not SENTENCE.match(body) and not SHORT.search(body) else body


def titles(lines):
    """Each heading on a line of its own: it ends with its first sentence."""
    for i, line in enumerate(lines):
        head, last = HEAD.fullmatch(line), i == len(lines) - 1
        if not head:
            yield line
            continue
        stop = ends(head[2])
        title, rest = (head[2][:stop.start()], head[2][stop.end():]) if stop else (head[2], None)
        whole = title.endswith(".") and not SHORT.search(title)
        yield f"{head[1]} {capital(title.rstrip(' .,;:') if whole or not last else title)}"
        if rest is not None or last and whole:
            yield (rest or "")[:1].upper() + (rest or "")[1:]


def neat(text):
    """Capitals and full stops of the items. The last one is still being said, so it keeps what was heard: see laid()."""
    lines, out, said, long = list(titles(text.split("\n"))), [], 0, False         # said: how many things were announced; long: one of them had two sentences
    for i, line in enumerate(lines):
        m, last = ITEM.fullmatch(line), i == len(lines) - 1
        if not m:
            told = ANNOUNCED.search(line) if line.endswith(":") else None
            said, long = value(told["n"]) if told else 0, False
            out.append(line)
            continue
        body, rest, stop = m[2].strip(), None, ends(m[2].strip())
        if stop and said and m[1] == f"{said}." and not long and (last or not lines[i + 1].strip()):       # "two things", and the second one is said: what comes now is no part of the list
            body, rest = body[:stop.start()], body[stop.end():]
        long = long or bool(stop)
        if rest is not None or not last:
            body = unstopped(body.rstrip(" ,;"))
            body += ("?" if ASKS.match(body) else ".") * bool(SENTENCE.match(body) and body[-1:].isalnum())
        out.append(f"{m[1]} {capital(body)}" if body or last else m[1])
        if rest is not None:
            out += ["", rest[:1].upper() + rest[1:]]
    return "\n".join(out)


# ---- as the place can take it -----------------------------------------------------
# These make a list of their own out of "- " or "1. " at the start of a line, and a big heading out of "# ". The mark is gone from the text then, the next line gets one by itself, and ours would stand
# behind it. So they get marks that none of them takes for the start of a list.
FORMS = set("""winword outlook olk hxoutlook onenote onenoteim notion slack teams msteams claude linear evernote craft clickup
    docs.google.com mail.google.com keep.google.com notion.so notion.site notion.com slack.com teams.microsoft.com teams.live.com teams.cloud.microsoft outlook.live.com outlook.office.com outlook.office365.com outlook.cloud.microsoft
    word.cloud.microsoft onenote.cloud.microsoft officeapps.live.com sharepoint.com onedrive.live.com claude.ai linear.app atlassian.net coda.io evernote.com mail.proton.me medium.com substack.com clickup.com asana.com trello.com""".split()) | {"ms teams"}
READS = set("""obsidian typora marktext joplin logseq zettlr discord discordptb discordcanary mattermost zulip element github githubdesktop
    github.com gitlab.com codeberg.org bitbucket.org stackoverflow.com stackexchange.com discord.com zulipchat.com app.element.io hackmd.io obsidian.md""".split())


def place(app, site, known, *_):
    """How a list is written there: "forms", where the program makes one itself, "marks", where Markdown is read, or "" for all others. The first three things styles.place() says."""
    is_in = lambda names: any(site == x or site.endswith("." + x) for x in names if "." in x) if site else app in names
    return "forms" if is_in(FORMS) else "marks" if is_in(READS) or known and known[0] == "code" else ""


def quiet(text):
    """With a space that does not break behind the numbers. It looks the same, and it does not make the program begin a list."""
    return re.sub(r"(?m)^( *\d+\)) ", "\\1\u00a0", text)


def laid(text, lead="", before="", many=True, sort=""):
    """(what goes before it, the text) as it goes into a box. before: what stands on the line of the cursor. many: it takes several lines."""
    if tongue.code != "en":                     # lists are said in English only so far, and "Wir kommen am" with "3. Mai" behind it is none
        return lead, text
    lines = text.split("\n")
    if sum(bool(ITEM.fullmatch(x)) for x in lines) == 1 and not re.match(rf"\s*(?:{MARK}|\u2022|\d+\))(?: |$)", before) and re.match(r"(?!1\.)\d{1,3}\. ", text):          # "12. That's all", also behind "We are in room": a number that was said, and no list begins with it
        return lead, text
    if not any(ITEM.fullmatch(x) or HEAD.fullmatch(x) for x in lines):
        return lead, text
    if not many:
        return lead, flat(lines)
    first, out, deep, round, dot = ITEM.fullmatch(lines[0]), [], "  ", sort == "forms", sort == "forms"
    indent = None
    if (first or HEAD.fullmatch(lines[0])) and before.strip():
        there = before.strip()
        if first and (re.fullmatch(rf"{MARK}|\u2022|\d+\)", there) or sort == "marks" and re.fullmatch(r"[0-9]{4,9}\.", there)):
            lines[0] = first[2]
            lines[1:] = going_on(lines[1:], there)
            deep = " " * (len(there) + 1) if there[0].isdigit() else deep
            if sort == "marks":
                indent = before[:len(before) - len(before.lstrip(" \t"))]
                if there != "- [ ]":          # the check box belongs to the text of the item
                    width = len(before.expandtabs(4)) - len(indent.expandtabs(4))
                    deep = " " * max(len(deep), width)
            round, dot = round or there[-1] == ")", dot or there == "\u2022"
        else:
            lead = lead.rstrip(" ") + "\n"
    for i, line in enumerate(lines):
        m, head = ITEM.fullmatch(line), HEAD.fullmatch(line)
        if i and indent is not None and not m:
            m = re.fullmatch(r"([0-9]{4,9}\.) (.*)", line)         # going_on can cross 999
            if not m:
                indent = None
        if head:
            line = line if sort == "marks" else head[2]
        elif m:
            mark, body = m[1], unstopped(m[2]) if i == len(lines) - 1 else m[2]
            below, mark = mark[0] == "\t", mark.strip()
            if mark == "- [ ]" and sort != "marks":
                mark = "-"
            if mark[0].isdigit():
                deep, mark = " " * (len(mark) + 1), mark[:-1] + ")" if round else mark
            elif not below:
                deep = "  "
            line = deep * below + (mark.replace("-", "\u2022") if dot else mark) + " " * bool(body) + body
        out.append(indent + line if i and indent else line)
    return lead, "\n".join(out)


def going_on(lines, there):
    """The other items of a list whose first one goes behind a mark that stands there already. They follow that one: behind "4. " comes 5, and behind "- " no number."""
    count, wanted = int(there[:-1]) if there[:-1].isdigit() else 0, "-" if there == "\u2022" else there
    for i, line in enumerate(lines):
        m = ITEM.fullmatch(line)
        if m and m[1][0] != "\t":
            count += 1
            lines[i] = f"{count}. {m[2]}" if there[:-1].isdigit() else f"{wanted} {m[2]}"
        elif not line.strip():                  # an empty line ends the list, and another one counts for itself
            break
    return lines


def flat(lines):
    """In a box of one line: "Buy: Milk, Eggs, Bread", or "1) Call the bank, 2) Buy milk"."""
    items = [unstopped(m[2]) for x in lines if (m := ITEM.fullmatch(x))]
    comma, out, was = "; " if any("," in x for x in items) else ", ", "", ""
    for line in lines:
        m, head = ITEM.fullmatch(line), HEAD.fullmatch(line)
        if not line.strip():
            continue
        piece = (f"{m[1][:-1]}) " if m[1][0].isdigit() else "") + unstopped(m[2]) if m else head[2] if head else line
        if out:
            done = out[-1] in ".!?:"
            out += " " if done else comma if was == "item" and m else ": " if was == "head" else ". " if was == "item" else " "
        out, was = out + piece, "item" if m else "head" if head else "text"
    return out


def plain(text):
    """For the clipboard, which nobody knows the way of."""
    return laid(text)[1]

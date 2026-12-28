"""What a word means, other words for it, and how it is spelled: "what does ephemeral mean", "synonyms for happy", "how do you spell necessary".

Everything comes from en.wiktionary.org, and only the word goes there. What Wiktionary does not have is said to be missing: nothing is made up and nothing similar is offered.
"""
import re
import unicodedata

from .wiki import WORD, WRONG, chosen, entries, linked, section, synonyms

SITE = "https://en.wiktionary.org"
MOST, LONG = 4, 45                      # words, and letters: the longest word in English dictionaries has 45
FROM = " From Wiktionary."
W = r"[\"'\u201c\u2018]?(?P<w>[^\W\d_]{2,}(?:['\u2019-][^\W\d_]+)*)[\"'\u201d\u2019]?"
SOME = r"[\"\u201c\u2018]?(?P<p>[^\W\d_]+(?:[ '\u2019-][^\W\d_]+){1,8})[\"\u201d\u2019]?"
LEAD = re.compile(r"(?i)^(?:(?:hey|hi|ok|okay|so|and|um|uh|now|well|oh|please|quick question|terp ?pilot|terp|(?:can|could|would|will) you(?: please)?|tell me|give me|do you know|just|quickly),? )+")
TRAIL = re.compile(r"(?i)(?:,? (?:please|thanks|thank you|terp ?pilot|terp|for me|again|exactly))+$")
THE = r"(?:the (?:word|term) )?"
IDIOM = r"the (?:phrase|idiom|expression|saying) "
ASKS = [(want, more, re.compile("(?i)" + rule)) for want, more, rule in (       # more: the sentence may go on, "define machine" with "learning"
    ("meaning", False, rf"what(?: does|'s|\u2019s) (?:{THE}{W}|{IDIOM}{SOME}) mean"),
    ("meaning", False, rf"what (?:{THE}{W}|{IDIOM}{SOME}) means"),
    ("meaning", True, rf"define (?:{THE}{W}|{IDIOM}{SOME})"),
    ("meaning", True, rf"(?:what(?: is|'s|\u2019s) )?the (?:definition|meaning) of (?:{THE}{W}|{IDIOM}{SOME})"),
    ("synonyms", True, rf"(?:(?:what are|what(?: is|'s|\u2019s)) )?(?:some |the |a )?(?:synonyms?|(?:another|other|different) words?) (?:for|of) {THE}{W}"),
    ("spelling", True, rf"how (?:do|would|does|should) (?:you|i|one) spell {THE}{W}"),
    ("spelling", False, rf"how(?: is|'s|\u2019s) {THE}{W} spel(?:led|t)"))]
# "What does this mean", "what does she mean" and "what does highlighted mean" are about the screen or the talk, not about a word in a dictionary
NOT = set("""this that these those it its they them he him she her we us you i me my your his their our mine yours who what which one ones all both everyone everybody someone somebody anyone nobody
something anything everything nothing here there now then mom mum dad boss life error errors warning warnings message messages code button buttons icon icons symbol sign light screen page window tab
picture image text word words phrase sentence paragraph line part bit thing stuff name names marked highlighted selected underlined circled red green yellow orange blue grey gray black white purple""".split())
PLACE = set("on in at from with under above below next that which you i he she they we".split())         # "the phrase at the top" is a place


class Missing(RuntimeError):
    """Wiktionary does not have it. The words are for the user."""


def tidy(word):
    """The word as it may leave the PC, or an error. A sentence, a number, an address or a password does not get through."""
    word = " ".join(unicodedata.normalize("NFC", str(word or "")).replace("\u2019", "'").split()).strip(" .,?!\"'\u201c\u201d\u2018")
    if not word:
        raise RuntimeError("I need the word to look up")
    if len(word) > LONG or len(re.split(r"[ -]", word)) > MOST:
        raise RuntimeError(f"I only look up a word or a short phrase, {MOST} words at most, so nothing was sent")
    if not WORD.fullmatch(word):
        raise RuntimeError("That is not a word I can look up, so nothing was sent")
    return word


def big(text):
    return text[:1].upper() + text[1:]


class Addon:
    DO, WHOLE = {"define"}, True                # WHOLE: a capital letter shows that "Robin" is somebody
    PROMPT = """
    You can look a word up in Wiktionary. The answer is told to the user by itself:
    {"do":"define","word":"ephemeral","want":"meaning"}      want: "meaning", "synonyms" or "spelling". word: only the word or idiom the user named, four words at most.
    The word is sent to a website. Never put in a sentence, a name of a person, or anything the user did not say themselves.
    Not for "what does this mean" about the screen, not for spell check, and not for translating.
    """

    def __init__(self, host):
        self.host = host

    def read(self, path, word):
        """The answer about one spelling, or None when there is no such page. word fits WORD: letters, with single spaces, hyphens and apostrophes, so it can stand in an address."""
        try:
            return self.host.fetch(SITE + path + word.replace(" ", "_"))
        except RuntimeError as e:
            if getattr(e, "status", 0) == 404:
                return None
            raise

    def find(self, path, word, take):
        """(the word as Wiktionary writes it, what take makes of its page). "monday" has its page under a capital letter."""
        there = False
        for form in dict.fromkeys((word, word.lower(), big(word.lower()))):
            if answer := self.read(path, form):
                there = True
                if got := take(answer.json()):
                    return form, got
        language = self.host.options["language"]
        raise Missing(f"Wiktionary has \"{word}\", but not as a word in {language}" if there else f"Wiktionary has no entry for \"{word}\"")

    def look(self, word):
        return self.find("/api/rest_v1/page/definition/", word, lambda data: entries(data, self.host.options["language"]))

    def meaning(self, word):
        word, found = self.look(word)
        out, last = [], ""
        for part, some in chosen(found):
            out.append(f"{'Another ' + part if part == last else big(part)}: " + " Or: ".join(x if x[-1] in ".!?" else x + "." for x in some))
            last = part
        return f"{big(word)}. " + " ".join(out) + FROM

    def spelling(self, word):
        """Only for a word that is there, and with its meaning: "their" and "there" sound the same, and the user hears which one it is."""
        word, found = self.look(word)
        first = chosen(found)[0][1][0]
        if WRONG.match(first):
            raise Missing(f"\"{word}\" is not how it is usually spelled. Wiktionary says: {first}")
        letters = "-".join({" ": "space", "'": "apostrophe", "-": "hyphen"}.get(x, x.upper() if len(x.upper()) == 1 else x) for x in word)
        return f"{big(word)} is spelled {letters}. That is the word for: {first if first[-1] in '.!?' else first + '.'}{FROM}"

    def synonyms(self, word):
        language = self.host.options["language"]
        source = lambda data: str(data.get("source") or "") if isinstance(data, dict) else ""
        word, page = self.find("/w/rest.php/v1/page/", word, lambda data: section(source(data), language) and source(data))
        groups, more = synonyms(page, language, word)
        if more and sum(map(len, groups)) < 3 and (answer := self.read("/w/rest.php/v1/page/Thesaurus:", more)):       # the common words have a page of their own for them
            some = linked(section(section(source(answer.json()), language), "Synonyms", 0), word)
            groups = [list(dict.fromkeys(sum(groups, []) + some))] if some else groups
        if not groups:
            raise Missing(f"I found no synonyms for \"{word}\" that I can read on its page in Wiktionary")
        groups = [g[:8 if len(groups) == 1 else 4] for g in groups[:3]]
        return f"Other words for {word}: " + "; in another meaning ".join(", ".join(g) for g in groups) + "." + FROM

    def serve(self, step, window):
        want = str(step.get("want") or "meaning")
        if want not in ("meaning", "synonyms", "spelling"):
            raise RuntimeError("I can look up a meaning, synonyms or a spelling")
        return getattr(self, want)(tidy(step.get("word")))

    def quick(self, text, window):
        if len(text) > 120:
            return None
        text = TRAIL.sub("", LEAD.sub("", " ".join(text.split())).rstrip(" .?!"))
        for want, more, rule in ASKS:
            if m := rule.fullmatch(text):
                said = m.groupdict()
                word, phrase = said["w"], said.get("p")
                parts = re.split(r"[ -]", word or phrase)
                if NOT & {x.lower() for x in parts} or len(parts) > MOST or phrase and parts[0].lower() in PLACE:
                    return None
                if self.host.options["language"] == "English" and not (word or phrase).islower():
                    return None                 # a name, or letters that stand for something: the planner knows more about those
                step = dict(do="define", word=word or phrase, want=want)
                return dict(step, more=True) if more else step
        return None

    def way_back(self, step):
        """It only looks, so "undo that" is about what was done before it."""
        return {}

    def told(self, step):                       # the licence wants to be named beside the text
        return f"Looked up {str(step.get('word') or '')[:LONG]} (Wiktionary, CC BY-SA 4.0)"

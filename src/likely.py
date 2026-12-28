"""The words he is likely to say: names and labels on the screen, open apps and tabs, and words of his own.

A name the speech model does not know comes out as the nearest thing it does know: "Priya Nair" was "pre and air", "Kalshi" was "CalShe".
When such a name is on the screen, it is found here by how it sounds, and then the same model says how well the name fits what it heard.
Only words it was not sure of are looked at, so plain sentences stay as they are and cost next to nothing.
"""
import functools
import math
import re
import threading
import time
import unicodedata
import weakref

import numpy as np

import privacy
import scribe
import words

MOST = 400              # phrases kept from one screen
UNSURE = .93            # a word the model gives less than this may be a name it does not know
# Never put in and never taken out: a yes, a no and a stop are only ever what he said.
FIXED = set(" ".join(words.YES).split()) | words.AGAINST | words.TURNS | words.AFTER_YES | {"send", "post", "buy", "pay", "order", "confirm", "accept", "agree", "allow", "ok", "okay"}
FIXED |= set("publish submit purchase checkout uninstall install erase discard transfer withdraw sell trade approve authorize grant merge deploy donate subscribe unsubscribe".split())      # what goes out or is gone is not put in his mouth by a button
FIXED -= {"that's", "thats", "right", "now", "one"}
VERBS = "tell ask call play open message text ping show find close".split()      # what a name is run together with: "Telloys in" was "Tell Oisin"

SPELL = [(re.compile(p), s) for p, s in (
    (r"[^a-z]", ""), (r"^x", "z"), (r"(?:ss|[tsc])i(?=on|an|al|ous|ent)|ce(?=an)", "C"), (r"g(?=e[sd]?$|ment)|(?<=an)g(?=e)|^g(?=e[emno]|i[ao])", "j"), (r"g(?=n(?:s|er|ers|ed|ing)?$)|^g(?=n)|(?<=m)b(?=s?$)", ""), (r"tch|sch", "C"), (r"[sc]h", "C"), (r"ph", "f"), (r"th", "t"), (r"kh|ck|q(?=[^u])|c(?=[^eiy]|$)", "k"), (r"qu", "kw"), (r"gh(?=[^aeiou]|$)", ""), (r"^wr", "r"), (r"^kn", "n"),
    (r"x", "ks"), (r"c", "s"), (r"dg", "j"), (r"h", ""), (r"(?<=[^aeiou])e$", ""), (r"(?<=[^aeiou])es$", "s"), (r"(.)\1+", r"\1"))]
KINDS = {k: n for n, group in enumerate(("pbfv", "tdj", "kgC", "szC", "mn", "lr", "w")) for k in group}
LETTERS = "aeiouypbfvtdjkgszCmnlrw"
VOWELS = set("aeiouy")
# Names that are not said the way they are written, as they would be written if they were. Both ways are listened for: people say them both.
ALOUD = dict(x.split("=") for x in """siobhan=shivon saoirse=sersha niamh=neev caoimhe=keeva aoife=eefa oisin=osheen sean=shon sinead=shinaid eoin=owen ciaran=keeran maeve=mayv tadhg=tyg
    nguyen=win ngozi=engozi joao=juwow wojcik=voychik agnieszka=agnyeshka mateusz=matayush xiomara=seeomara vasquez=vaskez jose=hosay javier=haviair juan=hwan jorge=horhay joaquin=wakeen
    hugh=hyu isla=aila tchaikovsky=chaikofsky jira=jeera""".split())
SPOKEN = dict(zip("0123456789", "ziro won tu tri for faiv siks seven eit nain".split())) | dict(a="ei", b="bi", c="si", d="di", e="i", g="ji", k="kei", o="o", p="pi", t="ti", u="yu", v="vi", s="es", x="eks")


def fixed(said):
    """Is this heard word one that stays as it is? "Can't" as well, and "No\u2014leave"."""
    return any(w in FIXED or w.endswith("n't") or w in ("cannot", "nothing", "none") for w in said.split())


def short(text):
    """A stop, an answer or a word about how to listen, as a whole: "Hold on" is not "Hold Ann", and "Never mind" is not "Never Mina"."""
    return bool(words.is_enough(text) or words.only_answer(text) or words.is_goodbye(text) or words.mode(text) or words.DONE.match(" ".join(words.clean(text))))


def table():
    """What it costs to hear one sound as another. Vowels are cheap, they are what goes wrong most."""
    n = len(LETTERS); cost = np.ones((n + 1, n + 1), np.float32)
    for i, a in enumerate(LETTERS, 1):
        for j, b in enumerate(LETTERS, 1):
            cost[i, j] = 0 if a == b else .3 if a in VOWELS and b in VOWELS else .6 if {a, b} <= VOWELS | {"w"} else .4 if KINDS.get(a, a) == KINDS.get(b, b) else 1
    return cost


SWAP = table()
SKIP = np.array([1] + [.4 if a in VOWELS | {"w"} else .8 for a in LETTERS], np.float32)


@functools.lru_cache(4096)
def sound(text):
    """Roughly how it is said, as numbers. "Khruangbin" and "Crewin bin" come out much alike."""
    out = ""
    for part in re.findall(r"\d|[a-z']+", unicodedata.normalize("NFKD", text.casefold()).encode("ascii", "ignore").decode()):
        part = re.sub(r"'s$", "s", part)
        if len(part) == 1:
            out += SPOKEN.get(part, part)
            continue
        for rule, said in SPELL:
            part = rule.sub(said, part)
        out += part
    out = re.sub(r"(.)\1+", r"\1", out)
    return tuple(LETTERS.index(x) + 1 for x in out if x in LETTERS)


def phrases(seen):
    """The names and short labels in what is on the screen, the first ones first."""
    out = {}
    for text in seen:
        for line in re.split(r"[\n|\u2022\u00b7()\[\]:;,!?\"]+| [-\u2013\u2014] |\.(?=\s|$)", str(text)[:2000]):
            said = [w for w in re.findall(r"[^\W_][\w'\u2019]*", line)]
            long = len(said) > 5                        # a sentence: only the names in it
            plain = len(said) > 1 and not any(w[:1].isupper() for w in said[1:] if not w.isdigit())    # "Brass gears": the capital is the label's
            for i in range(len(said)):
                for n in (1, 2, 3):
                    run = said[i:i + n]
                    if len(run) < n or run[0].casefold() in words.SMALL or run[-1].casefold() in words.SMALL or any(re.fullmatch(r"[^\W\d]?\d+\w?", w) for w in run) or FIXED & {w.casefold() for w in run}:
                        continue
                    if long and not all(w[:1].isupper() for w in run) or long and i == 0 and n == 1 or len("".join(run)) < 3:
                        continue
                    name = " ".join(run)
                    if plain and i == 0:
                        name = name[0].lower() + name[1:]
                    out.setdefault(name.casefold(), name)
        if len(out) > MOST:
            break
    return list(out.values())[:MOST]


class Judge:
    """The speech model itself, asked about words it has just heard: how well do these fit the sound? 2 ms on a graphics card, because the sound was taken in already."""

    def __init__(self, model):
        from faster_whisper.tokenizer import Tokenizer
        self.net, self.last, self.slow = model.model, threading.local(), model.model.device == "cpu"
        self.tokens = Tokenizer(model.hf_tokenizer, model.model.is_multilingual, task="transcribe", language="en")
        own, usual, me = vars(model).get("encode"), type(model).encode, weakref.ref(model)     # held by its own encode, the model would stay in memory for minutes after another one took its place

        def encode(sound):
            self.last.sound = own(sound) if own else usual(me(), sound)       # own: somebody else already gave this model a way to take sound in, such as a shorter one. That one is kept
            return self.last.sound
        model.encode = encode

    def weigh(self, said):
        """The total for a sentence, given as a list of words, and how sure each word of it is, 0 to 1."""
        ids = [self.tokens.encode(" " + w) for w in said]
        got = self.net.align(self.last.sound, self.tokens.sot_sequence, [sum(ids, [])], [min(1500, 2 * self.last.sound.shape[1])])[0].text_token_probs
        got, at, each = [max(p, 1e-9) for p in got], 0, []
        for w, mine in zip(said, ids):
            marks = len(re.search(r"\W*$", w)[0])
            each.append(min(got[at:at + max(1, len(mine) - (marks > 0))], default=1))
            at += len(mine)
        return float(np.log(got).sum()), each

    def times(self, said, seconds):
        """From when to when each word of a sentence was said, in the sound that was heard last, which is so many seconds long."""
        ids = [self.tokens.encode(" " + w) for w in said]
        first = {}
        for token, at in self.net.align(self.last.sound, self.tokens.sot_sequence, [sum(ids, [])], [min(2 * self.last.sound.shape[1], int(100 * seconds))])[0].alignments:
            first.setdefault(token, .02 * at)
        ends = np.cumsum([0] + [len(x) for x in ids])
        return [(w, first[a], first.get(b, seconds)) for w, a, b in zip(said, ends[:-1], ends[1:])]

    def pieces(self, name):
        return len(self.tokens.encode(" " + name))

    def rare(self, word):
        """0 for a word people use all the time, 1 for one the model knows, 2 for one it has put together from pieces. Its own word list has the frequent ones first."""
        ids = min((self.tokens.encode(" " + w) for w in (word, word.capitalize())), key=len)
        return 2 if len(ids) > 1 else int(ids[0] >= 20000)


def root(text):
    """"Walnut shelves" is no other way to hear "walnut shelf", and "Files changed" on a button does not make "change" a "changed"."""
    return re.sub(r"(?<=\w{3})(?:ed|ing)$", "", re.sub(r"(?:ves|ies|'s|es|s|fe|f|y|e)$", "", text.casefold()))


class Sounds:
    """Some names, and how far each of them is from what was heard."""

    def __init__(self, names):
        other = {i: " ".join(ALOUD.get(w, w) for w in n.casefold().split()) for i, n in enumerate(names)}
        other = {i: n for i, n in other.items() if n != names[i].casefold()}
        self.names, self.twice, self.rows, sounds = names, list(other), {}, [sound(n) for n in (*names, *other.values())]
        self.size = np.array([len(s) for s in sounds], np.int32)
        self.grid = np.zeros((len(sounds), max(self.size, default=0)), np.int8)
        for row, s in zip(self.grid, sounds):
            row[:len(s)] = s
        self.steps = np.concatenate((np.zeros((len(sounds), 1), np.float32), np.cumsum(SKIP[self.grid], 1)), 1)
        self.whole = self.steps[np.arange(len(sounds)), self.size]

    def near(self, heard):
        """0 for the same and 1 for nothing alike, for each name."""
        if not heard or not len(self.names):
            return np.ones(max(1, len(self.names)), np.float32)
        heard, row = tuple(heard), self.steps
        if len(self.rows) > 300:
            self.rows = {}
        rows = self.rows
        for n, h in enumerate(heard, 1):                # the usual table of edits, for all names at once. "Pre and air" goes on where "pre and" ended
            old, row = row, rows.get(heard[:n])
            if row is None:
                new = old + SKIP[h]
                new[:, 1:] = np.minimum(new[:, 1:], old[:, :-1] + SWAP[h][self.grid])
                row = rows[heard[:n]] = np.minimum.accumulate(new - self.steps, 1) + self.steps
        far = row[np.arange(len(row)), self.size] / np.maximum(self.whole, SKIP[list(heard)].sum())
        for k, at in enumerate(self.twice, len(self.names)):
            far[at] = min(far[at], far[k])
        return far[:len(self.names)]


class Likely(Sounds):
    until = math.inf                                    # when the time for this sentence is over

    def __init__(self, seen=()):
        super().__init__(phrases(seen))
        self.known = {w for n in self.names for w in n.casefold().split()}

    def mend(self, text, judge, spare=.06):
        """The sentence with the names in it that he most likely said. spare: the seconds there are for it, he is waiting. None: it stays as it is."""
        if not spare or short(text):
            return text
        heard, said, weight, self.until = text, text.split(), None, time.perf_counter() + spare
        if judge.slow and not any(far < .32 for far, *_ in self.guesses(said, [0] * len(said))):
            return text                                 # nothing on the screen sounds like it, so the model need not be asked
        for _ in range(3 if self.names and said else 0):
            better, weight = self.once(said, weight or judge.weigh(said), judge)
            if not better:
                break
            said, text = better, " ".join(better)
        return heard if short(text) else text

    def once(self, said, weight, judge):
        """The one name that fits best in place of words the model was not sure of, and how the sentence weighs then. Or nothing."""
        (total, sure), best, found, near = weight, 0, (None, None), 1
        for far, i, j, name, run, size, odd in self.guesses(said, sure):
            if far > near + .15 or time.perf_counter() > self.until:
                break                                   # a much closer one fits already
            new = said[:i] + name[:-1] + [name[-1] + re.search(r"\W*$", said[j - 1])[0]] + said[j:]
            then = judge.weigh(new)
            fits, may = then[0] - total, self.limit(far, run, name, min(sure[i:j]), size, judge)
            score = fits + may + 2 * odd
            if fits > -may and score > best:
                best, found, near = score, (new, then), min(near, far)
        return found

    def guesses(self, said, sure):
        """The names that sound like something in the sentence, the closest six: how far, from which word to which, the name, what was heard there, how long that is, and how many unsure words it covers."""
        bare = [" ".join(words.clean(w)) for w in said]
        free = [bool(w) and not set(re.sub(r"'s$", "", w).split()) <= self.known and not fixed(w) for w in bare]
        odd = {i for i, w in enumerate(bare) if free[i] and sure[i] < (UNSURE if i else .7)}
        beside = {i for i, w in enumerate(bare) if free[i] and w not in words.SMALL and self.known & set(bare[max(0, i - 1):i + 2])}     # "poll request", and there is a "pull request"
        tries = []
        for i in sorted(i for i in odd if bare[i] not in VERBS):                    # "Telloys in the stream": a short word and a name in one
            for j in (i + 1, i + 2):
                heard = sound(" ".join(bare[i:j]))
                for verb in VERBS if j <= len(said) and not any(map(fixed, bare[i + 1:j])) else ():
                    first = list(sound(verb))
                    while first and first[-1] <= len(VOWELS):
                        first.pop()
                    if heard[:len(first)] == tuple(first) and len(heard) > len(first) + 3:
                        far = self.near(heard[len(first):]); at = far.argmin()
                        if far[at] < .25:
                            tries.append((float(far[at]), i, j, [verb.capitalize() if i == 0 else verb, *self.names[at].split()], bare[i:j], len(heard), 1))
        for i in range(len(said)):
            if time.perf_counter() > self.until:
                break
            for j in range(i + 1, min(i + 4, len(said)) + 1):
                run, inside = bare[i:j], set(range(i, j))
                if not run[-1] or fixed(run[-1]) or j - i > 1 and re.search(r"[.,;:!?]$", said[j - 2]):
                    break                               # never over a comma, and never a yes or a no
                if not inside & odd and not (inside & beside and j - i > 1) or any(w in words.SMALL and sure[k] >= UNSURE for w, k in ((run[0], i), (run[-1], j - 1))):
                    continue
                if j - i == 1 and re.search(r"'(?!s$)", run[0]):
                    continue                            # "I'll be there" is not "Isla be there". Beside another word it may be: "we'll son" is Wilson
                for heard, end in [(run, "")] + ([(run[:-1] + [re.sub(r"'?s$", "", run[-1])], re.search(r"'?s$", run[-1])[0])] if len(run[-1]) > 3 and run[-1].endswith("s") else []):
                    far = self.near(sound(" ".join(heard)))
                    for at in far.argsort()[:3]:
                        name = self.names[at].split()
                        new = {w.casefold() for w in name}
                        if far[at] < .45 and not new <= set(run) and not (len(name) == 1 and root(name[0]) in map(root, run)) and not set(run) & self.known - new and (inside & odd or new & set(run) and far[at] < .2) and not (end and name[-1].endswith("s")) and root(" ".join(name)) != root(" ".join(run)):
                            tries.append((float(far[at]), i, j, name[:-1] + [name[-1] + end], run, len(sound(" ".join(heard))), len(inside & odd)))
        return sorted(tries, key=lambda t: t[0])[:6]

    def limit(self, far, run, name, sure, size, judge):
        """How much less likely than the first words the name may be, as a logarithm. A name the model never learned is always unlikely to it.
        A word it knows and heard well is not to be touched."""
        other = [w for w in run if w not in " ".join(name).casefold().split()]
        if not other or any(w in words.DIGITS or w.isdigit() for w in other):
            return 2.5 if other else 0
        if len(run) == 1 and run[0] in words.SMALL and not any(judge.rare(w) for w in name):
            return 0                                    # "at six" and a button "Sign out": two everyday words, so only the sound decides
        rare = max(judge.rare(w) for w in other)
        if rare == 2 and far < .32:
            may = 3 + 3 * judge.pieces(" ".join(name)) + max(0, size - 5)
        elif len(run) > 1 and size > 6 and sure < .7:
            may = 14 if far < .2 else 7 if far < .35 else 3
        else:
            may = 6 if rare == 1 else 3
        return max(may if sure < .9 else may / 2, 4 if far < .1 and len(run) > 1 else 0)


class Around:
    """Read the screen while he speaks. Only names checked again by hints() may go to a speech service."""

    def __init__(self, desktop, own=lambda: [], closed=lambda: False, taught=lambda: [], *, sharing=lambda: True):
        """own: more words, from his list and his notes. closed: not now, for example while a yes or no is waited for.
        taught: "Your words" from the settings, the only ones of his a speech server is told too. His notes and data/words.txt stay here."""
        self.desktop, self.own, self.closed, self.taught, self.sharing = desktop, own, closed, taught, sharing
        self.far, self.open, self.shown = False, False, []      # do the ears send names out of this PC, may those of this window go, and which are they?
        self.at, self.when, self.took, self.likely, self.busy = None, 0.0, 0.0, None, threading.Lock()
        self.meant, self.said = [], ""                  # names made sure of lately, and everything heard lately

    def look(self):
        """He begins to speak."""
        front = self.desktop.front
        if not self.closed() and (front != self.at or time.monotonic() - self.when > max(1.5, 20 * self.took)) and self.busy.acquire(blocking=False):
            threading.Thread(target=self.read, args=(front,), daemon=True).start()

    def allowed(self, front):
        return bool(front) and not self.desktop.shy(front) and self.desktop.front == front and self.sharing() and not self.closed()

    def read(self, front):
        start = time.monotonic()
        try:
            self.open, self.shown = self.far and self.allowed(front), []
            if self.open:
                self.shown = self.labels(front)
                self.open = self.allowed(front)     # he may have gone from one page to another while it was read
            self.likely, self.at = Likely(phrases(self.own())[:MOST // 2] + self.desktop.names(front)), front      # many notes may not push the screen out
        except Exception:                               # then he is heard as well as without it
            self.likely, self.open = None, False
        finally:
            self.when = time.monotonic(); self.took = self.when - start       # a window that takes long to read is not asked at every sentence
            self.busy.release()

    @staticmethod
    def few(taught):
        """As many of his words as leave half of the room to the window. The newest stand at the end of his list, and they go first."""
        out = scribe.hints(taught[::-1])[len(scribe.OWN):][:scribe.MOST // 2]
        while sum(map(len, out)) > scribe.ROOM // 2:
            out.pop()
        return out

    def labels(self, front):
        """What stands there and was not typed there. In a list the two look the same."""
        return [x for x in self.desktop.inside(front) if not getattr(x, "typed", False)]

    def hints(self):
        """His own words, and the names in the window in front, once they have been read. Nothing for an app he keeps private, and nothing of another window."""
        time.sleep(.01)                                 # look() was called just now
        with self.busy:
            front = self.desktop.front
            if not self.far or not self.open or self.at != front or not self.allowed(front):
                return list(scribe.OWN)
            still = set(self.labels(front))         # by the end of a phrase another tab may be showing in the same window
            names = scribe.hints(x for x in self.few(self.taught()) + [x for x in self.shown if x in still] if not privacy.names.hides(title=x))
            return names if self.allowed(front) else list(scribe.OWN)

    def prompt(self):
        """A speech server hears at the end of a phrase. If the names or the last privacy check take too long, it goes without them."""
        if self.busy.locked() or not self.open or not self.sharing() or self.closed() or self.at != self.desktop.front:
            return ""
        names = []
        def look():
            try:
                names.extend([n for n in self.hints() if not fixed(" ".join(words.clean(n)))])
            except Exception:                           # a window may have gone away
                pass
        thread = threading.Thread(target=look, daemon=True)
        thread.start(); thread.join(scribe.HOLD)
        return ", ".join(names) if not thread.is_alive() and len(names) > len(scribe.OWN) and self.sharing() and not self.closed() and self.at == self.desktop.front else ""

    def mend(self, text, judge, spare):
        likely = self.likely
        if not likely or self.closed() or self.desktop.front != self.at:
            return text
        text = likely.mend(text, judge, spare)
        said, now = f" {' '.join(words.clean(text))} ", time.monotonic()
        self.said = (self.said + said)[-300:]
        self.meant = [(at, n) for at, n in self.meant if now - at < 12] + [
            (now, n) for n in likely.names if f" {n.casefold()} " in said and any(judge.rare(w) for w in n.split())]
        return text

    def agree(self, text):
        """The voice service wrote down the same words without knowing the screen. A name that was made sure of here a moment ago goes in there too."""
        for at, name in [] if short(text) else sorted(self.meant, key=lambda m: -len(m[1])):
            said = text.split(); bare = [" ".join(words.clean(w)) for w in said]
            if time.monotonic() - at > 12 or set(name.casefold().split()) & set(bare):
                continue
            one, best = Sounds([name]), (.32, 0, 0)
            for i in range(len(said)):
                for j in range(i + 1, min(i + 4, len(said)) + 1):
                    if not bare[j - 1] or fixed(bare[j - 1]):
                        break
                    if f" {' '.join(bare[i:j])} " not in self.said:     # those are heard the same here
                        best = min(best, (float(one.near(sound(" ".join(bare[i:j])))[0]), i, j))
            if best[2]:
                _, i, j = best
                text = " ".join(said[:i] + [name + re.search(r"\W*$", said[j - 1])[0]] + said[j:])
        return text

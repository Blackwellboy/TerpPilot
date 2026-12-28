"""What was copied today, found again by what it was, and texts kept under a name.

TerpPilot itself knows the last few copied texts by their number. This finds "the link from this morning" among the last 200.
"""
import collections
import json
import re
import threading
import time

from . import clipboard

KINDS = dict(link=r"(?:https?://|www\.)\S+", email=r"[\w.+-]+@[\w-]+\.[\w.-]+", number=r"[\s(+$€£#-]*\d[\d\s.,()/%-]*")
SECRET = re.compile(r"\b(?:pass ?(?:word|code|phrase)|pin|secret|seed|private key|api key|cvv)\b", re.I)
KEEP, HOURS, LONG = 200, 24, 200_000
FILLER = set("a an the my of for to in on from about that this it".split())       # "the invoice" is looked for by "invoice"


def short(text, n=90):
    text = " ".join(text.split())
    return text if len(text) <= n else text[:n - 1] + "…"


class Addon:
    DO = {"clips"}
    PROMPT = """
    Older copied texts and kept ones. For the last copied text use sys.
    {"do":"clips","act":"find","kind":"link","words":"pricing"}  what was copied in the last day, newest first. "kind" is link, email or number; both optional. The user is told by itself
    {"do":"clips","act":"take","n":2}            puts that one back on the clipboard. Also with "kind" or "words" for the newest that fits, or "name" for a kept one. To insert it as well: sys paste next
    {"do":"clips","act":"keep","name":"shipping address"}  keeps the copied text under that name for good, or "text":"..."
    {"do":"clips","act":"drop","name":"shipping address"}  deletes a kept one. "clear" forgets everything that was copied
    End with done and no expect.
    """

    def __init__(self, host):
        self.host, self.past, self.found, self.seen, self.over = host, collections.deque(maxlen=KEEP), [], None, threading.Event()
        self.file, self.did = host.data / "kept.json", False
        self.kept = json.loads(self.file.read_text("utf-8")) if self.file.is_file() else {}
        threading.Thread(target=self.watch, daemon=True).start()

    def watch(self):
        while not self.over.wait(.4):
            now = clipboard.turn()
            if now != self.seen:
                try:
                    self.note(clipboard.read())
                    self.seen = now
                except RuntimeError:
                    pass                        # held by another program: again in a moment

    def note(self, text):
        if text and text.strip():
            for old in [x for x in self.past if x[1] == text]:
                self.past.remove(old)
            self.past.appendleft((time.time(), text[:LONG]))

    def fits(self, step):
        """The copied texts that are meant, the best and newest first."""
        kind, words = str(step.get("kind") or "").rstrip("s"), str(step.get("words") or "").casefold().split()
        words = [x for x in words if x not in FILLER] or words
        if kind and kind not in KINDS:
            raise RuntimeError(f"I can look for {', '.join(KINDS)} or words, not for {kind}")
        out = [x for x in list(self.past) if time.time() - x[0] < HOURS * 3600 and (not kind or re.fullmatch(KINDS[kind], x[1].strip()))]
        hits = lambda x: sum(word in x[1].casefold() for word in words)
        return sorted((x for x in out if hits(x)), key=hits, reverse=True) if words else out

    def serve(self, step, window):
        act = str(step.get("act") or "find")
        if act not in ("find", "take", "keep", "drop", "clear"):
            raise RuntimeError(f"clips cannot {act}")
        self.did = False
        return getattr(self, act)(step)

    def find(self, step):
        self.found = self.fits(step)
        if not self.found:
            return "Nothing like that was copied since I started." if self.past else "Nothing was copied since I started."
        lines = [f"{n}. {time.strftime('%H:%M', time.localtime(at))} {short(text)}" for n, (at, text) in enumerate(self.found[:5], 1)]
        return "\n".join(lines + [f"And {len(self.found) - 5} more."] * (len(self.found) > 5))

    def take(self, step):
        if step.get("name"):
            text = self.kept[self.known(step["name"])]
        elif step.get("n") is not None:
            if not 1 <= int(step["n"]) <= len(self.found):
                raise RuntimeError(f"there is no number {step['n']} in what I found")
            text = self.found[int(step["n"]) - 1][1]
        elif step.get("kind") or step.get("words"):
            fits = self.fits(step)
            if not fits:
                raise RuntimeError("nothing like that was copied since I started")
            text = fits[0][1]
        else:
            raise RuntimeError("say which one: a number, a kind, a word in it or a kept name")
        self.did = True
        clipboard.put(text)
        return f"On the clipboard: {short(text)}" + f" Only its first {LONG:,} letters; I do not remember more of one text." * (len(text) == LONG)

    def known(self, name):
        """The kept name that is meant. "address" finds "shipping address" when there is only one."""
        name = " ".join(str(name).casefold().split())
        near = [name] if name in self.kept else [x for x in self.kept if name in x or x in name]
        if len(near) != 1:
            raise RuntimeError(f"more than one kept text fits: {', '.join(near)}" if near else f"nothing is kept as {name}")
        return near[0]

    def keep(self, step):
        name = " ".join(str(step.get("name") or "").casefold().split())[:60]
        if not name:
            raise RuntimeError("it needs a name to keep it under")
        if SECRET.search(name):
            raise RuntimeError("that belongs in a password manager; kept texts lie in a plain file")
        text = str(step["text"]) if step.get("text") else clipboard.read()
        if text is None:
            raise RuntimeError("what is copied is marked as private, so I did not read it")
        if not text.strip():
            raise RuntimeError("no text is copied right now")
        if self.kept.get(name, text) != text and not self.host.approve(f"Replace the kept text {name}", short(self.kept[name])):
            return "Left as it was."
        self.save({**self.kept, name: text})
        return f"Kept as {name}: {short(text)}"

    def drop(self, step):
        name = self.known(step.get("name") or "")
        if not self.host.approve(f"Delete the kept text {name}", short(self.kept[name])):
            return "Still kept."
        self.save({x: text for x, text in self.kept.items() if x != name})
        return f"Deleted {name}."

    def clear(self, step):
        if not self.host.approve(f"Forget the {len(self.past)} copied texts"):
            return "Nothing was forgotten."
        self.did = True
        self.past.clear()
        self.found = []
        return "Forgotten. What is on the clipboard now is still there."

    def save(self, kept):
        self.did = True
        new = self.file.with_suffix(".new")     # written beside it first, so a crash never leaves half a file
        new.write_text(json.dumps(kept, ensure_ascii=False, indent=1), "utf-8")
        new.replace(self.file)
        self.kept = json.loads(self.file.read_text("utf-8"))

    def quick(self, text, window):
        if re.fullmatch(r"(?:show me |what is in )?(?:my |the )?(?:clipboard|copy) history|what (?:have i|did i) cop(?:ied|y) (?:today|so far|earlier)", text):
            return dict(do="clips", act="find")
        return None

    def around(self):
        return f"Kept texts: {', '.join(list(self.kept)[:20])}" if self.kept else ""

    def way_back(self, step):
        return None if self.did else {}         # {}: it only looked, or the user said no, so "undo that" is about what was done before it

    def told(self, step):
        return dict(find="Looked through what you copied", take="Put it back on the clipboard", keep=f"Kept as {step.get('name')}", drop=f"Dropped {step.get('name')}", clear="Forgot what you copied").get(step.get("act"), "Clips")

    def close(self):
        self.over.set()

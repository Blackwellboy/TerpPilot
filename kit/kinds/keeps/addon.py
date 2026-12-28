"""Counts things and keeps the counts. An add-on that keeps data, reads it back, and can take back its last change: change it into yours."""
import json
import re


class Addon:
    DO = {"keeps"}
    PROMPT = """
    You can keep counts of things the user names, only when the user asks for it:
    {"do":"keeps","act":"add","what":"coffee"}      one more. "n":3 is three more. "what" is always in the singular
    {"do":"keeps","act":"show"}      all counts, or one with "what". The count is told to the user by itself.
    """

    def __init__(self, host):
        self.host, self.file, self.last = host, host.data / f"{host.name}.json", None

    def read(self):
        """What is on the disk, checked: a hand or a power cut can have made anything of it."""
        if not self.file.exists():
            return {}
        try:
            had = json.loads(self.file.read_text("utf-8"))
            if isinstance(had, dict) and all(type(n) is int for n in had.values()):
                return had
        except ValueError:
            pass
        aside = self.file.with_name(f"{self.host.name}-damaged.json")       # never an empty one over it
        self.file.replace(aside)
        raise RuntimeError(f"my counts could not be read. The file is kept as {aside.name}, and the next count starts a new one")

    def write(self, counts):
        self.host.keep(self.file.name, json.dumps(counts, ensure_ascii=False, indent=1))
        if self.read() != counts:
            raise RuntimeError("the count did not get onto the disk")

    def serve(self, step, window):
        act, self.last = step.get("act"), None
        counts, what = self.read(), " ".join(str(step.get("what") or "").casefold().split())
        if act == "add":
            n = step.get("n", 1)
            if not what or len(what) > 40 or type(n) is not int or not 1 <= n <= 1000:
                raise RuntimeError("I did not get what to count")
            self.write({**counts, what: counts.get(what, 0) + n})
            self.last = dict(what=what, n=n, now=counts.get(what, 0) + n)
            return f"{what}: {self.last['now']}."
        if act == "undo":
            mark = step.get("mark")             # only TerpPilot can set it, from way_back below
            if not mark or counts.get(mark["what"]) != mark["now"]:
                raise RuntimeError("that count has changed since, so I left it")
            left = mark["now"] - mark["n"]
            self.write({**counts, mark["what"]: left} if left else {k: v for k, v in counts.items() if k != mark["what"]})
            return f"{mark['what']} is back at {left}."
        if act == "show":
            if what:
                return f"{what}: {counts.get(what, 0)}."
            return ", ".join(f"{k}: {v}" for k, v in counts.items()) + "." if counts else "Nothing is counted yet."
        raise RuntimeError("I can add to a count or show it")

    def way_back(self, step):
        """For "undo that", asked right after each serve: the step that takes back what this one did, {} when it changed nothing, or None for a change that cannot be taken back."""
        return dict(do="keeps", act="undo", mark=self.last) if self.last else None if step.get("act") == "undo" else {}

    def quick(self, text, window):
        m = re.fullmatch(r"count one more (\w{2,20})", text)
        return dict(do="keeps", act="add", what=m[1]) if m else None

    def told(self, step):
        return "Looked at the counts" if step.get("act") == "show" else "Changed a count"

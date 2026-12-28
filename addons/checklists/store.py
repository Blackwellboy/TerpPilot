"""One small file that is kept safely. The same as in the add-on streaks: it knows nothing about checklists.

    checklists.json          what counts. Written by host.keep, so a crash leaves the old one or the new one, never half of one
    checklists.before.json   the one from before the last change. It is needed when the PC lost power before Windows had really put the new one on the disk
    checklists.damaged 2026-12-25 143005.json     one that could not be read, put aside. Nothing here ever writes over it or deletes it

What cannot be opened right now is not damaged: another program holds it. Then this raises an error and writes nothing.
"""
import datetime
import json
import time


class Store:
    def __init__(self, host, name, empty, sound):
        """host: what the add-on got. empty: what a new file holds. sound(data): is all of it in the shape it should be? It may also raise ValueError, KeyError or TypeError when not."""
        self.folder, self.keep, self.name, self.empty, self.sound = host.data, host.keep, name, empty, sound
        self.file, self.before = (host.data / f"{name}{x}.json" for x in ("", ".before"))

    def read(self):
        """What is in the file, and a sentence for the user when that is not what was there before, else ""."""
        data, note = self.look(self.file)
        if data is not None:
            return data, ""
        old, more = self.look(self.before)
        if old is None and not note and not more:
            return json.loads(json.dumps(self.empty)), ""       # the first time
        note = note or f"The file {self.file.name} was gone"
        if old is None:
            return json.loads(json.dumps(self.empty)), f"{note}. There was no good copy, so I started an empty one."
        return old, f"{note}. I went back to the copy from before the last change, so that change is missing."

    def look(self, file):
        """What one file holds, or None. With a sentence when it was damaged and is put aside now."""
        raw = self.patient(lambda: file.read_bytes() if file.is_file() else None, f"{file.name} cannot be opened right now, so I changed nothing")
        if raw is None:
            return None, ""
        try:
            data = json.loads(raw.decode("utf-8-sig"))          # -sig: an editor may put a mark in front
            if self.sound(data):
                return data, ""
        except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
            pass
        at, n = f"{datetime.datetime.now():%Y-%m-%d %H%M%S}", 1
        while (aside := self.folder / f"{self.name}.damaged {at}{f' {n}' * (n > 1)}.json").exists():
            n += 1
        self.patient(lambda: file.rename(aside), f"{file.name} is damaged and cannot be put aside, so I changed nothing")
        return None, f"The file {file.name} was damaged. I put it aside as {aside.name}"

    def write(self, data, forget=False):
        """All of it or nothing, and read back. forget: something was deleted for good, so it may not stay in the copy either."""
        text = json.dumps(data, ensure_ascii=False, indent=1) + "\n"
        try:
            if old := self.patient(lambda: self.file.is_file() and self.file.read_bytes(), "it cannot be read"):
                self.keep(self.before, old)
            self.keep(self.file, text)
        except RuntimeError as e:
            raise RuntimeError(f"{self.file.name} could not be written, so nothing was changed: {e}") from e
        if self.patient(self.file.read_bytes, f"{self.file.name} was written, but cannot be read now") != text.encode("utf-8"):
            raise RuntimeError(f"{self.file.name} does not say what was written into it, so look at it before you count on this")
        if forget:
            try:
                self.keep(self.before, text)
            except RuntimeError as e:
                raise RuntimeError(f"it is deleted, but the copy {self.before.name} still has it") from e

    @staticmethod
    def patient(what, says):
        """A virus scanner or an editor may hold a file for a moment."""
        for left in range(9, -1, -1):
            try:
                return what()
            except OSError as e:
                if not left or not isinstance(e, PermissionError):
                    raise RuntimeError(says) from e
                time.sleep(.03)

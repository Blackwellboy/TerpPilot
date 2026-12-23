"""The names he is likely to say, for the ears: what is open, the folders he used last, and his apps. Whisper spells a name it was told about right.

They stay in memory and go only to the speech model on this PC, never to a voice service, a brain or a log.
"""
import re

MOST, FOLDERS, LONG = 60, 25, 28                # names in all, folders among them, letters in a name. Whisper takes about 220 word pieces
DULL = re.compile(r"(?i)\b(?:uninstall|readme|read me|help|documentation|manual|website|release notes|license|setup|updater?|report|sdk|runtime|redistributable|driver|x64|x86|64.bit|32.bit)\b")


def tidy(name):
    """A name as people say it, or nothing if nobody would say it."""
    name = re.sub(r"\.exe$", "", str(name), flags=re.I)
    name = " ".join(re.sub(r"\(.*?\)|[_,;:|\"\u2022\u200e\u200b]", " ", name).split())
    return name if 3 <= len(name) <= LONG and len(name.split()) <= 4 and re.search(r"[A-Za-z]{3}", name) and sum(c.isdigit() for c in name) < 4 and not DULL.search(name) else ""


def names(windows, folders, apps):
    """windows: (program, title), the front one first. folders: (name, when it last changed). apps: names. One line, the most likely first."""
    out = {}

    def add(name, most=MOST):
        name = tidy(name)
        if name and len(out) < most:
            out.setdefault(name.casefold(), name)
    for program, title in windows:
        add(re.split(r" [-\u2013\u2014] ", str(title))[-1])         # "notes.txt - Notepad"
        add(program)
    room = len(out) + FOLDERS
    for name, _ in sorted(folders, key=lambda x: x[1], reverse=True):
        add(name, min(room, MOST))
    for name in apps:
        add(name)
    return ", ".join(out.values())

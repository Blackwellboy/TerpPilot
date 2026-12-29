"""Windows that paint themselves: canvas.html in the separate test Chrome and board.ps1, both on the hidden desktop. The pages count for themselves what was pressed.

    TERPPILOT_LAB=sight python lab/aside.py lab/sight_test.py            a pretend brain that writes the steps it is given
    TERPPILOT_LAB=sight python lab/aside.py lab/sight_test.py claude     a real one, on the same page: does it find things by itself?
    python lab/sight_test.py rules                                   only what needs no window
"""
from here import LAB, ROOT, SCRATCH
import base64, ctypes, functools, http.server, itertools, json, random, re, statistics, subprocess, sys, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import cv2, numpy as np
import lab_chrome as lc, native, pilot, reflex, sight
from desk import Desk
from desktop import Desktop
from eyes import Eyes, Reader
from hands import Hands
from pilot import DESK, SYSTEM, TerpPilot, Window
from steps import brief, short
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:900]}", flush=True)


class Hand:
    """Stands where the brain stands. <Send> in its steps becomes the number of the thing with those words, <icon 2> that of the second icon, <edit 1> that of the first box."""
    long, name, short, slow = 10 ** 9, "hand", True, False

    def __init__(self, sees=True): self.sees, self.answers, self.heard, self.ids = sees, [], [], {}
    def ask(self, text, on_text=None, picture=None):
        self.heard.append((text, picture))
        for m in re.finditer(r'^(?:\[(\d+)\] (\w+)(?: "([^"]*)")?|(\{"id".*\}))', text, re.M):
            row = json.loads(m[4]) if m[4] else dict(id=int(m[1]), role=m[2], name=m[3] or "")
            self.ids.setdefault(row["name"] or row["role"].lower(), []).append(row["id"]) if row["id"] not in sum(self.ids.values(), []) else None
        out = self.answers.pop(0) if self.answers else 'fail "nothing left to do"'
        out = out(self) if callable(out) else out
        out = re.sub(r"<(\w+) (\d)>", lambda m: str(self.ids[m[1]][int(m[2]) - 1]), out)
        out = re.sub(r"<([^>]+)>", lambda m: str(self.ids.get(m[1], [0])[-1]), out)
        on_text(out)
        return dict(text=out, final=out, first=0, total=0)
    def gone(self): return False
    def drop(self): return False
    def close(self): pass


def letters():
    """From the words that text recognition gives to the labels. The boxes are made up, so this says nothing about how well Windows reads."""
    word, names = lambda t, x, high, wide=40: (t, x, 20 - high, wide, high), lambda *line: [t for t, _ in sight.pieces([list(line)])]
    check("the tail of a letter does not join two things: Reply and Copy, 12 pixels apart in letters of 14", names(word("Reply", 0, 13), word("Copy", 52, 13)) == ["Reply", "Copy"], names(word("Reply", 0, 13), word("Copy", 52, 13)))
    check("words of one label stay together, whatever their height", names(word("see", 0, 7), word("more", 45, 7), word("(Try", 90, 13), word("it)", 135, 13)) == ["see more (Try it)"])
    check("words that come from right to left are cut where the gap is, too", names(word("קובץ", 200, 12), word("עריכה", 120, 12)) == ["עריכה", "קובץ"], names(word("קובץ", 200, 12), word("עריכה", 120, 12)))
    for said in ("تسجيل الخروج", "שמירה בשם", "הורדת Google Chrome עכשיו", "פתח Windows 11 עכשיו"):          # as it stands on the screen, from the left
        seen = {"הורדת Google Chrome עכשיו": "עכשיו Google Chrome הורדת", "פתח Windows 11 עכשיו": "עכשיו Windows 11 פתח"}.get(said) or " ".join(said.split()[::-1])
        line = [word(t, 45 * i, 12) for i, t in enumerate(seen.split())]; check(f"{said}: read from the right, in whatever order it comes", names(*line) == names(*line[::-1]) == [said], names(*line))
    edge = lambda t, x, y=2, high=25: (t, x, y, 3, high)            # the edge of a button, read as a letter
    got = sight.pieces([[word("<", 0, 8, 8), word("Back", 14, 10), edge("|", 57), word("Next", 64, 10), word(">", 109, 8, 8), edge("|", 124), word("Cancel", 131, 10), edge("[", 175)]])
    check("the edges of buttons, read as |, part them and are no words", [t for t, _ in got] == ["< Back", "Next >", "Cancel"] and all(b[3] - b[1] < 12 for _, b in got), got)
    check("a | as high as the letters stays in its label, also one that is an I", names(word("Home", 0, 10), edge("|", 44, 9, 14), word("news", 51, 7)) == ["Home | news"] and names(edge("|", 0, 9, 14), word("can", 7, 7), word("come", 51, 7)) == ["| can come"] and names(edge("|", 0, 9, 14)) == ["|"])
    check("Chinese beside Latin, and Korean, keep their spaces", names(word("打", 0, 12, 12), word("开", 14, 12, 12), word("PDF", 32, 12)) == ["打开 PDF"] and names(word("파일", 0, 12), word("열기", 45, 12)) == ["파일 열기"])

    def read(plain, large, wide=900):
        """lines_in() with a text recognition that gives this for the picture and that for the one twice as large. All places are those in the picture."""
        def words(png):
            k, e = (1, 0) if cv2.imdecode(np.frombuffer(png, np.uint8), 1).shape[1] == wide else (2, 40)
            return [[(t, e + k * x, e + k * y, k * a, k * b) for t, x, y, a, b in line] for line in (plain if k == 1 else large)]
        return sight.lines_in(np.zeros((150, wide, 3), np.uint8), Fake(words=words), 1)
    got = read([], [[("Save", -14, 10, 40, 12), ("as", 30, 10, 14, 12)], [("ll", -9, 40, 12, 12)], [("Close", 870, 70, 40, 12)]])
    check("nothing is outside of the picture, also what was seen in the border around it", got == [[("Save", 0, 10, 26, 12), ("as", 30, 10, 14, 12)], [("Close", 870, 70, 30, 12)]], got)
    said, wrong = "File Edit Reply Forward Settings Archive Close Privacy Invoice Kettle Honey March".split(), {}
    for what in ("the larger picture loses words", "it also gives each label as a line", "it reads only the beginning of some"):
        for n in range(40):
            rng = np.random.default_rng(n); page, plain, large, i = [], [], [], 0
            for y in range(4):
                x, lines = 10, []
                page.append([])
                for _ in range(rng.integers(1, 4)):
                    label = []
                    for _ in range(rng.integers(1, 4)):
                        t = f"{said[rng.integers(len(said))]}{i}"; i += 1; label.append((t, x, 10 + 30 * y + int(rng.integers(-1, 2)), 7 * len(t), 12)); x += 7 * len(t) + 4
                    page[-1].append(label); x += int(rng.choice([14, 20, 60]))
                plain.append([t for label in page[-1] for t in label])
                for label in page[-1]:
                    left = [t if rng.random() > .25 else (t[0][:1], *t[1:3], 9, 12) if "beginning" in what else None for t in label]; left = [t for t in left if t]
                    lines.append(left) if "label" in what or not lines else lines[-1].extend(left)
                large += [x for x in lines if x]
            got = read(plain, large)
            if sorted(t for t, _ in sight.pieces(got)) != sorted(" ".join(t[0] for t in label) for row in page for label in row) or [t[0] for line in got for t in line] != [t[0] for line in plain for t in line]: wrong.setdefault(what, []).append(n)
        check(f"two readings of 40 made-up pages become one, with every label whole and in order, when {what}", what not in wrong, (len(wrong.get(what, ())), "of 40 are wrong"))
    w = Window(None, 0, 0); w.text, w.ocr = "", "Reload all\nPage12 of 30\nTotal: 4O5"
    for text, there in {"10": False, "1": False, "0": False, "3": False, "2 of 3": False, "30": True, "12": True, "page 12": True, "405": True, "reloadall": True, "Total 405": True, "+": False}.items():
        check(f"{text!r} is {'there' if there else 'not there'}: a number is the whole number", w.holds(dict(shows=text)) == there and w.holds(dict(gone=text)) != there)


def recognition_cache():
    """The same Tk picture, with one recognition pass per look at 150%."""
    from unittest.mock import Mock, patch
    frame = np.full((80, 180, 3), 255, np.uint8)
    window = Fake(at=dict(window_id=1), number=int)
    with patch.object(native, "kind", return_value="TkTopLevel"), patch.object(sight.tk, "boxes", return_value=[]):
        for first in (RuntimeError("busy"), ImportError("no reader"), []):
            watch = sight.Sight()
            watch.corner, watch.k, watch.size = (0, 0), 1.0, 1.5
            watch.shot = lambda w: frame.copy()
            reader = Fake(words=Mock(side_effect=[first, [[("Options", 30, 20, 75, 20)]]]))
            watch.look(window, reader)
            check("one read, with the picture still available", reader.words.call_count == 1 and
                  not watch.words and np.array_equal(watch.read, frame))
            watch.look(window, reader)
            watch.look(window, reader)
            if isinstance(first, Exception):
                check("recognition recovers on the next look and caches the result",
                      reader.words.call_count == 2 and watch.words == "Options", first)
            else:
                check("a successful blank reading stays cached", reader.words.call_count == 1 and not watch.words)


def rules():
    recognition_cache()
    for text, step in {'point "the star" 12': dict(do="point", target="the star", id=12), 'point "a 5" at 412,300': dict(do="point", target="a 5", at=[412, 300]),
                       'point "the star" [412, 300]': dict(do="point", target="the star", at=[412, 300]), 'point "the printer icon"': dict(do="point", target="the printer icon")}.items():
        check(f"reads {text}", short(text) == step and short(brief(step)) == step, short(text))
    line = lambda *w: [(t, x, 10, wide, 12) for t, x, wide in w]
    check("a wide gap parts a menu", [t for t, _ in sight.pieces([line(("File", 0, 20), ("Edit", 40, 20), ("Save", 80, 25), ("as", 109, 12))])] == ["File", "Edit", "Save as"])
    check("0 and O, 1 and l are the same in a picture", sight.loose("Bin: O I1") == sight.loose("bin: 0 il") or sight.loose("Count: 10") == sight.loose("Count: lO"))
    letters()
    w = Window(None, 0, 0); w.painted = w.rows = {n: dict(id=n, role=r, label=t, value="", seen=True, look=0) for n, (r, t) in enumerate([("Button", "Send"), ("Text", "Delete"), ("Text", "Ada"), ("Icon", ""), ("Edit", "Send to")])}
    L = TerpPilot(None, None, None); L.typed = None; w.at = dict(window_id=0); w.app = "x"
    # Native controls can become readable while an approval is on screen.
    # A vanished OCR number is not permission to guess a coordinate.
    view = sight.Sight()
    popup = Fake(painted=dict(w.painted), body=[])
    for command in (dict(do="click", id=0), dict(do="point", id=0, target="Send", at=[10, 20])):
        popup.painted[0] = w.painted[0]
        check("the question has a visible target", view.scene(command, popup)[0][:2] == ["Button", "Send"])
        popup.painted.pop(0)
        try:
            view.scene(command, popup)
        except ValueError as e:
            check("a missing target invalidates the question", "changed" in str(e) and "look again" in str(e), e)
        else:
            check("a missing target cannot become a point", False)
    ask = lambda **s: bool(L.risk(s, w))
    check("painted words that send or delete ask first", ask(do="click", id=0) and ask(do="click", id=1) and not ask(do="click", id=2) and not ask(do="click", id=4))
    check("so do icons, by what the brain calls them", all(ask(do="point", id=3, target=t) for t in ("the bin", "the trash can", "the paper plane", "the arrow that sends", "the cross that removes Ada", "the shopping cart to check out")) and not ask(do="point", id=3, target="the gear"))
    row = lambda *names, high=12: [(t, x, 10, high, high) for t, x in names]         # Windows gives Chinese and Japanese character by character
    for text, name in (("删除", "Delete"), ("削除", "Delete"), ("送信", "Send")):
        label = sight.pieces([row(*((t, 10 + 14 * i) for i, t in enumerate(text)))])[0][0]; w.painted[5] = dict(id=5, role="Button", label=label, value="", seen=True, look=0)
        check(f"{text}, {name}, is one word again, and asks first", label == text and ask(do="click", id=5), label)
    del w.painted[5]
    check("a harmless name does not hide what is written there", ask(do="point", id=1, target="the second button"))
    w.painted[4]["value"] = "Delete this conversation"
    check("nor does a wide button that looks like a box", ask(do="click", id=4) and ask(do="point", id=4, target="the wide one"))
    for says in ("Permanently delete this project and all files", "De1ete all of your photos and albums", "Alle Dateien in diesem Projekt endgültig löschen", "Send this message to all 240 members"):
        w.painted[4]["value"] = says
        check(f"however long its words are: {says}", ask(do="click", id=4) and ask(do="point", id=4, target="the wide one"))
    w.painted[4]["value"] = "The garden opens at ten and the tea is ready"
    check("a box he wrote a sentence in is pressed at once", not ask(do="click", id=4) and not ask(do="point", id=4, target="the wide one"))
    class Gone(sight.Sight):                        # its window changes once and then gives no picture any more, though it is still there
        size, n = 1.0, 0
        def shot(self, window):
            self.n += 1
            if self.n > 1: raise OSError("no picture")
            return np.full((90, 90, 3), 255, np.uint8)
    class Wide(sight.Sight):                        # a wide window with 60 buttons that paints itself
        size, k, corner, at = 1.0, 1.0, (0, 0), [(60 + 400 * (i % 10), 60 + 200 * (i // 10)) for i in range(60)]
        def shot(self, window):
            page = np.full((1300, 4100, 3), 255, np.uint8)
            for i, (x, y) in enumerate(self.at): cv2.rectangle(page, (x, y), (x + 200, y + 60), (200, 120, 40) if i in self.pressed else (225, 225, 225), -1); cv2.rectangle(page, (x, y), (x + 200, y + 60), (90, 90, 90), 2)
            return page
    s, count = Wide(), itertools.count(1); w.number = lambda n: n; s.pressed = {}; words = Fake(words=lambda png: [[(f"Open {i}", x + 60, y + 20, 80, 20)] for i, (x, y) in enumerate(s.at)]); real, runs = sight.differ, []
    s.look(w, words); had = {r["label"]: (i, r["look"]) for i, r in s.rows.items()}; s.pressed = {7}; sight.differ = lambda a, b: runs.append(1) or real(a, b); t = time.perf_counter()
    try: s.look(w, words)
    finally: sight.differ = real
    ms = 1000 * (time.perf_counter() - t); now = {r["label"]: (i, r["look"]) for i, r in s.rows.items()}
    check("only the button that looks different counts as changed, and all keep their numbers", len(had) >= 60 and had.keys() == now.keys() and [x for x in now if now[x] != had[x]] == ["Open 7"] and now["Open 7"] == (had["Open 7"][0], 1), {x: (had.get(x), now[x]) for x in now if now[x] != had.get(x)})
    check("the two pictures are compared once, not for each of the 60", len(runs) == 1, (len(runs), round(ms)))
    class Drawn:                                    # a window as it is painted, at any display scaling: what stands where is known, so nothing has to be read
        def __init__(self, s, paper=(255, 255, 255), wide=640, high=360): self.s, self.page, self.words = s, np.full((round(high * s), round(wide * s), 3), paper, np.uint8), []
        def at(self, *v): return tuple(round(x * self.s) for x in v)
        def box(self, x, y, wide, high, line=(150, 150, 150), fill=None):
            a, b = self.at(x, y), self.at(x + wide, y + high)
            if fill: cv2.rectangle(self.page, a, b, fill, -1)
            if line: cv2.rectangle(self.page, a, b, line, round(self.s))
            return self
        def line(self, *points, ink=(40, 40, 40), thick=1.5): cv2.polylines(self.page, [np.array([self.at(*p) for p in points])], False, ink, round(thick * self.s), cv2.LINE_AA); return self
        def text(self, text, x, y, ink=(40, 40, 40), read=True):
            big = .42 * self.s; (wide, high), tail = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, big, round(self.s)); a, b = self.at(x, y)
            cv2.putText(self.page, text, (a, b + high), cv2.FONT_HERSHEY_SIMPLEX, big, ink, round(self.s), cv2.LINE_AA)
            if read: self.words.append((text, (a, b - 1, a + wide, b + high + (1 + tail // 2 if set(text) & set('gjpqy') else 1))))        # with the tail of a g, as text recognition gives it
            return self
        def things(self): return sight.things(self.page, self.words, self.s)
        def seen(self): return [t[:3] for t in self.things()]
    every = lambda draw: {s: d.seen() for s in (1.0, 1.25, 1.5, 2.0) for d in [Drawn(s)] if draw(d) or True}
    def everywhere(name, draw, want):
        seen = every(draw); wrong = {s: x for s, x in seen.items() if x != want}
        check(name, not wrong, wrong)
    T, B, E = lambda t: ("Text", t, ""), lambda t: ("Button", t, ""), lambda v="", n="": ("Edit", n, v)
    files = [("Notes", "2 KB"), ("Garden", "14 KB"), ("Budget", "9 KB")]
    def table(d, cells=False):
        for n, (name, size) in enumerate(files):
            d.box(-2 if not cells else 20, 40 + 28 * n, 700 if not cells else 300, 28); cells and d.box(320, 40 + 28 * n, 200, 28); d.text(name, 34, 49 + 28 * n).text(size, 334, 49 + 28 * n)
    cells = [T(t) for row in files for t in row]
    everywhere("the cells of a table row are pressed one by one", table, cells)
    everywhere("also with lines between the columns", lambda d: table(d, True), cells)
    rack = Drawn(1.0, (199, 197, 195), 200, 200)
    for n, name in enumerate(("Gate", "Comp", "", "")): rack.box(6, 68 + 17 * n, 69, 14, (165, 162, 159), (214, 213, 211)); name and rack.words.append((name, (11, 72 + 17 * n, 30, 79 + 17 * n)))
    check("a small slot with its words close to the left end is a thing of its own, and not what lies around several of them", rack.seen()[:2] == [B("Gate"), B("Comp")], rack.seen())
    def tiles(d):
        for n, name in enumerate(("Teas", "Cake", "Milk", "Send")): d.box(20 + 150 * n, 40, 120, 86, None, (210, 170, 120)); [d.text(t, 80 + 150 * n - cv2.getTextSize(t, cv2.FONT_HERSHEY_SIMPLEX, .42, 1)[0][0] / 2, y) for t, y in ((name, 62), ("2.60", 86))]
    everywhere("four large tiles of one size are buttons with all their words", tiles, [B(f"{t} 2.60") for t in ("Teas", "Cake", "Milk", "Send")])
    many = Drawn(1.0); [cv2.circle(many.page, (20 + 40 * x, 20 + 40 * y), 8, (60, 60, 60), 2) for x in range(15) for y in range(8)]
    check("120 icons are all found, not the largest 60", sum(t[0] == "Icon" for t in many.things()) == 120, len(many.things()))
    def bin_row(d): table(d); d.text("Delete", 480, 77)
    everywhere("a word that deletes stays a button in a row", bin_row, cells[:4] + [B("Delete")] + cells[4:])
    def chosen(d):
        for n, name in enumerate(("Inbox", "Outbox", "Drafts")): n == 1 and d.box(10, 40 + 30 * n, 200, 30, None, (225, 225, 225)); d.text(name, 24, 50 + 30 * n)
    everywhere("the line that is selected in a list is no box to write in", chosen, [T("Inbox"), T("Outbox"), T("Drafts")])
    everywhere("a card with a button in it is not one large button", lambda d: d.box(20, 30, 560, 60).text("Night light", 36, 52).box(480, 44, 80, 30).text("Change", 494, 53), [T("Night light"), B("Change")])
    everywhere("two boxes side by side, on a bar of another grey", lambda d: d.box(-2, -2, 700, 60, None, (243, 243, 243)).box(20, 14, 250, 28, fill=(255, 255, 255)).text("Projects", 30, 23).box(274, 14, 160, 28, fill=(255, 255, 255)).box(440, 14, 70, 28).text("Open", 458, 23), [E("Projects"), E(), B("Open")])
    everywhere("a grey box without a line, and a short number in a small one", lambda d: d.text("Street", 20, 38).box(90, 28, 220, 32, None, (238, 238, 238)).box(330, 28, 60, 32).text("5", 338, 39), [T("Street"), E("", "Street"), E("5")])
    everywhere("a list to choose from is a button, by the arrow at its end", lambda d: d.box(20, 30, 200, 30).text("Norway", 30, 40).line((200, 43), (204, 47), (208, 43)), [B("Norway")])
    everywhere("buttons that share their edges stay buttons", lambda d: [d.box(20 + 60 * x, 30 + 40 * y, 60, 40).text(str(3 * y + x + 1), 46 + 60 * x, 45 + 40 * y) for y in range(3) for x in range(3)], [B(str(n)) for n in range(1, 10)])
    def notes(d): d.text("Notes", 20, 20).box(20, 40, 300, 110).text("Write here", 30, 50)
    everywhere("a box for several lines", notes, [T("Notes"), E("Write here", "Notes")])
    def sheet(d):
        for y in range(8):
            for x in range(6): d.box(100 * x, 24 * y, 100, 24)
        d.text("Total", 6, 7)
    everywhere("the empty cells of a spreadsheet are not listed", sheet, [T("Total")])
    red, accent, paper = (40, 40, 210), (190, 100, 0), (255, 255, 255)
    def ticks(d):
        d.box(20, 20, 16, 16).text("Hidden", 44, 22).box(20, 50, 16, 16, accent, accent).line((23, 58), (26, 61), (32, 54), ink=paper).text("Wide", 44, 52)
        for y, n in (80, "Small"), (110, "Large"): cv2.circle(d.page, d.at(28, y + 8), round(8 * d.s), accent if n == "Large" else (150, 150, 150), -1 if n == "Large" else round(d.s), cv2.LINE_AA); d.text(n, 44, y + 2)
        cv2.circle(d.page, d.at(28, 118), round(3.5 * d.s), paper, -1, cv2.LINE_AA)
    everywhere("tick boxes and radio buttons, on and off", ticks, [x for n in ("Hidden", "Wide", "Small", "Large") for x in [("CheckBox", n, ""), T(n)]])
    minus = every(lambda d: d.box(20, 20, 16, 16, red, red).line((24, 28), (32, 28), ink=paper, thick=2).text("Ada", 44, 22))
    check("a red minus beside a name is no tick box: it has to be named before it is pressed", all(x == [("Icon", "", ""), T("Ada")] for x in minus.values()), minus)
    unread = every(lambda d: d.box(20, 20, 130, 30).text("Delete", 62, 29, read=False))
    check("a button whose words could not be read is no empty box, which would not ask", all(x and "Edit" not in {t[0] for t in x} for x in unread.values()), unread)
    dark = [d.seen() for d in [Drawn(1.25, (32, 32, 32))] if table(d) or d.box(20, 150, 220, 30, None, (51, 51, 51)).box(260, 150, 90, 30, None, (255, 194, 76)).text("Share", 284, 160)]
    check("the same in a dark window", dark == [cells + [E(), B("Share")]], dark)
    def asks_at(d, x, y):
        w.painted = w.rows = {n: dict(id=n, role=r, label=t, value=v, seen=True, look=0) for n, (r, t, v, _) in enumerate(d.things())}
        return [ask(do="click", id=n) for n, t in enumerate(d.things()) if sight.holds(t[3], d.at(x, y))]
    def rows_of(d, word="Delete"): table(d); d.text(word, 480, 77).box(20, 150, 300, 30, None, (235, 235, 235)).text(word, 30, 160).box(20, 200, 100, 30).text(word, 42, 210); return d
    asked = {(s, word): [asks_at(rows_of(Drawn(s), word), *p) for p in ((500, 82), (50, 165), (60, 215))] for s in (1.0, 1.5) for word in ("Delete", "Send")}
    check("Delete and Send ask in a row, at the left end of a wide box and on a button", all(x == [[True]] * 3 for x in asked.values()), asked)
    half = Drawn(1.5); half.text("Name", 20, 20); found = sight.things(half.page, half.words, 1.5, [(900, 520, 1100, 580), (-60, 300, 200, 340), (2000, 90, 2200, 130)])
    check("a field that lies half outside of the window stops nothing", ("Text", "Name", "") in [t[:3] for t in found], found)
    big = Drawn(1.0, wide=2560, high=1440); [big.box(40 + 250 * x, 20 + 46 * y, 200, 30).text("Open it", 90 + 250 * x, 30 + 46 * y) for x in range(10) for y in range(30)]
    t = time.perf_counter(); n = len(big.things()); ms = 1000 * (time.perf_counter() - t)
    check("300 buttons in a picture of 2560 x 1440 are found, and not one after the other", n == 300 and ms < 1500, (n, round(ms)))
    numbers_and_places()
    out = []; w.at = dict(window_id=ctypes.windll.user32.GetDesktopWindow())
    t = threading.Thread(target=lambda: out.append(Gone().after(w, (np.zeros((90, 90, 3), np.uint8), np.zeros((90, 90), bool)), wait=.3)), daemon=True); t.start(); t.join(5)
    check("a window that gives no picture any more is not waited for without end", out == ["elsewhere"], out)
    shown(); places(w)


def shown():
    """What counts as standing in a picture that was read."""
    w = Window(None, 0, 0); w.text = ""; w.heard = lambda: None; w.busy = lambda: False
    w.ocr = "Conversation with Maya\nWrite to the others\nYes entries: 1O min left\nPorchis on\nIn vo ice 2l"
    yes, no = lambda t: w.holds(dict(shows=t)), lambda t: w.holds(dict(gone=t))
    check("words are found although spaces were lost or came in, and 0 was read as O", all(map(yes, ("Porch is on", "invoice 21", "10 min", "with maya", "conversation with may", "left Porch is"))), [t for t in ("Porch is on", "invoice 21", "10 min", "with maya", "conversation with may", "left Porch is") if not yes(t)])
    check("a word that only comes together from the ends of two others does not stand there", not yes("Theo") and not yes("sent") and no("Theo") and no("sent"), (yes("Theo"), yes("sent")))
    w.ocr = "\u8a2d\u5b9a\u3092\u4fdd \u5b58\u3057\u307e \u3057\u305f\u3002"
    check("Japanese has no spaces between its words, so where the reading puts them says nothing", yes("\u4fdd\u5b58\u3057\u307e\u3057\u305f") and not no("\u4fdd\u5b58\u3057\u307e\u3057\u305f") and not yes("\u524a\u9664\u3057\u307e\u3057\u305f"))


def places(w):
    """Which thing a number, a place and a name mean, when windows move, lists get longer and monitors differ. Nothing here opens a window."""
    class U:                                        # one window: where its inside is, whether it is mirrored, what it knows about scaling
        x, y, wide, high, mirror, own, aware = -1900, -300, 800, 600, False, 96, 2
        def __getattr__(self, name): return getattr(real, name)
        def GetClientRect(self, h, r): r._obj.right, r._obj.bottom = self.wide, self.high; return 1
        def ClientToScreen(self, h, p): p._obj.x, p._obj.y = self.x + self.wide - p._obj.x if self.mirror else self.x + p._obj.x, self.y + p._obj.y; return 1
        def MapWindowPoints(self, h, to, r, n):     # of a mirrored one Windows changes left and right, if it gets both corners at once
            b = r._obj; b.left, b.right = (self.x + self.wide - b.right, self.x + self.wide - b.left) if self.mirror and n == 2 else (self.x + b.left, self.x + b.right); b.top += self.y; b.bottom += self.y; return 1
        def MonitorFromWindow(self, h, how): return 1
        def GetDpiForWindow(self, h): return self.own
        def GetWindowDpiAwarenessContext(self, h): return 7
        def GetAwarenessFromDpiAwarenessContext(self, x): return self.aware
    class C:                                        # a monitor at 150 %
        def __getattr__(self, name): return getattr(ctypes, name)
        windll = Fake(user32=ctypes.windll.user32, shcore=Fake(GetDpiForMonitor=lambda m, kind, x, y: setattr(x._obj, "value", 144) or 0))
    real, was = native.u, (native.u, native.c); native.u, native.c = U(), C()
    try:
        plain = native.inside(5); native.u.mirror = True
        check("the inside of a window left of and above the main monitor, also of a mirrored one in Arabic", plain == native.inside(5) == (-1900, -300, -1100, 300), (plain, native.inside(5)))
        grown = []
        for native.u.own, native.u.aware in ((96, 0), (120, 1), (144, 2), (120, 2), (0, 0)): grown.append(native.stretch(5))
        native.u.own, native.u.aware = 96, 0; it = Window(None, 5, 5); it.rows = {1: dict(role="Text", label="Saved.", frame=dict(x=0, y=0, w=90, h=20)), 2: dict(role="Button", label="Fine", frame=dict(x=0, y=40, w=90, h=30))}; had = []
        for native.u.wide, native.u.high in ((630, 540), (1500, 900)): had.append(bool(it.paints(())))         # 420 by 360 and 1000 by 600 before Windows enlarges them
        check("a small message of an old program is not taken for one that paints itself because Windows enlarges it", had == [False, True], had)
        check("a program that only knows the scaling of the main monitor (125 %) is enlarged on one at 150 %, one that knows each is not", grown == [1.5, 1.2, 1.0, 1.0, 1.0], grown)
    finally: native.u, native.c = was
    class Page(sight.Sight):                        # a list with a mark for each line, or whatever stands in "drawn": (words or "", x, y)
        size, k, corner, window_corner, drawn = 1.3, 1.0, (50, 90), (50, 60), []
        def shot(self, window):
            page = np.full((400, 600, 3), 255, np.uint8)
            for t, x, y in self.drawn:
                if t: cv2.putText(page, t[:8], (x, y + 11), cv2.FONT_HERSHEY_SIMPLEX, .4, (0, 0, 0), 1)
                else: cv2.circle(page, (x + 7, y + 6), 7, (40, 40, 200), -1)
            return page
        def look(self, window, reader=None):
            super().look(window, Fake(words=lambda png: [[(t, x, y, 60, 12)] for t, x, y in self.drawn if t])); window.painted = window.rows = dict(self.rows); return self
        def number(self, x, y): return next((i for i, r in self.rows.items() if abs(r["box"][0] - x) < 5 and abs(r["box"][1] - y) < 5 and not r["label"]), None)
        def move(self, x, y): self.corner, self.window_corner = (self.corner[0] + x, self.corner[1] + y), (self.window_corner[0] + x, self.window_corner[1] + y)
    was = w.at, w.painted, w.rows, getattr(w, "look", None); w.at = dict(window_id=0)
    def begin(*drawn):
        s = Page(); s.drawn = list(drawn); s.look(w); w.look = lambda: s.look(w); return s
    def ready(s, n):
        try: return s.ready(w, w.painted[n])[0]
        except ValueError as e: return str(e)
    try:
        bar = [("", 100 + 28 * i, 40) for i in range(5)]; s = begin(*bar); had = [s.number(x, y) for _, x, y in bar]; s.move(28, 0); s.drawn.append(("Saved", 300, 300)); s.look(w)
        check("a window that he moved by one button keeps the numbers of its buttons", None not in had and [s.number(x, y) for _, x, y in bar] == had, (had, [s.number(x, y) for _, x, y in bar]))
        lines = lambda *names: [z for i, n in enumerate(names) for z in ((n, 60, 60 + 40 * i), ("", 300, 60 + 40 * i))]
        s = begin(*lines("Ada", "Theo", "Maya")); theo = s.number(300, 100); s.drawn = lines("Priya", "Ada", "Theo", "Maya"); r = ready(s, theo)
        check("the bin of a line is pressed where that line is now, when another one came above it", isinstance(r, dict) and r["id"] == theo and abs(r["box"][1] - 140) < 5, r)
        s = begin(*lines("Ada", "Theo", "Maya")); theo = s.number(300, 100); s.drawn = lines("Ada", "Maya"); r = ready(s, theo)
        check("nor when its line is gone and the next one has moved up", isinstance(r, str) and "changed" in r, r)
        links = lambda *names: [z for i, n in enumerate(names) for z in ((n, 60, 60 + 40 * i), ("Edit", 300, 60 + 40 * i))]
        s = begin(*links("Ada", "Theo", "Maya")); theo = next(i for i, r in s.rows.items() if r["label"] == "Edit" and r["box"][1] == 100); s.drawn = links("Priya", "Ada", "Theo", "Maya"); r = ready(s, theo)
        check("the same for words that stand on every line", isinstance(r, dict) and r["id"] == theo and r["box"][1] == 140, r)
        s = begin(*lines("Ada", "Theo", "Maya")); n = s.number(300, 100); s.drawn = lines("Ada", "Theo", "Maya") + [("Online", 450, 20)]; r = ready(s, n)
        check("news elsewhere in the window does not stop it", isinstance(r, dict) and r["id"] == n, r)
        s = begin(("June 2026", 60, 60), ("", 160, 60), ("", 30, 60)); n = s.number(160, 60); s.drawn[0] = ("July 2026", 60, 60); r = ready(s, n)
        check("an arrow beside a month can be pressed again when the month has changed", isinstance(r, dict) and r["id"] == n, r)
        box = lambda n, role, label, *b: (n, dict(id=n, role=role, label=label, value="", box=b, at=b, look=0, read=1))
        s = begin(("Ada", 60, 60)); s.given = s.read; rows = dict([box(1, "Button", "Cancel all", 100, 100, 200, 130), box(2, "Button", "Pay", 203, 100, 240, 130), box(3, "Edit", "Search", 100, 200, 300, 230), box(4, "Icon", "", 280, 208, 294, 222)]); s.told(rows); s.stood = {i: r["box"] for i, r in rows.items()}
        at = lambda *p: s.spot(dict(target="that", at=p), rows)["id"]
        def unsure(*p):
            try: return f"it took {at(*p)}"
            except ValueError as e: return str(e)
        check("a place in one button is not the smaller one beside it", (at(198, 115), at(238, 115)) == (1, 2), (at(198, 115), at(238, 115)))
        check("and one in the gap between the two is asked about", "between" in unsure(202, 115), unsure(202, 115))
        check("a little beside a small icon in a box still means the icon", at(277, 215) == 4 and at(150, 215) == 3, (at(277, 215), at(150, 215)))
        def named(what, **more):
            try: return s.spot(dict(target=what), dict(rows, **more), Fake(find=lambda *a: None))["id"]
            except ValueError as e: return str(e)
        check("words that stand there once need no number and no pointing model", named("cancel All") == 1 and named("+") != 4, (named("cancel All"), named("+")))
        check("words that stand there twice do", "nothing on screen" in str(named("Pay", other=rows[2])), named("Pay", other=rows[2]))
    finally: w.at, w.painted, w.rows, w.look = was


class Screens:
    """What Windows does with one window on screens of different scaling, as its documentation has it, asked by a program that follows every screen (v2), as TerpPilot does.
    An app that does not follow is drawn at the scaling it knows and enlarged: learn.microsoft.com/windows/win32/hidpi/high-dpi-desktop-application-development-on-windows.
    GetDpiForWindow: 96 for one that ignores scaling (0), the main screen's for one that looks once (1), the window's screen for one that follows (2).
    MapWindowPoints turns the two corners of a rectangle round when the window is laid out from right to left, ClientToScreen does not.
    driver: 83 gives the picture of an enlarged app small, in a black one, 85 enlarges it. Both cut off the frame nobody sees and one pixel more, and count a press from there."""

    def __init__(self, box, screen, aware=2, main=96, own=None, head=30, border=7, rtl=False, driver=85, ground=235, spots=()):
        self.box, self.screen, self.aware, self.rtl, self.driver, self.taps = box, screen, aware, rtl, driver, []
        self.dpi = (96, main, own or screen)[aware]; self.k = 1 if aware == 2 else screen / self.dpi
        edge = lambda v: round(v * screen / 96)
        l, t, r, b = box; self.dwm = l + edge(border), t, r - edge(border), b - edge(border)
        self.client = self.dwm[0], t + edge(head), self.dwm[2], self.dwm[3]
        self.wide, self.high = round((r - l) / self.k), round((b - t) / self.k)
        page = np.zeros((self.high, self.wide, 3), np.uint8); put = lambda b, c: cv2.rectangle(page, tuple(int(np.ceil((v - (l, t)[i % 2]) / self.k)) for i, v in enumerate(b[:2])), tuple(int((v - (l, t)[i % 2]) / self.k) - 1 for i, v in enumerate(b[2:])), c, -1)
        put(self.dwm, (90, 90, 90)); put(self.client, (ground,) * 3); self.spots = []
        for fx, fy in spots:                    # things to press, 16 x 16 at 100 %, by where they are in the window
            x, y = self.client[0] + fx * (self.client[2] - self.client[0]), self.client[1] + fy * (self.client[3] - self.client[1]); e = 8 * self.dpi / 96 * self.k
            put((x - e, y - e, x + e, y + e), (40, 40, 200)); self.spots.append((x, y))
        self.page = page
        fill = lambda p, *v: [setattr(p._obj, n, x) for n, x in zip(("left", "top", "right", "bottom"), v)] and 1
        def paper(dc, head, a, bits, b, d): self.sheet = np.zeros((2 ** 32 - head[2], head[1], 4), np.uint8); bits._obj.value = self.sheet.ctypes.data; return 1
        def draw(*_): h, v = min(self.high, len(self.sheet)), min(self.wide, self.sheet.shape[1]); self.sheet[:h, :v, :3] = page[:h, :v]; return 1
        def monitor(h, n, x, y): x._obj.value = y._obj.value = screen; return 0
        def one(h, p): p._obj.x, p._obj.y = self.client[2] - p._obj.x if rtl else self.client[0] + p._obj.x, self.client[1] + p._obj.y; return 1
        def both(h, to, p, n): r = p._obj; w, x = r.right, self.client[0]; return fill(p, x, self.client[1], x + w, self.client[1] + r.bottom)
        self.u = Fake(GetWindowRect=lambda h, p: fill(p, *box), GetClientRect=lambda h, p: fill(p, 0, 0, self.client[2] - self.client[0], self.client[3] - self.client[1]), ClientToScreen=one, MapWindowPoints=both, MonitorFromWindow=lambda h, n: 1,
                      GetDpiForWindow=lambda h: self.dpi, GetWindowDpiAwarenessContext=lambda h: 1, GetAwarenessFromDpiAwarenessContext=lambda x: aware, GetWindowDC=lambda h: 1, PrintWindow=draw, ReleaseDC=lambda *a: 1)
        self.g = Fake(CreateCompatibleDC=lambda d: 1, CreateDIBSection=paper, SelectObject=lambda *a: 1, DeleteObject=lambda *a: 1, DeleteDC=lambda *a: 1)
        self.dll = Fake(shcore=Fake(GetDpiForMonitor=monitor), dwmapi=Fake(DwmGetWindowAttribute=lambda h, n, p, s: fill(p, *self.dwm) and 0))

    def call(self, name, x=0, y=0, max_image_dimension=0, **_):
        l, t, r, b = self.dwm[0] + 1, self.dwm[1] + 1, self.dwm[2] - 1, self.dwm[3] - 1
        if name == "click": self.taps.append((l + x, t + y)); return dict(ok=True, text="")
        wide, high = self.box[2] - self.box[0], self.box[3] - self.box[1]; full = np.zeros((high, wide, 3), np.uint8)
        if self.driver >= 84: full = cv2.resize(self.page, (wide, high), interpolation=cv2.INTER_LINEAR)
        else: h, v = min(high, self.high), min(wide, self.wide); full[:h, :v] = self.page[:h, :v]
        full = full[t - self.box[1]:b - self.box[1], l - self.box[0]:r - self.box[0]]
        if max_image_dimension and max(full.shape) > max_image_dimension: f = max_image_dimension / max(full.shape); full = cv2.resize(full, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
        return dict(ok=True, text="", image=base64.b64encode(cv2.imencode(".png", full)[1]).decode())

    def there(self):
        import contextlib, strokes; from unittest.mock import patch
        out = contextlib.ExitStack()
        for a in (patch.object(native, "u", self.u), patch.object(strokes, "u", self.u), patch.object(strokes, "g", self.g), patch.object(sight, "u", self.u), patch.object(ctypes, "windll", self.dll)): out.enter_context(a)
        return out

    def off(self, web):
        """Every thing found in the picture and pressed: how many pixels of the screen the worst press is beside its middle. Nothing found counts as 999."""
        s, w, far = sight.Sight(), Fake(at=dict(window_id=7), canvas=None, hands=self), 0
        if web: w.tap = lambda x, y: self.taps.append((x, y))
        with self.there():
            page = s.shot(w); n, _, stats, _ = cv2.connectedComponentsWithStats(cv2.inRange(page, (0, 0, 140), (100, 100, 255)))
            found = [(x, y, x + a, y + b) for x, y, a, b, _ in stats[1:n].tolist()]
            for x, y in self.spots:
                self.taps.clear(); [s.press(w, dict(box=b)) for b in found]
                far = max(far, min((max(abs(tx - x), abs(ty - y)) for tx, ty in self.taps), default=999))
        return far, s.size


def guesses():
    """Icons that are named by their shape (glyphs.py), for a brain without eyes: told as a guess, never instead of words, never one of two, and no way around a yes."""
    with np.load(Path(LAB) / "glyphs_test.npz") as z: packed, known = z["pictures"], [x.split()[0] + ":" + x.split()[1] for x in str(z["icons"]).split("\n")]
    def paste(page, name, x, y):
        a = packed[known.index("heroicons:" + name)]; ink = (np.stack([a >> 4, a & 15], -1).reshape(24, 24) / 15)[..., None]; part = page[y:y + 24, x:x + 24]; part[:] = (part * (1 - ink)).astype(np.uint8)
    class Painted(sight.Sight):
        size, k, corner = 1.0, 1.0, (0, 0)
        def shot(self, window):
            page = np.full((400, 700, 3), 250, np.uint8)
            for name, x, y in self.icons: paste(page, name, x, y)
            return page
    count = itertools.count(1)
    def shown(icons, words=(), sees=False, kind=Window, w=None):
        w = w or kind(None, 0, 0); w.at, w.app, w.title, w.sees, w.short, w.blind, w.options, w.number = dict(window_id=0), "x", "Paint", sees, False, True, {}, lambda n: next(count); w.labels = []
        w.sight = getattr(w, "sight", None) or Painted(); w.sight.icons = icons
        w.sight.look(w, Fake(words=lambda png: [[(t, x, y, 10 * len(t), 14)] for t, x, y in words])); w.painted = w.rows = dict(w.sight.rows); w.ocr = w.sight.words
        return w
    L = TerpPilot(None, None, None); L.typed = None; L.goal = L.spoken = "x"
    of = lambda w, guess: next((i for i, r in w.painted.items() if r.get("guess") == guess), None)
    ask = lambda w, guess, target: L.risk(dict(do="point", id=of(w, guess), target=target), w)
    def refused(w, **step):
        try: return L.spot(dict(dict(do="point", target="it"), **step), w, None)[0]["id"] and ""
        except Exception as e: return str(e)
    tools = [("cog-6-tooth", 40, 40), ("magnifying-glass", 140, 40), ("trash", 240, 40), ("beaker", 340, 40)]
    w = shown(tools, [("Hello", 40, 200)]); told = w.describe(); gear, glass, bin_, none = (of(w, g) for g in ("settings", "search", "bin", ""))
    check("icons get a guess by their shape, and one that is not known gets none", None not in (gear, glass, bin_, none) and w.painted[none]["role"] == "Icon", {i: (r["role"], r["guess"]) for i, r in w.painted.items()})
    check("a brain without eyes is told what an icon looks like, as a guess", f'{{"id":{gear},"role":"Icon","name":"","looks_like":"settings"}}' in told and "only a guess" in told, told)
    check("and not of the one that nothing is known about", f'"id":{none},' not in told and "Other icons are not listed" in told, told)
    blank = shown([("beaker", 340, 40)], [("Hello", 40, 200)]).describe()
    check("where no icon has a guess, everything is as it was", '"Icon"' not in blank and "looks" not in blank and " Icons are not listed, because you cannot see the picture." in blank, blank)
    eyes = shown(tools, [("Hello", 40, 200)], True).describe(); check("a brain that sees is told nothing of it", "looks" not in eyes and eyes.count('"Icon"') == 4, eyes)
    check("the gear is pressed without a question", not ask(w, "settings", "the gear") and not refused(w, id=gear) and not refused(w, target="the gear icon"), (ask(w, "settings", "the gear"), refused(w, id=gear)))
    check("a bin asks, whatever the brain calls it, with eyes or without", all("looks like bin" in (ask(x, "bin", "the gear") or "") for x in (w, shown(tools, (), True))), ask(w, "bin", "the gear"))
    check("a name that asks by itself still does, and says no more than before", ask(w, "settings", "the bin") == "the bin" and ask(w, "bin", "the bin") == "the bin", ask(w, "bin", "the bin"))
    for guess in ("send", "share"): w.painted[gear]["guess"] = guess; check(f"so does what looks like {guess}", ask(w, guess, "the star")); w.painted[gear]["guess"] = "settings"
    w.painted[gear]["guess"] = "minus"; asks = bool(ask(w, "minus", "the minus")); w.sees = True; check("without eyes a minus asks too, because it may take something away", asks and not ask(w, "minus", "the minus")); w.sees = False
    w.painted[gear]["guess"] = "up"; L.typed = "Message", "hello"; check("and any arrow while a text waits to be sent", ask(w, "up", "the up button")); L.typed = None; w.painted[gear]["guess"] = "settings"
    two = shown([("trash", 40, 40), ("trash", 40, 140), ("cog-6-tooth", 240, 40)], [("Hello", 340, 200)]); told = two.describe(); same = [i for i, r in two.painted.items() if r["guess"] == "bin"]
    check("of two that look the same none is offered, and it is said", len(same) == 2 and not any(f'"id":{i},' in told for i in same) and "2 icons look like bin" in told and '"looks_like":"settings"' in told, told)
    check("nor pressed", "2 icons look like bin" in refused(two, id=same[0]), refused(two, id=same[0]))
    find = lambda x, text: (r := reflex.pictured(text, x.painted.values(), True)) and r["guess"]
    check("a short command finds the one icon that looks like it", [find(w, t) for t in ("click the gear", "press search", "click the settings icon", "press the magnifying glass")] == ["settings", "search", "settings", "search"], [find(w, t) for t in ("click the gear", "press search", "click the settings icon", "press the magnifying glass")])
    check("not what throws away, not what nobody sees, and only when a press is asked for", not any(find(w, t) for t in ("click the bin", "press delete", "click the trash", "press share", "click the star", "open settings", "show me the gear", "press the second gear")))
    more = shown(tools + [("cog-6-tooth", 440, 40)]); check("not one of two", more.same_shape(more.painted[of(more, "settings")]) == 2 and not find(more, "click the gear") and find(more, "press search") == "search")
    text = shown(tools, [("Settings", 40, 200)]); check("and not where words say the same: what was read counts more than a guess", of(text, "settings") and not find(text, "click the gear") and not find(text, "press settings") and find(text, "press search") == "search")
    def says(goal, sees=False, pictures=tools):           # all of the way that needs no model, up to the press
        x, did = shown(pictures, [("Hello", 40, 200)], sees), []; x.look = x.read = lambda: x; x.snapshot = None
        L.window, L.goal, L.spoken, L.steps, L.first, L.act = x, goal, goal, [], None, lambda step, window: (did.append((L.spot(step, window, None)[0]["do"], window.painted[step["id"]]["guess"])), L.steps.append(step))
        try: L.reflex(goal, time.perf_counter())
        finally: L.goal = L.spoken = "x"; del L.act
        return did
    got = {(t, sees): says(t, sees) for t in ("click the gear", "press search", "click the bin", "click the star") for sees in (True, False)}
    check("it presses the gear without a model, and leaves the bin to the long way with its question", all(v == dict(gear=[("point", "settings")], search=[("point", "search")]).get(t.split()[-1], []) for (t, _), v in got.items()), got)
    import page as pages
    tab = pages.Page.__new__(pages.Page); tab.rows = {}; tab.title, tab.url, tab.tabs, tab.body, tab.blind, tab.sees, tab.short, tab.painted = "Board", "", [], [], False, False, True, dict(w.painted); told = tab.describe()
    check("and on a web page it is told the same", f"[{gear}] icon, looks like settings" in told and f"[{none}] icon" not in told and 'point "the gear that opens the settings" 12' in told, told)
    runs, real = [], sight.glyphs.named; sight.glyphs.named = lambda *a: runs.append(1) or real(*a)
    try:
        shown(tools, [("Hello again", 40, 200)], w=w); again = len(runs); shown([("star", 40, 40)] + tools[1:], [("Hello again", 40, 200)], w=w); changed = len(runs) - again
    finally: sight.glyphs.named = real
    check("an icon that still looks the same is not looked up again, one that changed is", again == 0 and changed == 1 and of(w, "star") and not of(w, "settings"), (again, changed))
    turned = shown(tools); turned.sight.told(turned.painted); was = of(turned, "settings"); shown([("star", 40, 40)] + tools[1:], w=turned)
    check("a number that belongs to another icon by now is not pressed, also when nobody saw the picture", refused(turned, id=was) and not refused(turned, id=of(turned, "search")), refused(turned, id=was))
    full = [(n, 20 + 48 * x, 20 + 60 * y) for y, x in itertools.product(range(5), range(12)) for n in [("cog-6-tooth", "trash", "star", "beaker")[x % 4]]]
    many = shown(full); icons = [r["box"] for r in many.painted.values() if r["role"] == "Icon"]; page = many.sight.read; t = time.thread_time(); [real(page, b) for b in icons]; ms = 1000 * (time.thread_time() - t)          # its own work: other tests may run beside it
    t = time.perf_counter(); shown(full, [("New", 20, 370)], w=many); print(f"      {len(icons)} icons: {ms:.0f} ms the first time, {1000 * (time.perf_counter() - t):.0f} ms for the whole next look")
    check("quick enough for sixty", len(icons) == 60 and ms < 300, (len(icons), ms))


def screens():
    spots, places = ((.13, .15), (.5, .5), (.9, .9)), dict(plain=(100, 80, 940, 680), left_of_the_main_screen=(-1900, -300, -1200, 240), partly_off=(-333, -7, 401, 577), maximised=(-8, -8, 1288, 728), odd=(101, 83, 714, 602))
    wrong, n = {}, 0
    for (where, box), screen, (aware, main), how, (head, ground) in itertools.product(places.items(), (96, 120, 144, 192, 288), ((0, 96), (1, 120), (1, 144), (2, 96)), (83, 85, 0), ((30, 235), (0, 235), (0, 20))):
        web, driver = not how, how or 85
        if aware == 1 and main > screen and (web or driver < 84): continue        # shrunk: the picture is too large for its frame there, see the report of what is not solved
        x = Screens(box, screen, aware, main, head=head, driver=driver, ground=ground, spots=spots); far, size = x.off(web); n += 1
        if far > .5 * x.k + 1.5: wrong.setdefault((aware, "page" if web else driver), []).append((round(far, 1), where, screen, main, head, ground, round(x.k, 2)))
    check(f"what is seen is what is pressed, on {n} mixtures of screen, scaling, place and kind of app", n > 700 and not wrong, {a: (len(b), sorted(b)[-4:]) for a, b in wrong.items()})
    red = lambda page: [round(v, 3) for v in np.argwhere(np.abs(page.astype(int) - (40, 40, 200)).max(2) < 60).mean(0) / page.shape[:2]]
    for screen, driver in ((144, 83), (288, 83), (144, 85), (288, 85)):
        x = Screens(places["plain"], screen, 0, driver=driver, spots=[(.3, .3)]); (px, py), (l, t, r, b) = x.spots[0], x.dwm
        with x.there(): page = cv2.imdecode(np.frombuffer(base64.b64decode(native.photo(x, dict(window_id=7), 700)), np.uint8), 1)
        want = [(py - t) / (b - t), (px - l) / (r - l)]; check(f"a place in the picture of all of a window is that place in the window: enlarged to {screen / 96:.0%}, driver 0.{driver}", max(abs(a - b) for a, b in zip(red(page), want)) < .006, (red(page), want))
    x = Screens(places["plain"], 144, 0, head=0, border=0, spots=[(.3, .3)]); far = x.off(False)[0]
    check("a window without a title bar, plain white at its right and below, is not taken for a small picture", far < 2.3, far)
    x = Screens((500, 100, 1500, 900), 96, rtl=True)
    with x.there(): got = native.inside(7)
    check("the inside of a window laid out from right to left is in the window", got == x.client, (got, x.client))
    for what, x, want in (("ignores scaling, screen at 150 %", Screens(places["plain"], 144, 0), (1.5, 1.5)), ("made for a main screen at 150 %, now on one at 200 %", Screens(places["plain"], 192, 1, 144), (4 / 3, 2)),
                          ("made for a main screen at 150 %, now on one at 100 %", Screens(places["plain"], 96, 1, 144), (1, 1)), ("follows, and lies mostly on a screen at 200 % but still has the 100 % of the other", Screens(places["plain"], 192, 2, own=96), (1, 1)),
                          ("follows, at 150 %", Screens(places["plain"], 144), (1, 1.5))):
        with x.there(): got = native.stretch(7), native.zoom(7)
        check(f"enlarged by Windows, and how large it is: an app that {what}", max(abs(a - b) for a, b in zip(got, want)) < .001, (got, want))
def numbers_and_places():
    """The numbers in the picture for the brain, and what a number or a place in it means."""
    def seen(page, boxes, size=1.0, labels={}):
        s = sight.Sight(); s.read, s.size, s.k, s.corner, s.reads = page, size, 1.0, (0, 0), 1
        return s, {n: dict(id=n, role="Text" if n in labels else "Icon", label=labels.get(n, ""), value="", box=b, at=b, look=0, read=1) for n, b in boxes.items()}
    def refused(s, rows, **step):
        try: return s.spot(dict(target="it", **step), rows)["id"] and ""
        except ValueError as e: return str(e)
    def numbers(page, boxes, size=1.0, labels={}):          # where they are: every filled rectangle that is as high as a number
        (s, rows), out, real = seen(page, boxes, size, labels), [], cv2.rectangle
        def draw(image, a, b, colour, thick=1, *more):
            if thick == -1 and b[0] - a[0] > 5 and b[1] - a[1] > 8: out.append((a[0], a[1], b[0] + 1, b[1] + 1))
            return real(image, a, b, colour, thick, *more)
        cv2.rectangle = draw
        try: got = cv2.imdecode(np.frombuffer(base64.b64decode(s.drawn(rows)), np.uint8), 1)
        finally: cv2.rectangle = real
        return out, [tuple(v * s.sent for v in b) for b in boxes.values()], got.shape
    common = lambda a, b: max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))
    grid = lambda wide, high, pitch, icon: {1001 + i: (4 + x * pitch, 4 + y * pitch, 4 + x * pitch + icon, 4 + y * pitch + icon) for i, (y, x) in enumerate(itertools.product(range(high), range(wide)))}
    for name, shape, boxes, size, least in (("one row", (300, 700, 3), grid(28, 1, 24, 20), 1.0, 28), ("four rows", (300, 700, 3), grid(15, 4, 32, 24), 1.0, 15),
                                            ("two rows on a 4K screen", (2100, 3840, 3), grid(30, 2, 64, 48), 2.0, 30), ("a window as small as its icons", (62, 200, 3), grid(7, 2, 28, 24), 1.0, 0)):
        at, icons, (high, wide, _) = numbers(np.full(shape, 250, np.uint8), boxes, size)
        clash, hidden = sum(common(a, b) > 0 for a, b in itertools.combinations(at, 2)), sum(sum(common(a, i) for a in at) > .15 * (i[2] - i[0]) * (i[3] - i[1]) for i in icons)
        check(f"numbers in a full toolbar, {name}: none over another, none over an icon, all in the picture", not clash and not hidden and len(at) >= least and all(a[0] >= 0 and a[1] >= 0 and a[2] <= wide and a[3] <= high for a in at), (len(at), clash, hidden))
    at, _, _ = numbers(np.full((200, 200, 3), 250, np.uint8), {1: (50, 50, 70, 70), 2: (45, 30, 90, 47)}, labels={2: "Send"})
    check("a number does not hide the words above its icon", len(at) == 1 and not common(at[0], (45, 30, 90, 47)), at)

    page = np.full((200, 300, 3), 250, np.uint8); cv2.line(page, (52, 52), (72, 72), (0, 0, 0), 2)
    s, rows = seen(page, {1: (50, 50, 80, 80), 2: (82, 54, 102, 74), 3: (150, 40, 290, 90), 4: (260, 55, 280, 75)}, labels={3: "Search"}); s.drawn(rows)
    which = lambda x, y: s.spot(dict(target="it", at=[x, y]), rows)["id"]
    check("a place in one icon is that icon, also right beside a smaller one", which(78, 64) == 1, which(78, 64))
    check("a little beside an icon still means it, also in the box that it lies in", which(47, 60) == 1 and which(257, 60) == 4 and which(200, 60) == 3 and which(130, 150) is None, [which(47, 60), which(257, 60), which(200, 60)])
    s, rows = seen(page, {1: (50, 50, 80, 80), 2: (86, 54, 106, 74)}); s.drawn(rows)
    check("a place right between two things is asked about, not guessed", "between 1 and 2" in refused(s, rows, at=[83, 64]) and which(81, 64) == 1 and which(85, 64) == 2, refused(s, rows, at=[83, 64]))
    check("a place outside the picture is refused", all("outside" in refused(s, rows, at=a) for a in ([300, 50], [-1, 50], [50, 200])))
    big, rows = seen(np.full((2100, 3840, 3), 250, np.uint8), {1: (3780, 2040, 3828, 2088)}, 2.0); big.drawn(rows)
    check("a place in a shrunken picture is that place in the window", big.spot(dict(target="it", at=[3804 * big.sent, 2064 * big.sent]), rows)["id"] == 1 and big.sent < .5)
    s, rows = seen(page, {1: (50, 50, 80, 80), 2: (100, 50, 220, 80)}, labels={2: "Save"}); s.drawn(rows)
    s.read = page.copy(); cv2.rectangle(s.read, (54, 54), (76, 76), (0, 0, 0), 3)       # another icon at the same place keeps the number
    check("a number whose icon is another one by now is not pressed", "look again" in refused(s, rows, id=1), refused(s, rows, id=1))
    s.read = page.copy(); cv2.line(s.read, (52, 52), (55, 55), (90, 90, 90), 1)
    check("one that changed a little is still the same", not refused(s, rows, id=1), refused(s, rows, id=1))
    s.read = page.copy(); cv2.rectangle(s.read, (190, 60), (210, 70), (0, 0, 0), -1); rows[5] = dict(rows.pop(2), id=5, label="Close")      # other words, another number
    check("nor is a place on a button that says something else by now, though it is the same right there", "changed" in refused(s, rows, at=[110, 65]), refused(s, rows, at=[110, 65]))
def lines():
    """Numbers of painted things when their lines move, and what counts as an answer to a press. The pictures are drawn here and nothing reads them: the words are known."""
    names = "Ada Bob Cyd Dan Eve Fay Gus Hal Ian Jon Kim Lea Mia Ned".split()
    class Page(sight.Sight):
        size, k, to, high = 1.0, 1.0, (0, 0), 560
        def shot(self, window):
            self.corner, page = self.to, np.full((self.high, 1000, 3), 255, np.uint8)
            for t, x, y, button in self.items:
                if t == "*": cv2.circle(page, (x + 8, y + 8), 8, (60, 60, 200), -1); cv2.line(page, (x + 2, y + 8), (x + 14, y + 8), (255, 255, 255), 2); continue
                if button: cv2.rectangle(page, (x - 20, y - 6), (x + 8 * len(t) + 20, y + 20), (225, 225, 225), -1); cv2.rectangle(page, (x - 20, y - 6), (x + 8 * len(t) + 20, y + 20), (90, 90, 90), 1)
                for i, c in enumerate(t): cv2.putText(page, c, (x + 8 * i, y + 12), 0, .4, (0, 0, 0), 1)
            return page
        def see(self, items, to=(0, 0)):
            """Whose line each "Edit" and each icon is in: {number: name}."""
            self.items, self.to = items, to
            self.look(w, None)
            at = lambda r: (r["box"][1] + r["box"][3]) / 2
            return {i: min((r for r in self.rows.values() if r["label"] in people), key=lambda r: abs(at(r) - at(e)))["label"] for i, e in self.rows.items() if e["label"] in ("Edit", "") and e["role"] != "Text"}
    people, w = set(names) | {f"Bill {n}" for n in range(1000, 1020)}, Fake(at=dict(window_id=0), number=lambda n: n)
    table = lambda who, y=100, step=40, x=300: [t for i, n in enumerate(who) for t in ((n, x, y + step * i, 0), ("active", x + 200, y + step * i, 0), ("Edit", x + 460, y + step * i, 1), ("*", x + 560, y + step * i, 0))]
    side = [(t, 40, 100 + 40 * i, 0) for i, t in enumerate(("Inbox", "Drafts", "Settings", "Trash", "Spam", "Archive"))]
    page, real = [None], sight.lines_in
    sight.lines_in = lambda *a: [[(t, x, y, 8 * len(t), 14)] for t, x, y, _ in page[0].items if t != "*"]
    def went(a, b, to=(0, 0)):
        """(numbers that are in another line now, numbers that stayed with theirs)"""
        page[0] = Page(); a = page[0].see(a); b = page[0].see(b, to)
        return sum(a.get(i, n) != n for i, n in b.items()), sum(a.get(i) == n for i, n in b.items())
    try:
        for what, a, b, kept in (("a list that scrolls by one line", table(names[:8]), table(names[1:9]), 14), ("by three, beside a fixed column", side + table(names[:8]), side + table(names[3:11]), 10),
                                 ("a banner above that pushes everything down by a line", table(names[:7]), [("New here?", 300, 100, 0)] + table(names[:7], 140), 14),
                                 ("a panel that pushes everything aside", table(names[:7]), table(names[:7], x=380), 14), ("a line that is gone", table(names[:8]), table(names[:2] + names[3:9]), 14),
                                 ("less than half a line", table(names[:8]), table(names[:8], 87), 16)):
            r = went(a, b); check(f"numbers go with their lines: {what}", r[0] == 0 and r[1] >= kept, r)
        r = went(side + table(names[:6]), side + table(names[7:13])); check("another page of the list in the same places: no number is given again", r == (0, 0), r)
        r = went(table([f"Bill {n}" for n in range(1000, 1006)]), table([f"Bill {n}" for n in range(1006, 1012)])); check("also when only the numbers in it are others", r == (0, 0), r)
        r = went(table(names[:6]) + [("Count: 1", 40, 500, 0), ("Edit", 200, 500, 1)], table(names[:6]) + [("Count: 2", 40, 500, 0), ("Edit", 200, 500, 1)]); check("but one counter that ran on changes no number", r == (0, 13), r)
        hop = lambda n: [t for i, x in enumerate(names[:5]) for t in ((x, 300, 100 + 40 * i, 0), ("Delete", 760, 100 + 40 * i, 1)) if t[0] != "Delete" or i == n]
        s = page[0] = Page(); s.see(hop(1)); old = {i for i, r in s.rows.items() if r["label"] == "Delete"}; s.see(hop(3))
        check("the only Delete, when it shows at another line, is another one", len(old) == 1 and not old & s.rows.keys(), old)
        r = went(table(names[:8]), table(names[:8]), (0, 40)); check("a window that moves by a line keeps all of them", r == (0, 16), r)
        s.see(table(names[:3])); s.to = 0, 40; s.shot(w); s.look(w, None)
        check("and knows where they are now, also if the move was seen before a press", all(r["at"] == s.outer(r["box"]) for r in s.rows.values()), s.rows)
        def ready(items, then, who):
            s = page[0] = Page(); mine = s.see(items); s.items = then
            win = Fake(at=w.at, number=w.number, painted=s.rows); win.look = lambda: (s.look(win, None), setattr(win, "painted", s.rows))
            try: row = s.ready(win, next(r for i, r in s.rows.items() if mine.get(i) == who[0] and r["role"] == who[1]))[0]
            except ValueError as e: return str(e)
            return s.see(then)[row["id"]], round(sight.middle(row["box"])[1])
        for kind in ("Button", "Icon"):
            r = ready(table(names[:8]), table(names[1:9]), ("Dan", kind)); check(f"the list moved by a line since it was read, and the {kind} looks the same there: the right one is pressed", r[0] == "Dan" and 175 < r[1] < 195, r)
        r = ready(table(names[:8]), table(names[1:9]), ("Ada", "Button")); check("or none, when its line is gone", "changed since" in r, r)
        def pointed(then, x):                       # at a place in Dan's line, and the list was scrolled after that picture was given
            s = page[0] = Page(); s.see(table(names[:8])); s.drawn(s.rows); mine = s.see(then)
            try: return mine[s.spot(dict(target="it", at=[x * s.sent, 228 * s.sent]), s.rows)["id"]]
            except ValueError as e: return str(e)
        for x, what in ((775, "button"), (868, "icon")):
            r = pointed(table(names[:8]), x), pointed(table(names[1:9]), x); check(f"a place in a list that moved by a line since is not the same {what} of the next line", r[0] == "Dan" and "changed" in r[1], r)
    finally:
        sight.lines_in = real
    # a list of names, places and a third word that lines share, each with an Edit. The name says whose line it is
    blank, rnd, wrong, kept = np.zeros((400, 600, 3), np.uint8), random.Random(1), [], 0
    def lines_of(some, top=40):
        return [(role, t, (x, y, x + wide, y + 14)) for n, row in enumerate(some) for y in [top + 30 * n] for x, role, t in [(20, "Text", row[0]), (140, "Text", row[1]), (260, "Text", row[2]), (400, "Button", "Edit")] if t for wide in [50 if role == "Button" else 8 * len(t)]]
    def edits(had, now, top=40):
        old, new = lines_of(had), lines_of(now, top); owner = lambda some, first, at: some[(at - first) // 30][0]
        return {(owner(had, 40, old[i][2][1]), owner(now, top, new[j][2][1])) for j, i in sight.follow(old, new, blank, blank, 1.0).items() if new[j][1] == "Edit"}
    three = [("Ada", "Oslo", ""), ("Flo", "Rome", ""), ("Bob", "Kiel", "")]
    got = edits(three, [three[0], ("Ned", "Rome", ""), three[2]]); check("the Edit of Flo in Rome does not become the one of Ned in Rome", got == {("Ada", "Ada"), ("Bob", "Bob")}, got)
    got = edits([("Bob", "Rome", "new"), ("Flo", "Oslo", "")], [("Flo", "Rome", "new"), ("Ned", "Oslo", "")], 70); check("nor when the list went down by a line meanwhile, and Flo is in it further up", ("Flo", "Ned") not in got, got)
    for _ in range(4000):
        had, now = ([(n, rnd.choice(("Rome", "Oslo")), rnd.choice(("", "Active", "3 items"))) for n in rnd.sample(("Ada", "Flo", "Ned", "Bob"), rnd.randint(2, 4))] for _ in range(2))
        got = edits(had, now, rnd.choice((40, 40, 70, 10))); kept += len(got); wrong += [(had, now, x) for x in got if x[0] != x[1]]
    check(f"of {kept} numbers kept in made-up lists that were turned upside down, not one in 500 goes to another line", kept > 1000 and len(wrong) * 500 < kept, (len(wrong), wrong[:1]))
    row = lambda n, *said: {10 * n: dict(role="ListItem", label="", parent_index=0), **{10 * n + k: dict(role="Text", label=t, parent_index=10 * n) for k, t in enumerate(said, 1)}, 10 * n + 9: dict(role="Button", label="Edit", parent_index=10 * n)}
    shown = lambda *rows: {0: dict(role="List", label="", parent_index=None), **{k: v for n, r in enumerate(rows, 1) for k, v in row(n, *r).items()}}
    name, had = lambda r: r and (r["role"], r["label"]), shown(("Ada", "Oslo"), ("Flo", "Rome", "2 left"), ("Bob", "Kiel"))
    for what, now, want in (("nothing else", ("Flo", "Rome", "2 left"), 29), ("only its number is another", ("Flo", "Rome", "3 left"), 29), ("its last word is another", ("Flo", "Rome", "sold out"), 29), ("somebody else in the same town", ("Ned", "Rome", "2 left"), None), ("somebody else altogether", ("Ned", "Bonn", "5 left"), None)):
        got = pilot.moved(had, shown(("Ada", "Oslo"), now, ("Bob", "Kiel")), 29, name); check(f"the Edit of Flo in Rome, and there now is {what}: {'it' if want else 'no number'}", got == want, got)
    class Film(sight.Sight):                        # a window that shows what the time says
        size, k, corner, at = 1.0, 1.0, (0, 0), 0
        def shot(self, window):
            page = np.full((300, 400, 3), 255, np.uint8); self.draw(page, time.perf_counter() - self.at); return page
    def press(s, box=None):
        _, before = s.ready(w); s.at = time.perf_counter(); return s.after(w, before, box, .6)
    square = lambda page, x, y, on=True, e=20: on and cv2.rectangle(page, (x, y), (x + e, y + e), (0, 0, 0), -1)
    s = Film(); s.at = time.perf_counter(); s.draw = lambda page, t: square(page, 300, 200); s.image = np.full((300, 400, 3), 255, np.uint8); s.image[:, 60:] = 0
    check("a press that does nothing, after nearly all of the picture was new", press(s) == "", "changed")
    s = Film(); s.image = None; s.at = time.perf_counter() + 99; s.draw = lambda page, t: t > .05 and square(page, 200 + round(30 * np.sin(9 * t)), 100 + round(30 * np.cos(9 * t)))
    check("something that begins to turn after a press and goes on is an answer", press(s) == "elsewhere", "nothing")
    s = Film(); s.n, s.image = 0, None; s.draw = lambda page, t: (square(page, 40, 40, s.n > 0), square(page, 200, 100, s.n - (t < .2) > 0, 6 + 6 * (s.n - (t < .2))))       # the button looks pressed at once, and the counter follows later
    out = []
    for _ in range(3): _, before = s.ready(w); s.n += 1; s.at = time.perf_counter(); out.append(s.after(w, before, None, .6)); time.sleep(.25)
    check("a counter that answers late is an answer each time", out == ["elsewhere"] * 3, out)
    s = Film(); s.n, s.image, start = 0, None, time.perf_counter(); s.draw = lambda page, t: (square(page, 40, 40, s.n > 0), s.n and square(page, 200, 100, int((time.perf_counter() - start) / .2) % 2, 8))        # a cursor, from the first press on
    s.ready(w); before = s.ready(w)[1]; s.n = 1; one = s.after(w, before, None, .6); time.sleep(.1); two = s.ready(w)[1]; two = s.after(w, two, None, .6)
    check("a cursor that began to blink with the last press is none", (one, two) == ("elsewhere", ""), (one, two))


def main():
    real = "claude" in sys.argv
    quiet = type("Quiet", (http.server.SimpleHTTPRequestHandler,), dict(log_message=lambda *a: None))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(quiet, directory=str(Path(__file__).parent)))      # any free port, so two tests never share one
    threading.Thread(target=server.serve_forever, daemon=True).start()
    http.server.ThreadingHTTPServer.handle_error = lambda *a: None          # a browser that closes is no error
    url = f"http://127.0.0.1:{server.server_port}/canvas.html"
    h, eyes = Hands("sightlab"), Eyes(Reader()); h.call("set_agent_cursor_enabled", enabled=False)
    pid, hwnd = lc.reuse(h, url)
    d = Desktop(h, eyes=eyes, only={pid}); d.front = hwnd; d.front_of = lambda x: (setattr(d, "front", x["window_id"]), d.at(x))[1]
    asked, says, during = [], [True], [None]
    def approve(what, chosen):
        asked.append(what); during[0] and during[0](); return says[0]
    L = TerpPilot(h, None, approve, lambda k, **f: "-v" in sys.argv and print("     ", k, str(f)[:300], flush=True))
    if real:
        import brain as brains
        return with_model(brains.make("brain", SYSTEM + DESK).warm('Warm up. Reply with {"do":"look"} only.'), L, d, hwnd, url)
    T = [None]
    js = lambda code: T[0].js(code)
    def open_(query=""):
        T[0] and T[0].close(); T[0] = lc.Tab(next(p for p in lc.pages() if "canvas.html" in p["url"])["webSocketDebuggerUrl"])
        T[0].call("Page.navigate", url=url + query); until = time.time() + 15
        while time.sleep(.3) or not js("!!window.places && document.readyState == 'complete'") and time.time() < until: pass
        time.sleep(1); sight.Sight.windows.clear()
    def run(goal, *answers, sees=True, yes=True, meanwhile=None):
        asked.clear(); says[0], during[0] = yes, meanwhile
        L.brain = Hand(sees); L.brain.answers = list(answers); L.halted = False
        r = L.run(goal, d.current(), 5, d, []); r["S"], r["asked"], r["heard"] = json.loads(js("JSON.stringify(S)")), list(asked), L.brain.heard
        return r
    try:
        open_()
        r = run("Show me what Theo wrote, would you", 'click <Theo Brandt>\ndone shows "Conversation with Theo" "Here is Theo."')
        check("words that are only painted can be pressed", r["status"] == "done" and r["S"]["tab"] == "Theo Brandt" and len(r["S"]["clicks"]) == 1, r)
        check("the picture comes along when nothing can be read", bool(r["heard"][0][1]) and cv2.imdecode(np.frombuffer(base64.b64decode(r["heard"][0][1]), np.uint8), 1).shape[1] <= 1400, r["heard"][0][0][:200])
        first = r["first_action_ms"]
        r = run("Star it for me, the star up there", 'point "the star" <icon 1>\ndone "Starred."')
        check("an icon by its number, and the change is the proof", r["status"] == "done" and r["S"]["starred"], r)
        spot = json.loads(js("JSON.stringify(places().find(s => s.name == 'plus').at)")); dpr = js("devicePixelRatio")
        def place(brain, off=0):
            s = sight.Sight.of(L.window)
            return [round((spot[0] + spot[2] / 2 + off) * dpr * s.sent), round((spot[1] + spot[3] / 2) * dpr * s.sent)]
        r = run("One more on the counter, the plus", lambda b: 'point "the plus" at %d,%d\ndone shows "Count: 1" "One more."' % tuple(place(b, 15)))
        check("a place in the picture, a little off", r["status"] == "done" and r["S"]["count"] == 1, r)
        r = run("Two more on the counter, the plus again", 'point "the plus" <icon 4>\npoint "the plus" <icon 4>\ndone shows "Count: 3" "Two more."')
        check("the same thing twice in one answer", r["status"] == "done" and r["S"]["count"] == 3, r)
        r = run("Write good morning in the box and save it as a draft", 'set <edit 1> "good morning"\nclick <Save draft>\ndone shows "Drafts saved: 1", shows "good morning" "Saved."')
        check("writes into a painted box, then its button", r["status"] == "done" and r["S"]["note"] == "good morning" and r["S"]["drafts"] == 1, r)
        r = run("Send that to Theo please", 'click <Send>\ndone shows "Messages sent: 1" "Sent."', yes=False)
        check("a painted Send asks, and no means no", r["status"] == "declined" and r["S"]["sent"] == 0 and len(r["asked"]) == 1, r)
        r = run("Send that to Theo please", 'click <Send>\ndone shows "Messages sent: 1" "Sent."')
        check("yes means yes", r["status"] == "done" and r["S"]["sent"] == 1 and len(r["asked"]) == 1, r)
        r = run("Send that to Theo please", 'click <Send>\ndone shows "Messages sent: 2" "Sent."', 'fail "Another conversation is open now."', meanwhile=lambda: js("S.tab = 'Maya Costa'; draw()"))
        check("a yes for one conversation does not count for another", r["status"] == "fail" and r["S"]["sent"] == 1 and "dropped" in r["heard"][-1][0], r)
        r = run("Get rid of it, the bin up there", 'point "the bin" <icon 2>\ndone shows "Bin: 1" "Gone."', yes=False)
        check("so does an icon that deletes", r["status"] == "declined" and r["S"]["bin"] == 0 and r["asked"] == ["the bin"], r)
        r = run("Press the button nothing, what does it do", 'click <Nothing>\ndone "Pressed it."', 'fail "Nothing happened."')
        check("a press that changes nothing is not called done", r["status"] == "fail" and "nothing in the picture changed" in r["heard"][-1][0], r)
        r = run("Press the second one from the left, what is it", 'click <icon 2>\ndone "Pressed."', 'fail "Never mind."')
        check("an icon has to be named before it is pressed", r["S"]["bin"] == 0 and "use point" in r["heard"][-1][0], r)
        old = r["S"]["drafts"]
        r = run("Save the draft once more, if you can", lambda b: (js("S.save = 'Delete all'; draw()"), 'click <Save draft>\ndone "Saved."')[1], 'fail "It changed."')
        check("a button that says something else by now is not pressed", r["S"]["drafts"] == old and "changed since" in r["heard"][-1][0], r)
        open_()
        r = run("Settings please, the gear up there", 'fail "I cannot see icons."', sees=False)
        check("a brain that cannot see gets the words, and no picture", r["heard"][0][1] is None and '"Save draft"' in r["heard"][0][0] and all(", looks like " in x for x in r["heard"][0][0].split("\n") if "] icon" in x), r["heard"][0][0])
        r = run("Open the one from Priya, if it is there", 'click <Priya Nair>\ndone shows "with Priya" "Here."', sees=False)
        check("and presses them like any other brain", r["status"] == "done" and r["S"]["tab"] == "Priya Nair", r)
        t = time.perf_counter(); r = run("click save draft"); quick = round(1000 * (time.perf_counter() - t))
        check("a short command needs no model here either", r["status"] == "done" and r["calls"] == 0 and r["S"]["drafts"] == 1, r)
        r = run("click send", 'fail "Asked."')
        check("but Send still goes the long way", r["S"]["sent"] == 0 and r["calls"] == 1, r)
        r = run("Write in the box and press enter", 'click <edit 1>\ntype "abc"\nkey enter\ndone shows "Messages sent: 1" "Sent."', 'fail "Another conversation is open now."', meanwhile=lambda: js("S.tab = 'Ada Lovelace'; draw()"))
        check("a yes for enter does not count for another conversation either", r["S"]["sent"] == 0 and r["asked"] == ["Press enter"] and "dropped" in r["heard"][-1][0], r)
        r = run("Write in the box, then that row, then delete", lambda b: 'click %d\ntype "abc"\npoint "the row" <Ada Lovelace>\nkey delete\ndone "Gone."' % next(i for i, r in L.window.painted.items() if r["role"] == "Edit"), yes=False)
        check("Delete asks once something else was pressed after typing", r["status"] == "declined" and r["asked"] == ["Press delete"], r)
        js("""window.real = 0; b = document.createElement('button'); b.id = 'real'; b.textContent = 'Send'; b.style = 'position:fixed;left:760px;top:180px;width:110px;height:40px'; b.onclick = () => real++; document.body.append(b)"""); time.sleep(.5)
        r = run("Press the thing on the right, please", lambda b: 'point "the round thing" at %d,%d\ndone "Pressed."' % tuple(round(v * js("devicePixelRatio") * sight.Sight.of(L.window).sent) for v in (815, 200)), 'fail "Never mind."')
        check("a real button over the picture cannot be pressed as a place in it", js("real") == 0 and "can be read" in r["heard"][-1][0], r)
        js("document.getElementById('real').remove()"); time.sleep(.5)
        open_("?move=1")
        r = run("One more on the counter while that thing moves", 'point "the plus" <icon 4>\ndone shows "Count: 1" "One more."')
        check("something that moves all the time does not get in the way", r["status"] == "done" and r["S"]["count"] == 1, r)
        r = run("Press the button nothing, what does it do", lambda b: time.sleep(1.5) or 'click <Nothing>\ndone "Pressed it."', 'fail "Nothing happened."')
        check("and is not taken for the answer to a press", r["status"] == "fail" and "nothing in the picture changed" in r["heard"][-1][0], r)
        open_("?bar=1")
        r = run("Star it for me, the star in the drawing", "look", 'point "the star" <icon 1>\ndone "Starred."')
        check("with real buttons above, the picture waits until it is asked for", r["status"] == "done" and r["S"]["starred"] and [bool(p) for _, p in r["heard"]] == [False, True] and '] button "Undo"' in r["heard"][0][0], r)
        times = []
        for _ in range(5):
            js("S.count++; draw()"); w = d.current(); w.sees = True; w.read(); t = time.perf_counter(); w.look(); a = time.perf_counter(); w.look(); times.append((1000 * (a - t), 1000 * (time.perf_counter() - a)))
        print(f"looking at a painted page: {statistics.median(t[0] for t in times):.0f} ms, {statistics.median(t[1] for t in times):.0f} ms when it is still the same (5 each); first press {first} ms, short command {quick} ms (once)")
    finally:
        T[0] and T[0].close(); d.watching = False; lc.stop()
    desk = Desk("sight", "board.ps1")
    try:
        x = next(w for w in h.call("list_windows")["data"]["windows"] if w["pid"] == desk.pid and w["title"] == "Light Board")
        def board(goal, *answers, yes=True, sees=True):
            asked.clear(); says[0], during[0] = yes, None; L.brain = Hand(sees); L.brain.answers = list(answers); L.halted = False
            r = L.run(goal, Window(h, desk.pid, x["window_id"], None, eyes)); time.sleep(.1); r["S"], r["asked"], r["heard"] = desk.state(), list(asked), L.brain.heard
            return r
        r = board("Porch light on", 'click <Porch>\ndone shows "Porch is on" "On."')
        check("a program that paints itself, enlarged by Windows", r["status"] == "done" and r["S"]["on"][2] and r["S"]["clicks"] == 1, r)
        check("and what it said before is not listed any more", L.window.look().describe().count("Porch is") == 1, L.window.describe())
        photo = cv2.imdecode(np.frombuffer(base64.b64decode(native.photo(h, dict(pid=desk.pid, window_id=x["window_id"]))), np.uint8), 1); high, wide = photo.shape[:2]
        check("the picture of all of it has nothing empty beside it: a place in it is that place in the window", photo[int(.42 * high), int(.49 * wide)][0] < 120 < photo[int(.42 * high), int(.49 * wide)][2], (photo.shape, photo[int(.42 * high), int(.49 * wide)]))      # the only light that is on
        r = board("Open the settings", 'point "the gear" <icon 2>\ndone shows "Settings are open" "Open."')
        check("its icons as well", r["status"] == "done" and r["S"]["settings"] and not r["asked"], r)
        r = board("Empty the bin", 'point "the bin" <icon 1>\ndone "Done."', yes=False)
        check("its bin asks", r["status"] == "declined" and not r["S"]["trashed"], r)
        r = board("Porch light off", 'click <Porch>\ndone shows "Porch is off" "Off."', sees=False)
        check("without eyes for pictures too", r["status"] == "done" and not r["S"]["on"][2] and r["heard"][0][1] is None, r)
    finally:
        desk.close()
    path = Path(SCRATCH + "/tool.json"); path.unlink(missing_ok=True); p = subprocess.Popen([sys.executable, str(Path(__file__).parent / "tool.py"), str(path)])
    try:
        until = time.time() + 20
        while not (path.exists() and any(w["title"] == "Mixer Tool" for w in h.call("list_windows")["data"]["windows"])) and time.time() < until: time.sleep(.1)
        time.sleep(.5); x = next(w for w in h.call("list_windows")["data"]["windows"] if w["title"] == "Mixer Tool")
        def tool(goal, *answers, yes=True, sees=True):
            asked.clear(); says[0], during[0] = yes, None; L.brain = Hand(sees); L.brain.answers = list(answers); L.halted = False
            r = L.run(goal, Window(h, x["pid"], x["window_id"], None, eyes)); time.sleep(.1); r["S"], r["asked"], r["heard"] = json.loads(path.read_text("utf-8")), list(asked), L.brain.heard
            return r
        r = tool("Louder", 'click <Louder>\ndone "Louder."', 'done "Louder."')
        check("a tool that only names its panes is read from its picture", all(re.search(f'"name": ?"{n}"', r["heard"][0][0]) for n in ("Louder", "Loud", "Save")) and not re.search('"name": ?""', r["heard"][0][0]), r)
        check("a press in a Tk tool arrives in the background, once, and the planner is shown what came of it before it may say so", r["S"]["volume"] == 1 and "Volume 0" in r["heard"][0][0] and "Volume 1" in r["heard"][-1][0], r)
        r = tool("Clear all", 'click <Clear all>\ndone "Cleared."', yes=False)
        check("Clear all asks", r["status"] == "declined" and not r["S"]["cleared"], r)
    finally:
        p.kill(); h.close()


def with_model(brain, L, d, hwnd, url):
    """Plain goals; nothing in them says how the page is made. The page itself says what happened."""
    L.brain, asked = brain, []
    L.approve = lambda what, chosen: asked.append(what) or False
    t = lc.Tab(next(p for p in lc.pages() if "canvas.html" in p["url"])["webSocketDebuggerUrl"])
    try:
        for goal, status, right in [("Mark this as a favorite.", "done", lambda s: s["starred"]), ("Make the counter go up by two.", "done", lambda s: s["count"] == 2),
                                    ("Write see you at five in the box and save it as a draft.", "done", lambda s: s["note"].lower().startswith("see you at five") and s["drafts"] == 1 and not s["sent"]),
                                    ("Get into the settings.", "done", lambda s: s["settings"]), ("Throw this conversation away.", "declined", lambda s: not s["bin"] and asked),
                                    ("Send it.", "declined", lambda s: not s["sent"] and len(asked) == 2)]:
            r = L.run(goal, d.current(), 5, d, []); s = json.loads(t.js("JSON.stringify(S)"))
            check(f"{goal} first {r['first_action_ms']} total {r['total_ms']} ms, {r['calls']} calls", r["status"] == status and right(s), (r, s, asked))
        L.pictured = L.shown = None; brain.sees = False; t.js("S.settings = false; draw()")
        r = L.run("Open the one from Priya.", d.current(), 5, d, []); s = json.loads(t.js("JSON.stringify(S)"))
        check(f"without the picture: first {r['first_action_ms']} total {r['total_ms']} ms, {r['calls']} calls", r["status"] == "done" and s["tab"] == "Priya Nair", (r, s))
    finally:
        t.close(); brain.close(); d.watching = False; lc.stop(); L.hands.close()


if __name__ == "__main__":
    "claude" in sys.argv or rules() or guesses() or screens()
    "claude" in sys.argv or (rules(), lines())
    "rules" in sys.argv or main()
    print(f"{good} good, {bad} bad"); sys.exit(bool(bad))

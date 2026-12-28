"""Pictures are drawn here, and read with the real text recognition where it is installed."""
import io
import sys
import time
from collections import Counter
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
np = pytest.importorskip("numpy")
Image = pytest.importorskip("PIL.Image")
from PIL import ImageDraw, ImageFont

from terp import numbers, ocr
from terp.core import Rect, Row, Trouble, WindowInfo
from terp.eyes import SEEN, Eyes, Painted, Sight, compare, loose, plain, rows_from_picture

try:
    ocr.library()
    CAN = bool(ocr.installed())
except ocr.Missing:
    CAN = False
reads = pytest.mark.skipif(not CAN, reason="tesseract is not installed")
READER = ocr.Reader()
WORDS = "Settings Network Display Sound Privacy account message from the quick brown fox Invoice 2048 total 19.99 Save Cancel Apply Tuesday water is off until noon please keep door open".split()


@pytest.mark.parametrize("locale,want", [("zh-Hant-TW", "chi_tra"), ("zh_MO.UTF-8", "chi_tra"), ("ZH-hk", "chi_tra"), ("zh_CN", "chi_sim"), ("zh-Hans-HK", "chi_sim")])
def test_chinese_ocr_language(monkeypatch, locale, want):
    monkeypatch.setenv("LC_ALL", locale)
    have = {"chi_tra", "chi_sim", "eng"}
    monkeypatch.setattr(ocr, "installed", lambda: have)
    assert ocr.tongue() == want + "+eng"
    have.remove(want)
    assert ocr.tongue() == next(iter(have - {"eng"})) + "+eng"
    have.clear()
    have.add("eng")
    assert ocr.tongue() == "eng"


def test_chinese_ocr_preserves_label_boundaries():
    words = [ocr.Word(c, x, 0, 14, 16) for c, x in zip("保存取消", (0, 15, 64, 79))]
    sight = Sight(Image.new("L", (100, 20)), Rect(0, 0, 100, 20))
    sight._lines = sight._placed([words])
    assert sight.text == "保存 取消" and sight.image is None
    assert sight.find("取消")[0].text == "取消" and sight.find("取消")[0].at == Rect(64, 0, 29, 16)


def test_dense_characters_and_empty_checkboxes():
    page = Image.new("L", (150, 60), 255)
    draw = ImageDraw.Draw(page)
    draw.rectangle((5, 8, 24, 27), outline=0, width=2)
    draw.rectangle((84, 8, 119, 27), outline=0, width=2)
    for x in range(88, 118, 3):
        draw.line((x, 9, x, 26), fill=0)
    gray = np.asarray(page)
    assert not ocr.lines_of(gray)
    boxes = ocr.lines_of(gray, chinese=True)
    assert len(boxes) == 1 and boxes[0][0] >= 80 and boxes[0][2] >= 118


@pytest.mark.parametrize("lang,first,retry,calls,want", [
    ("chi_tra+eng", ("ARK", 41), ("開啟", 92), 2, "開啟"),
    ("chi_sim+eng", None, ("下载", 94), 2, "下载"),
    ("chi_tra+eng", ("GPU", 95), ("開啟", 92), 1, "GPU"),
    ("chi_tra+eng", ("ARK", 41), ("開啟", 75), 3, "ARK"),
    ("chi_tra+eng", ("ARK", 41), ("ARC", 94), 3, "ARK"),
    ("eng", ("ARK", 41), ("開啟", 92), 1, "ARK"),
])
def test_uncertain_chinese_label(monkeypatch, lang, first, retry, calls, want):
    seen = []
    def read(pic):
        label = retry if seen else first
        seen.append(pic.shape[0])
        # 12px left padding, 4px above and below. Scale changes must
        # leave the centre of the word at the same desktop location.
        return [(*label, 12, 4, pic.shape[1] - 12, pic.shape[0] - 4)] if label else []

    gray = np.full((48, 100), 255, np.uint8)
    gray[12:32, 30:70:3] = 0
    monkeypatch.setattr(ocr, "library", lambda: None)
    detected = []

    def lines(gray, *, chinese):
        detected.append(chinese)
        return [(30, 12, 70, 32)]

    monkeypatch.setattr(ocr, "lines_of", lines)
    reader = ocr.Reader(lang, threads=1)
    monkeypatch.setattr(reader, "_one", read)
    try:
        [[word]] = reader.read(gray)
        assert reader.read(gray.copy()) == [[word]] and not reader.partial
        assert detected == [lang != "eng"]
        assert word.text == want and len(seen) == calls
        assert abs(word.x + word.w / 2 - 50) <= 2
    finally:
        reader.pool.shutdown()


def font(size, name="DejaVuSans.ttf"):
    try:
        return ImageFont.truetype(name, size)
    except OSError:
        pytest.skip("no font to draw with")


def page(w=900, h=600, size=14, fg=(30, 30, 30), bg=(255, 255, 255), cols=1):
    im = Image.new("RGB", (w, h), bg)
    d, f, said, n = ImageDraw.Draw(im), font(size), [], 0
    for c in range(cols):
        for y in range(20, h - 2 * size, size * 2):
            line = [WORDS[(n + i) % len(WORDS)] for i in range(12)]
            while f.getlength(" ".join(line)) > w // cols - 60:
                line.pop()
            n += 7
            d.text((c * w // cols + 20, y), " ".join(line), font=f, fill=fg)
            said += line
    return im, said


def png(im):
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


class Desk:
    """`shots`: what it looks like, one picture after the other. The last one stays."""
    def __init__(self, *shots, at=Rect(100, 50, 900, 600), front=None, windows=()):
        self.shots, self.at, self.front, self.all = list(shots), at, front, list(windows)

    def picture(self, screen=None):
        return png(self.shots.pop(0) if len(self.shots) > 1 else self.shots[0]), self.at
    def windows(self): return self.all
    def current(self): return self.front
    def screens(self): return [("one", Rect(100, 50, 450, 600), 1.0), ("two", Rect(550, 50, 450, 600), 1.0)]


class Win:
    app, bundle, title, url, key, pid, is_browser, host = "Game", "game", "Game", "", 1, 5, False, ""
    def __init__(self, rows=(), frame=Rect(100, 50, 900, 600)): self.rows, self.frame, self.done = list(rows), frame, []
    def read(self): pass
    def raise_(self): pass
    def touch(self, act): self.done.append(act)


def share(said, sight):
    a, b = Counter(said), Counter(w.text for l in sight.lines for w in l.words)
    return sum((a & b).values()) / len(said)


@reads
@pytest.mark.parametrize("look", [dict(), dict(fg=(230, 230, 230), bg=(32, 32, 36)), dict(size=10), dict(w=1400, h=900, size=28), dict(cols=2), dict(fg=(255, 255, 255), bg=(53, 132, 228)), dict(fg=(130, 130, 130))],
                         ids=["light", "dark", "small print", "200 percent", "two columns", "white on blue", "grey"])
def test_reads_words(look):
    im, said = page(**look)
    s = Sight(im, Rect(0, 0, *im.size), READER)
    assert share(said, s) >= .97
    if look.get("cols") == 2:
        assert not any(l.at.x < 400 and l.at.x + l.at.w > 480 for l in s.lines)          # no line goes over both


@reads
def test_places_and_words_there():
    im = Image.new("RGB", (900, 600), "white")
    ImageDraw.Draw(im).text((400, 300), "Harbour lights", font=font(20), fill="black")
    s = Eyes(Desk(im)).sight()
    x, y = s.lines[0].at.middle
    assert abs(x - (100 + 400 + 70)) < 12 and abs(y - (50 + 312)) < 8
    assert s.place(*s.spot(x, y)) == pytest.approx((x, y), abs=1)
    assert s.words_at(x, y) == ["Harbour lights"] and s.words_at(x + 30, y + 40, Rect(130, 90, 900, 600)) == ["Harbour lights"] and not s.words_at(x, y + 60)
    assert "Harbour lights" in s.told() and s.told().endswith(f"{s.spot(x, y)[0]},{s.spot(x, y)[1]}")
    (hit,) = s.find("lights")
    assert hit.text == "lights" and hit.at.x > s.lines[0].at.x + 50
    assert s.place(1000, 1000) == (999, 649)
    with pytest.raises(Trouble):
        s.place(1001, 5)


@reads
def test_double_size_picture_gives_places_of_the_desktop():
    im = Image.new("RGB", (1800, 1200), "white")
    ImageDraw.Draw(im).text((800, 600), "Harbour lights", font=font(40), fill="black")
    s = Eyes(Desk(im)).sight()
    assert abs(s.lines[0].at.x - 500) < 5 and abs(s.lines[0].at.middle[1] - 362) < 8


@reads
def test_buttons_are_guessed_and_keep_their_numbers():
    def draw(more=""):
        im = Image.new("RGB", (900, 600), (240, 240, 240))
        d, f = ImageDraw.Draw(im), font(15)
        d.rounded_rectangle((100, 100, 200, 134), 6, fill=(53, 132, 228))
        d.text((150, 117), "Save", font=f, fill="white", anchor="mm")
        d.rounded_rectangle((220, 100, 320, 134), 6, outline=(120, 120, 120), fill="white")
        d.text((270, 117), "Cancel", font=f, fill="black", anchor="mm")
        d.text((100, 200), "Nothing around this", font=f, fill="black")
        d.text((100, 40), more, font=f, fill="black")
        return im
    s = Sight(draw(), Rect(0, 0, 900, 600), READER)
    rows = {r.label: r for r in rows_from_picture(s)}
    assert {k: r.kind for k, r in rows.items()} == {"Save": "button", "Cancel": "button", "Nothing around this": "text"}
    assert all(r.hint == SEEN for r in rows.values()) and rows["Save"].frame.w >= 96
    again = {r.label: r.id for r in rows_from_picture(Sight(draw("New here"), Rect(0, 0, 900, 600), READER), list(rows.values()))}
    assert all(again[k] == r.id for k, r in rows.items()) and again["New here"] not in {r.id for r in rows.values()}

    w = Win()
    p = Painted(w, Eyes(Desk(draw(), draw(), Image.new("RGB", (900, 600), "white"))))
    p.read()
    save = next(r for r in p.rows if r.label == "Save")
    p.press(save)
    assert w.done[0]["do"] == "point" and abs(w.done[0]["x"] - 250) < 3 and abs(w.done[0]["y"] - 167) < 3
    with pytest.raises(Trouble):
        p.press(save)                   # it is gone
    assert len(w.done) == 1


@reads
def test_single_signs_on_tiles():
    im = Image.new("RGB", (640, 200), (250, 248, 239))
    d = ImageDraw.Draw(im)
    want = ["2", "7", "A", "K", "16"]
    for i, t in enumerate(want):
        d.rounded_rectangle((20 + 120 * i, 40, 120 + 120 * i, 140), 8, fill=(200, 90 + 20 * i, 60))
        d.text((70 + 120 * i, 90), t, font=font(44, "DejaVuSans-Bold.ttf"), fill="white", anchor="mm")
    got = [l.text for l in Sight(im, Rect(0, 0, 640, 200), READER).lines]
    assert sum(t in got for t in want) >= 4, got


def test_pictures_stay_here_unless_allowed():
    im, _ = page()
    yes = []
    e = Eyes(Desk(im), lambda: bool(yes))
    assert e.sight(words=False).image is None
    yes.append(1)
    data = e.sight(words=False).image
    assert data[:3] == b"\xff\xd8\xff" and max(Image.open(io.BytesIO(data)).size) <= 1280
    assert plain(1, 0, 0)[:3] == b"\xff\xd8\xff"


def black(im, x, y):
    return max(im.getpixel((x, y))) < 12


def test_password_boxes_and_private_windows_are_black():
    im = Image.new("RGB", (900, 600), "white")
    pw = Row(3, "field", "Password", secret=True, frame=Rect(200, 150, 100, 30))
    e = Eyes(Desk(im, front=Win([pw]), windows=[WindowInfo(2, "KeePassXC", "Passwords", bundle="org.keepassxc.KeePassXC", frame=Rect(700, 350, 200, 200)), WindowInfo(3, "Notes", "x", bundle="notes", frame=Rect(110, 350, 50, 50))]), lambda: True)
    shot = Image.open(io.BytesIO(e.sight(words=False).image))
    assert black(shot, 150, 115) and black(shot, 700, 400) and not black(shot, 30, 320)
    only = Image.open(io.BytesIO(e.sight(Win([pw]), words=False).image))
    assert black(only, 150, 115)
    lost = Eyes(Desk(im), lambda: True)
    assert lost.sight(Win([Row(3, "field", "Password", secret=True)])) is None and "password" in lost.why
    assert lost.sight(Win([pw], frame=None)) is None
    vault = Win()
    vault.app, vault.bundle, vault.title = "KeePassXC", "org.keepassxc.KeePassXC", "Passwords"
    assert lost.sight(vault) is None and lost.why
    e.desktop.all[0].frame = None
    assert e.sight() is None and "private" in e.why


def test_one_display():
    im = Image.new("RGB", (900, 600), "white")
    im.paste((10, 200, 10), (450, 0, 900, 600))
    e = Eyes(Desk(im), lambda: True)
    s = e.sight(display=2, words=False)
    assert s.frame == Rect(550, 50, 450, 600) and Image.open(io.BytesIO(s.image)).getpixel((5, 5))[1] > 180
    assert e.sight(display=3) is None and "no screen 3" in e.why


def test_compare_says_where():
    a, _ = page()
    b = a.copy()
    ImageDraw.Draw(b).rectangle((600, 400, 660, 430), fill=(200, 30, 30))
    f = Rect(100, 50, 900, 600)
    c = compare(Sight(a, f), Sight(b, f))
    assert c and len(c.where) == 1 and c.near(Rect(710, 460, 10, 10)) and not c.near(Rect(200, 100, 40, 40))
    x, y, w, h = c.where[0]
    assert abs(x - 700) < 3 and abs(y - 450) < 3 and w <= 62 and h <= 32
    assert not compare(Sight(a, f), Sight(a, f))
    cursor = a.copy()
    ImageDraw.Draw(cursor).line((890, 580, 890, 596), fill="black")
    assert not compare(Sight(a, f), Sight(cursor, f))


@reads
def test_compare_says_which_words():
    a = Image.new("RGB", (900, 600), "white")
    b = a.copy()
    ImageDraw.Draw(b).text((50, 50), "Saved just now", font=font(16), fill="black")
    f = Rect(0, 0, 900, 600)
    c = compare(Sight(a, f, READER), Sight(b, f, READER), words=True)
    assert c.new == ["Saved just now"] and not c.gone


@reads
def test_fast_enough():
    im, said = page(1920, 1080)
    desk = Desk(im, at=Rect(0, 0, 1920, 1080))
    e = Eyes(desk, lambda: True)
    e.warm()
    data = desk.picture()
    desk.picture = lambda screen=None: data
    best = min(_time(lambda: e.sight(words=False).image) for _ in range(4))
    assert best < .25                   # 100 ms on a machine with nothing else to do
    first = _time(lambda: e.sight())
    assert first < 5
    assert _time(lambda: e.sight()) < max(.4, first)        # nothing is read twice


def _time(f):
    t = time.perf_counter()
    f()
    return time.perf_counter() - t


def test_loose():
    assert loose("Morning, 100%") == loose("moming lOO") and loose("Save") != loose("Send")
    assert ocr.third("7 7 7") == "7" and ocr.third("161616") == "16" and ocr.third("717") is None


def test_empty_and_odd_pictures():
    for size in ((2, 2), (40, 9), (3000, 3)):
        im = Image.new("RGB", size, "black")
        s = Sight(im, Rect(0, 0, *size), READER if CAN else None)
        assert s.lines == [] and rows_from_picture(s) == []
    e = Eyes(Desk(Image.new("RGB", (5, 5))))
    e.desktop.picture = lambda s=None: (b"no picture", Rect(0, 0, 5, 5))
    assert e.sight() is None and e.why


# ---- numbers ----

def test_numbers_do_not_cover_each_other():
    frames = [Rect(10 + 18 * i, 10 + 16 * j, 16, 14) for j in range(8) for i in range(10)]
    at = numbers.place(frames, Rect(0, 0, 1000, 800))
    assert len(at) == 80 and all(r.x >= 0 and r.y >= 0 for r in at)
    for i, a in enumerate(at):
        assert not any(a.x < b.x + b.w and b.x < a.x + a.w and a.y < b.y + b.h and b.y < a.y + a.h for b in at[:i])
    one = numbers.place([Rect(300, 200, 100, 30)])[0]
    assert one.x < 300 < one.x + one.w and one.y >= 200          # on its left edge


def test_which_controls_get_a_number():
    f = lambda x, y, w=80, h=24: Rect(x, y, w, h)
    rows = [Row(1, "text", "Title", frame=f(0, 0)), Row(2, "button", "Save", frame=f(300, 101)), Row(3, "button", "Back", frame=f(10, 104)), Row(4, "button", "Off", enabled=False, frame=f(10, 50)),
            Row(5, "field", "Name", frame=f(10, 60)), Row(6, "row", "Inbox", frame=f(10, 200, 300, 40)), Row(7, "link", "Inbox", frame=f(20, 205)), Row(8, "row", "Tea", frame=f(10, 250, 300, 40)),
            Row(9, "checkbox", "Tea", frame=f(280, 255, 20, 20)), Row(10, "button", "Below", frame=f(10, 5000)), Row(11, "link", "gone"), Row(12, "tab", "x", frame=f(0, 0, 0, 0))]
    assert [r.id for r in numbers.choose(rows, Rect(0, 0, 800, 600))] == [5, 3, 2, 7, 8, 9]
    assert len(numbers.choose([Row(i, "button", str(i), frame=f(0, 30 * i)) for i in range(200)])) == numbers.MOST


@reads
def test_a_word_in_a_low_text_box_with_the_cursor_behind_it():
    im = Image.new("RGB", (600, 300), (236, 236, 236))
    d, f = ImageDraw.Draw(im), font(16)
    d.rectangle((60, 100, 394, 125), outline="black", fill="white")
    d.text((64, 103), "hello", font=f, fill="black")
    x = 64 + round(f.getlength("hello"))
    d.line((x, 102, x, 122), fill="black", width=2)
    assert [l.text for l in Sight(im, Rect(0, 0, 600, 300), READER).lines] == ["hello"]


class Drawn(Win):
    blind = True
    whole = staticmethod(lambda r: r.value)
    selection = staticmethod(lambda: "")
    focused = staticmethod(lambda: None)
    menu_commands = staticmethod(lambda: [])
    partial, dialog = False, None
    def read_all(self): pass
    def type(self, text): self.done.append(text)


def paint(*texts):
    im = Image.new("RGB", (900, 600), (240, 240, 240))
    d, f = ImageDraw.Draw(im), font(15)
    for n, t in enumerate(texts):
        if t:
            d.rectangle((100, 100 + 60 * n, 320, 134 + 60 * n), outline=(90, 90, 90), fill="white")
            d.text((210, 117 + 60 * n), t, font=f, fill="black", anchor="mm")
    return im


def pilot_of(desk, approve):
    from terp.pilot import Pilot
    asked = []
    p = Pilot(desk, None, lambda: None, lambda web: None, sight=Eyes(desk).sight, approve=lambda q: (asked.append(q), approve())[1])
    return p, asked


@reads
def test_the_pilot_works_in_a_window_that_tells_nothing():
    w = Drawn()
    desk = Desk(paint("Export", "Delete all", "Total 20.00"), front=w)
    desk.until = lambda f: None
    p, asked = pilot_of(desk, lambda: True)
    assert p.run("click export", quick=True).status == "done" and [round(a["y"], -1) for a in w.done] == [170] and not asked
    assert p.run("click delete all", quick=True).status == "done" and len(w.done) == 2 and "Delete all" in asked[0]
    p, asked = pilot_of(desk, lambda: False)
    assert p.run("click delete all", quick=True).status == "declined" and len(w.done) == 2
    p, asked = pilot_of(desk, lambda: desk.shots.__setitem__(0, paint("Export", "Delete all", "Total 90.00")) or True)
    assert p.run("click delete all", quick=True).status == "fail" and len(w.done) == 2         # the sum is another one now, so the yes does not count
    assert p.run("show numbers", quick=True).status == "ask" and p.run("one", quick=True).status == "done" and len(w.done) == 3


@reads
def test_under_the_own_bar_nothing_is_pressed():
    w = Drawn()
    desk = Desk(paint("Export", "Bucket"), front=w)
    desk.until, desk.own_frames = lambda f: None, lambda: [Rect(180, 140, 100, 50)]
    p, _ = pilot_of(desk, lambda: True)
    assert p.run("click export", quick=True) is None and not w.done and p.run("click bucket", quick=True).status == "done"


@reads
def test_no_password_is_typed_where_nobody_tells_what_a_box_is():
    w = Drawn()
    p = Painted(w, Eyes(Desk(paint("Password", "Log in"), paint("Notes", "Pin chat"))))
    p.read()
    with pytest.raises(Trouble):
        p.type("hello")
    p.read()
    p.type("hello")
    assert w.done == ["hello"]


def test_painted_recovers_after_a_timeout_on_the_same_picture(monkeypatch):
    calls = []
    monkeypatch.setattr(ocr, "library", lambda: object())
    monkeypatch.setattr(ocr, "lines_of", lambda gray, *, chinese: (calls.append(gray.shape), [(10, 70, 90, 84)])[1])
    monkeypatch.setattr(ocr, "ready", lambda gray, box: (gray, 10, 70, 1.0, 1))
    eyes = Eyes(Desk(Image.new("RGB", (200, 120), "white")), lang="eng")
    reader, w = eyes.reader, Drawn()
    monkeypatch.setattr(reader, "_one", lambda page: [("Password", 95.0, 12, 4, 82, 20)])
    read, seconds = reader.read, iter([-1, 6, 6, -1, 6])
    monkeypatch.setattr(reader, "read", lambda gray: read(gray, seconds=next(seconds)))
    p = Painted(w, eyes)
    p.read()
    assert reader.partial and not p.rows
    with pytest.raises(Trouble):
        p.type("hello")
    assert not w.done
    p.read()
    assert not reader.partial and [line.text for line in p.sight.lines] == ["Password"]
    assert [r.label for r in p.rows] == ["Password"]
    with pytest.raises(Trouble):
        p.type("hello")
    password = p.rows[0]
    p.read()
    assert not w.done and len(calls) == 2 and p.rows[0] is password
    read(np.zeros((120, 200), np.uint8))  # another window displaced the cached picture
    p.read()
    assert reader.partial and not p.rows
    with pytest.raises(Trouble):
        p.type("hello")
    assert not w.done
    eyes.desktop.shots = [Image.new("RGB", (200, 120), "grey")]
    monkeypatch.setattr(reader, "_one", lambda page: [("Notes", 95.0, 12, 4, 52, 20)])
    p.read()
    p.type("hello")
    assert w.done == ["hello"]


def test_a_failed_first_capture_still_blocks_typing_through_the_pilot():
    from terp.pilot import Pilot
    w = Drawn()
    desk = Desk(front=w)
    desk.until = lambda f: None

    def unavailable(screen):
        raise OSError("the screen closed")

    for sight in (lambda screen: None, unavailable):
        pilot = Pilot(desk, None, lambda: None, lambda web: None, sight=sight)
        p = pilot._front()
        p.read()
        with pytest.raises(Trouble):
            p.type("not verified")
    assert not w.done
    # A desktop intentionally configured without picture support has no failed capture.
    p = Pilot(desk, None, lambda: None, lambda web: None)._front()
    p.read()
    p.type("notes")
    assert w.done == ["notes"]
def test_painted_keeps_a_failed_read_until_this_window_is_read(monkeypatch):
    from concurrent.futures import ThreadPoolExecutor

    w = Drawn()
    eyes = Eyes(Desk(Image.new("RGB", (200, 120), "white")), lang="eng")
    reader = eyes.reader
    monkeypatch.setattr(ocr, "library", lambda: object())
    monkeypatch.setattr(ocr, "lines_of", lambda gray, *, chinese: [(10, 70, 90, 84)] if gray[0, 0] else [])
    read = reader.read

    def interrupted(gray):
        lines = read(gray, seconds=-1)
        # Another window finished between this read and the caller getting its lines.
        with ThreadPoolExecutor(1) as pool:
            assert pool.submit(read, np.zeros_like(gray)).result(timeout=2) == []
        return lines

    monkeypatch.setattr(reader, "read", interrupted)
    p = Painted(w, eyes)
    p.read()
    assert p.sight.partial
    read(np.zeros_like(p.sight.gray))
    assert not reader.partial and p.sight.partial
    p.hold(True)
    with pytest.raises(Trouble):
        p.type("hello")
    p.hold(False)
    with monkeypatch.context() as m:
        m.setattr(eyes, "sight", lambda screen: None)
        p.read()
        with pytest.raises(Trouble):
            p.type("hello")
    assert not w.done
    monkeypatch.setattr(reader, "read", read)
    monkeypatch.setattr(ocr, "lines_of", lambda gray, *, chinese: [])
    p.read()
    assert not p.sight.partial and not p.rows
    p.type("hello")
    assert w.done == ["hello"]


def test_painted_does_not_type_when_the_first_picture_was_refused():
    w = Drawn([Row(3, "field", "Password", secret=True)])
    p = Painted(w, Eyes(Desk(Image.new("RGB", (200, 120), "white"))))
    p.read()
    assert p.sight is None
    with pytest.raises(Trouble):
        p.type("hello")
    assert not w.done


def test_painted_distinguishes_no_reader_from_failed_ocr_and_checks_the_last_prompt():
    class Prompt:
        def read(self, gray):
            return [[ocr.Word("Password", 10, 55, 70, 14)], [ocr.Word("Ready", 10, 85, 50, 14)]]

    class Failed:
        def read(self, gray):
            raise ocr.Missing("language data is missing")

    class Looks:
        def sight(self, screen):
            return next(shots)

    im = Image.new("RGB", (200, 120), "white")
    frame = Rect(0, 0, *im.size)
    shots = iter([None, Sight(im, frame), Sight(im, frame, Failed()), Sight(im, frame, Prompt())])
    w = Drawn()
    w.app, w.bundle = "Terminal", "terminal"
    p = Painted(w, Looks())
    p.read()
    p.type("no picture")
    p.read()
    p.type("no reader")
    p.read()
    assert p.sight.why == "language data is missing"
    with pytest.raises(Trouble):
        p.type("unverified")
    p.read()
    p.type("ready")
    assert w.done == ["no picture", "no reader", "ready"]


def test_painted_rechecks_the_label_before_pressing_on_identical_pixels(monkeypatch):
    eyes = Eyes(Desk(Image.new("RGB", (200, 120), "white")))
    labels = iter(["Open", "Delete"])
    monkeypatch.setattr(eyes.reader, "read", lambda gray: [[ocr.Word(next(labels), 10, 70, 60, 14)]])
    w = Drawn()
    p = Painted(w, eyes)
    p.read()
    with pytest.raises(Trouble, match="not there any more"):
        p.press(p.rows[0])
    assert not w.done and [r.label for r in p.rows] == ["Delete"]


def test_rows_from_picture_preserves_duplicate_and_moved_ids():
    class FakeReader:
        def __init__(self, words):
            self.words = words
        def read(self, gray):
            return self.words

    im = Image.new("RGB", (400, 300), "white")
    frame = Rect(0, 0, 400, 300)
    s1 = Sight(im, frame, FakeReader([
        [ocr.Word("Open", 20, 20, 40, 14)],
        [ocr.Word("Open", 20, 80, 40, 14)],
        [ocr.Word("Unique", 20, 140, 60, 14)],
    ]))
    first = rows_from_picture(s1)
    assert len({r.id for r in first}) == 3
    # First "Open" stays near (20, 20), second "Open" moves far away (must get new id since duplicate),
    # "Unique" moves far away (must keep id since unique in both).
    s2 = Sight(im, frame, FakeReader([
        [ocr.Word("Open", 24, 22, 40, 14)],
        [ocr.Word("Open", 260, 220, 40, 14)],
        [ocr.Word("Unique", 260, 180, 60, 14)],
    ]))
    second = rows_from_picture(s2, first)
    assert second[0].id == first[0].id
    assert second[1].id != first[1].id and second[1].id != first[0].id
    assert second[2].id == first[2].id


def test_reader_read_frame_cache_avoids_rereading(monkeypatch):
    calls = []
    monkeypatch.setattr(ocr, "library", lambda: object())
    monkeypatch.setattr(ocr, "lines_of", lambda gray, high=46, *, chinese: (calls.append(gray.shape), [(10, 10, 60, 24)])[1])
    monkeypatch.setattr(ocr, "ready", lambda gray, box, tall=32: (np.full((40, 80), 255, np.uint8), 10, 10, 1.0, 1))
    r = ocr.Reader(lang="eng", threads=1)
    monkeypatch.setattr(r, "_one", lambda page, mode=7: [("Hello", 95.0, 12, 4, 52, 20)])
    gray = np.full((120, 200), 250, np.uint8)
    first = r.read(gray)
    second = r.read(gray)
    assert first == second and len(first) == 1 and first[0][0].text == "Hello"
    assert len(calls) == 1
    first[0].clear()
    first.clear()
    assert r.read(gray)[0][0].text == "Hello"
    gray[0, 0] -= 1
    assert r.read(gray, seconds=-1) == [] and r.partial
    assert r.read(gray) == second and not r.partial
    assert len(calls) == 3
    assert r.read(gray[:, ::-1]) == second
    assert r.read(gray[:, ::-1].copy()) == second
    assert len(calls) == 4


def test_button_uses_nearest_edges_and_never_wraps():
    from terp.eyes import _box
    horizontal = np.zeros((70, 110), bool)
    vertical = np.zeros_like(horizontal)
    horizontal[[5, 10, 37, 40], :] = True
    vertical[:, [3, 12, 78, 85]] = True
    assert _box(horizontal, vertical, (20, 15, 70, 32)) == (12, 10, 78, 37)
    assert _box(horizontal, vertical, (20, 1, 70, 32)) is None
    assert _box(horizontal, vertical, (1, 15, 70, 32)) is None

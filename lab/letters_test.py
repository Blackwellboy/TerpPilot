"""Words read from a picture: small ones, on a wide screen, and at sizes where Windows' text recognition loses half of the page.

    python lab/letters_test.py       no window, no model. The second part needs Windows' text recognition, and says so when there is none
"""
import random, sys, threading, time
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import cv2, numpy as np
import eyes, sight
good = []


def check(name, ok, seen=""):
    good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:600], flush=True)


class Loses:
    """Reads two lines, and in the larger picture only one. Each call says how large its picture was."""
    def __init__(self, readers=1):
        self.wide, self.at_once, self.most = [], 0, 0
        self.lock = threading.Lock()
        self.ready = threading.Barrier(readers, timeout=4)

    def words(self, picture):
        wide = cv2.imdecode(np.frombuffer(picture, np.uint8), 1).shape[1]
        with self.lock:
            self.wide.append(wide)
            self.at_once += 1
            self.most = max(self.most, self.at_once)
        try:
            # Even on a busy runner both reads must be in progress together.
            # A serial implementation breaks the barrier instead of passing.
            self.ready.wait()
        finally:
            with self.lock:
                self.at_once -= 1
        k, e = {self.real: (1, 0), 2 * self.real + 80: (2, 40)}.get(wide, (1.5, 0))
        return [[("Save", e + 10 * k, e + 10 * k, 30 * k, 12 * k), ("draft", e + 44 * k, e + 10 * k, 30 * k, 12 * k)]] + ([[("File", 10 * k, 50 * k, 20 * k, 12 * k)]] if k == 1 else [])


def logic():
    for size, wide, asked in ((1, 800, [800, 1680]), (1.25, 800, [800, 1200]), (1.25, 1900, [1900, 2850]), (1, 2560, [2560, 3840]), (1.5, 1900, [1900]), (1, 3840, [3840])):
        r = Loses(len(asked)); r.real = wide; got = sight.lines_in(np.zeros((400, wide, 3), np.uint8), r, size)
        check(f"{wide} wide at {size:.0%}: read in {len(asked)} sizes, nothing lost and nothing twice", sorted(r.wide) == asked and sorted(w[0] for line in got for w in line) == ["File", "Save", "draft"] and r.most == len(asked), (r.wide, r.most, got))
        check("  and each word is where it is in the picture", all(abs(w[1] - x) < .01 and abs(w[2] - y) < .01 for line in got for w in line for n, x, y in [("Save", 10, 10), ("draft", 44, 10), ("File", 10, 50)] if n == w[0]), got)

    for gone in ("Save", "draft", "now"):        # the larger picture shows two words of three: they are still one label, in their order
        class Part(Loses):
            def words(self, picture): k, e = (1, 0) if cv2.imdecode(np.frombuffer(picture, np.uint8), 1).shape[1] == 800 else (2, 40); return [[(t, e + x * k, e + y * k, 30 * k, 12 * k) for t, x, y in line if k == 1 or t != gone] for line in ([("Mail", 10, 50)], [("Save", 10, 10), ("draft", 44, 11), ("now", 78, 10)])]
        got = sight.pieces(sight.lines_in(np.zeros((400, 800, 3), np.uint8), Part(), 1)); check(f"only the plain picture shows {gone!r}: it stays in its label", sorted(t for t, _ in got) == ["Mail", "Save draft now"], got)

    class Apart(Loses):                          # two buttons close together, and the larger picture shows only one of them
        def words(self, picture): k, e = (1, 0) if cv2.imdecode(np.frombuffer(picture, np.uint8), 1).shape[1] == 800 else (2, 40); return [[(t, e + x * k, e + 10 * k, 30 * k, 12 * k)] for t, x in (("Save", 10), ("Close", 50)) if k == 1 or t == "Save"]
    got = sight.pieces(sight.lines_in(np.zeros((400, 800, 3), np.uint8), Apart(), 1)); check("the button beside it, which only the plain picture shows, is one of its own", sorted(t for t, _ in got) == ["Close", "Save"], got)

    class Half(Loses):                           # each picture shows another word of one label
        def words(self, picture): return [[("Save", 10, 10, 30, 12)]] if cv2.imdecode(np.frombuffer(picture, np.uint8), 1).shape[1] == 800 else [[("draft", 40 + 88, 40 + 20, 60, 24)], [("Close", 40 + 168, 40 + 20, 60, 24)]]
    got = sight.pieces(sight.lines_in(np.zeros((400, 800, 3), np.uint8), Half(), 1)); check("each picture shows another word of a label: one label again, and the button beside it is not part of it", sorted(t for t, _ in got) == ["Close", "Save draft"], got)

    class Fails(Loses):
        def words(self, picture): raise RuntimeError("no text recognition")
    r = Fails(); r.real = 800
    try: sight.lines_in(np.zeros((400, 800, 3), np.uint8), r, 1); check("without text recognition it says so", False)
    except RuntimeError as e: check("without text recognition it says so", "no text" in str(e))


    for angle in (-1.8, 2.5):
        c, s = np.cos(np.radians(angle)), np.sin(np.radians(angle)); x, y = 40 + 15 - 500, 30 + 6 - 300; got = eyes.upright([[("File", 500 + c * x + s * y - 15, 300 - s * x + c * y - 6, 30, 12)]], angle, 500, 300)[0][0]
        check(f"a page that Windows takes for tilted by {angle} degrees: the word is where it stands", max(abs(got[1] - 40), abs(got[2] - 30)) < .01 and got[3:] == (30, 12), got)


def language():
    """Installed language packs and a switch while the previous page is still being read."""
    import asyncio
    from types import SimpleNamespace as Fake
    from unittest.mock import patch
    import tongue

    class Engines:
        profile = "en-US"
        available_recognizer_languages = [Fake(language_tag=t) for t in ("en-US", "zh-Hans-CN", "zh-Hant-TW")]
        broken = set()

        @classmethod
        def try_create_from_user_profile_languages(cls):
            return Fake(recognizer_language=Fake(language_tag=cls.profile)) if cls.profile else None

        @classmethod
        def try_create_from_language(cls, language):
            if language.language_tag in cls.broken:
                raise OSError("missing pack")
            return Fake(recognizer_language=language)

    async def recognize(picture, engine):
        if picture == b"first":
            tongue.code = "zh"
            other = await asyncio.to_thread(reader.words, b"second")
            check("the second page already uses Chinese", other == "zh-Hans-CN", other)
        return engine.recognizer_language.language_tag

    with patch.dict(sys.modules, {"winrt.windows.media.ocr": Fake(OcrEngine=Engines)}), patch.object(tongue, "code", "en"):
        reader = eyes.Reader()
        reader._words = recognize
        check("the old English engine cannot take over when it comes back", reader.words(b"first") == "en-US" and reader.words(b"third") == "zh-Hans-CN")
        tongue.code = "en"
        check("switching back needs no restart", reader.words(b"fourth") == "en-US")
        Engines.profile = "zh-Hant-TW"
        tongue.code = "zh"
        check("keep the user's Chinese script when it fits", reader.words(b"fifth") == "zh-Hant-TW")
        Engines.profile = "en-US"
        Engines.broken.add("zh-Hans-CN")
        check("another installed Chinese pack can still read", eyes.Reader.engine("zh").recognizer_language.language_tag == "zh-Hant-TW")
        check("no matching pack keeps Windows' own reader", eyes.Reader.engine("ko").recognizer_language.language_tag == "en-US")
        Engines.profile = None
        check("an installed Chinese pack works without a profile reader", eyes.Reader.engine("zh").recognizer_language.language_tag == "zh-Hant-TW")
        try:
            eyes.Reader.engine("ko")
            check("no reader at all is reported", False)
        except RuntimeError as e:
            check("no reader at all is reported", "not installed" in str(e))


def language_cache():
    from types import SimpleNamespace as Fake
    from unittest.mock import patch
    import tongue
    window = Fake(at={"window_id": 0})
    view = sight.Sight()
    view.corner, view.k, view.size = (0, 0), 1, 1
    view.shot = lambda w: np.zeros((50, 80, 3), np.uint8)
    def lines(*args):
        return [[(t, 10 * i, 0, 10, 14) for i, t in enumerate(("保", "存") if tongue.code == "zh" else ("Save",))]]
    with patch.object(sight.native, "kind", lambda h: ""), patch.object(sight.tk, "boxes", lambda h: []), patch.object(sight, "things", lambda *a: []), patch.object(sight, "lines_in", lines), patch.object(tongue, "code", "en"):
        view.look(window, None)
        view.look(window, None)
        check("same picture and language reuse the reading", view.reads == 1 and view.words == "Save")
        tongue.code = "zh"
        view.look(window, None)
        view.look(window, None)
        check("changing language rereads unchanged pixels once", view.reads == 2 and view.words == "保存")


def real():
    from PIL import Image, ImageDraw, ImageFont
    try: r = eyes.Reader()
    except (ImportError, RuntimeError) as e: return print("   no text recognition here, so nothing real was read:", e)
    small, menu = (ImageFont.truetype("segoeui.ttf", n) for n in (11, 16)); random.seed(5)
    words = "File Edit View Help Insert Format Tools Window Archive Reply Forward Settings Profile Account Billing Invoice March April Kettle Honey".split()
    page = Image.new("RGB", (1900, 950), "white"); d = ImageDraw.Draw(page); at = {}
    for i, w in enumerate(words): x, y, f = (20 + 54 * i, 8, menu) if i < 4 else (24 + 150 * (i % 4), 76 + 44 * (i // 4), small if i % 2 else menu); d.text((x, y), w, "#202124", f); b = d.textbbox((x, y), w, f); at[w] = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
    page, lost, off, ms = np.array(page)[:, :, ::-1], [], [], []
    for _ in range(60):
        w, h = random.randint(680, 1900), random.randint(330, 950); t = time.perf_counter(); read = [x for line in sight.lines_in(page[:h, :w].copy(), r, 1) for x in line]; got = [x[0] for x in read]; ms.append(1000 * (time.perf_counter() - t))
        off += [(w, h, n, round(x + a / 2 - at[n][0]), round(y + b / 2 - at[n][1])) for n, x, y, a, b in read if n in at and max(abs(x + a / 2 - at[n][0]), abs(y + b / 2 - at[n][1])) > 5]
        lost += [(w, h, x) for x in words if got.count(x) != 1]
    check(f"20 words at 60 sizes of a window, each read once ({sorted(ms)[30]:.0f} ms)", len(lost) <= 12, lost[:12])          # a word that is read wrong now and then is no lost line
    check("and each one where it stands, within 5 pixels", not off, off[:9])
    out = []; ts = [threading.Thread(target=lambda: out.append(len(sight.lines_in(page, r, 1)))) for _ in range(4)]; [t.start() for t in ts]; [t.join(20) for t in ts]
    check("four windows at the same time", len(out) == 4 and len(set(out)) == 1, out)


logic(); language(); language_cache(); real(); print(f"{sum(good)} of {len(good)}"); sys.exit(not all(good))

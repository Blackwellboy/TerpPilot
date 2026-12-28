"""PDF forms, the depths: pdfpage.py and pdfink.py where pdfform_test.py does not go. Made-up forms only, no window, no model, no drawing engine.

It proves that a page that lies on its side, stands on its head or is cut out of a larger sheet has the same blanks in the same places as he sees them, and is written the right way up;
that every way a PDF has to say "letter", "line" and "box" is understood; that text is only written where it fits and in letters that come out right;
that damaged files end in one plain sentence and never in a crash; and that a place to sign is not taken for a place to write.

    python lab/pdfdeep_test.py
"""
import io, os, random, re, struct, sys, tempfile, threading
from here import LAB, ROOT
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import pdf_pages as made, pdfink, pdfpage, pypdf
from PIL import Image
from pypdf.generic import FloatObject
good, bad, dice = 0, 0, random.Random(1815)


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:700]}", flush=True)


def near(a, b, by=.6): return len(a) == len(b) and all(abs(x - y) <= by for x, y in zip(a, b))
def tight(f, *a, **k):
    try: f(*a, **k); return None
    except pdfink.Tight as e: return e
def closed(raw):
    try: pdfpage.Form(raw); return None
    except pdfpage.Closed as e: return str(e)
def page(body, *more, **k): return made.pdf([(body, [], *more)], **k)
def sheet(body, *more, **k): F = pdfpage.Form(page(body, *more, **k)); return F.prints[0]
def said(s): return [pdfpage.flat(pdfpage.spelt(r)) for r in s.rows]
def places(F): return [(b.kind, b.label, b.spots[0][1]) for b in F.blanks]


# ---- a font of our own, so that the test is the same on every PC ------------------------------------------------
WIDE = {" ": 278, "i": 222, "l": 222, "I": 278, ".": 278, ",": 278, "W": 944, "m": 833, "M": 833, "-": 333, "/": 278}
def font_file():
    """Letters of Latin, Cyrillic and Hebrew without any picture: only what the program reads of a font. One run of letters is told by an offset, one by a list, as real fonts do."""
    runs = [(0x20, 0x17F, False), (0x300, 0x303, False), (0x410, 0x44F, True), (0x5D0, 0x5EA, False), (0xFFFF, 0xFFFF, False)]; wide, g, ends, starts, adds, offs, listed = [500], 1, [], [], [], [], []
    for n, (a, b, by_list) in enumerate(runs):
        ends.append(b); starts.append(a)
        if a == 0xFFFF: adds.append(1); offs.append(0); continue
        wide += [WIDE.get(chr(x), 556) + (x % 7 if x > 255 else 0) for x in range(a, b + 1)]
        if by_list: adds.append(3); offs.append(2 * (len(runs) - n) + 2 * len(listed)); listed += [g + x - a - 3 for x in range(a, b + 1)]
        else: adds.append(g - a); offs.append(0)
        g += b - a + 1
    k = len(runs); four = struct.pack(">7H", 4, 16 + 8 * k + 2 * len(listed), 0, 2 * k, 0, 0, 0) + struct.pack(f">{k}H", *ends) + b"\0\0" + struct.pack(f">{k}H", *starts) + struct.pack(f">{k}h", *adds) + struct.pack(f">{k}H", *offs) + struct.pack(f">{len(listed)}H", *listed)
    cmap = struct.pack(">HH", 0, 2) + struct.pack(">HHI", 1, 0, 20) + struct.pack(">HHI", 3, 1, 26) + b"\0\0\0\6\0\0" + four; wide += [777]
    parts = {"cmap": cmap, "head": b"\0" * 18 + struct.pack(">H", 1000) + b"\0" * 34, "hhea": b"\0" * 34 + struct.pack(">H", len(wide)), "hmtx": b"".join(struct.pack(">Hh", w, 0) for w in wide) + b"\0\0" * 5}
    out, at, body = struct.pack(">IHHHH", 0x10000, len(parts), 0, 0, 0), 12 + 16 * len(parts), b""
    for name, x in parts.items(): out += name.encode() + struct.pack(">III", 0, at + len(body), len(x)); body += x + b"\0" * (-len(x) % 4)
    return out + body


def letters():
    with tempfile.TemporaryDirectory() as folder:
        os.mkdir(os.path.join(folder, "Fonts"))
        with open(os.path.join(folder, "Fonts", "arial.ttf"), "wb") as f: f.write(font_file())
        was = os.environ.get("WINDIR"); os.environ["WINDIR"] = folder
        try: face = pdfink.arial()
        finally: os.environ.pop("WINDIR") if was is None else os.environ.__setitem__("WINDIR", was)
    check("the font is looked for where Windows keeps it, and read once", pdfink.arial() is face)
    check("widths: a letter told by an offset, by a list, and one it does not have", [round(1000 * face.width(c)) for c in "iWA\u0416\u044f\u4e2d"] == [222, 944, 556, 556 + 0x416 % 7, 556 + 0x44F % 7, 500], [face.width(c) for c in "iWA\u0416\u044f\u4e2d"])
    check("every letter has a picture of its own", len(set(face.glyphs.values())) == len(face.glyphs) == 0x160 + 4 + 64 + 27 and 0xFFFF not in face.glyphs, len(face.glyphs))
    check("a line is as wide as its letters, and grows with the size", near([pdfink.width("Wil .", 10), pdfink.width("", 10), pdfink.width("Wil .", 20)], [19.44, 0, 38.88], .001))
    check("what Helvetica can write", [pdfink.latin(x) for x in ("", "Zoë €5 – “x”", "Żółć", "Жук", "\u4e2d", "\U0001F600", "\ud800")] == [True, True] + [False] * 5)
    check("other letters can be written when the font has them, also over two lines", all(map(pdfink.writable, ("Żółkiewska", "Жук", "Жук\nŻaba", "Zoë €"))))
    check("not Hebrew, a loose accent, letters that no font of ours has, or half a letter", not any(map(pdfink.writable, ("\u05d0\u05d1", "Ada \u05d0", "Ż\u0301", "\u4e2d\u6587", "\u0627\u0644", "\U0001F600", "\ud800"))))
    line = pdfink.inked("Zoë (€)", 9.5, 1, 2.345); check("Latin goes in as Windows' own bytes, so a bracket breaks nothing", re.fullmatch(r"/TpH 9\.50 Tf 1 0 0 1 1\.00 2\.3[45] Tm <5a6feb20288029> Tj ", line), line)
    line = pdfink.inked("ŻЖ", 9, 0, 0); check("the rest goes in as pictures of the font", "/TpA" in line and f"<{face.glyphs[0x17B]:04x}{face.glyphs[0x416]:04x}>" in line, line)
    # does it fit
    L = pdfink.laid
    check("one line: the size asked for, 12 when the form leaves it open, 10 in a large field, and never more than the height allows", [L("Ada", 200, 20, 9)[1], L("Ada", 200, 20, 0)[1], L("Ada", 200, 60, 0, True)[1], L("Ada", 200, 10, 30)[1]] == [9, 12, 10, 8])
    check("breaks and tabs in a one-line field become spaces", L("Ada\r\n B.\t Lovelace", 300, 20, 10)[0] == ["Ada B. Lovelace"])
    check("it shrinks in half steps until it fits", L("m" * 10, 8.33 * 8.6, 20, 12)[1] == 8.5, L("m" * 10, 8.33 * 8.6, 20, 12)); check("smaller than anybody can read is refused", "fit" in str(tight(L, "m" * 10, 8.33 * 5, 20, 12)))
    check("exactly 5.5 is still allowed", L("m" * 10, 8.33 * 5.5, 20, 12)[1] == 5.5); check("letters we cannot write are refused with their own reason", "letters" in str(tight(L, "\u05d0", 100, 20, 10)))
    check("one letter per box: the width of the line does not matter", L("123456789", 10, 20, 10, comb=True) == (["123456789"], 10) and tight(L, "123456789", 10, 20, 10))
    code = lambda wide: pdfpage.Form(made.pdf([("", [made.box(100, 500, 100 + wide, 516, "Code", "/Ff 16777216/MaxLen 4")])]))
    data = pypdf.PdfReader(io.BytesIO(code(32).write({1: "W12W"}))).pages[0]["/Annots"][0].get_object()["/AP"]["/N"].get_object().get_data()
    size = float(re.search(rb"([\d.]+) Tf", data)[1])
    check("a wide letter in a narrow box gets smaller to stay inside it", 5.5 <= size and pdfink.width("W", size) <= 8, data)
    check("if even one letter cannot fit, he hears which blank", getattr(tight(code(16).write, {1: "W12W"}), "blank", 0) == 1)
    check("an empty line stays where he put it", L("One\n\nTwo", 200, 80, 10, True)[0] == ["One", "", "Two"])
    check("too many lines get smaller, and then are refused", L("a\nb\nc", 100, 27.7, 10, True)[1] == 8 and tight(L, "\n".join("abcdefgh"), 100, 30, 10, True), L("a\nb\nc", 100, 27.7, 10, True))
    wrong, fits = [], 0
    for _ in range(400):
        text = "\n".join(" ".join("".join(dice.choice("ailmWŻж., ") for _ in range(dice.randint(1, 9))) for _ in range(dice.randint(0, 9))) for _ in range(dice.randint(1, 3))); wide, high, size, many = dice.uniform(15, 300), dice.uniform(8, 90), dice.choice((0, 7, 10, 14)), dice.random() < .7
        try: lines, got = L(text, wide, high, size, many)
        except pdfink.Tight: continue
        fits += 1
        if " ".join(lines).split() != text.split() or got < 5.5 or got > (size or 12) or any(pdfink.width(x, got) > wide + .51 for x in lines) or many and got * 1.15 * len(lines) > high or not many and len(lines) != 1: wrong.append((text, wide, high, size, many, lines, got))
    check("400 made-up texts: no word is lost, and nothing that is written stands out of its field", fits > 100 and not wrong, (fits, wrong[:1]))
    wrong = []
    for _ in range(200):
        words, wide = [dice.choice(("i", "am", "Willi", "Mm", "mimi")) for _ in range(dice.randint(1, 20))], dice.uniform(30, 150); lines = pdfink.wrapped(" ".join(words), wide, 10)
        if any(pdfink.width(a + " " + b.split()[0], 10) <= wide for a, b in zip(lines, lines[1:])): wrong.append((words, wide, lines))
    check("and no line ends before it has to", not wrong, wrong[:1])
    inside = True
    for r in ((0, 0, 9, 9), (100, 50, 140, 62), (5, 5, 9, 30)):
        n = [float(x) for x in re.findall(rb"([\d.]+) ([\d.]+) [ml]", pdfink.cross(*r)) for x in x]; inside &= len(n) == 8 and all(r[0] < x < r[2] for x in n[::2]) and all(r[1] < y < r[3] for y in n[1::2]) and near((min(n[::2]) + max(n[::2]), min(n[1::2]) + max(n[1::2])), (r[0] + r[2], r[1] + r[3]), .02)
    check("a cross lies in the middle of its square and does not touch the edge", inside)


# ---- pages that lie on their side, or are cut out of a larger one ---------------------------------------------
def lying(turn, x, y):
    """A sheet of 500 by 400 as he sees it, stored with this turn, its corner at x, y: (the command that puts it there, keys of the page, his place -> the page's own)."""
    wide, high = (500, 400) if turn % 180 == 0 else (400, 500); x1, y1 = x + wide, y + high
    m = {0: (1, 0, 0, 1, x, y), 90: (0, 1, -1, 0, x1, y), 180: (-1, 0, 0, -1, x1, y1), 270: (0, -1, 1, 0, x, y1)}[turn % 360]
    own = lambda a, b: (m[0] * a + m[2] * b + m[4], m[1] * a + m[3] * b + m[5])
    return "q " + " ".join(map(str, m)) + " cm\n", f"/Rotate {turn}/CropBox[{x} {y} {x1} {y1}]", own


def turned():
    body = made.text((50, 350, "Surname"), (50, 300, "Born on __/__/____"), (65, 260, "Junior"), (300, 350, "Phone")) + made.line(100, 348, 250) + made.square(50, 259) + made.frame(340, 340, 460, 360); want = None
    for turn, x, y in [(t, *at) for t in (0, 90, 180, 270) for at in ((0, 0), (40, 60), (-30, -200))] + [(-90, 40, 60), (450, 7, 9)]:
        put, keys, own = lying(turn, x, y); F = pdfpage.Form(page(put + body + "Q\n", keys)); got = places(F); want = want or got; name = f"turned by {turn}, cut out at {x}, {y}"
        same = [g[:2] for g in got] == [("text", "Surname"), ("text", "Phone"), ("text", "Born on"), ("tick", "Junior")] or sorted(g[1] for g in got) == ["Born on", "Junior", "Phone", "Surname"]
        spots = {g[1]: g[2] for g in got}; check(f"{name}: the same blanks in the same places", same and near(spots["Surname"][:3], (100, 348, 250)) and near(spots["Phone"], (340, 340, 460, 360)) and near(spots["Junior"], (50, 259, 59, 268)) and [g[:2] for g in got] == [g[:2] for g in want], got)
        if not same: continue
        at = {g[1]: n for n, g in enumerate(got, 1)}; value = {"Surname": "Żółkiewska", "Phone": "555-0199", "Born on": "10.12.1990", "Junior": True}; raw = F.write({at[k]: v for k, v in value.items()}); after = pdfpage.Form(raw)
        seen = {k: after.reads(at[k], F) for k in value}; check(f"{name}: written there, and upright", seen["Surname"] == "Żółkiewska" and seen["Phone"] == "555-0199" and seen["Junior"] is True and re.sub(r"\D", "", seen["Born on"]) == "10121990", seen)
        found = []; pypdf.PdfReader(io.BytesIO(raw)).pages[0].extract_text(visitor_text=lambda t, cm, tm, *_: "555" in t and found.append(pdfpage.mul(tm, cm)))
        a, b = own(342, 340), own(343, 340); check(f"{name}: pypdf's own reader finds it at that place and in that direction too", found and near(found[0][:2], (b[0] - a[0], b[1] - a[1]), .01) and abs(pdfpage.put(pdfpage.back(found[0]), *own(342, 346.8))[1]) < 2, (found, a))
        x0, y0 = own(120, 200); x1, y1 = own(220, 216); wid = made.box(x0, y0, x1, y1, "Text1"); G = pdfpage.Form(made.pdf([(put + made.text((50, 204, "City")) + "Q\n", [wid], keys)]))         # some programs write the corners the other way round
        check(f"{name}: a real field, its corners in any order", [(b.label, [round(v) for v in b.spots[0][1]]) for b in G.blanks] == [("City", [120, 200, 220, 216])], places(G))
    # a field that is turned itself
    for turn in (0, 90, 180, 270):
        raw = made.pdf([(made.text((50, 504, "City")), [made.box(100, 500, 160, 530, "T", f"/MK<</R {turn}/BG[.9 .9 1]/BC[1 0 0]>>/BS<</W 2>>/Q 2").replace("0 Tf 0 g", "9 Tf .2 .4 .6 rg")])]); F = pdfpage.Form(raw); r = pypdf.PdfReader(io.BytesIO(F.write({1: "Oslo"}))); look = r.pages[0]["/Annots"][0].get_object()["/AP"]["/N"].get_object(); data = look.get_data().decode("latin-1")
        m = tuple(map(float, look.get("/Matrix", pdfpage.SAME))); w, h = map(float, look["/BBox"][2:]); lay = pdfpage.put(m, 1, 0)
        check(f"a field turned by {turn}: its drawing is turned the same way, with its own colours, edge and size", (w, h) == ((60, 30) if turn % 180 == 0 else (30, 60)) and near(lay, {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}[turn], .001) and all(x in data for x in ("0.900 0.900 1.000 rg", "1.000 0.000 0.000 RG", ".2 .4 .6 rg", "/TpH 9.00 Tf")), (m, w, h, data))
        x = float(re.search(r"1 0 0 1 ([\d.]+)", data)[1]); check(f"turned by {turn}: and ends at the right edge, as the form says", abs(x + pdfink.width("Oslo", 9) - (w - 4)) < .1, (x, data))
    wrong = []
    for _ in range(300):
        a, b, c = ([dice.uniform(-3, 3) for _ in range(6)] for _ in range(3))
        if abs(a[0] * a[3] - a[1] * a[2]) < .1: continue
        x, y = dice.uniform(-500, 500), dice.uniform(-500, 500)
        if not near(pdfpage.put(pdfpage.back(a), *pdfpage.put(a, x, y)), (x, y), 1e-4) or not near(pdfpage.put(pdfpage.mul(a, b), x, y), pdfpage.put(b, *pdfpage.put(a, x, y)), 1e-6) or not near(pdfpage.mul(pdfpage.mul(a, b), c), pdfpage.mul(a, pdfpage.mul(b, c)), 1e-6): wrong.append(a)
    check("there and back again is the same place, for 300 made-up turns", not wrong, wrong[:2])


# ---- every way to print a letter or a line ----------------------------------------------------------------------
def printed():
    T = lambda body: said(sheet("BT /F1 10 Tf " + body + " ET"))
    check("lines of text: Td, TD, T*, ' and \"", T("50 700 Td (one) Tj 0 -20 Td (two) Tj 0 -20 TD (three) Tj T* (four) Tj (five) ' 0 0 (six) \"") == ["one", "two", "three", "four", "five", "six"], T("50 700 Td (one) Tj 0 -20 Td (two) Tj 0 -20 TD (three) Tj T* (four) Tj (five) ' 0 0 (six) \""))
    check("the next line starts under the first letter, not under the last", [round(c[0]) for c in sheet("BT /F1 10 Tf 50 700 Td (Name) Tj 5 -20 Td (a) Tj ET").chars][-1:] == [55])
    check("and TL sets how far apart they are", [round(r[0][2]) for r in sheet("BT /F1 10 Tf 33 TL 50 700 Td (a) Tj T* (b) Tj ET").rows] == [700, 667]); check("a new BT starts again at the corner", [round(r[0][2]) for r in sheet("BT /F1 10 Tf 50 700 Td (a) Tj ET BT 50 20 Td (b) Tj ET").rows] == [700, 20])
    check("pieces of a word pushed together are one word, pushed apart two", T("50 700 Td [(Sur) 20 (name) -900 (of)] TJ") == ["Surname of"], T("50 700 Td [(Sur) 20 (name) -900 (of)] TJ")); check("letters as numbers, brackets and accents", T("50 700 Td <5a6feb> Tj ( \\(\\351\\)) Tj") == ["Zoë (é)"], T("50 700 Td <5a6feb> Tj ( \\(\\351\\)) Tj"))
    end = lambda more, text="ab c": max(c[1] for c in sheet(f"BT /F1 10 Tf {more} 100 700 Td ({text}) Tj ET").chars) - 100; plain = end("")
    check("wider letters, words and stretching move what comes after", near([plain, end("2 Tc"), end("5 Tw"), end("200 Tz"), end("50 Tz 2 Tc")], [18.9, 26.9, 23.9, 37.8, 13.45], .1), [plain, end("2 Tc"), end("5 Tw"), end("200 Tz"), end("50 Tz 2 Tc")])
    at = lambda body: [(round(c[0]), round(c[2]), round(c[3])) for c in sheet(body).chars]
    check("Tm and cm together, and Q takes back what q kept, the size of the letters too", at("q 2 0 0 2 10 20 cm BT /F1 10 Tf 1 0 0 1 30 40 Tm (a) Tj ET Q BT /F1 10 Tf 30 40 Td (b) Tj ET") == [(70, 100, 20), (30, 40, 10)], at("q 2 0 0 2 10 20 cm BT /F1 10 Tf 1 0 0 1 30 40 Tm (a) Tj ET Q BT /F1 10 Tf 30 40 Td (b) Tj ET"))
    check("one Q too many is no trouble", at("Q Q BT /F1 10 Tf 30 40 Td (b) Tj ET") == [(30, 40, 10)]); check("raised letters", at("BT /F1 10 Tf 4 Ts 30 40 Td (b) Tj ET") == [(30, 44, 10)])
    check("text that runs up the side, backwards, or is too small to see is not read", said(sheet("BT /F1 10 Tf 0 1 -1 0 30 40 Tm (up) Tj -1 0 0 1 300 40 Tm (back) Tj 1 0 0 1 30 90 Tm (yes) Tj /F1 .5 Tf (tiny) Tj ET")) == ["yes"])
    check("a font that is not there: plain letters are still read", said(sheet("BT /Nope 10 Tf 50 700 Td (Name \\200) Tj ET")) == ["Name \ufffd"], said(sheet("BT /Nope 10 Tf 50 700 Td (Name \\200) Tj ET")))
    def holds(body, inner):
        w = pypdf.PdfWriter(clone_from=io.BytesIO(page(body))); x = pypdf.generic.StreamObject(); x.set_data(inner[0]); x.update({pypdf.generic.NameObject("/Subtype"): pypdf.generic.NameObject("/Form"), **inner[1]})
        ref = w._add_object(x); mine = w.pages[0]["/Resources"]; mine[pypdf.generic.NameObject("/XObject")] = pypdf.generic.DictionaryObject({pypdf.generic.NameObject("/A"): ref}); out = io.BytesIO(); w.write(out); return pdfpage.Form(out.getvalue()).prints[0]
    s = holds("q 1 0 0 1 100 0 cm /A Do Q", (b"BT /F1 10 Tf 5 6 Td (in) Tj ET", {pypdf.generic.NameObject("/Matrix"): pypdf.generic.ArrayObject(map(FloatObject, (2, 0, 0, 2, 10, 20)))})); check("a drawing inside the page, moved and enlarged, with the page's fonts", said(s) == ["in"] and near(s.chars[0][0::2][:2], (120, 32)) and round(s.chars[0][3]) == 20, s.chars)
    s = holds("/A Do", (b"BT /F1 10 Tf 5 6 Td (x) Tj ET 1 0 0 1 0 20 cm /A Do", {})); check("one that contains itself comes to an end", 1 <= len(s.chars) <= 10, len(s.chars))
    # lines
    G = lambda body: (lambda s: ([tuple(round(v) for v in x) for x in s.across], [tuple(round(v) for v in x) for x in s.down], len(s.slants)))(sheet(body))
    check("a line drawn, filled as a thin box, and in pieces", G("50 100 m 200 100 l S 50 150 150 1 re f 50 200 m 90 200 l S 91 200 m 200 200 l S") == ([(100, 50, 200), (150, 50, 200), (200, 50, 200)], [], 0), G("50 100 m 200 100 l S 50 150 150 1 re f 50 200 m 90 200 l S 91 200 m 200 200 l S"))
    check("from right to left and downwards as well", G("200 100 m 50 100 l S 60 300 m 60 200 l S") == ([(100, 50, 200)], [(60, 200, 300)], 0)); check("what is only a clip is not drawn, and does not come back with the next line", G("50 100 m 200 100 l n 50 120 200 50 re W n 10 10 m 90 10 l S") == ([(10, 10, 90)], [], 0))
    check("a box with an edge has four sides, a coloured patch has none", G("50 100 100 50 re S") == ([(100, 50, 150), (150, 50, 150)], [(50, 100, 150), (150, 100, 150)], 0) and G("50 100 100 50 re f") == ([], [], 0)); check("a slanted line is neither", G("50 100 m 90 150 l S") == ([], [], 1))
    check("round corners: the straight parts are where they belong", G("60 100 m 200 100 l 205 100 210 105 210 110 c 210 150 l S") == ([(100, 60, 200)], [(210, 110, 150)], 0), G("60 100 m 200 100 l 205 100 210 105 210 110 c 210 150 l S")); check("every way to paint a path", all(G(f"50 100 100 50 re {op}")[0] for op in ("S", "s", "B", "B*", "b", "b*")) and all(G(f"50 100 100 1 re {op}")[0] for op in ("f", "F", "f*")))
    sides = ([(100, 50, 59), (109, 50, 59)], [(50, 100, 109), (59, 100, 109)], 0); three = "50 100 m 59 100 l 59 109 l 50 109 l "
    check("a box drawn side by side: closing it draws the last side", all(G(three + op) == sides for op in ("h S", "s", "b", "b*", "h B")) and len(G(three + "S")[1]) == 1, [G(three + op) for op in ("h S", "s", "b", "b*", "h B", "S")])
    check("in one that is only coloured, or never painted, it draws none", len(G(three + "h f")[1]) == 1 and G(three + "h n 10 10 m 90 10 l S") == ([(10, 10, 90)], [], 0), G(three + "h f")); check("each outline is closed at its own start, and one that is closed already gets nothing more", G("50 100 m 90 100 l 90 150 l h 200 100 m 240 100 l 240 150 l h S")[2] == 2 and G(three + "50 100 l h S") == sides and G("10 10 m 90 10 l S 50 100 100 50 re s")[2] == 0)
    F = pdfpage.Form(page(three + "h S\n" + made.text((70, 101, "Yes")))); check("so such a square is one to tick", [(b.kind, b.label) for b in F.blanks] == [("tick", "Yes")], places(F))
    wrong = []
    for _ in range(200):
        parts = [(dice.choice((100, 200, 300)), a := dice.randint(0, 200), a + dice.randint(1, 30)) for _ in range(dice.randint(1, 25))]; lines = pdfpage.joined(parts); on = lambda at, x, among: any(w == at and a <= x <= b for w, a, b in among)
        if any(not on(w, x, lines) for w, a, b in parts for x in (a, b)) or any(w == v and b < c <= b + 1.5 for w, a, b in lines for v, c, d in lines) or any(not any(p[0] == w and p[1] - 1.5 <= x <= p[2] + 1.5 for p in parts) for w, a, b in lines for x in range(a, b + 1)): wrong.append((parts, lines))
        if pdfpage.joined(dice.sample(parts, len(parts))) != lines: wrong.append("order")
    check("200 made-up heaps of pieces: joined lines cover the same places, in whatever order they came", not wrong, wrong[:1])


# ---- where somebody wants something ------------------------------------------------------------------------------
def wanted():
    P = lambda body: [(b.kind, b.label) for b in pdfpage.Form(page(body)).blanks]; t = made.text
    check("three underscores are a blank, two are not; eight dots, not seven", P(t((50, 700, "Age ___"), (50, 650, "Code __"), (50, 600, "Town ........"), (50, 550, "Well ......."))) == [("text", "Age"), ("text", "Town")], P(t((50, 700, "Age ___"), (50, 650, "Code __"), (50, 600, "Town ........"), (50, 550, "Well ......."))))
    check("a table of contents is none, with Roman numbers too", P(t((50, 700, "Rules ................ 12"), (50, 680, "Foreword ................ xiv"))) == []); check("a blank with nothing beside it is left out", P(t((50, 700, "____________"))) == [])
    F = pdfpage.Form(page(t((50, 700, "Name ______________ Town ______________"), (50, 650, "Date __/__/____")))); check("two on one line, each with its word", [b.label for b in F.blanks] == ["Name", "Town", "Date"] and [len(b.parts) for b in F.blanks] == [1, 1, 3], [(b.label, b.parts) for b in F.blanks])
    raw = F.write({3: "1/2/1990"}); spots = [min(c[0] for c in pdfpage.Form(raw).prints[0].chars if c[4] == x and c[2] > 651 and c[0] > 72) for x in "129"]; check("a date goes into its three parts", all(a - 3 <= x <= b for x, (a, b) in zip(spots, F.blanks[2].parts)), (spots, F.blanks[2].parts))
    table = made.frame(50, 600, 350, 660) + made.line(50, 630, 350) + "150 600 m 150 660 l S\n" + t((55, 640, "Name"), (55, 610, "Town")); F = pdfpage.Form(page(table)); check("a table: the empty cells, each with the word at its left", [(b.label, [round(v) for v in b.spots[0][1]]) for b in F.blanks] == [("Name", [150, 630, 350, 660]), ("Town", [150, 600, 350, 630])], places(F))
    F = pdfpage.Form(page(made.frame(50, 600, 250, 640) + t((53, 632, "Given name", 7)))); check("a cell with its name in the corner: there is room below the name", len(F.blanks) == 1 and F.blanks[0].label == "Given name" and near(F.blanks[0].spots[0][1], (50, 600, 250, 630)), places(F))
    check("a small square is for a tick, a larger box for text, a full one for nothing", P(t((70, 701, "Yes"), (50, 655, "Name"), (55, 604, "All rights")) + made.square(50, 700) + made.frame(100, 650, 200, 668) + made.frame(50, 600, 110, 614)) == [("tick", "Yes"), ("text", "Name")], P(t((70, 701, "Yes"), (50, 655, "Name"), (55, 604, "All rights")) + made.square(50, 700) + made.frame(100, 650, 200, 668) + made.frame(50, 600, 110, 614)))
    check("a line that parts the page asks for nothing, nor does a short dash", P(t((50, 700, "Rules")) + made.line(50, 690, 545) + made.line(300, 500, 330)) == [])
    s = pdfpage.Form(page(t((70, 700, "I have read the rules"), (70, 688, "and agree to pay"), (70, 660, "Newsletter")) + made.square(50, 699) + made.square(50, 659))).blanks; check("beside a square: the whole sentence, and not the next one's", [b.rest for b in s] == ["I have read the rules and agree to pay", "Newsletter"], [b.rest for b in s])
    # names and places to sign
    B = lambda name="", near="", tip="", kind="text": pdfpage.Blank(kind, [(0, (0, 0, 9, 9), None)], name=name, near=near, tip=tip)
    check("what a field is called: its tip, then what is printed, then its name, and never a name that says nothing", [b.label for b in (B("City", "Town:", "Home town"), B("City", "Town:"), B("person.City"), B("Text12"), B("topmostSubform[0].f1_02[0]"), B("a1"), B("Check Box 7"), B("Größe"))] == ["Home town", "Town", "City", "", "", "", "", "Größe"], [b.label for b in (B("City", "Town:", "Home town"), B("City", "Town:"), B("person.City"), B("Text12"), B("topmostSubform[0].f1_02[0]"), B("a1"), B("Check Box 7"), B("Größe"))])
    yes = ["Signature", "Sign here", "SIGNED BY", "Initials", "Unterschrift", "Signature du client", "Firma del solicitante", "Firma dell'interessato", "Assinatura", "Handtekening", "Podpis", "Подпись", "İmza".replace("İ", "i"), "署名", "서명", "X"]
    no = ["Name", "Printed name of signer", "Print name (signature)", "Date signed", "Middle initial", "Sign up for the newsletter", "Sign in name", "Design", "Assignment", "Firma", "Signal", "Datum"]
    check("where somebody signs, in many languages", all(B(near=x).sign for x in yes), [x for x in yes if not B(near=x).sign]); check("and where not", not any(B(near=x).sign for x in no), [x for x in no if B(near=x).sign])
    both = ["Ort, Datum, Unterschrift", "Datum und Unterschrift", "Datum/Stempel/Unterschrift", "Signature and date", "Signature / Date", "Date, signature", "Date & signature", "Date/Applicant signature", "Name/Signature", "Name, title, signature", "Signature and printed name", "Signed / Date", "Applicant's signature and date"]
    only = ["Date of signature", "Signature date", "Date/time of signature", "Date/time signed", "Name and title of signer", "Datum der Unterschrift", "Ort und Datum der Unterschrift", "Name and signature date", "Date of signature, place", "Name des Unterzeichners", "Date and sign up"]
    check("a line for the date or the name and the signature is one to sign", all(B(near=x).sign for x in both) and B("date_and_signature").sign, [x for x in both if not B(near=x).sign]); check("the date or the name of a signature alone is not", not any(B(near=x).sign for x in only), [x for x in only if B(near=x).sign])
    yes = ["Underskrift", "Underskrifter", "Dato/underskrift", "Namnteckning", "Datum och namnteckning", "Ondertekening", "Datum en ondertekening", "Allekirjoitus", "Aláírás", "Kérelmező aláírása", "Υπογραφή", "ΥΠΟΓΡΑΦΗ"]; no = ["Dato for underskrift", "Datum för underskrift", "Datum ondertekening", "Datum van ondertekening", "Aláírás dátuma", "Allekirjoituspäivä", "Ημερομηνία υπογραφής", "Namnförtydligande", "Naam ondertekenaar"]
    check("Danish, Norwegian, Swedish, Dutch, Finnish, Hungarian and Greek as well", all(B(near=x).sign for x in yes), [x for x in yes if not B(near=x).sign]); check("and there too the date and the name are not", not any(B(near=x).sign for x in no), [x for x in no if B(near=x).sign])
    check("a name inside the file or a tip says so too", B("applicantSignature").sign and B("form.sig_1").sign and B(tip="Your signature", near="Name").sign and B(kind="sign").sign); check("a tick beside such words is still a tick", not B(near="I signed the lease", kind="tick").sign)
    mix = lambda *c: (b := B(kind="pick"), b.__dict__.update(choices=list(c)))[0].mixed; check("choices that could be mixed up", mix(("0", "1"), ("1", "2")) and not mix(("CA", "California"), ("NY", "New York")) and not mix(("1", "1"), ("2", "2")) and not mix(("0", "1"), ("1", "1")))


# ---- real fields -------------------------------------------------------------------------------------------------
def fields():
    box, t = made.box, made.text; bare = lambda y, more="": f"<</Type/Annot/Subtype/Widget/Parent {{UP}}/Rect[120 {y} 300 {y + 16}]/F 4/P {{P}}{more}>>"
    raw = made.pdf([(t((50, 700, "Name"), (50, 660, "Again")), [("<</FT/Tx/T(who)/TU(Your name)/V(Ada)/MaxLen 20/Ff 0/Kids[{KIDS}]>>", [bare(696), bare(656)])])]); F = pdfpage.Form(raw); b = F.blanks[0]
    check("one field that stands in two places: one blank, and what its parent says counts", len(F.blanks) == 1 and (b.label, b.has, b.most, len(b.spots)) == ("Your name", "Ada", 20, 2), places(F))
    after = pypdf.PdfReader(io.BytesIO(F.write({1: "Grace"}))); check("written once, and drawn in both", after.get_fields()["who"]["/V"] == "Grace" and all(b"4772616365" in w.get_object()["/AP"]["/N"].get_object().get_data() for w in after.pages[0]["/Annots"]))
    F2 = pdfpage.Form(F.write({1: ""})); check("and emptied", F2.blanks[0].has == "" and pypdf.PdfReader(io.BytesIO(F.write({1: ""}))).get_fields()["who"].get("/V") in (None, pypdf.generic.NullObject()), F2.blanks[0].has)
    rows = [("fixed", "/Ff 1"), ("large", "/Ff 4096"), ("secret", "/Ff 8192"), ("comb", "/Ff 16777216/MaxLen 4"), ("loose", "/Ff 16777216"), ("dated", "/AA<</F<</S/JavaScript/JS(AFDate_FormatEx\\(\"dd.mm.yyyy\"\\);)>>>>"), ("sum", "/AA<</C<</S/JavaScript/JS(1)>>>>"), ("hidden", "/F 2"), ("unseen", "/F 32")]
    G = pdfpage.Form(made.pdf([(t(*((50, 704 - 30 * i, n) for i, (n, _) in enumerate(rows))), [box(120, 700 - 30 * i, 300, 716 - 30 * i, n, m) if "/F " not in m else box(120, 700 - 30 * i, 300, 716 - 30 * i, n).replace("/F 4", m) for i, (n, m) in enumerate(rows)] + [box(400, 700, 402, 716, "thin"), box(400, 600, 460, 616, "push", "/Ff 65536", "Btn")])])); by = {b.name: b for b in G.blanks}
    check("hidden ones, slivers and buttons are no blanks", set(by) == {"fixed", "large", "secret", "comb", "loose", "dated", "sum"}, list(by)); check("which are left alone", [n for n, b in by.items() if b.shut] == ["fixed", "secret", "sum"], {n: b.shut for n, b in by.items()})
    check("large, one letter per box only when their number is known, and the way a date is written", by["large"].many and by["comb"].comb and by["comb"].most == 4 and not by["loose"].comb and by["dated"].hint == "dd.mm.yyyy" and not by["fixed"].many)
    comb = pypdf.PdfReader(io.BytesIO(G.write({next(n for n, b in enumerate(G.blanks, 1) if b.name == "comb"): "123"}))); data = next(w.get_object() for w in comb.pages[0]["/Annots"] if w.get_object()["/T"] == "comb")["/AP"]["/N"].get_object().get_data().decode(); xs = [float(x) for x in re.findall(r"1 0 0 1 ([\d.]+)", data)]
    check("each letter stands in the middle of its own box", near(xs, [45 * i + 22.5 - pdfink.width("1", 12) / 2 for i in range(3)], .1), xs)
    # a list, squares and circles
    H = pdfpage.Form(made.pdf([(t((50, 700, "Land"), (50, 660, "Colour"), (65, 620, "Pets"), (50, 580, "Size"), (135, 580, "small"), (235, 580, "large")), [box(120, 696, 300, 712, "c", "/Ff 131072/Opt[[(CH)(Switzerland)][(AT)(Austria)]]", "Ch"), box(120, 656, 300, 672, "d", "/Ff 393216/Opt[(red)(blue)]", "Ch"),
        made.tick(50, 618, "p", "Ja"), ("<</FT/Btn/Ff 49152/T(s)/V/Off/Kids[{KIDS}]>>", [made.dot(120, 578, "a"), made.dot(220, 578, "b")])])], more=made.LOOKS)); check("a list with its choices, one that takes other words too, a square, two circles", [(b.kind, b.label, b.choices, b.free) for b in H.blanks] ==
        [("pick", "Land", [("CH", "Switzerland"), ("AT", "Austria")], False), ("pick", "Colour", [("red", "red"), ("blue", "blue")], True), ("tick", "Pets", [("Ja", "")], False), ("one", "Size", [("a", "small"), ("b", "large")], False)], [(b.kind, b.label, b.choices, b.free) for b in H.blanks])
    raw = H.write({1: "AT", 2: "pink", 3: True, 4: "b"}); r = pypdf.PdfReader(io.BytesIO(raw)); w = [x.get_object() for x in r.pages[0]["/Annots"]]; J = pdfpage.Form(raw)
    check("the file keeps the short name and shows the long one", J.blanks[0].has == "AT" and "Austria".encode().hex().encode() in w[0]["/AP"]["/N"].get_object().get_data() and [b.has for b in J.blanks[1:]] == ["pink", "Ja", "b"], [b.has for b in J.blanks]); check("one circle on, the other off", [str(x["/AS"]) for x in w[2:]] == ["/Ja", "/Off", "/b"], [x.get("/AS") for x in w])
    K = pdfpage.Form(J.write({3: False, 4: "a"})); check("and taken back", [b.has for b in K.blanks[2:]] == ["", "a"], [b.has for b in K.blanks]); lone = pdfpage.Form(made.pdf([(t((65, 620, "Pets")), [made.tick(50, 618, "p").replace("/AP<</N<</Yes 6 0 R/Off 7 0 R>>>>", "")])], more=made.LOOKS))
    w = pypdf.PdfReader(io.BytesIO(lone.write({1: True}))).pages[0]["/Annots"][0].get_object(); check("a square that nobody ever drew gets a cross of ours", w["/AS"] == "/Yes" and b" l S" in w["/AP"]["/N"]["/Yes"].get_object().get_data() and w["/AP"]["/N"]["/Off"].get_object().get_data() == b"", w)
    # the numbers of the blanks, and the text the model reads
    text = J.text(); check("each blank has its number where it stands", re.search(r"--- page 1 ---\nLand *\[1\]", text) and re.search(r"\[4\] small *\[4\] large", text), text); check("a number that does not fit says which blank it was", getattr(tight(H.write, {1: "AT", 2: "m" * 99}), "blank", 0) == 2)
    long = pdfpage.Form(page(t((50, 700, "Name ______________"), (50, 650, "Town ______________")))); check("on paper as well", getattr(tight(long.write, {1: "Ada", 2: "m" * 99}), "blank", 0) == 2); check("and the same file always has the same numbers", places(pdfpage.Form(made.rental())) == places(pdfpage.Form(made.rental())))
    # other pages stay as they are, and a picture of a signature
    many = pdfpage.Form(made.pdf([(t((50, 700, f"Page {i}"), (50, 650, "Name ______________")), []) for i in range(3)])); raw = many.write({2: "Ada"}); pages = pypdf.PdfReader(io.BytesIO(raw)).pages; check("only the page that is written on changes", ["Ada" in p.extract_text() for p in pages] == [False, True, False]); check("twice is as good as once", pdfpage.Form(pdfpage.Form(raw).write({1: "Eve"})).reads(2, many) == "Ada")
    for size in ((400, 40), (30, 300)):
        S = pdfpage.Form(page(t((50, 700, "Signature ____________________")))); ink = Image.new("RGBA", size, (0, 0, 90, 0)); ink.putpixel((3, 4), (1, 2, 3, 255)); raw = S.write({}, {1: ink}); p = pypdf.PdfReader(io.BytesIO(raw)).pages[0]; k, pic = next((k, v.get_object()) for k, v in p["/Resources"]["/XObject"].items()); w, h, x, y = map(float, re.search(rb"q ([\d.]+) 0 0 ([\d.]+) ([\d.]+) ([\d.]+) cm " + k.encode(), p.get_contents().get_data()).groups()); r = S.blanks[0].spots[0][1]
        mask = pic["/SMask"].get_object().get_data(); check(f"a picture of {size[0]} by {size[1]}: not stretched, not wider than its line, standing on it, and only its ink covers the paper", abs(w / h - size[0] / size[1]) < .02 * size[0] / size[1] and w <= r[2] - r[0] + .1 and h <= 26.1 and near((x, y), r[:2], .1) and sum(mask) == 255 and mask[4 * size[0] + 3] == 255 and pic.get_data()[3 * (4 * size[0] + 3):][:3] == b"\1\2\3", (w, h, x, y, r))
        check("and the file says that our picture is in it", pdfpage.Form(raw).pictured and not pdfpage.Form(page("")).pictured)


# ---- files that are broken -------------------------------------------------------------------------------------------
def broken():
    no = closed(b"%PDF-1.7\n%%EOF"); check("nothing but a first line: one sentence he understands", no and no.startswith("I cannot read this PDF"), no); check("other files that call themselves PDF", all((closed(x) or "").startswith("I cannot read") for x in (b"", b"\0" * 999, b"PK\3\4" + b"x" * 99, "ł".encode() * 50)))
    for name, body, more in (("no end of a text", "BT /F1 10 Tf 50 700 Td (Name", ""), ("commands without their numbers", "cm Td re l Tj BT Tf ET", ""), ("words where numbers belong", "/a /b /c /d re S (x) Tc", ""), ("a page without any content", "", "/Contents null"), ("a turn that is none", "BT ET", "/Rotate 45"), ("a page of no size", "BT ET", "/CropBox[0 0 0 0]")):
        try: r = pdfpage.Form(page(body, more)); ok = True
        except pdfpage.Closed as e: r, ok = str(e), "damaged" in str(e)
        except Exception as e: r, ok = repr(e), False
        check(f"{name}: read as far as it goes, or refused in words", ok, r)
    raw = made.rental(); odd, read = [], 0
    for i in range(36):
        x = bytearray(raw)
        if i % 3 == 0: x = x[:dice.randrange(len(x))]
        elif i % 3 == 1:
            for _ in range(12): x[dice.randrange(len(x))] = dice.randrange(256)
        else: a = dice.randrange(len(x)); del x[a:a + dice.randint(1, 60)]
        try: F = pdfpage.Form(bytes(x)); F.text(); read += 1
        except pdfpage.Closed: pass
        except Exception as e: odd.append((i, repr(e)))
    check("36 damaged copies of a form: read, or refused in words, never a crash", not odd and read, (read, odd[:4]))
    ring = made.pdf([("", [("<</FT/Tx/T(a)/Parent {UP}/Kids[{KIDS}]>>".replace("{UP}", "8 0 R"), ["<</Type/Annot/Subtype/Widget/T(b)/Parent {UP}/Rect[10 10 90 30]/F 4>>"])])]); F = pdfpage.Form(ring); check("a field that is its own parent comes to an end", len(F.blanks) == 1 and F.blanks[0].kind == "text", places(F))
    bare = lambda up: made.pdf([("", [(f"<</FT/Tx/Parent {up}/Kids[{{KIDS}}]>>", ["<</Type/Annot/Subtype/Widget/Parent {UP}/Rect[10 10 90 30]/F 4>>"])])])
    def ends(raw):                              # in a thread of its own: one that never ends is a failed check, not a test that hangs
        got = []; t = threading.Thread(target=lambda: got.append(places(pdfpage.Form(raw))), daemon=True); t.start(); t.join(20); return got
    for name, up in (("itself", "8 0 R"), ("its own child", "9 0 R")): got = ends(bare(up)); check(f"nor does one without a name that stands under {name} go on forever", got and len(got[0]) == 1 and got[0][0][0] == "text", got)


for part in (letters, turned, printed, wanted, fields, broken):
    print("---", part.__name__)
    try: part()
    except Exception: import traceback; check(f"{part.__name__} ran to its end", False, traceback.format_exc()[-1500:])
print(f"{good} of {good + bad}", flush=True); sys.exit(bool(bad))

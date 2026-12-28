"""A PDF form as a sheet of paper: which blanks it has, what is printed beside each, and how something gets into them.

A form can have real fields, which any PDF program can fill in, or only printed ones: lines, dots, boxes. Both are found here and both are written,
with pypdf (BSD-3-Clause). Nothing here asks, saves or opens anything: that is pdfform.py.
"""
import io
import logging
import os
import re
import time
import unicodedata

from pdfink import Tight, arial, cross, inked, laid, latin, width

SIGN = re.compile(r"(?i)\bsig\b|\bsign(?:ature|atory|ed|s)?\b(?! (?:up|in)\b)|\binitials?\b|unterschrift|unterzeichne|\bsignatur\b|\bfirma (?:d|autori|legg|legi)|assinatura|handtekening|podpis|подпись|підпис|\bimza|署名|签名|簽名|서명"
                  r"|underskrift(?:er)?\b|\bnamnteckning\b|\bondertekening\b|\ballekirjoitus\b|\baláírás(?:a|ok)?\b(?! (?:dátum|kelt|nap))|\bυπογραφ[ήη]\b")
PRINTED = re.compile(r"(?i)\b(?:print(?:ed)?|typed?|block)\b.{0,30}\bname|\bname\b.{0,20}\b(?:print|of|in block)|\bdate\b.{0,12}\bsign|\bsign.{0,12}\bdate\b|\bmiddle initial|(?:name|title|datum)\b.{0,12}(?:sign|unterz|unterschrift)"
                     r"|\bdat(?:um|o)(?: (?:van|för|for|av))? (?:underskrift|namnteckning|ondertekening)")
AND = r"(?:[,;/&+|]| [-\u2013\u2014] |\b(?:and|und|et|en|og|och)\b)"
# "Date, signature" asks for both on one line, so somebody signs there. "Date of signature" and "Signature date" ask only for the date
BOTH = re.compile(rf"(?i){AND}\W*(?:(?!(?:of|der|the)\b)\w+\W+){{0,2}}(?:sign|signatur(?:e|es|en)?|unterschrift(?:en)?)\b(?! (?:up|in|date|datum)\b)"
                  rf"|(?:^signed|(?<!of )(?<!of the )(?<!der )\b(?:sign|signatur(?:es?)?))\b\W*?{AND}")
FIRMA = re.compile(r"(?i)firma\W*")                # a signature in Spanish and Italian, a company in German, Dutch, Polish and the north
ROMAN = re.compile(r"(?i)\b(?:nombre|apellidos?|fecha|lugar|direcci[oó]n|cognome|luogo|indirizzo|nascita|nato|codice)\b")
NAMELESS = re.compile(r"(?i)(?:form\d*|topmost.*|text ?(?:field)?|check ?box|undefined|untitled|[fc]\d+_.*|field|group|cb)[ _]?\d*.*")
READ, SHEETS = 12, 60                           # seconds for the printed words of a long document, and how many of its pages are looked at
STROKED, FILLED = {b"S", b"s", b"B", b"B*", b"b", b"b*"}, {b"f", b"F", b"f*"}
SAME = 1, 0, 0, 1, 0, 0


class Closed(Exception):
    """This PDF cannot be filled in, in words he understands."""


def flat(text):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", str(text))).strip()


def there(x):
    """An entry of a PDF, or nothing. "null" and a number that leads nowhere, as programs leave behind for what they took out, both mean that there is none. For pypdf that is an object, and one that counts as true."""
    from pypdf.generic import NullObject
    x = None if x is None else x.get_object()
    return None if isinstance(x, NullObject) else x


def mul(a, b):
    """First a, then b."""
    return (a[0] * b[0] + a[1] * b[2], a[0] * b[1] + a[1] * b[3], a[2] * b[0] + a[3] * b[2], a[2] * b[1] + a[3] * b[3],
            a[4] * b[0] + a[5] * b[2] + b[4], a[4] * b[1] + a[5] * b[3] + b[5])


def put(m, x, y):
    return m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]


def box(m, r):
    (a, b), (c, d) = put(m, float(r[0]), float(r[1])), put(m, float(r[2]), float(r[3]))
    return min(a, c), min(b, d), max(a, c), max(b, d)


def turned(page):
    """From the page's own numbers to how it lies in front of him, with 0, 0 at the bottom left."""
    x0, y0, x1, y1 = box(SAME, page.cropbox)
    return {90: (0, -1, 1, 0, -y0, x1), 180: (-1, 0, 0, -1, x1, y1), 270: (0, 1, -1, 0, y1, -x0)}.get(page.rotation % 360, (1, 0, 0, 1, -x0, -y0))


def back(m):
    d = m[0] * m[3] - m[1] * m[2]
    return m[3] / d, -m[1] / d, -m[2] / d, m[0] / d, (m[2] * m[5] - m[3] * m[4]) / d, (m[1] * m[4] - m[0] * m[5]) / d


# ---- what is printed on a page ----------------------------------------------------
class Print:
    """The letters, lines and boxes of one page, each with its place."""

    def __init__(self, page, doc):
        self.chars, self.across, self.down, self.slants, self.fonts = [], [], [], [], {}
        self.end, body = time.perf_counter() + READ / 2, there(page.get("/Contents"))
        if body is not None:
            self.walk(body, there(page.get("/Resources")) or {}, turned(page), doc)         # a page with lines only has no resources, or empty ones
        self.across, self.down, self.rows = joined(self.across), joined(self.down), rows(self.chars)

    def font(self, res, name):
        from pypdf.generic._font import Font    # what each letter is and how wide: pypdf's own reading of it
        f = (res.get("/Font") or {}).get(name)
        f = f and f.get_object()
        if id(f) not in self.fonts:
            try:
                self.fonts[id(f)] = f and Font.from_font_resource(f), f
            except Exception:                   # a font it does not understand: its words are missing, the rest is not
                self.fonts[id(f)] = None, f
        return self.fonts[id(f)][0]

    def walk(self, body, res, m, doc, deep=0):
        from pypdf.generic import ContentStream
        res, stack, tm, line, path, at = there(res) if res else {}, [], SAME, SAME, [], (0, 0)
        now = dict(m=m, font=None, size=1.0, Tc=0.0, Tw=0.0, Tz=100.0, TL=0.0, Ts=0.0)

        def show(raw):
            nonlocal tm
            size = now["size"]
            raw = raw.original_bytes if hasattr(raw, "original_bytes") else bytes(raw) if isinstance(raw, bytes) else str(raw).encode("latin-1", "replace")
            for ch, wide in letters(now["font"], raw):
                step = (wide / 1000 * size + now["Tc"] + now["Tw"] * (ch == " ")) * now["Tz"] / 100
                full = mul(tm, now["m"])
                (x0, y0), (x1, y1) = put(full, 0, now["Ts"]), put(full, step, now["Ts"])
                high = size * (full[2] ** 2 + full[3] ** 2) ** .5
                if x1 >= x0 and abs(y1 - y0) < .1 + (x1 - x0) / 4 and high > 1:           # upright, as he reads it
                    self.chars.append((x0, x1, y0, high, ch))
                tm = mul((1, 0, 0, 1, step, 0), tm)

        start, shut = at, []                    # where this outline began, and the sides that only closing it draws
        for args, op in ContentStream(body, doc).operations:
            if time.perf_counter() > self.end:
                return
            if op in (b"h", b"s", b"b", b"b*") and at != start:
                shut.append((*at, *start))
                at = start
            if op == b"q":
                stack.append(dict(now))
            elif op == b"Q":
                now = stack.pop() if stack else now
            elif op == b"cm":
                now["m"] = mul([float(x) for x in args], now["m"])
            elif op == b"BT":
                tm = line = SAME
            elif op == b"Tf":
                now.update(font=self.font(res, args[0]), size=float(args[1]))
            elif op in (b"Tc", b"Tw", b"Tz", b"TL", b"Ts"):
                now[op.decode()] = float(args[0])
            elif op in (b"Td", b"TD"):
                now["TL"] = -float(args[1]) if op == b"TD" else now["TL"]
                tm = line = mul((1, 0, 0, 1, float(args[0]), float(args[1])), line)
            elif op == b"Tm":
                tm = line = tuple(float(x) for x in args)
            elif op in (b"T*", b"'", b'"'):
                tm = line = mul((1, 0, 0, 1, 0, -now["TL"]), line)
                if op == b'"':
                    now.update(Tw=float(args[0]), Tc=float(args[1]))
                if args:
                    show(args[-1])
            elif op == b"Tj":
                show(args[0])
            elif op == b"TJ":
                for x in args[0]:
                    if isinstance(x, (int, float)):
                        tm = mul((1, 0, 0, 1, -float(x) / 1000 * now["size"] * now["Tz"] / 100, 0), tm)
                    else:
                        show(x)
            elif op in (b"m", b"l"):
                was, at = at, put(now["m"], float(args[0]), float(args[1]))
                path += [(*was, *at)] if op == b"l" else []
                start = at if op == b"m" else start
            elif op in (b"c", b"v", b"y"):      # a round corner: no line of ours, but the next one starts there
                at = put(now["m"], float(args[-2]), float(args[-1]))
            elif op == b"re":
                x, y, wide, high = map(float, args)
                path.append(box(now["m"], (x, y, x + wide, y + high)) + (True,))
                start = at = put(now["m"], x, y)
            elif op in STROKED or op in FILLED:
                self.painted(path + shut * (op in STROKED), op in STROKED)       # a patch that is only coloured is no box to write in
                path, shut, start = [], [], at
            elif op == b"n":
                path, shut, start = [], [], at
            elif op == b"Do" and deep < 6:
                form = (res.get("/XObject") or {}).get(args[0])
                form = form and form.get_object()
                if form and form.get("/Subtype") == "/Form":
                    self.walk(form, form.get("/Resources") or res, mul([float(x) for x in form.get("/Matrix") or SAME], now["m"]), doc, deep + 1)

    def painted(self, path, drawn):
        for x0, y0, x1, y1, *whole in path:
            if whole and y1 - y0 >= 2.5 and x1 - x0 >= 2.5:
                if drawn:
                    self.across += [(y0, x0, x1), (y1, x0, x1)]
                    self.down += [(x0, y0, y1), (x1, y0, y1)]
            elif abs(y1 - y0) < (2.5 if whole else .8):         # Word fills thin boxes where others draw a line
                self.across.append(((y0 + y1) / 2, min(x0, x1), max(x0, x1)))
            elif abs(x1 - x0) < (2.5 if whole else .8):
                self.down.append(((x0 + x1) / 2, min(y0, y1), max(y0, y1)))
            else:
                self.slants.append((min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))


def letters(font, raw):
    """Each letter with its width in thousandths of the size."""
    if font is None:
        return [(chr(x) if 32 <= x < 127 else "\ufffd", 500) for x in raw]
    try:
        codes = raw.decode(font.encoding, "surrogatepass") if isinstance(font.encoding, str) else [font.encoding.get(x, chr(x)) for x in raw]
    except (UnicodeDecodeError, LookupError):
        codes = raw.decode("latin-1")
    return [(font.character_map.get(x, x), font.space_width if x == font.space_char else font.get_text_width(x)) for x in codes]


def joined(lines):
    """Pieces of one line that touch are one line: [(where, from, to)]. Word draws a table that way, cell by cell."""
    out = []
    for where, a, b in sorted((round(w * 2) / 2, a, b) for w, a, b in lines):
        if out and abs(out[-1][0] - where) < 1.1 and out[-1][1] - 1.5 <= a <= out[-1][2] + 1.5:
            out[-1][2] = max(b, out[-1][2])
        else:
            out.append([where, a, b])
    return [tuple(x) for x in out]


def rows(chars):
    """The letters in rows from the top, each row from the left."""
    out = []
    for ch in sorted(chars, key=lambda x: -x[2]):
        if out and abs(out[-1][0][2] - ch[2]) < max(1.5, .35 * min(ch[3], out[-1][0][3])):
            out[-1].append(ch)
        else:
            out.append([ch])
    return [sorted(r, key=lambda x: x[0]) for r in out]


def spelt(row):
    """A row's letters as text, with a space where there is a gap."""
    out, last = "", None
    for x0, x1, _, size, ch in row:
        out += " " * (last is not None and x0 - last > .18 * size and out[-1:] != " " and ch != " ") + ch
        last = x1
    return out


# ---- blanks -------------------------------------------------------------------------
class Blank:
    """One thing to fill in: text, tick, one (of several circles), pick (from a list), or sign.
    spots: (page, box as he sees it, the field's entry there or None when it is only printed)."""

    def __init__(self, kind, spots, **more):
        self.kind, self.spots, self.field = kind, spots, None
        self.name = self.tip = self.near = self.rest = self.has = self.hint = self.shut = ""         # shut: why we leave it alone. rest: what stands around the words beside a tick
        self.most, self.comb, self.many, self.high, self.line, self.choices, self.parts, self.free = 0, False, False, 0, False, [], [], False
        self.__dict__.update(more)

    @property
    def label(self):
        """What it is called, as he would call it."""
        name = self.name.split(".")[-1]
        return flat(self.tip or self.near or (name if re.search(r"[^\W\d_]{3}", name) and not NAMELESS.fullmatch(name) else "")).strip(" :.*_")[:80]

    @property
    def mixed(self):
        """Is what stands beside one choice what another one is called inside the file, such as 0 to 4 for 1 to 5? Then only what he sees is told, or a 4 could be either."""
        seen = [s for _, s in self.choices]
        return not self.free and len(set(seen)) == len(seen) and any(s != k and s in dict(self.choices) for k, s in self.choices)

    @property
    def sign(self):
        """Is this where somebody signs? Then no text of ours goes there. An X alone before a line says so too."""
        spoken = re.sub(r"[_.\d]+|(?<=[a-z])(?=[A-Z])", " ", self.name)
        return self.kind == "sign" or self.kind == "text" and self.near in ("X", "x", "\u2717", "\u2715", "\u00d7") or self.kind == "text" and any(SIGN.search(x) and (BOTH.search(x) or not PRINTED.search(x)) for x in (self.tip, self.near, spoken))


class Form:
    """A PDF that was read, with its blanks in order. The same file always gives the same numbers."""

    def __init__(self, raw):
        import pypdf
        from pypdf.errors import DependencyError
        logging.getLogger("pypdf").setLevel(logging.CRITICAL)           # it tells every small fault of a file, and those are not ours to print
        try:
            reader = pypdf.PdfReader(io.BytesIO(raw))
            self.lock, root = self.unlock(reader), reader.trailer["/Root"]
            acro = there(root.get("/AcroForm")) or pypdf.generic.DictionaryObject()
            if str(root.get("/NeedsRendering")) == "True" or "/XFA" in acro and not acro.get("/Fields"):
                raise Closed("this form only works in Adobe's own Acrobat Reader, so I cannot fill it in")
            self.doc = pypdf.PdfWriter(clone_from=reader)
            self.acro = there(self.doc.root_object.get("/AcroForm")) or pypdf.generic.DictionaryObject()
            self.pages, self.prints, self.blanks = list(self.doc.pages), {}, []
            self.find()
        except Closed:
            raise
        except DependencyError:
            raise Closed("this PDF is locked in a way I cannot open")
        except Exception as e:                  # a broken file can fail in any way there is
            raise Closed(f"I cannot read this PDF, it may be damaged ({type(e).__name__})")

    @staticmethod
    def unlock(reader):
        """What its maker allows to be done with it, or nothing when it is not locked."""
        if not reader.is_encrypted:
            return None
        if not reader.decrypt(""):
            raise Closed("this PDF opens only with a password. Open it, print it to a new PDF, and I can fill in that one")
        return reader.user_access_permissions

    def find(self):
        end = time.perf_counter() + READ
        self.fields()
        self.real = bool(self.blanks)           # has it fields of its own
        for p in (sorted({p for b in self.blanks for p, *_ in b.spots}) if self.real else range(len(self.pages)))[:SHEETS]:
            if time.perf_counter() < end:
                self.prints[p] = Print(self.pages[p], self.doc)
        if self.real:
            for b in self.blanks:
                self.called(b)
        else:
            self.blanks = [b for p, sheet in self.prints.items() for b in blanks(p, sheet)]
        if any(ROMAN.search(spelt(r)) for s in self.prints.values() for r in s.rows):
            for b in self.blanks:
                b.kind = "sign" if b.kind == "text" and FIRMA.fullmatch(b.label) else b.kind
        self.blanks.sort(key=lambda b: (b.spots[0][0], -round(b.spots[0][1][3] / 6), b.spots[0][1][0]))

    @property
    def signed(self):
        """Did somebody sign it with a digital signature? Every change would break that."""
        return any(up(w, "/FT") == "/Sig" and up(w, "/V") for _, w in self.widgets())

    @property
    def pictured(self):
        """Is a picture of his signature in it already, from us?"""
        return any(k.startswith("/TpS") for p in self.pages for k in ((p.get("/Resources") or {}).get("/XObject") or {}))

    def widgets(self):
        for n, page in enumerate(self.pages):
            for a in there(page.get("/Annots")) or []:
                w = there(a)
                if w and w.get("/Subtype") == "/Widget":
                    yield n, w

    def fields(self):
        found, sums = {}, {id(x.get_object()) for x in self.acro.get("/CO") or []}
        for n, w in self.widgets():
            top, kind, bits, rect = w, up(w, "/FT"), int(up(w, "/Ff") or 0), box(turned(self.pages[n]), w["/Rect"])
            for _ in range(12):                 # as far as up() goes: in a damaged file an entry can stand above itself
                if "/T" in top or "/Parent" not in top:
                    break
                top = top["/Parent"].get_object()
            if int(w.get("/F") or 0) & 0x22 or min(rect[2] - rect[0], rect[3] - rect[1]) < 3 or kind == "/Btn" and bits & 1 << 16 or kind not in ("/Tx", "/Btn", "/Ch", "/Sig"):
                continue                        # out of sight, or a button to press
            if id(top) in found:
                found[id(top)].spots.append((n, rect, w))
                continue
            now, more = up(w, "/V"), up(w, "/AA") or {}
            b = found[id(top)] = Blank({"/Tx": "text", "/Ch": "pick", "/Sig": "sign"}.get(kind, "tick"), [(n, rect, w)], field=top, name=named(top), tip=flat(up(w, "/TU") or ""))
            b.has = "" if kind == "/Sig" or not isinstance(now, str) or kind == "/Btn" and now == "/Off" else now[1:] if kind == "/Btn" else flat(now)
            script = " ".join(str((more[k].get_object()).get("/JS", "")) for k in ("/K", "/F") if k in more)
            b.hint = next(iter(re.findall(r"AFDate_\w+\(\s*[\"']([^\"']+)", script)), "")
            if kind == "/Tx":
                b.most, b.many = int(up(w, "/MaxLen") or 0), bool(bits & 1 << 12)
                b.comb = bool(bits & 1 << 24 and b.most)
            if kind == "/Ch":
                b.choices, b.free = [(str(o[0]), str(o[1])) if isinstance(o, list) else (str(o),) * 2 for o in (x.get_object() for x in up(w, "/Opt") or [])], bool(bits & 1 << 18)
            b.shut = "it cannot be changed" if bits & 1 else "it is for a password" if kind == "/Tx" and bits & 1 << 13 else "the form works it out itself" if id(top) in sums or "/C" in more else ""
        self.blanks = list(found.values())
        for b in self.blanks:
            if b.kind == "tick":
                b.choices = [(next((k for k in looks(w) if k != "/Off"), "/Yes")[1:], "") for *_, w in b.spots]
                b.kind = "one" if len({k for k, _ in b.choices}) > 1 else "tick"

    def called(self, b):
        """What is printed beside a field. Its own name often says nothing."""
        beside_ = lambda s, tick: beside(self.prints.get(s[0]), s[1], [r for o in self.blanks if o is not b for p, r, _ in o.spots if p == s[0]], tick)
        if b.kind == "one":
            b.choices = [(k, beside_(s, True) or k) for (k, _), s in zip(b.choices, b.spots)]
        b.near = beside_(min(b.spots, key=lambda s: (s[0], -s[1][3], s[1][0])) if b.kind == "one" else b.spots[0], b.kind == "tick")
        if b.kind in ("tick", "one"):
            squares = [(p, r) for o in self.blanks if o.kind in ("tick", "one") for p, r, _ in o.spots]
            b.rest = " ".join(around(self.prints.get(p), r, [q for n, q in squares if n == p and q != r]) for p, r, _ in b.spots)

    def text(self):
        """The form as text, with the number of each blank where it stands."""
        out = []
        for p, sheet in sorted(self.prints.items()):
            marks = [(r[0], r[0] + 1, r[1] + 2 if r[3] - r[1] < 24 else r[3] - 10, 10.0, f" [{n}] ") for n, b in enumerate(self.blanks, 1) for i, (q, r, _) in enumerate(b.spots) if q == p and not b.shut]
            out += [f"--- page {p + 1} ---", *filter(None, (flat(spelt(r)) for r in rows([c for c in sheet.chars if self.real or c[4] not in "_\u2026"] + marks)))]
        return re.sub(r"(?:[.] ?){6,}", "", "\n".join(out))

    # ---- writing ---------------------------------------------------------------------
    def write(self, answers, signs=()):
        """The whole file with these answers in it: {number: text, or True for a tick}. signs: {number: picture}. Tight when something does not fit."""
        from pypdf.generic import NameObject
        over, self.used, self.pictures = {}, {}, {}
        for n, value in answers.items():
            b = self.blanks[n - 1]
            try:
                if b.field is not None:
                    self.into(b, value)
                elif value:
                    over.setdefault(b.spots[0][0], []).append(self.on_paper(b, value))
            except Tight as e:
                e.blank = n                     # which one, so that the rest can go in without it
                raise
        for n, picture in dict(signs).items():
            b = self.blanks[n - 1]
            p, r, w = b.spots[0]
            if w is not None and "/MK" in w:    # its own colour would lie over the picture
                w["/MK"].get_object().pop("/BG", None)
                w.pop("/AP", None)
            over.setdefault(p, []).append(self.pasted(picture, r, b))
        still = False
        if str(self.acro.get("/NeedAppearances")) == "True":        # what another program had filled in was only drawn by the one that shows it, and that is not asked to any more
            for n, b in enumerate(self.blanks, 1):
                if n in answers or n in dict(signs) or not b.has or b.kind in ("tick", "one") or b.kind == "text" and int(up(b.field, "/Ff") or 0) & 1 << 13:         # never a password
                    continue
                now = "\n".join(str(up(b.field, "/V")).splitlines())
                try:
                    for *_, w in b.spots:
                        self.look(w, N=self.written(b, w, next((s for k, s in b.choices if k == now), now)))
                except Exception:               # too long, or made in a way we do not know. He did not ask for this one, so it is still left to the program that shows it
                    still = True
        for p, parts in over.items():
            self.overlay(self.pages[p], b"\n".join(parts))
        for d, key in ((self.acro, "/XFA"), (self.acro, "/NeedAppearances"), (self.doc.root_object, "/Perms")):         # XFA: the same form a second time, in Adobe's own way. It would still be empty there
            if not (still and key == "/NeedAppearances"):
                d.pop(NameObject(key), None)
        if self.lock is not None:               # what its maker did not allow stays not allowed
            self.doc.encrypt("", os.urandom(16).hex(), permissions_flag=self.lock, algorithm="AES-256")
        out = io.BytesIO()
        self.doc.write(out)
        return out.getvalue()

    def into(self, b, value):
        """Into a real field, and how it then looks: not every program draws that by itself."""
        from pypdf.generic import NameObject, NullObject, TextStringObject
        if b.kind in ("tick", "one"):
            on = "Off" if not value else b.choices[0][0] if value is True else value
            b.field[NameObject("/V")] = NameObject("/" + on)
            for (_, r, w), (k, _) in zip(b.spots, b.choices):
                if k == on and "/" + k not in looks(w):
                    wide, high = r[2] - r[0], r[3] - r[1]
                    self.look(w, **{k: self.stream(cross(0, 0, wide, high), wide, high), "Off": self.stream(b"", wide, high)})
                w[NameObject("/AS")] = NameObject("/" + (on if k == on else "Off"))
            return
        for x in (b.field, *(w for *_, w in b.spots)):
            for key in ("/I", "/RV", "/V"):     # what was marked in the list, and the same text with its fonts
                x.pop(key, None)
        b.field[NameObject("/V")] = TextStringObject(value) if value else NullObject()
        for _, r, w in b.spots:
            self.look(w, N=self.written(b, w, next((s for k, s in b.choices if k == value), value)))

    def look(self, w, **what):
        """How it is drawn from now on: N for a text, or each state of a square by its name."""
        from pypdf.generic import DictionaryObject, NameObject
        drawn = DictionaryObject({NameObject("/" + k): self.doc._add_object(v) for k, v in what.items()})
        w[NameObject("/AP")] = DictionaryObject({NameObject("/N"): drawn}) if "Off" in what else drawn

    def stream(self, body, wide, high, turn=0, **res):
        from pypdf.generic import ArrayObject, DictionaryObject, FloatObject, NameObject, StreamObject
        s = StreamObject()
        s.set_data(body)
        s.update({NameObject("/Type"): NameObject("/XObject"), NameObject("/Subtype"): NameObject("/Form"), NameObject("/BBox"): ArrayObject(map(FloatObject, (0, 0, wide, high))),
                  NameObject("/Resources"): DictionaryObject({NameObject("/" + k): v for k, v in res.items()})})
        if turn:
            s[NameObject("/Matrix")] = ArrayObject(map(FloatObject, {90: (0, 1, -1, 0, 0, 0), 180: (-1, 0, 0, -1, 0, 0), 270: (0, -1, 1, 0, 0, 0)}[turn]))
        return s

    def fonts(self, text=""):
        """What we write with: Helvetica, which every program has, and Arial inside the file for letters that are not in it."""
        from pypdf.generic import DictionaryObject, NameObject as N
        if "/TpH" not in self.used:
            self.used["/TpH"] = self.doc._add_object(DictionaryObject({N(k): N(v) for k, v in {"/Type": "/Font", "/Subtype": "/Type1", "/BaseFont": "/Helvetica", "/Encoding": "/WinAnsiEncoding"}.items()}))
        if not latin(text) and "/TpA" not in self.used:
            self.used["/TpA"] = self.doc._add_object(arial().inside(self.doc))
        return DictionaryObject({N(k): v for k, v in self.used.items()})

    def written(self, b, w, text):
        """How a filled field looks: its own colour and edge, then the text where and as large as the form says."""
        look = w.get("/MK") or {}
        turn, r = int(look.get("/R") or 0) % 360, box(SAME, w["/Rect"])
        wide, high = (r[3] - r[1], r[2] - r[0]) if turn in (90, 270) else (r[2] - r[0], r[3] - r[1])
        edge = float((w.get("/BS") or {}).get("/W", 1)) if look.get("/BC") else 0
        paint = lambda c, ops: " ".join(f"{float(x):.3f}" for x in c) + " " + ops[len(c) // 2]
        out = f"{paint(look['/BG'], ('g', 'rg', 'k'))} 0 0 {wide:.2f} {high:.2f} re f " if look.get("/BG") else ""
        out += f"{edge} w {paint(look['/BC'], ('G', 'RG', 'K'))} {edge / 2} {edge / 2} {wide - edge:.2f} {high - edge:.2f} re S " if edge else ""
        style = str(up(w, "/DA") or self.acro.get("/DA") or "")
        size = float(next(iter(re.findall(r"([\d.]+)\s+Tf", style)), 0))
        colour = next(iter(re.findall(r"(?:[\d.]+\s+){1,4}(?:g|rg|k)\b", re.sub(r"/\S+\s+[\d.]+\s+Tf", " ", style))), "0 g")
        room = (wide / b.most if b.comb else wide - 4) - 2 * edge         # a comb must fit the widest letter in one box
        lines, size = laid(text, room, high - 2 * edge, size, b.many, b.comb)
        out += f"/Tx BMC q {edge} {edge} {wide - 2 * edge:.2f} {high - 2 * edge:.2f} re W n BT {colour} "
        side = int(up(w, "/Q") or 0)
        for i, line in enumerate(lines):
            y = high - edge - 2 - size * (.8 + 1.15 * i) if b.many else (high - size * .72) / 2
            if b.comb:                          # one letter in each little box
                part, first = wide / b.most, (0, (b.most - len(line)) // 2, b.most - len(line))[side]
                out += "".join(inked(ch, size, (first + k + .5) * part - width(ch, size) / 2, y) for k, ch in enumerate(line))
            else:
                out += inked(line, size, edge + 2 + (wide - 2 * edge - 4 - width(line, size)) * side / 2, y)
        return self.stream((out + "ET Q EMC").encode("latin-1"), wide, high, turn, Font=self.fonts(text))

    def on_paper(self, b, value):
        """Onto a form that has no fields: letters over the printed line."""
        r = b.spots[0][1]
        if b.kind == "tick":
            return cross(*r)
        parts, out = re.split(r"[/.\-\s]+", value) if len(b.parts) > 1 else [], "BT 0 g "
        apart = len(parts) == len(b.parts) > 1               # __/__/____ takes a day, a month and a year
        for (x0, x1), text in zip(b.parts, parts) if apart else [((r[0], r[2]), value)]:
            lines, size = laid(text, x1 - x0 - 2, r[3] - r[1], b.high, b.many)
            for i, line in enumerate(lines):
                y = r[3] - 2 - size * (.8 + 1.15 * i) if b.many else r[1] + (2 if b.line else (r[3] - r[1] - .72 * size) / 2)
                out += inked(line, size, (x0 + x1 - width(line, size)) / 2 if apart else x0 + 2, y)
        self.fonts(value)
        return (out + "ET").encode()

    def pasted(self, picture, r, b):
        """The picture of his signature: as large as its place allows, standing on the line."""
        from pypdf.generic import NameObject as N, NumberObject, StreamObject
        image, name = picture.convert("RGBA"), f"/TpS{os.urandom(4).hex()}"         # a name of its own: another one can be on this page already
        for band, space in ((image.getchannel("A"), "/DeviceGray"), (image.convert("RGB"), "/DeviceRGB")):         # how much of the paper shows through, then its colours
            s = StreamObject()
            s.set_data(band.tobytes())
            s = s.flate_encode()
            s.update({N(k): N(v) if isinstance(v, str) else NumberObject(v) for k, v in {"/Type": "/XObject", "/Subtype": "/Image", "/Width": image.width, "/Height": image.height, "/ColorSpace": space, "/BitsPerComponent": 8}.items()})
            if name in self.pictures:
                s[N("/SMask")] = self.pictures[name]
            self.pictures[name] = self.doc._add_object(s)
        k = min((r[2] - r[0]) / image.width, max(r[3] - r[1], 26 * b.line) / image.height)
        return f"q {image.width * k:.2f} 0 0 {image.height * k:.2f} {r[0]:.2f} {r[1]:.2f} cm {name} Do Q".encode()

    def overlay(self, page, body):
        """Over what is printed, whatever state the page's own drawing leaves behind."""
        from pypdf.generic import ArrayObject, DictionaryObject, NameObject as N, StreamObject
        res = DictionaryObject(there(page.get("/Resources")) or {})
        for kind, new in (("/Font", self.used), ("/XObject", self.pictures)):
            res[N(kind)] = DictionaryObject({**(res.get(kind) or DictionaryObject()).get_object(), **{N(k): v for k, v in new.items()}})
        page[N("/Resources")] = res

        def piece(data):
            s = StreamObject()
            s.set_data(data)
            return self.doc._add_object(s)
        had = page.raw_get("/Contents") if there(page.get("/Contents")) is not None else ArrayObject()
        had = list(had.get_object()) if isinstance(had.get_object(), ArrayObject) else [had]
        turn = " ".join(f"{x:.4f}" for x in back(turned(page)))
        page[N("/Contents")] = ArrayObject([piece(b"q\n"), *had, piece(f"\nQ q {turn} cm\n".encode() + body + b"\nQ")])

    def reads(self, n, was):
        """What stands in a blank, read from the file and not from what we wanted. Text for a line, True or False for a printed square.
        was: the same form before it was filled in. A printed blank with something on it is not found as a blank any more."""
        b = (self if was.real else was).blanks[n - 1]
        p, r, _ = b.spots[0]
        within = lambda x0, y0, x1, y1: r[0] - 1 <= x0 and x1 <= r[2] + 1 and r[1] - 1 <= y0 and y1 <= r[3] + 1
        if b.field is not None:
            return b.has
        if b.kind == "tick":
            return any(within(*x) for x in self.prints[p].slants)
        return flat(" ".join(spelt(row) for row in rows([c for c in self.prints[p].chars if within(c[0], c[2], c[1], c[2]) and not (b.line and c[2] < r[1] + 1)])))         # the dots themselves stand a little lower


def up(w, key):
    """A field's own value, or the one it has from the entry above it."""
    for _ in range(12):
        if key in w:
            return w[key].get_object() if w[key] is not None else None
        if "/Parent" not in w:
            return None
        w = w["/Parent"].get_object()


def named(w):
    names = []
    while w is not None and len(names) < 12:
        names.insert(0, str(w.get("/T") or ""))
        w = w["/Parent"].get_object() if "/Parent" in w else None
    return ".".join(filter(None, names))


def looks(w):
    """The states a square or circle can be drawn in."""
    n = (w.get("/AP") or {}).get("/N")
    return n.get_object() if n is not None and not hasattr(n.get_object(), "get_data") else {}


# ---- a form that is only printed --------------------------------------------------------
def pieces(sheet, cuts=()):
    """What is printed, in pieces as he would point at them: (x0, x1, y, size, text). cuts: blanks, which no piece goes across."""
    out = []
    for row in sheet.rows:
        part = []
        for ch in row:
            if part and (ch[0] - part[-1][1] > 1.1 * ch[3] or any(part[-1][0] < c[0] + 1 <= ch[0] + 2 and c[1] - 3 <= ch[2] <= c[3] for c in cuts)):
                out.append(part)
                part = []
            if ch[4].strip() or part:
                part.append(ch)
        out.append(part)
    made = [(p[0][0], p[-1][1], p[0][2], max(c[3] for c in p), spelt(p)) for p in out if p]
    return [p for p in made if re.search(r"\w", p[4].replace("_", ""))]


def beside(sheet, r, taken, tick=False, line=False):
    """The words that belong to a blank: at its left, above it, or below a line. For a square to tick, those at its right come first."""
    if sheet is None:
        return ""
    best, (x0, y0, x1, y1) = (200, ""), r
    for a, b, y, size, text in pieces(sheet, [*taken, r]):
        level, over = y0 - 3 <= y <= max(y1 - size * .5, y0 + 2), min(b, x1) - max(a, x0) > 0
        left, right = level and b <= x0 + 3, level and a >= x1 - 2
        far = a - x1 if tick and right else x0 - b + 30 * tick if left else 1e9 if tick or right else \
            4 + abs(y - y1) + max(0, a - x0) / 4 if over and y1 - size * 1.3 <= y <= y1 + 1.3 * size else \
            (6 if line else 60) + y0 - y + max(0, a - x0) / 4 if over and y0 - 1.6 * size - 3 <= y < y0 - 2 else 1e9
        gap = (b, x0) if left else (x1, a)
        if far < best[0] and not ((left or right) and any(t[0] < gap[1] - 1 and t[2] > gap[0] + 1 and t[1] < y1 and t[3] > y0 for t in taken)):         # no other blank between them
            best = far, text
    return flat(best[1]).strip(" :*_")


def around(sheet, r, squares):
    """The whole of what is said beside a square: the lines above and below that belong to it. "I agree to pay" often stands in the second one."""
    if sheet is None:
        return ""
    said = sorted(pieces(sheet, [*squares, r]), key=lambda w: -w[2])
    level = lambda q, w: q[1] - 3 <= w[2] <= max(q[3] - w[3] * .5, q[1] + 2)
    near = [i for i, w in enumerate(said) if level(r, w)]
    if not near:
        return ""
    first = min(near, key=lambda i: said[i][0] - r[2] if said[i][0] >= r[2] - 2 else r[0] - said[i][1] + 30)
    out = [said[first][4]]
    for way in (said[first + 1:], said[:first][::-1]):
        last = said[first]
        for w in way:
            if abs(w[2] - last[2]) > 1.8 * max(w[3], last[3]) or len(out) > 20 or any(level(q, w) for q in squares):
                break
            if min(r[0], said[first][0]) - 3 <= w[0] <= said[first][0] + 12 and abs(w[2] - last[2]) > 1:
                out.append(w[4])
                last = w
    return flat(" ".join(out))


def cells(sheet):
    """The boxes that lines make, tables too: from each corner to the next one at its right and the next line above."""
    out, on = set(), lambda at, a, b: any(abs(w - at) < 1.2 and lo <= a + 1.5 and hi >= b - 1.5 for w, lo, hi in sheet.down)
    for y, xa, xb in sheet.across if len(sheet.across) * len(sheet.down) < 40000 else ():
        xs = sorted({x for x, lo, hi in sheet.down if xa - 1.5 <= x <= xb + 1.5 and lo <= y + 1.5 and hi > y + 4})
        for x0, x1 in zip(xs, xs[1:]):
            top = min((w for w, lo, hi in sheet.across if w > y + 4 and lo <= x0 + 1.5 and hi >= x1 - 1.5), default=None)
            if top and on(x0, y, top) and on(x1, y, top):
                out.add((x0, y, x1, top))
    return sorted(out)


def blanks(p, sheet):
    """Where a printed form wants something: ____ and ....., an empty box, a small square, a line with a word at its left or below it."""
    out, said, add = [], pieces(sheet), lambda kind, r, **more: out.append(Blank(kind, [(p, r, None)], **more))
    inside = lambda r: [c for c in sheet.chars if c[4].strip() and r[0] + 1 <= (c[0] + c[1]) / 2 <= r[2] - 1 and r[1] - 1 <= c[2] < r[3] - 1]
    for row in sheet.rows:
        text, spot = "".join(ch[4] for ch in row), [ch for ch in row for _ in ch[4]]
        for m in re.finditer(r"_(?:[_ ]|[/.\-](?= ?_))*_|(?:[.\u2026] ?){3,}", text):
            run = m[0].rstrip()
            if run.count("_") < 3 and run.count(".") + 3 * run.count("\u2026") < 8 or run[0] != "_" and re.fullmatch(r"\s*[\divxlc]{1,5}\s*", text[m.end():]):         # a table of contents has dots as well
                continue
            a, b, size = spot[m.start()], spot[m.start() + len(run) - 1], max(c[3] for c in row)
            add("text", (a[0], a[2], b[1], a[2] + 1.25 * size), high=min(size, 11), line=True, parts=[(spot[m.start() + k.start()][0], spot[m.start() + k.end() - 1][1]) for k in re.finditer(r"_(?:[_ ]*_)?", run)])
    boxes = cells(sheet)
    for r in boxes:
        wide, high, had = r[2] - r[0], r[3] - r[1], inside(r)
        if max(wide, high) <= 16 and max(wide, high) < 1.4 * min(wide, high):
            had or add("tick", r)
        elif wide >= 24 and high >= 9 and not had:
            add("text", r, high=min(10, high * .7), many=high > 40)
        elif wide >= 24 and high < 200 and re.search(r"\w", spelt(had)):         # its name in the top corner, and room below that
            low, size = min(c[2] for c in had), max(c[3] for c in had)
            if low - r[1] > 1.3 * size and r[3] - low < 2.2 * size:
                add("text", (r[0], r[1], r[2], low - 2), high=min(10, (low - r[1]) * .7), many=low - r[1] > 40, near=flat(" ".join(map(spelt, rows(had)))).strip(" :*_"))
    for y, a, b in sheet.across:
        size = min(said, key=lambda w: abs(w[2] - y), default=(0, 0, 0, 10))[3]
        r = a, y, b, y + 1.25 * size
        if b - a < 40 or inside(r) or any(q[0] - 2 <= a and b <= q[2] + 2 and q[1] - 2 <= y <= q[3] + 2 or q[0] - 2 <= (a + b) / 2 <= q[2] + 2 and min(abs(y - q[1]), abs(y - q[3])) < 2 for q in boxes):
            continue
        left = any(abs(w[2] - y) < 5 and -3 < a - w[1] < 25 for w in said)
        if left or b - a < 420 and any(y - 1.8 * w[3] - 3 <= w[2] < y - 2 and a - 5 <= w[0] < (a + b) / 2 and w[1] < b + 20 for w in said):         # a line across the whole page parts it, it asks for nothing
            add("text", r, high=min(size, 11), line=True)
    for b in out:
        b.near = b.near or beside(sheet, b.spots[0][1], [o.spots[0][1] for o in out if o is not b], b.kind == "tick", b.line)
    squares = [b.spots[0][1] for b in out if b.kind == "tick"]
    for b in out:
        b.rest = around(sheet, b.spots[0][1], [r for r in squares if r != b.spots[0][1]]) if b.kind == "tick" else ""
    return [b for b in out if b.near]           # with nothing written beside it, nobody can say what goes there

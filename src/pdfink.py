"""Letters for a PDF: how wide they are, how they are written into the file, and whether they fit. Used by pdfpage.py."""
import os
import re
import struct
import unicodedata


class Tight(Exception):
    """It does not fit into the blank, or cannot be written there."""


class Face:
    """Arial as Windows has it. Its letters are as wide as Helvetica's, and the whole of it goes into a file that needs letters Helvetica has not."""

    def __init__(self, path):
        with open(path, "rb") as f:
            self.raw = f.read()
        n = struct.unpack_from(">H", self.raw, 4)[0]
        self.at = {self.raw[12 + 16 * i:16 + 16 * i].decode("latin-1"): struct.unpack_from(">I", self.raw, 20 + 16 * i)[0] for i in range(n)}
        self.unit, count = struct.unpack_from(">H", self.raw, self.at["head"] + 18)[0], struct.unpack_from(">H", self.raw, self.at["hhea"] + 34)[0]
        self.wide = [x[0] for x in struct.iter_unpack(">Hh", self.raw[self.at["hmtx"]:self.at["hmtx"] + 4 * count])]
        self.glyphs, cmap = {}, self.at["cmap"]
        for i in range(struct.unpack_from(">H", self.raw, cmap + 2)[0]):
            who, how, off = struct.unpack_from(">HHI", self.raw, cmap + 4 + 8 * i)
            if (who, how) == (3, 1):
                self.table(cmap + off)

    def table(self, at):
        """Which picture belongs to which letter (cmap, format 4)."""
        two = struct.unpack_from(">H", self.raw, at + 6)[0]
        part = lambda k, sign="H": struct.unpack_from(f">{two // 2}{sign}", self.raw, at + 14 + k)
        for i, (end, start, add, off) in enumerate(zip(part(0), part(two + 2), part(2 * two + 2, "h"), part(3 * two + 2))):
            for ch in range(start, min(end, 0xFFFE) + 1):
                g = ch if not off else struct.unpack_from(">H", self.raw, at + 16 + 3 * two + 2 * i + off + 2 * (ch - start))[0]
                if g:
                    self.glyphs[ch] = (g + add) & 0xFFFF

    def width(self, ch):
        return self.wide[min(self.glyphs.get(ord(ch), 0), len(self.wide) - 1)] / self.unit

    def inside(self, doc):
        """The font as an entry of this PDF, with what each picture means, so that the text can be found and copied."""
        from pypdf.generic import ArrayObject, DictionaryObject, NameObject as N, NumberObject as I, StreamObject, TextStringObject
        D = lambda **k: DictionaryObject({N("/" + x): v for x, v in k.items()})
        file, to, pairs = StreamObject(), StreamObject(), [f"<{g:04x}> <{ch:04x}>" for ch, g in self.glyphs.items()]
        file.set_data(self.raw)
        to.set_data(("/CIDInit /ProcSet findresource begin 12 dict begin begincmap /CMapType 2 def 1 begincodespacerange <0000> <ffff> endcodespacerange\n" + "".join(
            f"{len(pairs[i:i + 100])} beginbfchar\n" + "\n".join(pairs[i:i + 100]) + "\nendbfchar\n" for i in range(0, len(pairs), 100)) + "endcmap end end").encode())
        about = D(Type=N("/FontDescriptor"), FontName=N("/ArialMT"), Flags=I(32), FontBBox=ArrayObject(map(I, (-665, -325, 2000, 1040))), ItalicAngle=I(0), Ascent=I(905), Descent=I(-212),
                  CapHeight=I(716), StemV=I(80), FontFile2=doc._add_object(file.flate_encode()))
        kid = D(Type=N("/Font"), Subtype=N("/CIDFontType2"), BaseFont=N("/ArialMT"), CIDSystemInfo=D(Registry=TextStringObject("Adobe"), Ordering=TextStringObject("Identity"), Supplement=I(0)),
                FontDescriptor=doc._add_object(about), CIDToGIDMap=N("/Identity"), DW=I(1000), W=ArrayObject([I(0), ArrayObject(I(round(1000 * x / self.unit)) for x in self.wide)]))
        return D(Type=N("/Font"), Subtype=N("/Type0"), BaseFont=N("/ArialMT"), Encoding=N("/Identity-H"), DescendantFonts=ArrayObject([doc._add_object(kid)]), ToUnicode=doc._add_object(to.flate_encode()))


def arial(kept=[]):
    if not kept:
        kept.append(Face(os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", "arial.ttf")))
    return kept[0]


def latin(text):
    try:
        return bool(text.encode("cp1252")) or True
    except UnicodeEncodeError:
        return False


def writable(text):
    """Can it be written so that it looks right? Not in scripts whose letters change with their neighbours, or that run from the right."""
    return latin(text) or all(ch == "\n" or ord(ch) in arial().glyphs and unicodedata.bidirectional(ch) not in ("R", "AL", "NSM") for ch in text)


def inked(text, size, x, y):
    """The commands that write one line there."""
    code = text.encode("cp1252").hex() if latin(text) else "".join(f"{arial().glyphs[ord(ch)]:04x}" for ch in text)
    return f"/{'TpH' if latin(text) else 'TpA'} {size:.2f} Tf 1 0 0 1 {x:.2f} {y:.2f} Tm <{code}> Tj "


def width(text, size):
    return sum(map(arial().width, text)) * size


def laid(text, wide, high, size, many=False, comb=False):
    """The lines, and the size they are written in. A little smaller than the form asks for is fine, too small to read is not."""
    if not writable(text):
        raise Tight("I cannot write these letters into a PDF")
    size = size or (10 if many else 12)
    size = size if many else max(5.5, min(size, high * .8))
    while size >= 5.5:
        lines = wrapped(text, wide, size) if many else [re.sub(r"\s+", " ", text)]
        fits = all(width(ch, size) <= wide for ch in lines[0]) if comb else all(width(x, size) <= wide + .5 for x in lines)
        if fits and (not many or size * 1.15 * len(lines) <= high):
            return lines, size
        size -= .5
    raise Tight("it does not fit")


def wrapped(text, wide, size):
    out = []
    for part in text.split("\n"):
        out.append("")
        for word in part.split():
            if out[-1] and width(out[-1] + " " + word, size) > wide:
                out.append(word)
            else:
                out[-1] = f"{out[-1]} {word}".strip()
    return out


def cross(x0, y0, x1, y1):
    k = min(x1 - x0, y1 - y0) * .2
    return f"q 0 G {max(.8, k / 2):.2f} w {x0 + k:.2f} {y0 + k:.2f} m {x1 - k:.2f} {y1 - k:.2f} l {x0 + k:.2f} {y1 - k:.2f} m {x1 - k:.2f} {y0 + k:.2f} l S Q".encode()

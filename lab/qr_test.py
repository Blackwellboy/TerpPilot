"""The QR code for pairing a phone, read back by another program (OpenCV). Nothing is shown.    python lab/qr_test.py"""
from here import ROOT
import hashlib, random, sys; sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8")
import cv2
import numpy as np
import qr
bad = helped = 0; rng = random.Random(7)
LETTERS = "ABCDEFGHJKMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789-._~/:#"
FITS = (14, 26, 42, 62, 84, 106, 122, 152, 180, 213)         # bytes at level M, from the table in the standard


def check(name, ok, seen=""):
    global bad
    bad += not ok; print("PASS" if ok else "FAIL", name, "" if ok else f"  saw: {seen!r}")


def read(rows):
    """What a reader sees: dark squares on white, with the white edge that every code needs. OpenCV does not find about one code
    in a hundred in a picture, whichever program drew it. Then it is told where the corners are, and still has to read it all by itself."""
    global helped
    a = np.pad(np.array([[255 * (c == "0") for c in row] for row in rows], np.uint8), 4, constant_values=255)
    picture = np.kron(a, np.ones((8, 8), np.uint8)); reader = cv2.QRCodeDetector()
    if text := reader.detectAndDecode(picture)[0]: return text
    helped += 1; low, high = 32, 32 + 8 * len(rows)
    return reader.decode(picture, np.array([[[low, low], [high, low], [high, high], [low, high]]], np.float32))[0]


def some(count): return "".join(rng.choice(LETTERS) for _ in range(count))


def same(name, texts):
    wrong = [(t, got) for t in texts if (got := read(qr.rows(t))) != t]
    check(f"{name} ({len(texts)})", not wrong, wrong[:2])


for size, most in enumerate(FITS, 1):
    least = FITS[size - 2] + 1 if size > 1 else 1; n = 17 + 4 * size
    texts = [some(least), some(most), some(rng.randint(least, most))]
    check(f"size {size} is the smallest that fits {least} to {most} bytes", all(len(g) == n and {len(r) for r in g} == {n} for g in map(qr.rows, texts)), [len(qr.rows(t)) for t in texts])
    same(f"size {size} is read back", texts)
    words = qr.pack(texts[0].encode(), size); masks = [m for m in range(8) if read(qr.draw(words, size, m)) != texts[0]]
    check(f"size {size} with each of the 8 masks", not masks, masks)
same("addresses of a PC", ["https://192.168.178.123:47625/#ABCDEFGHJK", "https://10.0.0.2:47625/#23456789AB", "https://172.16.254.254:65535/#ZZZZZZZZZZ"]
     + [f"https://192.168.{rng.randrange(256)}.{rng.randrange(256)}:47625/#" + "".join(rng.choices("ABCDEFGHJKMNPQRSTUVWXYZ23456789", k=10)) for _ in range(40)])
same("random lengths", [some(rng.randint(1, 213)) for _ in range(60)])
same("other alphabets", ["Grüße aus Köln", "Привет, компьютер", "こんにちは、世界", "ready 🚀 set 🎉 go"])
# OpenCV forgives a wrong note about the size or the mask, and wrong filling, which other readers may not. So every square is compared
# as well: this is the sum over the same 80 codes drawn by another program, the Python package qrcode.
drawn = [qr.draw(qr.pack(("https://10.0.0.2/#" * 12)[:most - 3].encode(), size), size, m) for size, most in enumerate(FITS, 1) for m in range(8)]
total = hashlib.sha256("".join("".join(g) for g in drawn).encode()).hexdigest()[:16]
check("every square as another program draws it (80)", total == "621ff6b31821eb89", total)
check("nothing but 0 and 1", {c for r in qr.rows("x") for c in r} == {"0", "1"})
for name, text in (("214 letters", "a" * 214), ("108 letters of two bytes each", "ü" * 108)):
    try: got = len(qr.rows(text))
    except ValueError as e: got = str(e)
    check(f"{name} are too many, and it says so", "too long" in str(got), got)
print(f"OpenCV had to be shown the corners this many times: {helped}")
print("good" if not bad else f"{bad} wrong"); sys.exit(bool(bad))

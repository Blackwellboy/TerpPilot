"""What an icon in a painted window shows, told from its picture: "close", "settings", "bin". For a brain that cannot see, and without a model of its own.

A small net, trained on icon sets with a free licence (lab/glyphs_build.py, NOTICE), in glyphs.npz. It needs numpy and OpenCV only, and under a millisecond.
A wrong name leads to a wrong press, so it names only what it is sure of, and says "" to everything else.
"""
import functools
from pathlib import Path

import cv2
import numpy as np

SIDE = 32               # the picture the net gets
SURE = .95              # how sure it has to be
# These it knows, and never says. A filled triangle is also what opens a branch of a tree, and a square is a tick box or a colour: the pictures are the same.
SILENT = {"play", "stop"}


def drawn(image, box):
    """The icon alone, as the net gets it: how far each pixel is from the background, 0 to 1, as large as it fits, in the middle of 32 x 32. None: there is nothing to see."""
    high, wide = image.shape[:2]
    x0, y0, x1, y1 = max(0, round(box[0]) - 2), max(0, round(box[1]) - 2), min(wide, round(box[2]) + 2), min(high, round(box[3]) + 2)
    if x1 - x0 < 6 or y1 - y0 < 6 or max(x1 - x0, y1 - y0) > 160:
        return None
    part = image[y0:y1, x0:x1]
    part = part[..., :3] if part.ndim == 3 else np.repeat(part[..., None], 3, 2)
    rim = np.concatenate([part[0], part[-1], part[:, 0], part[:, -1]]).astype(int)
    near = np.abs(rim[:, None] - rim[None, ::3]).max(2) < 10       # the background is the colour that most of the rim has
    ground = np.median(rim[near[:, near.sum(0).argmax()]], axis=0)
    far = np.abs(part - ground.astype(np.float32)).max(2)
    top = np.partition(far, -4, None)[-4] if far.size > 4 else 0
    if top < 28:
        return None
    ink = np.minimum(far / top, 1)
    ink[ink < .06] = 0
    ys, xs = np.nonzero(ink.max(1) > .3)[0], np.nonzero(ink.max(0) > .3)[0]
    ink = ink[ys[0]:ys[-1] + 1, xs[0]:xs[-1] + 1]
    h, w = ink.shape
    if max(h, w) < 6:
        return None
    f = (SIDE - 4) / max(h, w)
    size = max(1, round(w * f)), max(1, round(h * f))
    ink = cv2.resize(ink, size, interpolation=cv2.INTER_AREA if f < 1 else cv2.INTER_LINEAR)
    out = np.zeros((SIDE, SIDE), np.float32)
    x, y = (SIDE - size[0]) // 2, (SIDE - size[1]) // 2
    out[y:y + size[1], x:x + size[0]] = ink
    return out


def alone(image, box):
    """Is there nothing right beside it? Of an icon in two parts, "< >", each half would get a name of its own."""
    x0, y0, x1, y1 = (round(v) for v in box)
    slack, near = 2, max(5, round(.22 * max(x1 - x0, y1 - y0)))
    left, top = max(0, x0 - near), max(0, y0 - near)
    part = image[top:y1 + near, left:x1 + near]
    ground = part[max(0, y0 - top - 1), max(0, x0 - left - 1)].astype(np.int16)
    other = np.abs(part.astype(np.int16) - ground) > 40
    other[max(0, y0 - slack - top):y1 + slack - top, max(0, x0 - slack - left):x1 + slack - left] = False
    return np.count_nonzero(other) < 4


@functools.cache
def nets():
    """The names, and two nets that learnt apart from each other: ([(four layers that look at 3 x 3 pixels), two that take it all together])."""
    with np.load(Path(__file__).with_name("glyphs.npz")) as z:
        whole = lambda k, i: (z[f"{k}_{i}"] * z[f"s{k}_{i}"], z[f"{'b' if k[0] == 'c' else 'g'}{k[1]}_{i}"].astype(np.float32))
        return [""] + str(z["names"]).split(), [([whole(f"c{n}", i) for n in range(4)], [whole(f"f{n}", i) for n in range(2)]) for i in range(2)]


def likely(ink):
    """How likely each name is, for what drawn() gives. The first is "none of them". Both nets have to think so: the mean of the two."""
    out = 0
    for looks, last in nets()[1]:
        x = ink[..., None]
        for n, (k, b) in enumerate(looks):
            x = np.pad(x, ((1, 1), (1, 1), (0, 0)))
            s, (h, w, c), step = x.strides, x.shape, 1 if n == 0 else 2         # every 3 x 3 pixels as one row
            x = np.lib.stride_tricks.as_strided(x, ((h - 2 + step - 1) // step, (w - 2 + step - 1) // step, 3, 3, c), (s[0] * step, s[1] * step, *s), writeable=False)
            x = np.maximum(x.reshape(-1, 9 * c) @ k + b, 0).reshape(*x.shape[:2], -1)
        x = np.maximum(x.reshape(-1) @ last[0][0] + last[0][1], 0) @ last[1][0] + last[1][1]
        x = np.exp(x - x.max())
        out = out + x / x.sum() / 2
    return out


def named(image, box):
    """The name of the icon in that box of the picture (blue, green, red), or "" when it is none of them or not sure."""
    ink = drawn(image, box)
    if ink is None or not alone(image, box):
        return ""
    p = likely(ink)
    n = int(p.argmax())
    name = nets()[0][n]
    return name if p[n] >= SURE and name not in SILENT else ""

"""Draws a QR code, so that a phone can read the address of this PC off the screen. Small on purpose: text as bytes, error
correction M (a sixth of it may be unreadable), sizes 1 to 10. That is up to 213 bytes, and the address needs about 40."""

TOTAL = (26, 44, 70, 100, 134, 172, 196, 242, 292, 346)     # bytes in a code of size 1, 2, ...
SPARE = (10, 16, 26, 18, 24, 16, 18, 22, 22, 26)            # of them for repair, in each block
BLOCKS = (1, 1, 1, 2, 2, 4, 4, 4, 5, 5)
MASKS = (lambda r, c: (r + c) % 2, lambda r, c: r % 2, lambda r, c: c % 3, lambda r, c: (r + c) % 3,
         lambda r, c: (r // 2 + c // 3) % 2, lambda r, c: r * c % 2 + r * c % 3,
         lambda r, c: (r * c % 2 + r * c % 3) % 2, lambda r, c: ((r + c) % 2 + r * c % 3) % 2)      # 0 = this square is turned over


def times(a, b):
    """Two bytes multiplied the way QR codes count: without carrying, and folded back into a byte with 0x11D."""
    out = 0
    while b:
        out ^= a * (b & 1); b >>= 1
        a = a << 1 ^ (a >> 7) * 0x11D
    return out


def repair(data, count):
    """The Reed-Solomon bytes for one block: what is left when it is divided by (x - 1)(x - 2)(x - 4)..."""
    by, root = [1], 1
    for _ in range(count):
        by = [a ^ times(b, root) for a, b in zip(by + [0], [0] + by)]; root = times(root, 2)
    left = list(data) + [0] * count
    for i in range(len(data)):
        lead = left[i]
        for j, b in enumerate(by): left[i + j] ^= times(b, lead)
    return left[-count:]


def room(size):
    """How many bytes a code of this size has for everything that is not repair."""
    return TOTAL[size - 1] - SPARE[size - 1] * BLOCKS[size - 1]


def pack(data, size):
    """All bytes of the code, in the order they are drawn. The blocks take turns, so that one stain hurts each of them only a little."""
    wide = 8 if size < 10 else 16
    bits = f"0100{len(data):0{wide}b}" + "".join(f"{b:08b}" for b in data) + "0000"      # 0100: what follows are bytes. 0000: the end
    bits += "0" * (-len(bits) % 8)
    full = [int(bits[i:i + 8], 2) for i in range(0, len(bits), 8)]
    full += [(0xEC, 0x11)[i % 2] for i in range(room(size) - len(full))]
    count, blocks, at = BLOCKS[size - 1], [], 0
    for i in range(count):
        long = (len(full) + i) // count                      # when it does not divide evenly, the last blocks are one byte longer
        blocks.append(full[at:at + long]); at += long
    extra = [repair(b, SPARE[size - 1]) for b in blocks]
    return [b[i] for part in (blocks, extra) for i in range(len(part[-1])) for b in part if i < len(b)]


def checked(value, by):
    """A small number with its own check bits behind it, for the two notes a reader needs before it can read the rest."""
    more = by.bit_length() - 1; left = value << more
    while left.bit_length() > more: left ^= by << left.bit_length() - by.bit_length()
    return value << more | left


def frame(size):
    """What looks the same in every code of this size: {(row, column): dark}. The places of the note about the mask are only kept free."""
    n = 17 + 4 * size; out = {}
    for i in range(n): out[6, i] = out[i, 6] = i % 2 == 0                               # the dotted lines
    lines = [] if size == 1 else [6, 4 * size + 10] if size < 7 else [6, 2 * size + 8, 4 * size + 10]
    for r in lines:
        for c in lines:
            if (r, c) in ((6, 6), (6, n - 7), (n - 7, 6)): continue                     # a corner is there already
            for y in range(-2, 3):
                for x in range(-2, 3): out[r + y, c + x] = max(abs(y), abs(x)) != 1
    for r, c in ((3, 3), (3, n - 4), (n - 4, 3)):                                       # the three corners, each with a light edge
        for y in range(-4, 5):
            for x in range(-4, 5):
                if 0 <= r + y < n and 0 <= c + x < n: out[r + y, c + x] = max(abs(y), abs(x)) in (0, 1, 3)
    if size >= 7:
        note = checked(size, 0x1F25)
        for i in range(18): out[i // 3, n - 11 + i % 3] = out[n - 11 + i % 3, i // 3] = bool(note >> i & 1)
    return out | dict.fromkeys((spot for pair in notes(n) for spot in pair), False) | {(n - 8, 8): True}


def notes(n):
    """Where the 15 bits about the mask go, the lowest first. Each one is there twice."""
    first = [(r, 8) for r in (0, 1, 2, 3, 4, 5, 7, 8)] + [(8, c) for c in (7, 5, 4, 3, 2, 1, 0)]
    return zip(first, [(8, n - 1 - i) for i in range(8)] + [(n - 7 + i, 8) for i in range(7)])


def draw(words, size, mask):
    """The finished code with one of the eight masks, as rows of 0 and 1."""
    n = 17 + 4 * size; fixed = frame(size); grid = [[int(fixed.get((r, c), 0)) for c in range(n)] for r in range(n)]
    bits = iter("".join(f"{w:08b}" for w in words)); up = True
    for right in (c - (c <= 6) for c in range(n - 1, 0, -2)):                           # two columns at a time, up and down, from the right
        for r in (range(n - 1, -1, -1) if up else range(n)):
            for c in (right, right - 1):
                if (r, c) not in fixed: grid[r][c] = int(next(bits, "0")) ^ (not MASKS[mask](r, c))
        up = not up
    note = checked(mask, 0x537) ^ 0x5412                                                # level M is 00, so the mask is all it says
    for i, pair in enumerate(notes(n)):
        for r, c in pair: grid[r][c] = note >> i & 1
    return ["".join(map(str, row)) for row in grid]


def ugly(grid):
    """How hard a code is to read, by the four rules of the standard: long runs, 2x2 squares, what looks like a corner, too dark or too light."""
    n = len(grid); out = 0
    for line in grid + ["".join(c) for c in zip(*grid)]:
        for run in line.replace("01", "0 1").replace("10", "1 0").split(): out += len(run) - 2 if len(run) >= 5 else 0
        out += 40 * sum(line.startswith(("10111010000", "00001011101"), i) for i in range(n - 10))
    out += 3 * sum(a[i:i + 2] == b[i:i + 2] in ("00", "11") for a, b in zip(grid, grid[1:]) for i in range(n - 1))
    return out + 10 * (abs(20 * "".join(grid).count("1") - 10 * n * n) // (n * n))


def rows(text):
    """The smallest code that holds the text, with the mask that reads best. "1" is dark. Whoever shows it leaves 4 squares of white around it."""
    data = text.encode("utf-8")
    size = next((s for s in range(1, 11) if len(data) + (2 if s < 10 else 3) <= room(s)), 0)
    if not size: raise ValueError(f"too long for a QR code: {len(data)} bytes, and 213 fit")
    words = pack(data, size)
    return min((draw(words, size, m) for m in range(8)), key=ugly)

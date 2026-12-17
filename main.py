#!/usr/bin/env python3
"""Caught on the keyboard, denying everything: a stdlib-only PNG scene.

The picture is painted on a 2x supersampled canvas and box-downsampled
to 1024x1024, then encoded as a PNG by hand (zlib + struct, no PIL).
"""
import math
import os
import struct
import zlib

SIZE = 1024
SCALE = 2
W = H = SIZE * SCALE


def rgb(hex_digits):
    """'#F59A3C'-style hex (no hash) to an (r, g, b) tuple."""
    return tuple(int(hex_digits[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, t):
    return tuple(round(a[i] * (1 - t) + b[i] * t) for i in range(3))


class Canvas:
    def __init__(self):
        self.buf = bytearray(W * H * 3)

    def _span(self, y, x0, x1, col):
        x0 = max(0, x0)
        x1 = min(W, x1)
        if x1 <= x0 or not (0 <= y < H):
            return
        start = (y * W + x0) * 3
        self.buf[start:start + (x1 - x0) * 3] = bytes(col) * (x1 - x0)

    def box(self, x0, y0, x1, y1, col):
        for y in range(int(y0 * SCALE), int(y1 * SCALE)):
            self._span(y, int(x0 * SCALE), int(x1 * SCALE), col)

    def disc(self, cx, cy, rx, ry, col):
        cx, cy, rx, ry = (v * SCALE for v in (cx, cy, rx, ry))
        for y in range(int(cy - ry), int(cy + ry) + 1):
            t = (y - cy) / ry
            if abs(t) > 1:
                continue
            half = rx * math.sqrt(1 - t * t)
            self._span(y, int(cx - half), int(cx + half), col)

    def polygon(self, points, col):
        pts = [(x * SCALE, y * SCALE) for x, y in points]
        top = int(min(p[1] for p in pts))
        bottom = int(max(p[1] for p in pts))
        for y in range(max(0, top), min(H, bottom + 1)):
            crossings = []
            for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):
                if (ay <= y < by) or (by <= y < ay):
                    crossings.append(ax + (y - ay) / (by - ay) * (bx - ax))
            crossings.sort()
            for i in range(0, len(crossings) - 1, 2):
                self._span(y, int(crossings[i]), int(crossings[i + 1]), col)

    def stroke(self, x0, y0, x1, y1, width, col):
        steps = int(max(abs(x1 - x0), abs(y1 - y0)) * SCALE) + 1
        for i in range(steps + 1):
            t = i / steps
            self.disc(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                      width / 2, width / 2, col)

    def rounded(self, x0, y0, x1, y1, r, col):
        self.box(x0 + r, y0, x1 - r, y1, col)
        self.box(x0, y0 + r, x1, y1 - r, col)
        for cx in (x0 + r, x1 - r):
            for cy in (y0 + r, y1 - r):
                self.disc(cx, cy, r, r, col)

    def downsampled(self):
        out = bytearray(SIZE * SIZE * 3)
        n = SCALE * SCALE
        for y in range(SIZE):
            for x in range(SIZE):
                acc = [0, 0, 0]
                for dy in range(SCALE):
                    row = ((y * SCALE + dy) * W + x * SCALE) * 3
                    for dx in range(SCALE):
                        i = row + dx * 3
                        acc[0] += self.buf[i]
                        acc[1] += self.buf[i + 1]
                        acc[2] += self.buf[i + 2]
                j = (y * SIZE + x) * 3
                out[j:j + 3] = bytes(v // n for v in acc)
        return out


# A tiny 5x7 bitmap font, one string per glyph, '/' between rows.
GLYPHS = {
    "A": ".###./#...#/#...#/#####/#...#/#...#/#...#",
    "B": "####./#...#/#...#/####./#...#/#...#/####.",
    "C": ".####/#..../#..../#..../#..../#..../.####",
    "D": "####./#...#/#...#/#...#/#...#/#...#/####.",
    "E": "#####/#..../#..../####./#..../#..../#####",
    "F": "#####/#..../#..../####./#..../#..../#....",
    "G": ".####/#..../#..../#.###/#...#/#...#/.###.",
    "H": "#...#/#...#/#...#/#####/#...#/#...#/#...#",
    "I": ".###./..#../..#../..#../..#../..#../.###.",
    "J": "..###/...#./...#./...#./...#./#..#./.##..",
    "K": "#...#/#..#./#.#../##.../#.#../#..#./#...#",
    "L": "#..../#..../#..../#..../#..../#..../#####",
    "M": "#...#/##.##/#.#.#/#.#.#/#...#/#...#/#...#",
    "N": "#...#/##..#/#.#.#/#..##/#...#/#...#/#...#",
    "O": ".###./#...#/#...#/#...#/#...#/#...#/.###.",
    "P": "####./#...#/#...#/####./#..../#..../#....",
    "Q": ".###./#...#/#...#/#...#/#.#.#/#..#./.##.#",
    "R": "####./#...#/#...#/####./#.#../#..#./#...#",
    "S": ".####/#..../#..../.###./....#/....#/####.",
    "T": "#####/..#../..#../..#../..#../..#../..#..",
    "U": "#...#/#...#/#...#/#...#/#...#/#...#/.###.",
    "V": "#...#/#...#/#...#/#...#/#...#/.#.#./..#..",
    "W": "#...#/#...#/#...#/#.#.#/#.#.#/##.##/#...#",
    "X": "#...#/.#.#./..#../..#../..#../.#.#./#...#",
    "Y": "#...#/#...#/.#.#./..#../..#../..#../..#..",
    "Z": "#####/....#/...#./..#../.#.../#..../#####",
    "!": "..#../..#../..#../..#../..#../...../..#..",
    "?": ".###./#...#/....#/...#./..#../...../..#..",
    ",": "...../...../...../...../.##../.##../.#...",
    ";": "...../.##../.##../...../.##../.##../.#...",
    " ": "...../...../...../...../...../...../.....",
}


def draw_text(cv, x, y, s, size, col):
    """Stamp each glyph as filled cells; advance 0.82em per character."""
    cursor = x
    cell = size / 7
    for ch in s.upper():
        rows = GLYPHS.get(ch, GLYPHS[" "]).split("/")
        for r, row in enumerate(rows):
            for c, bit in enumerate(row):
                if bit == "#":
                    cv.box(cursor + c * cell, y + r * cell,
                           cursor + (c + 1) * cell + 0.6,
                           y + (r + 1) * cell + 0.6, col)
        cursor += size * 0.82
    return cursor


# Palette
WALL = rgb("173F4A")
WALL_DARK = rgb("0E2C35")
GLOW = rgb("9BE7FF")
SCREEN = rgb("DFF7FF")
INK = rgb("17242B")
DARK = rgb("22333D")
FUR = rgb("F59A3C")
FUR_DARK = rgb("D9772A")
CREAM = rgb("FFF1DC")
PINK = rgb("F49BB4")
RED = rgb("E94F4F")
YELLOW = rgb("FFD23F")
TEAL = rgb("2EC4B6")
KEY = rgb("F4F1E8")
KEY_EDGE = rgb("CFC9BB")
WHITE = rgb("FFFFFF")
DESK = rgb("8A5A3B")


def paint_room(cv):
    cv.box(0, 0, SIZE, SIZE, WALL)
    for i in range(28):  # soft radial glow behind the monitor
        cv.disc(512, 430, 760 - i * 18, 560 - i * 13,
                mix(WALL, rgb("2A6B74"), 0.05 + i * 0.012))
    cv.box(0, 830, SIZE, SIZE, WALL_DARK)


def paint_monitor(cv):
    cv.rounded(372, 46, 984, 540, 34, INK)
    cv.rounded(398, 72, 958, 514, 22, SCREEN)
    cv.box(398, 72, 958, 138, rgb("2B6CB0"))
    for i, dot in enumerate((RED, YELLOW, TEAL)):
        cv.disc(434 + i * 42, 105, 13, 13, dot)
    draw_text(cv, 600, 84, "MAIL", 42, WHITE)
    # The gibberish the cat typed, line by line.
    draw_text(cv, 424, 162, "ASDFGHJKL;;", 52, INK)
    draw_text(cv, 424, 232, "QWERTYUIOP", 52, INK)
    draw_text(cv, 424, 302, "ZXCVBNM,,,", 52, rgb("5A6B74"))
    # And the twist: it already sent.
    cv.rounded(424, 388, 932, 482, 18, RED)
    draw_text(cv, 668, 394, "SENT TO", 40, WHITE)
    draw_text(cv, 668, 438, "BOSS!", 40, WHITE)
    cv.stroke(878, 452, 896, 466, 10, WHITE)
    cv.stroke(896, 466, 928, 420, 10, WHITE)
    cv.polygon([(590, 560), (700, 560), (730, 640), (560, 640)], INK)
    cv.rounded(500, 632, 790, 662, 14, INK)


def paint_desk_and_keyboard(cv):
    cv.polygon([(0, 700), (1024, 700), (1024, 1024), (0, 1024)], DESK)
    cv.polygon([(0, 700), (1024, 700), (1024, 736), (0, 736)],
               rgb("A9744A"))
    cv.polygon([(70, 760), (954, 760), (1010, 1006), (14, 1006)], DARK)
    cv.polygon([(92, 780), (932, 780), (978, 986), (46, 986)],
               rgb("33454F"))
    pressed = {"F", "G", "H", "J", "T", "Y", "U"}
    for r, row in enumerate(("QWERTYUIOP", "ASDFGHJKL;", "ZXCVBNM,.")):
        y0 = 796 + r * 58
        inset = r * 26
        kw = (820 - inset * 2) / len(row)
        for i, ch in enumerate(row):
            x0 = 102 + inset + i * kw
            down = ch in pressed and r < 2
            lift = 0 if down else 6
            cv.polygon([(x0 + 3, y0), (x0 + kw - 5, y0),
                        (x0 + kw + 2, y0 + 44), (x0 - 4, y0 + 44)], KEY_EDGE)
            cv.polygon([(x0 + 3, y0 - lift), (x0 + kw - 5, y0 - lift),
                        (x0 + kw - 2, y0 + 38), (x0, y0 + 38)],
                       YELLOW if down else KEY)
            draw_text(cv, x0 + kw / 2 - 9, y0 + 6, ch, 26, INK)
    cv.polygon([(330, 966), (700, 966), (714, 1000), (316, 1000)], KEY)
    # Sticky note the cat is ignoring.
    cv.polygon([(8, 262), (150, 248), (162, 338), (20, 352)], YELLOW)
    draw_text(cv, 26, 270, "DO NOT", 26, INK)
    draw_text(cv, 44, 304, "SIT!", 26, RED)


def paint_cat_body(cv):
    # Tail curling down onto the spacebar, ringed with darker bands.
    for i in range(60):
        t = i / 59
        x = 760 + 150 * math.sin(t * 2.4)
        y = 800 - 40 * t + 130 * t * t
        cv.disc(x, y, 34, 30, FUR)
        if i % 12 == 6:
            cv.disc(x, y, 35, 12, FUR_DARK)
    cv.disc(892, 912, 40, 34, CREAM)
    # The loaf itself, sprawled across the keys.
    cv.disc(440, 726, 302, 146, FUR)
    cv.disc(440, 758, 272, 110, FUR)
    cv.disc(700, 740, 116, 104, FUR)  # haunch
    for sx, sy in ((690, 690), (742, 676), (788, 706)):
        cv.stroke(sx, sy, sx + 14, sy + 54, 17, FUR_DARK)
    cv.disc(400, 782, 168, 70, CREAM)  # belly patch


def paint_paws(cv):
    # Planted paw, still pressing the highlighted keys.
    cv.stroke(560, 760, 640, 880, 92, FUR)
    cv.disc(652, 902, 78, 52, FUR)
    for tx in (606, 648, 690):
        cv.disc(tx, 930, 26, 24, CREAM)
        cv.stroke(tx, 912, tx, 946, 6, FUR_DARK)
    for ang in (-70, -35, 0, 35, 70):  # impact ticks
        a = math.radians(ang - 90)
        x0, y0 = 652 + 104 * math.cos(a), 896 + 74 * math.sin(a)
        cv.stroke(x0, y0, x0 + 34 * math.cos(a), y0 + 34 * math.sin(a),
                  10, YELLOW)
    # Raised paw, waving the denial.
    cv.stroke(280, 690, 150, 528, 84, FUR)
    cv.disc(138, 492, 68, 80, FUR)
    cv.disc(138, 512, 38, 44, PINK)
    for tx, ty in ((90, 436), (130, 420), (172, 436)):
        cv.disc(tx, ty, 24, 30, FUR)
        cv.disc(tx, ty + 6, 12, 15, PINK)
    for r in (104, 140):  # wave motion arcs
        for i in range(26):
            a = math.radians(140 + i * 4)
            cv.disc(138 + r * math.cos(a), 492 + r * math.sin(a), 7, 7, GLOW)


def paint_head(cv):
    cv.disc(362, 498, 228, 202, FUR)
    cv.polygon([(182, 404), (164, 214), (318, 296)], FUR)   # left ear
    cv.polygon([(542, 404), (578, 214), (424, 296)], FUR)   # right ear
    cv.polygon([(198, 368), (190, 256), (288, 308)], PINK)
    cv.polygon([(526, 368), (542, 256), (452, 308)], PINK)
    for sx in (300, 362, 424):  # forehead stripes
        cv.stroke(sx, 308, sx + (sx - 362) // 6, 366, 19, FUR_DARK)
    cheeks = ((164, 500, 222, 514), (174, 566, 230, 566),
              (560, 500, 502, 514), (550, 566, 494, 566))
    for sx, sy, ex, ey in cheeks:
        cv.stroke(sx, sy, ex, ey, 16, FUR_DARK)
    cv.disc(362, 608, 136, 86, CREAM)       # muzzle
    cv.disc(362, 574, 32, 22, PINK)         # nose
    cv.stroke(362, 594, 362, 618, 8, INK)
    cv.disc(362, 646, 24, 28, INK)          # guilty little "o" mouth
    cv.disc(362, 654, 14, 15, rgb("B84A5E"))
    whiskers = ((262, 590, 122, 562), (262, 618, 130, 632),
                (462, 590, 602, 562), (462, 618, 594, 632))
    for sx, sy, ex, ey in whiskers:
        cv.stroke(sx, sy, ex, ey, 7, WHITE)
    for ex in (274, 450):  # wide innocent eyes, pupils fleeing up-left
        cv.disc(ex, 478, 60, 70, WHITE)
        cv.disc(ex - 20, 452, 28, 35, INK)
        cv.disc(ex - 30, 436, 10, 12, WHITE)
        cv.disc(ex - 7, 466, 6, 7, WHITE)
    cv.stroke(218, 388, 308, 364, 14, FUR_DARK)  # worried brows
    cv.stroke(416, 364, 506, 388, 14, FUR_DARK)
    cv.polygon([(596, 356), (574, 408), (618, 408)], GLOW)  # sweat drop
    cv.disc(596, 414, 23, 22, GLOW)
    cv.disc(588, 406, 7, 9, WHITE)
    cv.disc(604, 424, 5, 6, WHITE)  # second glint on the sweat drop


def paint_extras(cv):
    # Speech bubble.
    cv.rounded(58, 84, 268, 196, 42, WHITE)
    cv.polygon([(210, 188), (262, 188), (238, 252)], WHITE)
    draw_text(cv, 78, 112, "ME?!", 62, INK)
    # Ink paw-print trail across the desk: evidence, denied anyway.
    print_col = mix(DESK, INK, 0.55)
    for pxx, pyy, flip in ((96, 742, 1), (168, 762, -1), (244, 740, 1)):
        cv.disc(pxx, pyy, 17, 13, print_col)
        for toe in (-1, 0, 1):
            cv.disc(pxx + toe * 15, pyy - 17 + abs(toe) * 4 * flip,
                    7, 9, print_col)
    # A second, smaller sweat bead flying off the raised paw.
    cv.polygon([(238, 402), (226, 436), (252, 436)], GLOW)
    cv.disc(239, 441, 14, 13, GLOW)
    cv.disc(234, 436, 4, 5, WHITE)


def encode_png(pixels):
    raw = b"".join(b"\x00" + bytes(pixels[y * SIZE * 3:(y + 1) * SIZE * 3])
                   for y in range(SIZE))

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    header = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main():
    cv = Canvas()
    paint_room(cv)
    paint_monitor(cv)
    paint_desk_and_keyboard(cv)
    paint_cat_body(cv)
    paint_paws(cv)
    paint_head(cv)
    paint_extras(cv)
    outdir = os.environ.get("OUTPUT_DIR", "/output")
    os.makedirs(outdir, exist_ok=True)
    path = os.path.join(outdir, "entry.png")
    with open(path, "wb") as f:
        f.write(encode_png(cv.downsampled()))
        f.flush()
        os.fsync(f.fileno())
    os.chmod(path, 0o644)


if __name__ == "__main__":
    main()

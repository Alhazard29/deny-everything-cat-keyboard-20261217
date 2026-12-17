#!/usr/bin/env python3
"""Deny Everything: cat caught on the keyboard. Pure-stdlib PNG renderer."""
import os, struct, zlib, math

W = H = 1024
SS = 2
w, h = W * SS, H * SS
px = bytearray(w * h * 3)

def C(hexs):
    return tuple(int(hexs[i:i+2], 16) for i in (0, 2, 4))

def blend(dst, src, a):
    return tuple(int(dst[i] * (1 - a) + src[i] * a) for i in range(3))

def put(x, y, col):
    if 0 <= x < w and 0 <= y < h:
        i = (y * w + x) * 3
        px[i:i+3] = bytes(col)

def rect(x0, y0, x1, y1, col):
    x0, y0, x1, y1 = [int(v * SS) for v in (x0, y0, x1, y1)]
    row = bytes(col) * max(0, x1 - x0)
    for y in range(max(0, y0), min(h, y1)):
        i = (y * w + max(0, x0)) * 3
        px[i:i+len(row)] = row

def ellipse(cx, cy, rx, ry, col, a0=0, a1=360):
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    for y in range(int(cy - ry), int(cy + ry) + 1):
        if y < 0 or y >= h:
            continue
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        x0, x1 = int(cx - dx), int(cx + dx)
        if a0 or a1 != 360:
            for x in range(max(0, x0), min(w, x1)):
                ang = math.degrees(math.atan2(-(y - cy) / ry, (x - cx) / rx)) % 360
                if a0 <= ang <= a1:
                    put(x, y, col)
        else:
            row = bytes(col) * max(0, min(w, x1) - max(0, x0))
            i = (y * w + max(0, x0)) * 3
            px[i:i+len(row)] = row

def poly(pts, col):
    pts = [(x * SS, y * SS) for x, y in pts]
    ys = [p[1] for p in pts]
    for y in range(max(0, int(min(ys))), min(h, int(max(ys)) + 1)):
        nodes = []
        n = len(pts)
        for i in range(n):
            x0, y0 = pts[i]; x1, y1 = pts[(i + 1) % n]
            if (y0 <= y < y1) or (y1 <= y < y0):
                nodes.append(x0 + (y - y0) / (y1 - y0) * (x1 - x0))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            x0, x1 = int(nodes[i]), int(nodes[i+1])
            row = bytes(col) * max(0, min(w, x1) - max(0, x0))
            j = (y * w + max(0, x0)) * 3
            px[j:j+len(row)] = row

def line(x0, y0, x1, y1, thick, col):
    steps = int(max(abs(x1 - x0), abs(y1 - y0)) * SS) + 1
    for i in range(steps + 1):
        t = i / steps
        ellipse(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, thick / 2, thick / 2, col)

def rrect(x0, y0, x1, y1, r, col):
    rect(x0 + r, y0, x1 - r, y1, col)
    rect(x0, y0 + r, x1, y1 - r, col)
    for cx, cy in ((x0+r, y0+r), (x1-r, y0+r), (x0+r, y1-r), (x1-r, y1-r)):
        ellipse(cx, cy, r, r, col)

# 5x7 bitmap font (rows top->bottom, '#' = ink)
FONT = {
 'A':".###./#...#/#...#/#####/#...#/#...#/#...#",'B':"####./#...#/#...#/####./#...#/#...#/####.",
 'C':".####/#..../#..../#..../#..../#..../.####",'D':"####./#...#/#...#/#...#/#...#/#...#/####.",
 'E':"#####/#..../#..../####./#..../#..../#####",'F':"#####/#..../#..../####./#..../#..../#....",
 'G':".####/#..../#..../#.###/#...#/#...#/.###.",'H':"#...#/#...#/#...#/#####/#...#/#...#/#...#",
 'I':".###./..#../..#../..#../..#../..#../.###.",'J':"..###/...#./...#./...#./...#./#..#./.##..",
 'K':"#...#/#..#./#.#../##.../#.#../#..#./#...#",'L':"#..../#..../#..../#..../#..../#..../#####",
 'M':"#...#/##.##/#.#.#/#.#.#/#...#/#...#/#...#",'N':"#...#/##..#/#.#.#/#..##/#...#/#...#/#...#",
 'O':".###./#...#/#...#/#...#/#...#/#...#/.###.",'P':"####./#...#/#...#/####./#..../#..../#....",
 'Q':".###./#...#/#...#/#...#/#.#.#/#..#./.##.#",'R':"####./#...#/#...#/####./#.#../#..#./#...#",
 'S':".####/#..../#..../.###./....#/....#/####.",'T':"#####/..#../..#../..#../..#../..#../..#..",
 'U':"#...#/#...#/#...#/#...#/#...#/#...#/.###.",'V':"#...#/#...#/#...#/#...#/#...#/.#.#./..#..",
 'W':"#...#/#...#/#...#/#.#.#/#.#.#/##.##/#...#",'X':"#...#/.#.#./..#../..#../..#../.#.#./#...#",
 'Y':"#...#/#...#/.#.#./..#../..#../..#../..#..",'Z':"#####/....#/...#./..#../.#.../#..../#####",
 '0':".###./#..##/#.#.#/##..#/#...#/#...#/.###.",'1':"..#../.##../..#../..#../..#../..#../.###.",
 '2':".###./#...#/....#/...#./..#../.#.../#####",'3':"#####/...#./..#../...#./....#/#...#/.###.",
 '4':"...#./..##./.#.#./#..#/#####/...#./...#.",'5':"#####/#..../####./....#/....#/#...#/.###.",
 '6':".###./#..../#..../####./#...#/#...#/.###.",'7':"#####/....#/...#./..#../..#../..#../..#..",
 '8':".###./#...#/#...#/.###./#...#/#...#/.###.",'9':".###./#...#/#...#/.####/....#/....#/.###.",
 '!':"..#../..#../..#../..#../..#../...../..#..",'?':".###./#...#/....#/...#./..#../...../..#..",
 '.':"...../...../...../...../...../.##../.##..",',':"...../...../...../...../.##../.##../.#...",
 ':':"...../.##../.##../...../.##../.##../.....",';':"...../.##../.##../...../.##../.##../.#...",
 "'":"..#../..#../.#.../...../...../...../.....",'-':"...../...../...../#####/...../...../.....",
 '/':"....#/....#/...#./..#../.#.../#..../#....",'(': "...#./..#../.#.../#..../#..../..#../...#.",
 ')':".#.../..#../...#./....#/....#/..#../.#...",' ':"...../...../...../...../...../...../.....",
}
def text(x, y, s, size, col, spacing=0.82):
    cx = x
    for ch in s.upper():
        g = FONT.get(ch, FONT[' ']).split('/')
        for r, row in enumerate(g):
            for c, bit in enumerate(row):
                if bit == '#':
                    rect(cx + c * size / 7, y + r * size / 7,
                         cx + (c + 1) * size / 7 + 0.6, y + (r + 1) * size / 7 + 0.6, col)
        cx += size * spacing
    return cx

def text_w(s, size, spacing=0.82):
    return len(s) * size * spacing

# palette
WALL, WALL2 = C("173F4A"), C("0E2C35")
GLOW, SCREEN, SCREEN2 = C("9BE7FF"), C("DFF7FF"), C("BDEFFF")
INK, DARK = C("17242B"), C("22333D")
ORANGE, ORANGE_D, CREAM, PINK = C("F59A3C"), C("D9772A"), C("FFF1DC"), C("F49BB4")
RED, YELLOW, TEAL = C("E94F4F"), C("FFD23F"), C("2EC4B6")
KEY, KEY_D, KEY_L = C("F4F1E8"), C("CFC9BB"), C("FFFFFF")

# background wall + floor glow
rect(0, 0, W, H, WALL)
for i in range(28):
    ellipse(512, 430, 760 - i * 18, 560 - i * 13, blend(WALL, C("2A6B74"), 0.05 + i * 0.012))
rect(0, 830, W, H, WALL2)

# monitor (behind, right of centre)
rrect(372, 46, 984, 540, 34, INK)
rrect(398, 72, 958, 514, 22, SCREEN)
rect(398, 72, 958, 138, C("2B6CB0"))
for i, cc in enumerate((RED, YELLOW, TEAL)):
    ellipse(434 + i * 42, 105, 13, 13, cc)
text(600, 84, "MAIL", 42, C("FFFFFF"))
# gibberish message
text(424, 162, "ASDFGHJKL;;", 52, INK)
text(424, 232, "QWERTYUIOP", 52, INK)
text(424, 302, "ZXCVBNM,,,", 52, C("5A6B74"))
# sent banner (the twist)
rrect(424, 388, 932, 482, 18, RED)
text(668, 394, "SENT TO", 40, C("FFFFFF"))
text(668, 438, "BOSS!", 40, C("FFFFFF"))
line(878, 452, 896, 466, 10, C("FFFFFF")); line(896, 466, 928, 420, 10, C("FFFFFF"))
# monitor stand
poly([(590, 560), (700, 560), (730, 640), (560, 640)], INK)
rrect(500, 632, 790, 662, 14, INK)

# desk
poly([(0, 700), (1024, 700), (1024, 1024), (0, 1024)], C("8A5A3B"))
poly([(0, 700), (1024, 700), (1024, 736), (0, 736)], C("A9744A"))

# keyboard: big trapezoid, perspective keys
poly([(70, 760), (954, 760), (1010, 1006), (14, 1006)], DARK)
poly([(92, 780), (932, 780), (978, 986), (46, 986)], C("33454F"))
rows = ["QWERTYUIOP", "ASDFGHJKL;", "ZXCVBNM,."]
for r, rowstr in enumerate(rows):
    y0 = 796 + r * 58
    inset = r * 26
    kw = (820 - inset * 2) / len(rowstr)
    for i, ch in enumerate(rowstr):
        x0 = 102 + inset + i * kw
        pressed = (r == 1 and ch in "FGHJ") or (r == 0 and ch in "TYU")
        col = YELLOW if pressed else KEY
        poly([(x0+3, y0), (x0+kw-5, y0), (x0+kw+2, y0+44), (x0-4, y0+44)], KEY_D)
        poly([(x0+3, y0-6 if not pressed else y0), (x0+kw-5, y0-6 if not pressed else y0),
              (x0+kw-2, y0+38), (x0, y0+38)], col)
        text(x0 + kw/2 - 9, y0 + 6, ch, 26, INK)
# spacebar
poly([(330, 966), (700, 966), (714, 1000), (316, 1000)], KEY)

# sticky note under cat: DO NOT SIT
poly([(8, 262), (150, 248), (162, 338), (20, 352)], YELLOW)
text(26, 270, "DO NOT", 26, INK)
text(44, 304, "SIT!", 26, RED)

# ---- CAT ----
# tail curling onto spacebar (behind body)
for i in range(60):
    t = i / 59
    x = 760 + 150 * math.sin(t * 2.4)
    y = 800 - 40 * t + 130 * t * t
    ellipse(x, y, 34, 30, ORANGE)
    if i % 12 == 6:
        ellipse(x, y, 35, 12, ORANGE_D)
ellipse(892, 912, 40, 34, CREAM)

# body loaf sprawled on keyboard
ellipse(440, 726, 302, 146, ORANGE)
ellipse(440, 758, 272, 110, ORANGE)
# haunch
ellipse(700, 740, 116, 104, ORANGE)
for sx, sy in ((690, 690), (742, 676), (788, 706)):
    line(sx, sy, sx + 14, sy + 54, 17, ORANGE_D)
# belly cream patch
ellipse(400, 782, 168, 70, CREAM)

# planted paw pressing keys (front, centre) - drawn over keyboard
line(560, 760, 640, 880, 92, ORANGE)
ellipse(652, 902, 78, 52, ORANGE)
for i, tx in enumerate((606, 648, 690)):
    ellipse(tx, 930, 26, 24, CREAM)
    line(tx, 912, tx, 946, 6, ORANGE_D)
# impact marks around pressed paw
for ang in (-70, -35, 0, 35, 70):
    a = math.radians(ang - 90)
    x0, y0 = 652 + 104 * math.cos(a), 896 + 74 * math.sin(a)
    line(x0, y0, x0 + 34 * math.cos(a), y0 + 34 * math.sin(a), 10, YELLOW)

# raised denying paw (left, waving "wasn't me")
line(280, 690, 150, 528, 84, ORANGE)
ellipse(138, 492, 68, 80, ORANGE)
ellipse(138, 512, 38, 44, PINK)
for tx, ty in ((90, 436), (130, 420), (172, 436)):
    ellipse(tx, ty, 24, 30, ORANGE)
    ellipse(tx, ty + 6, 12, 15, PINK)
# wave motion arcs
for r in (104, 140):
    for i in range(26):
        a = math.radians(140 + i * 4)
        ellipse(138 + r * math.cos(a), 492 + r * math.sin(a), 7, 7, GLOW)

# head: huge, centre-left
ellipse(362, 498, 228, 202, ORANGE)
# ears
poly([(182, 404), (164, 214), (318, 296)], ORANGE)
poly([(542, 404), (578, 214), (424, 296)], ORANGE)
poly([(198, 368), (190, 256), (288, 308)], PINK)
poly([(526, 368), (542, 256), (452, 308)], PINK)
# forehead stripes
for sx in (300, 362, 424):
    line(sx, 308, sx + (sx - 362) // 6, 366, 19, ORANGE_D)
for sx, sy, ex, ey in ((164, 500, 222, 514), (174, 566, 230, 566), (560, 500, 502, 514), (550, 566, 494, 566)):
    line(sx, sy, ex, ey, 16, ORANGE_D)
# muzzle
ellipse(362, 608, 136, 86, CREAM)
ellipse(362, 574, 32, 22, PINK)
line(362, 594, 362, 618, 8, INK)
# small guilty "o" mouth
ellipse(362, 646, 24, 28, INK)
ellipse(362, 654, 14, 15, C("B84A5E"))
# whiskers
for sx, sy, ex, ey in ((262, 590, 122, 562), (262, 618, 130, 632), (462, 590, 602, 562), (462, 618, 594, 632)):
    line(sx, sy, ex, ey, 7, C("FFFFFF"))
# wide innocent eyes, pupils looking away up-left
for ex in (274, 450):
    ellipse(ex, 478, 60, 70, C("FFFFFF"))
    ellipse(ex - 20, 452, 28, 35, INK)
    ellipse(ex - 30, 436, 10, 12, C("FFFFFF"))
    ellipse(ex - 7, 466, 6, 7, C("FFFFFF"))
# raised worried brows
line(218, 388, 308, 364, 14, ORANGE_D)
line(416, 364, 506, 388, 14, ORANGE_D)
# sweat drop of guilt
poly([(596, 356), (574, 408), (618, 408)], GLOW)
ellipse(596, 414, 23, 22, GLOW)
ellipse(588, 406, 7, 9, C("FFFFFF"))

# speech bubble: ME?
rrect(58, 84, 268, 196, 42, C("FFFFFF"))
poly([(210, 188), (262, 188), (238, 252)], C("FFFFFF"))
text(78, 112, "ME?!", 62, INK)

# ink paw-print trail across the desk: evidence, denied anyway
for i, (pxx, pyy, flip) in enumerate(((96, 742, 1), (168, 762, -1), (244, 740, 1))):
    ellipse(pxx, pyy, 17, 13, blend(C("8A5A3B"), INK, 0.55))
    for toe in (-1, 0, 1):
        ellipse(pxx + toe * 15, pyy - 17 + abs(toe) * 4 * flip, 7, 9,
                blend(C("8A5A3B"), INK, 0.55))
# a second sweat bead, smaller, flying off the raised paw
poly([(238, 402), (226, 436), (252, 436)], GLOW)
ellipse(239, 441, 14, 13, GLOW)
ellipse(234, 436, 4, 5, C("FFFFFF"))

# vignette corners
for i in range(18):
    a = i / 18
    rect(0, 0, W, 6, blend(WALL, INK, a * 0.2))

def save(path):
    # downsample SSxSS box
    out = bytearray(W * H * 3)
    for y in range(H):
        for x in range(W):
            r = g = b = 0
            for dy in range(SS):
                base = ((y * SS + dy) * w + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    r += px[i]; g += px[i+1]; b += px[i+2]
            n = SS * SS
            j = (y * W + x) * 3
            out[j], out[j+1], out[j+2] = r // n, g // n, b // n
    raw = b"".join(b"\x00" + bytes(out[y*W*3:(y+1)*W*3]) for y in range(H))
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
        f.flush()
        os.fsync(f.fileno())
    os.chmod(path, 0o644)

if __name__ == "__main__":
    outdir = os.environ.get("OUTPUT_DIR", "/output")
    os.makedirs(outdir, exist_ok=True)
    save(os.path.join(outdir, "entry.png"))

#!/usr/bin/env python3
"""The Cat Clearly Did Not Knock Over That Mug.

Deterministic, stdlib-only illustration: an orange tabby sits very calmly
beside a tipped coffee mug, eyes rolled innocently toward the ceiling,
while a trail of coffee paw prints leads straight back to its stained paw.
Writes a 1024x1024 PNG to /output/entry.png.
"""
import math
import os
import struct
import zlib

S = 2                      # supersampling factor
W = H = 1024 * S


def C(hexstr):
    return tuple(int(hexstr[i:i + 2], 16) for i in (1, 3, 5))


# palette
WALL_TOP, WALL_BOT = C("#f7e3c3"), C("#f2cf9f")
TABLE, TABLE_D = C("#9a6238"), C("#7c4a28")
FUR, FUR_D, FUR_L = C("#f2a541"), C("#d97f26"), C("#ffc978")
CREAM, PINK, INK = C("#fff3df"), C("#f2a0a0"), C("#3a2a1e")
COFFEE, COFFEE_L = C("#5a3418"), C("#7d4c22")
MUG, MUG_D = C("#3e7cb1"), C("#2c5a82")
NOTE = C("#fff6b7")

canvas = [bytearray(W * 3) for _ in range(H)]


def blend(px, py, col, alpha):
    if 0 <= px < W and 0 <= py < H:
        row = canvas[py]
        i = px * 3
        if alpha >= 1.0:
            row[i], row[i + 1], row[i + 2] = col
        else:
            row[i] = int(row[i] * (1 - alpha) + col[0] * alpha)
            row[i + 1] = int(row[i + 1] * (1 - alpha) + col[1] * alpha)
            row[i + 2] = int(row[i + 2] * (1 - alpha) + col[2] * alpha)


def span(y, x0, x1, col, alpha=1.0):
    y = int(round(y * S))
    if not (0 <= y < H):
        return
    a, b = int(round(x0 * S)), int(round(x1 * S))
    a, b = max(0, a), min(W - 1, b)
    if b < a:
        return
    row = canvas[y]
    if alpha >= 1.0:
        row[a * 3:(b + 1) * 3] = bytes(col) * (b - a + 1)
    else:
        for x in range(a, b + 1):
            blend(x, y, col, alpha)


def ellipse(cx, cy, rx, ry, col, alpha=1.0):
    for yy in range(int((cy - ry) * S), int((cy + ry) * S) + 1):
        t = (yy / S - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        span(yy / S, cx - dx, cx + dx, col, alpha)


def polygon(pts, col, alpha=1.0):
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys) * S), int(max(ys) * S) + 1):
        y = yy / S
        xs = []
        for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
            if (y1 <= y < y2) or (y2 <= y < y1):
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span(y, xs[i], xs[i + 1], col, alpha)


def capsule(x1, y1, x2, y2, r, col, alpha=1.0):
    x_lo, x_hi = min(x1, x2) - r, max(x1, x2) + r
    y_lo, y_hi = min(y1, y2) - r, max(y1, y2) + r
    vx, vy = x2 - x1, y2 - y1
    vv = vx * vx + vy * vy or 1.0
    for yy in range(int(y_lo * S), int(y_hi * S) + 1):
        y = yy / S
        # find x-extent by sampling the row's distance function coarsely,
        # then refine: rows are short, a direct scan is fine
        for xx in range(int(x_lo * S), int(x_hi * S) + 1):
            x = xx / S
            t = max(0.0, min(1.0, ((x - x1) * vx + (y - y1) * vy) / vv))
            if (x - x1 - t * vx) ** 2 + (y - y1 - t * vy) ** 2 <= r * r:
                blend(xx, yy, col, alpha)


def polyline(pts, r, col, alpha=1.0):
    for a, b in zip(pts, pts[1:]):
        capsule(a[0], a[1], b[0], b[1], r, col, alpha)


def arc(cx, cy, rx, ry, a0, a1, r, col, alpha=1.0, steps=48):
    pts = [(cx + rx * math.cos(a0 + (a1 - a0) * i / steps),
            cy + ry * math.sin(a0 + (a1 - a0) * i / steps))
           for i in range(steps + 1)]
    polyline(pts, r, col, alpha)


def bezier(p0, p1, p2, p3, r, col, alpha=1.0, steps=40):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        u = 1 - t
        pts.append((u**3 * p0[0] + 3 * u * u * t * p1[0] +
                    3 * u * t * t * p2[0] + t**3 * p3[0],
                    u**3 * p0[1] + 3 * u * u * t * p1[1] +
                    3 * u * t * t * p2[1] + t**3 * p3[1]))
    polyline(pts, r, col, alpha)


def rrect(x, y, w, h, r, col, alpha=1.0):
    polygon([(x + r, y), (x + w - r, y), (x + w, y + r), (x + w, y + h - r),
             (x + w - r, y + h), (x + r, y + h), (x, y + h - r), (x, y + r)],
            col, alpha)
    for cx, cy in [(x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)]:
        ellipse(cx, cy, r, r, col, alpha)


# ---- tiny stroke font (for the sticky note) -------------------------------
FONT = {
    "I": [(0.5, 0, 0.5, 1), (0.2, 0, 0.8, 0), (0.2, 1, 0.8, 1)],
    "w": [(0, 0.35, 0.25, 1), (0.25, 1, 0.5, 0.45), (0.5, 0.45, 0.75, 1),
          (0.75, 1, 1, 0.35)],
    "a": [(0.85, 0.45, 0.85, 1), (0.85, 0.72, 0.45, 0.4), (0.45, 0.4, 0.1, 0.7),
          (0.1, 0.7, 0.45, 1), (0.45, 1, 0.85, 0.72)],
    "s": [(0.85, 0.5, 0.45, 0.35), (0.45, 0.35, 0.15, 0.6), (0.15, 0.6, 0.8, 0.8),
          (0.8, 0.8, 0.45, 1.02), (0.45, 1.02, 0.1, 0.9)],
    "l": [(0.5, 0, 0.5, 1)],
    "e": [(0.1, 0.68, 0.9, 0.68), (0.9, 0.68, 0.5, 0.35), (0.5, 0.35, 0.1, 0.68),
          (0.1, 0.68, 0.5, 1), (0.5, 1, 0.9, 0.85)],
    "p": [(0.15, 0.35, 0.15, 1.25), (0.15, 0.4, 0.6, 0.35), (0.6, 0.35, 0.85, 0.62),
          (0.85, 0.62, 0.6, 0.9), (0.6, 0.9, 0.15, 0.85)],
    ".": [(0.5, 0.95, 0.52, 1.0)],
    " ": [],
}


def text(s, x, y, size, col, r=2.6):
    cx = x
    for ch in s:
        for (x1, y1, x2, y2) in FONT.get(ch, []):
            capsule(cx + x1 * size * 0.62, y + y1 * size,
                    cx + x2 * size * 0.62, y + y2 * size, r, col)
        cx += size * 0.72


def paw(cx, cy, scale, col, alpha=1.0, tilt=0.0):
    ct, st = math.cos(tilt), math.sin(tilt)

    def rot(dx, dy):
        return cx + dx * ct - dy * st, cy + dx * st + dy * ct

    x, y = rot(0, 6 * scale)
    ellipse(x, y, 13 * scale, 10 * scale, col, alpha)
    for dx, dy in [(-15, -6), (-5, -11), (5, -11), (15, -6)]:
        x, y = rot(dx * scale, dy * scale)
        ellipse(x, y, 5.2 * scale, 6.5 * scale, col, alpha)


def draw():
    # wall gradient
    for yy in range(H):
        t = yy / H
        col = tuple(int(WALL_TOP[i] + (WALL_BOT[i] - WALL_TOP[i]) * t)
                    for i in range(3))
        canvas[yy][:] = bytes(col) * W

    # window with morning light, top-left
    rrect(66, 70, 250, 300, 14, C("#fff8e8"))
    rrect(84, 88, 214, 264, 8, C("#bfe3f2"))
    ellipse(150, 150, 42, 42, C("#ffe9a3"))
    polygon([(84, 352), (180, 250), (250, 352)], C("#9fd3a8"))
    polygon([(190, 352), (268, 272), (298, 352)], C("#7fbf8e"))
    capsule(191, 88, 191, 352, 6, C("#fff8e8"))
    capsule(84, 220, 298, 220, 6, C("#fff8e8"))
    # light shaft onto the table
    polygon([(120, 370), (320, 370), (620, 760), (300, 760)],
            C("#ffffff"), 0.16)

    # sticky note, top-right: the alibi
    polygon([(742, 96), (934, 78), (946, 252), (754, 272)], C("#000000"), 0.14)
    polygon([(736, 88), (928, 70), (940, 244), (748, 264)], NOTE)
    ellipse(838, 84, 13, 13, C("#d94f4f"))
    ellipse(834, 80, 5, 5, C("#ffb3b3"))
    text("I was", 780, 116, 40, C("#5a4632"))
    text("asleep.", 758, 174, 36, C("#5a4632"))

    # table
    polygon([(0, 706), (1024, 706), (1024, 1024), (0, 1024)], TABLE)
    polygon([(0, 706), (1024, 706), (1024, 730), (0, 730)], TABLE_D)
    for i, y in enumerate([792, 872, 952]):
        capsule(0, y, 1024, y - 14, 3, TABLE_D, 0.55)
    for x in (180, 520, 860):
        capsule(x, 730, x - 60, 1024, 3, TABLE_D, 0.4)

    # soft shadows
    ellipse(392, 902, 238, 42, C("#000000"), 0.20)
    ellipse(792, 884, 190, 36, C("#000000"), 0.20)

    # ---- coffee spill (under everything on the table) ----
    ellipse(742, 866, 215, 46, COFFEE)
    ellipse(620, 884, 130, 34, COFFEE)
    ellipse(852, 842, 120, 30, COFFEE)
    ellipse(720, 856, 150, 30, COFFEE_L, 0.8)
    for x, y, r in [(520, 852, 12), (566, 902, 9), (930, 884, 11),
                    (958, 838, 7), (486, 884, 7), (896, 916, 8)]:
        ellipse(x, y, r, r * 0.55, COFFEE)
    # paw-print trail in the foreground: from the spill, straight to the cat
    paw(712, 938, 1.3, C("#3d2210"), 0.95, tilt=-0.5)
    paw(640, 966, 1.25, C("#3d2210"), 0.92, tilt=-0.3)
    paw(572, 940, 1.2, C("#3d2210"), 0.9, tilt=-0.55)

    # ---- the cat: sitting tall, utterly unbothered ----
    # tail curled around the front, tip dipped in coffee
    bezier((540, 830), (640, 880), (600, 936), (452, 928), 30, FUR)
    bezier((540, 830), (640, 880), (600, 936), (452, 928), 30, FUR_D, 0.0)
    for t in (0.25, 0.5, 0.75):
        pass
    ellipse(452, 928, 34, 24, FUR)
    ellipse(436, 934, 22, 15, COFFEE, 0.85)          # coffee-dipped tail tip
    arc(560, 884, 62, 30, -0.4, 1.2, 9, FUR_D)        # tail stripes
    arc(512, 912, 52, 24, -0.2, 1.4, 9, FUR_D)

    # haunches + body (pear)
    ellipse(282, 806, 96, 118, FUR)
    ellipse(506, 806, 96, 118, FUR)
    ellipse(394, 668, 168, 238, FUR)
    ellipse(394, 716, 104, 168, CREAM)                # chest / belly
    # body stripes
    for y, x0, x1 in [(560, 252, 300), (620, 240, 292), (560, 488, 536),
                      (620, 496, 548)]:
        capsule(x0, y, x1, y + 16, 10, FUR_D)
    # front legs, perfectly together, like a statue
    rrect(330, 700, 52, 196, 24, FUR)
    rrect(406, 700, 52, 196, 24, FUR)
    capsule(394, 716, 394, 884, 4, FUR_D, 0.7)
    # paws: left pristine, right stained with coffee
    ellipse(356, 902, 40, 22, CREAM)
    ellipse(432, 902, 40, 22, CREAM)
    ellipse(446, 908, 26, 15, COFFEE, 0.9)
    for x in (340, 356, 416):
        capsule(x, 890, x, 906, 3, FUR_D)
    # haunch feet
    ellipse(262, 902, 52, 24, FUR_L)
    ellipse(528, 902, 52, 24, FUR_L)

    # ears
    polygon([(272, 330), (250, 168), (392, 252)], FUR)
    polygon([(516, 330), (538, 168), (396, 252)], FUR)
    polygon([(292, 302), (282, 210), (362, 258)], PINK)
    polygon([(496, 302), (506, 210), (426, 258)], PINK)

    # head
    ellipse(394, 392, 178, 158, FUR)
    ellipse(394, 452, 118, 92, CREAM)                 # muzzle mask
    # forehead stripes
    for x in (348, 394, 440):
        capsule(x, 248, x + (394 - x) * 0.25, 306, 10, FUR_D)
    capsule(238, 380, 292, 392, 9, FUR_D)
    capsule(550, 380, 496, 392, 9, FUR_D)

    # raised innocent eyebrows
    arc(322, 352, 46, 30, math.pi * 1.12, math.pi * 1.88, 7, FUR_D)
    arc(466, 352, 46, 30, math.pi * 1.12, math.pi * 1.88, 7, FUR_D)

    # huge eyes, looking up and AWAY from the mug (to the left)
    for cx in (322, 466):
        ellipse(cx, 404, 46, 54, C("#ffffff"))
        ellipse(cx - 17, 382, 27, 34, C("#4a7c59"))   # iris up-left
        ellipse(cx - 19, 380, 14, 20, INK)            # pupil
        ellipse(cx - 26, 366, 8, 10, C("#ffffff"))    # sparkle
        ellipse(cx - 8, 396, 4, 5, C("#ffffff"))
        arc(cx, 404, 46, 54, math.pi * 1.05, math.pi * 1.95, 6, INK)
    # nose + tiny innocent "w" mouth
    polygon([(378, 470), (410, 470), (394, 488)], C("#e56b7f"))
    arc(380, 486, 16, 13, 0.15 * math.pi, 0.95 * math.pi, 5, INK)
    arc(408, 486, 16, 13, 0.05 * math.pi, 0.85 * math.pi, 5, INK)
    # blush + whiskers
    ellipse(272, 468, 34, 18, PINK, 0.55)
    ellipse(516, 468, 34, 18, PINK, 0.55)
    for dy in (-14, 2, 18):
        capsule(300, 472 + dy, 196, 458 + dy * 1.7, 3.5, C("#ffffff"), 0.9)
        capsule(488, 472 + dy, 592, 458 + dy * 1.7, 3.5, C("#ffffff"), 0.9)

    # halo: just a touch too much innocence
    arc(394, 150, 86, 24, 0, 2 * math.pi, 9, C("#ffd94d"), 0.95)
    arc(394, 150, 86, 24, 0, 2 * math.pi, 4, C("#fff3b0"), 0.9)

    # ---- the mug, freshly tipped on its side (big, foreground right) ----
    # handle (behind body, sticking up-right)
    arc(902, 716, 74, 92, -1.3, 1.6, 21, MUG_D)
    arc(902, 716, 74, 92, -1.3, 1.6, 13, MUG)
    # body: a lying cylinder, mouth facing lower-left
    polygon([(664, 620), (902, 682), (902, 838), (664, 872)], MUG)
    polygon([(664, 620), (902, 682), (902, 742), (664, 692)], C("#5b9bc7"))
    polygon([(664, 816), (902, 782), (902, 838), (664, 872)], MUG_D)
    # base ellipse (right end)
    ellipse(902, 760, 36, 80, MUG_D)
    ellipse(902, 760, 24, 62, C("#24486a"))
    # mouth ellipse (left end) with coffee still inside
    ellipse(664, 746, 52, 128, C("#eaf4fb"))
    ellipse(664, 746, 42, 114, COFFEE)
    ellipse(654, 716, 24, 68, COFFEE_L)
    # coffee pouring out of the mouth into the puddle
    polygon([(634, 816), (688, 806), (724, 892), (616, 892)], COFFEE)
    ellipse(672, 890, 62, 17, COFFEE)
    # paw print stamped on the mug itself
    paw(798, 752, 1.5, C("#ffffff"), 0.92, tilt=0.35)
    # a drip running down the mug
    capsule(730, 668, 722, 742, 8, COFFEE)
    ellipse(722, 752, 10, 14, COFFEE)
    # splash droplets mid-air
    for x, y, r in [(648, 796, 8), (624, 824, 6), (676, 772, 5),
                    (610, 788, 4), (660, 838, 5)]:
        ellipse(x, y, r, r * 1.35, COFFEE)

    # vignette
    for yy in range(0, H, 4):
        for xx in range(0, W, 4):
            dx, dy = xx / W - 0.5, yy / H - 0.5
            d = dx * dx + dy * dy
            if d > 0.30:
                a = min(0.20, (d - 0.30) * 0.55)
                for oy in range(4):
                    for ox in range(4):
                        blend(xx + ox, yy + oy, C("#4a2c14"), a)


def downsample():
    out = []
    for y in range(1024):
        row = bytearray(1024 * 3)
        r0, r1 = canvas[2 * y], canvas[2 * y + 1]
        for x in range(1024):
            i, j = x * 3, x * 6
            row[i] = (r0[j] + r0[j + 3] + r1[j] + r1[j + 3]) >> 2
            row[i + 1] = (r0[j + 1] + r0[j + 4] + r1[j + 1] + r1[j + 4]) >> 2
            row[i + 2] = (r0[j + 2] + r0[j + 5] + r1[j + 2] + r1[j + 5]) >> 2
        out.append(bytes(row))
    return out


def write_png(path, rows):
    raw = b"".join(b"\x00" + r for r in rows)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(raw, 9)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    draw()
    out = os.environ.get("OUTPUT_PATH", "/output/entry.png")
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    write_png(out, downsample())


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""The Cat Has No Comment.

Renders one 1024x1024 PNG with nothing but the Python standard library:
a round grey cat sits up very straight beside a flowerpot it definitely
did not knock over, halo polished, eyes wide, speech bubble empty.
A trail of muddy pawprints leads from the spilled soil straight to
the cat's one dirty paw.

The picture is painted into a bytearray with scanline span fills
(ellipses, polygons, thick strokes), then encoded as a PNG by hand
with zlib and struct. Output goes to /output/entry.png, with a
best-effort local entry.png copy beside the working directory.
"""

import math
import os
import struct
import sys
import zlib

W = 1024
H = 1024

# Palette: warm room, terracotta, one very innocent grey cat.
WALL_TOP = (250, 231, 199)
WALL_BOT = (244, 211, 168)
FLOOR = (196, 138, 92)
FLOOR_DARK = (172, 116, 74)
RUG = (168, 74, 74)
RUG_EDGE = (140, 56, 58)
OUTLINE = (74, 52, 44)
CAT = (150, 158, 170)
CAT_DARK = (118, 127, 141)
CAT_LIGHT = (226, 230, 236)
PINK = (240, 160, 168)
POT = (186, 96, 58)
POT_DARK = (152, 72, 42)
SOIL = (96, 64, 42)
SOIL_DARK = (72, 46, 30)
LEAF = (86, 150, 84)
LEAF_DARK = (58, 116, 62)
FLOWER = (232, 106, 128)
FLOWER_CORE = (250, 204, 92)
HALO = (250, 196, 64)
BUBBLE = (255, 252, 246)
EYE = (40, 36, 40)
WHITE = (255, 255, 255)

buf = bytearray(W * H * 3)


def put_span(y, x0, x1, color):
    """Fill one horizontal run of pixels, clipped to the canvas."""
    if y < 0 or y >= H:
        return
    if x0 < 0:
        x0 = 0
    if x1 >= W:
        x1 = W - 1
    if x1 < x0:
        return
    start = (y * W + x0) * 3
    count = x1 - x0 + 1
    buf[start:start + count * 3] = bytes(color) * count


def fill_rect(x0, y0, x1, y1, color):
    for y in range(int(y0), int(y1) + 1):
        put_span(y, int(x0), int(x1), color)


def ellipse(cx, cy, rx, ry, color):
    """Filled ellipse via per-row spans."""
    if rx <= 0 or ry <= 0:
        return
    y_lo = int(math.floor(cy - ry))
    y_hi = int(math.ceil(cy + ry))
    for y in range(y_lo, y_hi + 1):
        t = (y - cy) / ry
        if t < -1.0 or t > 1.0:
            continue
        half = rx * math.sqrt(1.0 - t * t)
        put_span(y, int(math.ceil(cx - half)), int(math.floor(cx + half)), color)


def outlined_ellipse(cx, cy, rx, ry, color, edge=OUTLINE, width=7):
    ellipse(cx, cy, rx + width, ry + width, edge)
    ellipse(cx, cy, rx, ry, color)


def circle(cx, cy, r, color):
    ellipse(cx, cy, r, r, color)


def polygon(points, color):
    """Filled polygon, even-odd scanline rule."""
    ys = [p[1] for p in points]
    y_lo = int(math.floor(min(ys)))
    y_hi = int(math.ceil(max(ys)))
    n = len(points)
    for y in range(y_lo, y_hi + 1):
        nodes = []
        for i in range(n):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            put_span(y, int(math.ceil(nodes[i])), int(math.floor(nodes[i + 1])), color)


def outlined_polygon(points, color, edge=OUTLINE, width=7):
    cx = sum(p[0] for p in points) / len(points)
    cy = sum(p[1] for p in points) / len(points)
    grown = []
    for x, y in points:
        dx, dy = x - cx, y - cy
        dist = math.hypot(dx, dy) or 1.0
        grown.append((x + dx / dist * width, y + dy / dist * width))
    polygon(grown, edge)
    polygon(points, color)


def stroke(x0, y0, x1, y1, width, color):
    """Thick line: stamp circles along the segment."""
    steps = max(2, int(math.hypot(x1 - x0, y1 - y0) / 3))
    r = width / 2.0
    for i in range(steps + 1):
        t = i / steps
        circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, color)


def arc_stroke(cx, cy, rx, ry, start_deg, end_deg, width, color):
    steps = max(8, int(abs(end_deg - start_deg) / 3))
    for i in range(steps + 1):
        ang = math.radians(start_deg + (end_deg - start_deg) * i / steps)
        circle(cx + rx * math.cos(ang), cy + ry * math.sin(ang), width / 2.0, color)


def pawprint(cx, cy, scale, angle_deg, color):
    """One muddy paw: a pad ellipse plus four toe beans, rotated."""
    ang = math.radians(angle_deg)
    ca, sa = math.cos(ang), math.sin(ang)

    def place(dx, dy):
        return cx + (dx * ca - dy * sa) * scale, cy + (dx * sa + dy * ca) * scale

    px, py = place(0, 10)
    ellipse(px, py, 26 * scale, 20 * scale, color)
    for dx, dy in ((-30, -14), (-11, -24), (11, -24), (30, -14)):
        tx, ty = place(dx, dy)
        ellipse(tx, ty, 10 * scale, 13 * scale, color)


def leaf(cx, cy, length, angle_deg, color):
    """A simple pointed leaf: two quadratic-ish edges via polygon."""
    ang = math.radians(angle_deg)
    tip = (cx + length * math.cos(ang), cy + length * math.sin(ang))
    side = ang + math.pi / 2
    wdt = length * 0.30
    mid_x = cx + length * 0.45 * math.cos(ang)
    mid_y = cy + length * 0.45 * math.sin(ang)
    left = (mid_x + wdt * math.cos(side), mid_y + wdt * math.sin(side))
    right = (mid_x - wdt * math.cos(side), mid_y - wdt * math.sin(side))
    polygon([(cx, cy), left, tip, right], color)


def flower(cx, cy, r, petal, core):
    for k in range(6):
        ang = math.radians(k * 60 + 15)
        ellipse(cx + r * 0.85 * math.cos(ang), cy + r * 0.85 * math.sin(ang),
                r * 0.62, r * 0.62, petal)
    circle(cx, cy, r * 0.52, core)


def sparkle(cx, cy, r, color):
    polygon([(cx, cy - r), (cx + r * 0.22, cy - r * 0.22), (cx + r, cy),
             (cx + r * 0.22, cy + r * 0.22), (cx, cy + r),
             (cx - r * 0.22, cy + r * 0.22), (cx - r, cy),
             (cx - r * 0.22, cy - r * 0.22)], color)


def paint_room():
    # Wall with a gentle vertical gradient.
    for y in range(0, 700):
        t = y / 700.0
        color = tuple(int(WALL_TOP[i] + (WALL_BOT[i] - WALL_TOP[i]) * t)
                      for i in range(3))
        put_span(y, 0, W - 1, color)
    # Skirting board, then floorboards.
    fill_rect(0, 688, W - 1, 716, (232, 196, 152))
    fill_rect(0, 716, W - 1, H - 1, FLOOR)
    for i, y in enumerate(range(752, H, 46)):
        fill_rect(0, y, W - 1, y + 5, FLOOR_DARK)
        seam = (i * 317) % W
        fill_rect(seam, y - 41, seam + 5, y, FLOOR_DARK)
    # A framed picture of a fish, hanging slightly crooked. Suspicious.
    outlined_polygon([(64, 402), (286, 380), (298, 572), (76, 594)],
                     (252, 246, 230), edge=(120, 84, 52), width=10)
    polygon([(112, 492), (196, 444), (196, 540)], (110, 168, 196))
    ellipse(224, 492, 50, 33, (110, 168, 196))
    circle(246, 482, 6, OUTLINE)
    circle(128, 440, 7, (170, 205, 224))
    circle(152, 420, 5, (170, 205, 224))
    # Round rug under the whole crime scene.
    ellipse(512, 872, 452, 128, RUG_EDGE)
    ellipse(512, 864, 438, 118, RUG)
    ellipse(512, 864, 360, 90, (180, 88, 84))


def paint_crime_scene():
    # Spilled soil: overlapping dark blobs fanning out of the pot mouth.
    for cx, cy, rx, ry in ((318, 838, 150, 42), (252, 862, 120, 36),
                           (392, 866, 110, 32), (196, 828, 70, 26),
                           (452, 838, 64, 24)):
        ellipse(cx, cy, rx, ry, SOIL)
    for cx, cy, r in ((238, 846, 13), (330, 826, 10), (408, 852, 12),
                      (286, 874, 9), (168, 856, 8), (470, 826, 7)):
        circle(cx, cy, r, SOIL_DARK)
    # The toppled pot, lying on its side, mouth facing the soil.
    outlined_polygon([(196, 700), (300, 664), (428, 742), (330, 822)],
                     POT, width=8)
    polygon([(228, 716), (316, 686), (404, 744), (326, 796)], POT_DARK)
    # Pot rim: a fat ellipse at the mouth.
    outlined_ellipse(408, 756, 52, 74, POT_DARK, width=8)
    ellipse(408, 756, 34, 56, SOIL_DARK)
    # Crack lines on the pot body.
    stroke(268, 716, 316, 752, 6, POT_DARK)
    stroke(316, 752, 300, 792, 6, POT_DARK)
    # The plant, sprawled out of the mouth, still blooming bravely.
    stroke(420, 740, 512, 700, 10, LEAF_DARK)
    stroke(430, 776, 540, 786, 10, LEAF_DARK)
    stroke(414, 716, 478, 648, 9, LEAF_DARK)
    leaf(512, 700, 86, -24, LEAF)
    leaf(540, 786, 92, 8, LEAF)
    leaf(478, 648, 80, -58, LEAF_DARK)
    leaf(452, 812, 74, 34, LEAF_DARK)
    flower(566, 676, 34, FLOWER, FLOWER_CORE)
    flower(596, 792, 28, FLOWER, FLOWER_CORE)
    flower(516, 606, 26, (244, 150, 170), FLOWER_CORE)
    # One escaped shard.
    outlined_polygon([(128, 872), (196, 850), (188, 896)], POT, width=6)
    # Muddy pawprints: from the soil, in a guilty dotted line, to the cat.
    # Kept low and large so the trail reads even at thumbnail size.
    pawprint(452, 912, 1.05, 28, SOIL_DARK)
    pawprint(562, 946, 1.05, 6, SOIL_DARK)
    pawprint(664, 912, 1.08, 28, SOIL_DARK)


def paint_cat():
    cx = 742  # the suspect, sitting up very straight on the right
    # Tail curled around the base, tip twitching with innocence.
    arc_stroke(cx - 6, 806, 196, 74, 168, 372, 44, OUTLINE)
    arc_stroke(cx - 6, 806, 196, 74, 168, 372, 32, CAT_DARK)
    for ang in (196, 232, 268, 304):
        a = math.radians(ang)
        circle(cx - 6 + 196 * math.cos(a), 806 + 74 * math.sin(a), 17, CAT)
    # Body: a dignified pear.
    outlined_ellipse(cx, 692, 158, 196, CAT, width=8)
    ellipse(cx, 736, 104, 142, CAT_LIGHT)
    # Back feet peeking out at the base.
    outlined_ellipse(cx - 132, 862, 62, 34, CAT, width=7)
    outlined_ellipse(cx + 132, 862, 62, 34, CAT, width=7)
    # Front legs, pressed together, posture perfect.
    outlined_ellipse(cx - 44, 776, 34, 108, CAT, width=7)
    outlined_ellipse(cx + 44, 776, 34, 108, CAT, width=7)
    # Front paws: the left one spotless, the right one muddy. Oh no.
    outlined_ellipse(cx - 44, 884, 40, 26, CAT_LIGHT, width=7)
    outlined_ellipse(cx + 44, 884, 40, 26, SOIL, width=7)
    for dx in (-16, 0, 16):
        stroke(cx - 44 + dx, 866, cx - 44 + dx, 884, 5, CAT_DARK)
        stroke(cx + 44 + dx, 866, cx + 44 + dx, 884, 5, SOIL_DARK)
    # Ears, tall and alert, with pink middles.
    outlined_polygon([(cx - 138, 420), (cx - 168, 268), (cx - 44, 352)],
                     CAT, width=8)
    outlined_polygon([(cx + 138, 420), (cx + 168, 268), (cx + 44, 352)],
                     CAT, width=8)
    polygon([(cx - 128, 392), (cx - 144, 302), (cx - 70, 352)], PINK)
    polygon([(cx + 128, 392), (cx + 144, 302), (cx + 70, 352)], PINK)
    # Head: big, round, blameless.
    outlined_ellipse(cx, 452, 172, 148, CAT, width=8)
    # Forehead stripes, neatly combed.
    for dx, tilt in ((-58, -10), (0, 0), (58, 10)):
        stroke(cx + dx, 322, cx + dx + tilt, 372, 13, CAT_DARK)
    # Cheek stripes.
    stroke(cx - 168, 470, cx - 118, 482, 11, CAT_DARK)
    stroke(cx - 164, 512, cx - 116, 514, 11, CAT_DARK)
    stroke(cx + 168, 470, cx + 118, 482, 11, CAT_DARK)
    stroke(cx + 164, 512, cx + 116, 514, 11, CAT_DARK)
    # Muzzle.
    ellipse(cx, 528, 78, 52, CAT_LIGHT)
    # Enormous innocent eyes, gazing up and away from the evidence.
    for side in (-1, 1):
        ex = cx + side * 72
        outlined_ellipse(ex, 448, 42, 50, WHITE, width=6)
        ellipse(ex - 10, 432, 25, 32, EYE)
        circle(ex - 19, 418, 10, WHITE)
        circle(ex + 2, 448, 5, WHITE)
    # Raised brows: who, me?
    arc_stroke(cx - 72, 392, 44, 20, 196, 344, 9, OUTLINE)
    arc_stroke(cx + 72, 392, 44, 20, 196, 344, 9, OUTLINE)
    # Tiny nose and a small, closed, saying-nothing mouth.
    polygon([(cx - 17, 506), (cx + 17, 506), (cx, 526)], PINK)
    arc_stroke(cx - 20, 528, 21, 15, 18, 162, 7, OUTLINE)
    arc_stroke(cx + 20, 528, 21, 15, 18, 162, 7, OUTLINE)
    # Whiskers, fanned with dignity.
    for side in (-1, 1):
        for dy, lift in ((-16, -26), (2, -4), (20, 20)):
            stroke(cx + side * 66, 522 + dy, cx + side * 196, 522 + dy + lift,
                   5, (250, 250, 250))
    # One speck of soil on the cheek. The final betrayal.
    circle(cx + 118, 540, 11, SOIL)
    circle(cx + 134, 556, 7, SOIL_DARK)
    # Halo, freshly polished, floating at a saintly tilt.
    arc_stroke(cx, 238, 96, 30, 0, 360, 30, OUTLINE)
    arc_stroke(cx, 238, 96, 30, 0, 360, 19, HALO)
    sparkle(cx - 150, 196, 22, HALO)
    sparkle(cx + 156, 214, 17, HALO)
    sparkle(cx + 128, 140, 13, (252, 220, 140))


def paint_bubble():
    # Speech bubble with three dots: the full statement, on the record.
    outlined_ellipse(268, 238, 150, 92, BUBBLE, width=7)
    outlined_polygon([(352, 306), (452, 392), (300, 322)], BUBBLE, width=7)
    ellipse(268, 238, 146, 88, BUBBLE)
    for dx in (-56, 0, 56):
        circle(268 + dx, 238, 17, (150, 140, 140))


def render():
    paint_room()
    paint_crime_scene()
    paint_cat()
    paint_bubble()
    return bytes(buf)


def png_bytes(rgb):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)  # filter: none
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(kind, data):
        piece = struct.pack(">I", len(data)) + kind + data
        return piece + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    header = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    data = png_bytes(render())
    wrote = False
    try:
        os.makedirs("/output", exist_ok=True)
        with open("/output/entry.png", "wb") as fh:
            fh.write(data)
        wrote = True
    except OSError:
        pass
    try:
        with open("entry.png", "wb") as fh:
            fh.write(data)
        wrote = True
    except OSError:
        pass
    return 0 if wrote else 1


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""One Image: The Cat Is Innocent.

Deterministically renders entry.png (1024x1024), a flat poster-style scene:
a smug orange tabby sits upright, eyes closed, grooming one raised paw in
perfect innocence -- beside a toppled flowerpot, with a trail of muddy
pawprints in the spilled soil leading straight to the cat, and soil still
smudged on its other paw and cheek. Stdlib only; PNG written via zlib.

The make.fun harness runs this program in a sandbox and gates the image at
/output/entry.png, so that is where the PNG is written (falling back to
./entry.png when /output is not writable, e.g. a local run). Shapes are
filled with slice-assigned scanline spans, so the whole render finishes in
about a second on one CPU, far inside the harness's 60-second budget.
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2                      # supersample factor for anti-aliasing
IW, IH = W * SS, H * SS
buf = bytearray(IW * IH * 3)

# palette ---------------------------------------------------------------
INK    = (43, 32, 40)       # outline
WALL   = (246, 231, 216)
WALL_D = (238, 217, 196)
FLOOR  = (201, 139, 94)
FLOOR_D= (178, 118, 76)
RUG    = (64, 145, 140)
RUG_D  = (47, 116, 112)
RUG_L  = (110, 184, 176)
CAT    = (240, 150, 62)     # orange tabby
CAT_D  = (205, 108, 38)     # stripes / shade
CAT_L  = (252, 199, 130)
CREAM  = (255, 243, 224)    # chest / muzzle
PINK   = (244, 150, 160)
POT    = (196, 92, 60)      # terracotta
POT_D  = (158, 68, 42)
POT_L  = (222, 128, 90)
SOIL   = (94, 62, 42)
SOIL_D = (66, 42, 28)
LEAF   = (74, 158, 92)
LEAF_D = (52, 122, 70)
WHITE  = (255, 252, 246)


def span(y, x0, x1, c):
    """Fill one horizontal run of pixels (inclusive) with colour c."""
    if y < 0 or y >= IH:
        return
    x0 = max(0, x0)
    x1 = min(IW - 1, x1)
    if x1 < x0:
        return
    base = y * IW * 3
    buf[base + x0 * 3: base + (x1 + 1) * 3] = bytes(c) * (x1 - x0 + 1)


def rect(x0, y0, x1, y1, c):
    x0, y0, x1, y1 = (int(v * SS) for v in (x0, y0, x1, y1))
    for y in range(max(0, y0), min(IH, y1)):
        span(y, x0, x1 - 1, c)


def ellipse(cx, cy, rx, ry, c, rot=0.0):
    """Filled (optionally rotated) ellipse, scanline spans via the quadratic."""
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    cr, sr = math.cos(rot), math.sin(rot)
    ext_y = math.hypot(rx * sr, ry * cr) + 1
    # ((dx*cr+dy*sr)/rx)^2 + ((-dx*sr+dy*cr)/ry)^2 <= 1  ->  A dx^2+B dx+C<=0
    a = (cr / rx) ** 2 + (sr / ry) ** 2
    for y in range(max(0, int(cy - ext_y)), min(IH - 1, int(cy + ext_y)) + 1):
        dy = y - cy
        b = 2 * dy * (cr * sr / rx ** 2 - sr * cr / ry ** 2)
        cc = (dy * sr / rx) ** 2 + (dy * cr / ry) ** 2 - 1
        disc = b * b - 4 * a * cc
        if disc < 0:
            continue
        root = math.sqrt(disc)
        x0 = int(math.ceil(cx + (-b - root) / (2 * a)))
        x1 = int(math.floor(cx + (-b + root) / (2 * a)))
        span(y, x0, x1, c)


def circle(cx, cy, r, c):
    ellipse(cx, cy, r, r, c)


def poly(points, c):
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) / (y2 - y1) * (x2 - x1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            span(y, int(nodes[i]), int(nodes[i + 1]), c)


def line(x1, y1, x2, y2, w, c):
    """Thick round-capped segment."""
    steps = max(2, int(math.hypot(x2 - x1, y2 - y1) * 1.5))
    for i in range(steps + 1):
        t = i / steps
        circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, w / 2, c)


def arc(cx, cy, r, a0, a1, w, c):
    """Thick arc; angles in degrees, 0 = east, positive = clockwise (y down)."""
    steps = max(4, int(abs(a1 - a0) * r / 40))
    prev = None
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        p = (cx + r * math.cos(a), cy + r * math.sin(a))
        if prev:
            line(prev[0], prev[1], p[0], p[1], w, c)
        prev = p


def outlined_ellipse(cx, cy, rx, ry, c, ow=7, rot=0.0):
    ellipse(cx, cy, rx + ow, ry + ow, INK, rot)
    ellipse(cx, cy, rx, ry, c, rot)


def outlined_poly(points, c, ow=7):
    # stroke each edge thick, then fill -- gives a bold poster outline
    n = len(points)
    for i in range(n):
        x1, y1 = points[i]
        x2, y2 = points[(i + 1) % n]
        line(x1, y1, x2, y2, ow * 2, INK)
    poly(points, c)


def pawprint(cx, cy, s, rot, c=SOIL_D):
    """Muddy pawprint: main pad + four toes, rotated by rot radians."""
    cr, sr = math.cos(rot), math.sin(rot)

    def place(dx, dy, rx, ry):
        ellipse(cx + dx * cr - dy * sr, cy + dx * sr + dy * cr, rx, ry, c, rot)

    place(0, 6 * s, 17 * s, 13 * s)
    for dx, dy in ((-19, -8), (-7, -15), (7, -15), (19, -8)):
        place(dx * s, dy * s, 6.5 * s, 8.5 * s)


# scene -----------------------------------------------------------------
def draw():
    # wall + floor
    rect(0, 0, W, 712, WALL)
    rect(0, 712, W, H, FLOOR)
    for i in range(6):                      # floor planks
        y = 712 + i * 56
        rect(0, y, W, y + 5, FLOOR_D)
    for x in (150, 430, 700, 920):          # plank seams
        rect(x, 712, x + 5, H, FLOOR_D)
    rect(0, 688, W, 712, WALL_D)            # baseboard
    rect(0, 688, W, 694, INK)

    # crooked picture frame on the wall (something else got bumped)
    fx, fy = 790, 120
    outlined_poly([(fx - 95, fy - 70), (fx + 105, fy - 45),
                   (fx + 95, fy + 85), (fx - 105, fy + 60)], WHITE, 6)
    ellipse(fx, fy + 5, 52, 40, RUG_L, rot=0.12)          # little landscape
    circle(fx - 28, fy - 22, 15, (250, 205, 90))          # sun
    poly([(fx - 52, fy + 42), (fx - 5, fy - 2), (fx + 48, fy + 42)], LEAF)

    # rug
    outlined_ellipse(545, 880, 430, 108, RUG, 7)
    ellipse(545, 880, 372, 84, RUG_D)
    ellipse(545, 880, 300, 62, RUG)
    ellipse(545, 880, 205, 40, RUG_L)

    # ---- toppled flowerpot (left), lying on its side, mouth facing cat
    # soil spill first (under everything)
    ellipse(292, 845, 205, 52, SOIL)
    ellipse(262, 832, 145, 40, SOIL_D)
    ellipse(372, 858, 110, 34, SOIL)
    for x, y, r in ((178, 862, 16), (432, 838, 13), (222, 818, 11), (358, 820, 9)):
        circle(x, y, r, SOIL_D)
    # drooping plant spilling out of the pot mouth
    for (x1, y1, x2, y2) in ((262, 780, 358, 815), (258, 760, 372, 775),
                             (262, 800, 345, 850)):
        line(x1, y1, x2, y2, 11, LEAF_D)
    for cx, cy, rx, ry, rot in ((378, 812, 42, 20, 0.5), (395, 768, 46, 21, 0.15),
                                (362, 852, 40, 19, 0.9), (332, 742, 38, 18, -0.3),
                                (415, 800, 34, 16, 0.7)):
        outlined_ellipse(cx, cy, rx, ry, LEAF, 5, rot)
        line(cx - rx * 0.7 * math.cos(rot), cy - rx * 0.7 * math.sin(rot),
             cx + rx * 0.7 * math.cos(rot), cy + rx * 0.7 * math.sin(rot),
             4, LEAF_D)
    # pot body on its side: trapezoid, wide rim toward the cat
    outlined_poly([(82, 742), (262, 700), (262, 858), (82, 824)], POT, 7)
    outlined_poly([(244, 692), (300, 692), (300, 866), (244, 866)], POT_L, 7)
    ellipse(300, 779, 20, 87, POT_D)                    # dark mouth opening
    ellipse(300, 779, 13, 72, SOIL_D)
    line(112, 762, 240, 730, 9, POT_D)                  # pot stripes
    line(112, 800, 240, 828, 9, POT_D)
    # cracked shard beside the pot
    outlined_poly([(118, 878), (183, 862), (196, 902), (136, 914)], POT_L, 5)
    line(146, 880, 168, 898, 5, POT_D)

    # ---- pawprint trail: big muddy prints from the soil straight to the cat
    trail = [(380, 904, 1.5, 0.5), (455, 848, 1.6, 0.25),
             (522, 906, 1.55, 0.55)]
    for cx, cy, s, rot in trail:
        pawprint(cx, cy, s, rot)

    # ---- the cat (right of center, big, upright, blameless)
    cx = 735
    # tail curling around the front, striped
    arc(cx + 128, 838, 128, -55, 165, 52, INK)
    arc(cx + 128, 838, 128, -55, 165, 38, CAT)
    for a in (15, 55, 95, 135):
        ar = math.radians(a)
        x, y = cx + 128 + 128 * math.cos(ar), 838 + 128 * math.sin(ar)
        line(x - 14 * math.cos(ar), y - 14 * math.sin(ar),
             x + 14 * math.cos(ar), y + 14 * math.sin(ar), 13, CAT_D)
    circle(cx + 128 + 128 * math.cos(math.radians(165)),
           838 + 128 * math.sin(math.radians(165)), 24, CAT_L)  # tail tip

    # haunches + body
    outlined_ellipse(cx - 128, 812, 86, 104, CAT, 7, rot=0.25)
    outlined_ellipse(cx + 128, 812, 86, 104, CAT, 7, rot=-0.25)
    outlined_ellipse(cx, 700, 168, 205, CAT, 8)
    ellipse(cx + 92, 730, 62, 150, CAT_D)               # side shade (soft)
    ellipse(cx + 92, 730, 62, 150, CAT)                 # (kept subtle below)
    # body stripes
    for (x, y, rot) in ((cx - 150, 640, 0.5), (cx - 158, 705, 0.35),
                        (cx + 150, 640, -0.5), (cx + 158, 705, -0.35)):
        ellipse(x, y, 34, 13, CAT_D, rot)
    # cream chest
    ellipse(cx, 712, 88, 148, CREAM)
    ellipse(cx, 600, 62, 70, CREAM)

    # planted front leg (left) with soil-smeared paw -- the evidence
    line(cx - 58, 700, cx - 66, 872, 72, INK)
    line(cx - 58, 700, cx - 66, 872, 57, CAT)
    outlined_ellipse(cx - 68, 892, 44, 27, CAT, 6)
    ellipse(cx - 82, 884, 26, 15, SOIL)                 # soil smudge on paw
    ellipse(cx - 52, 900, 20, 11, SOIL_D)
    for dx in (-18, 0, 18):                             # toe lines
        line(cx - 68 + dx, 876, cx - 68 + dx, 894, 5, CAT_D)
    # right front leg folded, paw tucked
    outlined_ellipse(cx + 74, 890, 46, 28, CAT, 6)
    for dx in (-18, 0, 18):
        line(cx + 74 + dx, 874, cx + 74 + dx, 892, 5, CAT_D)

    # ears
    outlined_poly([(cx - 128, 392), (cx - 148, 258), (cx - 38, 322)], CAT, 7)
    outlined_poly([(cx + 128, 392), (cx + 148, 258), (cx + 38, 322)], CAT, 7)
    poly([(cx - 118, 366), (cx - 128, 292), (cx - 62, 332)], PINK)
    poly([(cx + 118, 366), (cx + 128, 292), (cx + 62, 332)], PINK)

    # head -- chin up, eyes serenely closed
    outlined_ellipse(cx, 428, 152, 132, CAT, 8)
    ellipse(cx - 96, 492, 44, 30, CAT_L)                # cheek light
    # forehead stripes
    for dx, tilt in ((-52, -0.25), (0, 0.0), (52, 0.25)):
        ellipse(cx + dx, 330, 13, 34, CAT_D, tilt)
    for dx in (-128, 128):                              # cheek stripes
        ellipse(cx + dx, 452, 26, 11, CAT_D, 0.3 if dx < 0 else -0.3)
        ellipse(cx + dx, 492, 22, 10, CAT_D, 0.45 if dx < 0 else -0.45)
    # muzzle
    ellipse(cx - 34, 508, 42, 30, CREAM)
    ellipse(cx + 34, 508, 42, 30, CREAM)
    # soil smudge on the left cheek / whisker roots -- more evidence
    ellipse(cx - 104, 512, 30, 17, SOIL, rot=0.4)
    ellipse(cx - 88, 528, 18, 11, SOIL_D, rot=0.4)
    circle(cx - 122, 496, 9, SOIL_D)
    # closed, smug eyes (downward-curving arcs) + raised brows of innocence
    arc(cx - 62, 428, 34, 15, 165, 10, INK)
    arc(cx + 62, 428, 34, 15, 165, 10, INK)
    arc(cx - 62, 398, 36, 200, 320, 7, CAT_D)
    arc(cx + 62, 398, 36, 220, 340, 7, CAT_D)
    # nose + tiny smug mouth, tongue just touching the raised paw side
    poly([(cx - 15, 486), (cx + 15, 486), (cx, 504)], PINK)
    line(cx - 15, 486, cx + 15, 486, 6, INK)
    line(cx - 15, 486, cx, 504, 6, INK)
    line(cx + 15, 486, cx, 504, 6, INK)
    arc(cx - 17, 508, 18, 10, 150, 7, INK)
    arc(cx + 17, 508, 18, 30, 170, 7, INK)
    # whiskers (left ones dragged through soil: brown-tipped)
    for (y1, y2) in ((492, 472), (508, 508), (524, 544)):
        line(cx - 70, y1, cx - 196, y2, 6, INK)
        line(cx + 70, y1, cx + 196, y2, 6, INK)
    line(cx - 150, 481, cx - 196, 472, 8, SOIL_D)
    line(cx - 152, 508, cx - 196, 508, 8, SOIL_D)

    # raised grooming paw, drawn in front: bent arm, paw at the cheek,
    # mid-lick -- the portrait of innocence itself
    line(cx + 122, 672, cx + 172, 580, 60, INK)
    line(cx + 122, 672, cx + 172, 580, 46, CAT)
    line(cx + 172, 580, cx + 108, 516, 56, INK)
    line(cx + 172, 580, cx + 108, 516, 42, CAT)
    outlined_ellipse(cx + 100, 508, 38, 32, CAT_L, 6, rot=-0.45)  # the paw
    ellipse(cx + 88, 500, 14, 10, PINK, rot=-0.45)                # paw pad
    for dx, dy in ((-18, -14), (-2, -20), (15, -14)):
        circle(cx + 100 + dx, 508 + dy, 6.5, PINK)
    # tiny tongue flick toward the paw
    ellipse(cx + 52, 532, 17, 9, PINK, rot=-0.35)

    # angelic sparkles by the head -- far too innocent
    for sx, sy, s in ((cx - 215, 330, 26), (cx - 178, 238, 17), (cx + 205, 300, 15)):
        poly([(sx, sy - s), (sx + s * 0.28, sy - s * 0.28), (sx + s, sy),
              (sx + s * 0.28, sy + s * 0.28), (sx, sy + s),
              (sx - s * 0.28, sy + s * 0.28), (sx - s, sy),
              (sx - s * 0.28, sy - s * 0.28)], (250, 205, 90))

    # a few drifting soil specks near the pawprints
    for x, y, r in ((505, 905, 6), (650, 862, 5), (580, 872, 4), (712, 868, 5)):
        circle(x, y, r, SOIL_D)


def downsample():
    out = bytearray(W * H * 3)
    src = buf
    for y in range(H):
        row0 = (y * SS) * IW * 3
        row1 = (y * SS + 1) * IW * 3
        o = y * W * 3
        for x in range(W):
            i0 = row0 + x * SS * 3
            i1 = row1 + x * SS * 3
            out[o] = (src[i0] + src[i0 + 3] + src[i1] + src[i1 + 3]) // 4
            out[o + 1] = (src[i0 + 1] + src[i0 + 4] + src[i1 + 1] + src[i1 + 4]) // 4
            out[o + 2] = (src[i0 + 2] + src[i0 + 5] + src[i1 + 2] + src[i1 + 5]) // 4
            o += 3
    return bytes(out)


def png_bytes(rgb):
    raw = b"".join(b"\x00" + rgb[y * W * 3:(y + 1) * W * 3] for y in range(H))

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9))
            + chunk(b"IEND", b""))


def main():
    draw()
    data = png_bytes(downsample())
    # The harness gates /output/entry.png; write there first. Keep a local
    # copy too when possible, but never let that fail the run.
    written = []
    try:
        os.makedirs("/output", exist_ok=True)
        with open("/output/entry.png", "wb") as f:
            f.write(data)
        written.append("/output/entry.png")
    except OSError:
        pass
    try:
        with open("entry.png", "wb") as f:
            f.write(data)
        written.append("entry.png")
    except OSError:
        pass
    if not written:
        raise SystemExit("could not write entry.png anywhere")
    print("wrote", ", ".join(written), W, "x", H, len(data), "bytes")


if __name__ == "__main__":
    main()

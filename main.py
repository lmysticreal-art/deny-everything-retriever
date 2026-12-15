#!/usr/bin/env python3
"""Deny Everything: a golden retriever, one exploded sofa cushion, no regrets.

Editorial cartoon drawn from scratch with only the Python standard library
(the grading sandbox does not promise Pillow). A tiny scanline rasterizer
renders at 2x and box-downsamples to exactly 1024x1024, then writes a
deterministic PNG to /output/entry.png (mode 0644).

The gag in one read: the cushion has exploded into a white fluff halo, the
dog sits proudly in the crater with eyes closed in unshakeable calm, one
paw raised as if swearing an oath, and a single feather of stuffing stuck
to its nose gives the whole denial away.
"""

import math
import os
import struct
import sys
import zlib

W = H = 1024
SS = 2  # supersample factor for smooth edges
GW, GH = W * SS, H * SS

# Palette: four thumbnail-readable colour masses (teal wall, rust sofa,
# golden dog, white fluff) plus dark-brown cartoon outlines.
INK = (62, 34, 22)
WALL_TOP = (16, 66, 78)
WALL_BOT = (34, 116, 118)
FLOOR = (128, 82, 50)
FLOOR_DARK = (104, 64, 38)
SOFA = (172, 64, 48)
SOFA_DARK = (138, 46, 36)
SOFA_LIGHT = (198, 88, 62)
FABRIC_IN = (96, 140, 138)
GOLD = (228, 168, 74)
GOLD_LIGHT = (244, 192, 102)
GOLD_DARK = (192, 122, 46)
CREAM = (252, 232, 196)
FLUFF = (255, 252, 246)
FLUFF_SHADE = (232, 226, 214)
NOSE = (44, 30, 30)
PINK = (244, 150, 140)

rows = [bytearray(GW * 3) for _ in range(GH)]


def _span(y, x0, x1, color, alpha=255):
    if y < 0 or y >= GH:
        return
    x0 = max(0, int(x0))
    x1 = min(GW - 1, int(x1))
    if x1 < x0:
        return
    row = rows[y]
    r, g, b = color
    if alpha >= 255:
        row[x0 * 3:(x1 + 1) * 3] = bytes((r, g, b)) * (x1 - x0 + 1)
    else:
        ia = 255 - alpha
        for x in range(x0, x1 + 1):
            i = x * 3
            row[i] = (r * alpha + row[i] * ia) // 255
            row[i + 1] = (g * alpha + row[i + 1] * ia) // 255
            row[i + 2] = (b * alpha + row[i + 2] * ia) // 255


def rect(x0, y0, x1, y1, color, alpha=255):
    for y in range(int(y0 * SS), int(y1 * SS) + 1):
        _span(y, x0 * SS, x1 * SS, color, alpha)


def ellipse(cx, cy, rx, ry, color, alpha=255):
    cy2, ry2 = cy * SS, ry * SS
    for y in range(int(cy2 - ry2), int(cy2 + ry2) + 1):
        t = (y - cy2) / ry2
        if abs(t) > 1:
            continue
        dx = rx * SS * math.sqrt(1 - t * t)
        _span(y, cx * SS - dx, cx * SS + dx, color, alpha)


def outlined_ellipse(cx, cy, rx, ry, color, outline=INK, width=5):
    ellipse(cx, cy, rx + width, ry + width, outline)
    ellipse(cx, cy, rx, ry, color)


def polygon(points, color, alpha=255):
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        xs = []
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            if (y1 <= y < y2) or (y2 <= y < y1):
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(y, xs[i], xs[i + 1], color, alpha)


def thick_line(p1, p2, width, color, alpha=255):
    x1, y1 = p1
    x2, y2 = p2
    steps = max(2, int(math.hypot(x2 - x1, y2 - y1) / 3))
    for i in range(steps + 1):
        t = i / steps
        ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                width / 2, width / 2, color, alpha)


def curve(points, width, color, alpha=255):
    for a, b in zip(points, points[1:]):
        thick_line(a, b, width, color, alpha)


def arc(cx, cy, rx, ry, start_deg, end_deg, width, color):
    pts = []
    steps = 28
    for i in range(steps + 1):
        a = math.radians(start_deg + (end_deg - start_deg) * i / steps)
        pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
    curve(pts, width, color)


def fluff_cluster(cx, cy, scale, seed):
    """Deterministic puffball: overlapping shaded + white circles."""
    offsets = [(-0.9, 0.25, 0.55), (-0.45, -0.35, 0.7), (0.1, -0.55, 0.8),
               (0.65, -0.3, 0.65), (0.95, 0.3, 0.5), (0.35, 0.35, 0.75),
               (-0.3, 0.45, 0.65), (0.0, 0.0, 0.9)]
    for j, (ox, oy, r) in enumerate(offsets):
        wob = ((seed * 37 + j * 53) % 17 - 8) / 60.0
        ellipse(cx + (ox + wob) * scale, cy + (oy + wob) * scale + 4,
                r * scale, r * scale * 0.82, FLUFF_SHADE)
    for j, (ox, oy, r) in enumerate(offsets):
        wob = ((seed * 37 + j * 53) % 17 - 8) / 60.0
        ellipse(cx + (ox + wob) * scale, cy + (oy + wob) * scale,
                r * scale, r * scale * 0.82, FLUFF)
    for ox, oy in ((-0.45, 0.1), (0.25, -0.25), (0.55, 0.3)):
        ellipse(cx + ox * scale, cy + oy * scale, scale * 0.3,
                scale * 0.14, FLUFF_SHADE, alpha=80)


def feather(cx, cy, angle_deg, scale):
    a = math.radians(angle_deg)
    dx, dy = math.cos(a), math.sin(a)
    px, py = -dy, dx
    pts = []
    for t in (-1, -0.4, 0.3, 1):
        w = scale * 0.34 * (1 - abs(t) * 0.55)
        pts.append((cx + dx * scale * t + px * w, cy + dy * scale * t + py * w))
    for t in (0.3, -0.4):
        w = scale * 0.34 * (1 - abs(t) * 0.55)
        pts.append((cx + dx * scale * t - px * w, cy + dy * scale * t - py * w))
    polygon(pts, FLUFF)
    thick_line((cx - dx * scale, cy - dy * scale),
               (cx + dx * scale * 1.15, cy + dy * scale * 1.15), 3, FLUFF_SHADE)


def background():
    for y in range(GH):
        t = y / GH
        if y < 830 * SS:
            c = tuple(int(WALL_TOP[i] + (WALL_BOT[i] - WALL_TOP[i]) * t)
                      for i in range(3))
        else:
            c = FLOOR
        _span(y, 0, GW - 1, c)
    for x in range(90, 1024, 150):  # floor plank seams
        rect(x, 838, x + 4, 1024, FLOOR_DARK)
    rect(0, 824, 1024, 838, FLOOR_DARK)
    ellipse(512, 430, 430, 360, (255, 240, 200), alpha=46)  # warm glow
    # Crooked picture frame: the explosion knocked it askew.
    polygon([(96, 120), (252, 92), (268, 228), (112, 256)], INK)
    polygon([(112, 128), (240, 106), (252, 216), (124, 238)], (240, 222, 180))
    ellipse(182, 166, 34, 26, GOLD)
    polygon([(140, 226), (196, 176), (232, 224)], (90, 140, 120))


def sofa():
    # Backrest and arms (outlined cartoon shapes).
    rect(96, 318, 928, 700, INK)
    rect(106, 328, 918, 700, SOFA)
    rect(106, 328, 918, 398, SOFA_LIGHT)
    for x in (300, 512, 724):  # backrest seams
        rect(x, 380, x + 6, 690, SOFA_DARK)
    for x in (196, 818):
        for y in (452, 552):
            ellipse(x, y, 11, 11, SOFA_DARK)
    # Torn cushion cover draped over the backrest, stuffing spilling out.
    polygon([(806, 330), (902, 344), (884, 470), (838, 430), (812, 478)], FABRIC_IN)
    curve([(812, 478), (838, 430), (884, 470)], 6, CREAM)
    outlined_ellipse(128, 640, 84, 196, SOFA_DARK)
    outlined_ellipse(896, 640, 84, 196, SOFA_DARK)
    ellipse(128, 492, 68, 62, SOFA)
    ellipse(896, 492, 68, 62, SOFA)
    # Seat cushions left/right of the crater, base and legs.
    rect(150, 660, 400, 800, INK)
    rect(160, 670, 390, 790, SOFA_LIGHT)
    rect(624, 660, 874, 800, INK)
    rect(634, 670, 864, 790, SOFA_LIGHT)
    rect(120, 786, 904, 866, INK)
    rect(130, 796, 894, 856, SOFA_DARK)
    rect(190, 866, 224, 916, INK)
    rect(800, 866, 834, 916, INK)


def crater_and_fluff_back():
    # Torn centre cushion: dark hole, fabric flaps, zigzag burst seam.
    ellipse(512, 742, 238, 104, INK)
    ellipse(512, 736, 226, 94, (70, 40, 34))
    polygon([(300, 700), (420, 660), (400, 770), (310, 790)], FABRIC_IN)
    polygon([(724, 700), (604, 660), (624, 770), (714, 790)], FABRIC_IN)
    zig = [(306 + i * 34, 700 + (26 if i % 2 else -8)) for i in range(13)]
    curve(zig, 7, CREAM)
    for x0 in (196, 668):  # ripped seams on the surviving side cushions
        seam = [(x0 + i * 26, 716 + (18 if i % 2 else -6)) for i in range(7)]
        curve(seam, 6, INK)
        curve([(x, y + 10) for x, y in seam], 5, CREAM)
    # Explosion halo of fluff behind the dog.
    halo = [(238, 286, 52), (322, 182, 48), (458, 122, 52), (596, 128, 48),
            (716, 196, 52), (792, 322, 46), (196, 436, 44), (836, 486, 42),
            (272, 580, 42), (756, 592, 42), (392, 150, 36), (660, 150, 36)]
    for i, (x, y, s) in enumerate(halo):
        fluff_cluster(x, y, s, i + 3)


def dog():
    # Tail sweeping out to the left, cream tip.
    curve([(360, 760), (268, 790), (196, 760), (168, 700)], 54, GOLD_DARK)
    ellipse(172, 692, 40, 34, CREAM)
    # Haunches and proud chest.
    outlined_ellipse(352, 716, 104, 128, GOLD)
    outlined_ellipse(672, 716, 104, 128, GOLD)
    outlined_ellipse(512, 640, 188, 216, GOLD)
    ellipse(512, 676, 118, 158, CREAM)
    for i in range(5):  # chest fur tufts
        x = 452 + i * 30
        polygon([(x, 548), (x + 15, 586), (x + 30, 548)], CREAM)
    for cx in (318, 706):  # hind paws splayed at the base
        outlined_ellipse(cx, 848, 62, 32, GOLD_LIGHT)
        for dx in (-28, 0, 28):
            thick_line((cx + dx, 832), (cx + dx, 856), 5, INK)
    # Front leg planted on the crater edge (viewer left).
    thick_line((438, 700), (424, 824), 66, INK)
    thick_line((438, 700), (424, 824), 54, GOLD_LIGHT)
    outlined_ellipse(420, 842, 58, 34, GOLD_LIGHT)
    for dx in (-26, 0, 26):
        thick_line((420 + dx, 826), (420 + dx, 850), 5, INK)
    # Raised oath paw (viewer right): bent leg up beside the head.
    thick_line((592, 676), (736, 566), 70, INK)
    thick_line((592, 676), (736, 566), 58, GOLD_LIGHT)
    thick_line((736, 566), (766, 430), 66, INK)
    thick_line((736, 566), (766, 430), 54, GOLD_LIGHT)
    outlined_ellipse(772, 398, 58, 68, GOLD_LIGHT)
    for dx in (-30, 0, 30):  # toe beans facing the viewer
        ellipse(772 + dx, 360, 15, 20, PINK)
    ellipse(772, 418, 26, 20, PINK)
    # Ears: long golden curtains framing the face.
    outlined_ellipse(362, 420, 62, 142, GOLD_DARK)
    outlined_ellipse(662, 420, 62, 142, GOLD_DARK)
    ellipse(368, 440, 34, 104, GOLD)
    ellipse(656, 440, 34, 104, GOLD)
    for ex in (356, 380, 644, 668):  # ear feathering
        curve([(ex, 360), (ex - 6, 450), (ex, 536)], 5, GOLD_DARK)
    # Head, chin up.
    outlined_ellipse(512, 368, 168, 150, GOLD_LIGHT)
    ellipse(512, 300, 128, 74, (250, 208, 128))
    # Muzzle, nose, serene smile.
    outlined_ellipse(512, 442, 92, 66, CREAM, width=4)
    outlined_ellipse(512, 412, 42, 30, NOSE, outline=NOSE, width=2)
    ellipse(496, 400, 13, 8, (140, 120, 120))
    thick_line((512, 440), (512, 462), 6, INK)
    arc(478, 452, 34, 24, 15, 150, 7, INK)
    arc(546, 452, 34, 24, 30, 165, 7, INK)
    # Eyes closed in unshakeable calm, brows serenely raised.
    arc(440, 356, 38, 26, 195, 345, 10, INK)
    arc(584, 356, 38, 26, 195, 345, 10, INK)
    arc(440, 318, 42, 22, 205, 335, 8, GOLD_DARK)
    arc(584, 306, 42, 22, 205, 335, 8, GOLD_DARK)
    ellipse(404, 424, 34, 20, PINK, alpha=150)
    ellipse(620, 424, 34, 20, PINK, alpha=150)
    # Evidence: fluff tuft on the head, feather stuck to the nose.
    fluff_cluster(512, 218, 46, 21)
    feather(556, 392, -38, 44)


def foreground_fluff():
    drifts = [(170, 928, 52), (350, 956, 60), (560, 944, 54), (760, 958, 62),
              (908, 922, 46), (238, 826, 38), (800, 830, 40), (512, 884, 42)]
    for i, (x, y, s) in enumerate(drifts):
        fluff_cluster(x, y, s, i + 31)
    fluff_cluster(262, 706, 40, 41)
    fluff_cluster(768, 712, 40, 43)
    for i, (x, y, a) in enumerate([(228, 210, -30), (806, 168, 24),
                                   (150, 560, 40), (884, 620, -18),
                                   (392, 120, 12), (668, 96, -26)]):
        feather(x, y, a, 34)


def downsample():
    out = []
    for y in range(H):
        r0, r1 = rows[2 * y], rows[2 * y + 1]
        line = bytearray(W * 3)
        for x in range(W):
            i, j = x * 6, x * 3
            line[j] = (r0[i] + r0[i + 3] + r1[i] + r1[i + 3]) >> 2
            line[j + 1] = (r0[i + 1] + r0[i + 4] + r1[i + 1] + r1[i + 4]) >> 2
            line[j + 2] = (r0[i + 2] + r0[i + 5] + r1[i + 2] + r1[i + 5]) >> 2
        out.append(bytes(line))
    return out


def png_bytes(lines):
    raw = b"".join(b"\x00" + line for line in lines)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main():
    os.umask(0o022)
    background()
    sofa()
    crater_and_fluff_back()
    dog()
    foreground_fluff()
    data = png_bytes(downsample())
    assert len(data) <= 1024 * 1024, "entry.png over the 1 MiB gate"
    out = sys.argv[1] if len(sys.argv) > 1 else "/output/entry.png"
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "wb") as fh:
        fh.write(data)
    os.chmod(out, 0o644)
    print(f"wrote {out}: {W}x{H} PNG, {len(data)} bytes")


if __name__ == "__main__":
    main()

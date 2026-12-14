#!/usr/bin/env python3
"""Loaf Achieved variant: a flour-dusted robot hoists a sagging sourdough.

Procedural 1024x1024 PNG, Python standard library only, deterministic.
"""
import math
import os
import struct
import zlib

W = H = 1024
PX = bytearray(W * H * 3)


def clamp(v, lo=0.0, hi=1.0):
    return lo if v < lo else hi if v > hi else v


def mix(a, b, t):
    return (a[0] + (b[0] - a[0]) * t,
            a[1] + (b[1] - a[1]) * t,
            a[2] + (b[2] - a[2]) * t)


def blend(x, y, col, alpha):
    if alpha <= 0.0 or x < 0 or y < 0 or x >= W or y >= H:
        return
    if alpha > 1.0:
        alpha = 1.0
    i = (y * W + x) * 3
    inv = 1.0 - alpha
    PX[i] = int(PX[i] * inv + col[0] * alpha)
    PX[i + 1] = int(PX[i + 1] * inv + col[1] * alpha)
    PX[i + 2] = int(PX[i + 2] * inv + col[2] * alpha)


def vgrad(top, bottom):
    for y in range(H):
        c = mix(top, bottom, y / (H - 1))
        row = bytes((int(c[0]), int(c[1]), int(c[2]))) * W
        PX[y * W * 3:(y + 1) * W * 3] = row


def ellipse(cx, cy, rx, ry, top, bottom=None, alpha=1.0, rot=0.0):
    if bottom is None:
        bottom = top
    cr, sr = math.cos(rot), math.sin(rot)
    ext = math.sqrt((rx * cr) ** 2 + (ry * sr) ** 2) + 2
    exty = math.sqrt((rx * sr) ** 2 + (ry * cr) ** 2) + 2
    x0, x1 = max(0, int(cx - ext)), min(W - 1, int(cx + ext))
    y0, y1 = max(0, int(cy - exty)), min(H - 1, int(cy + exty))
    for y in range(y0, y1 + 1):
        dy = y - cy
        t = clamp((dy / ry + 1.0) / 2.0) if ry else 0.5
        col = mix(top, bottom, t)
        for x in range(x0, x1 + 1):
            dx = x - cx
            u = (dx * cr + dy * sr) / rx
            v = (-dx * sr + dy * cr) / ry
            d = u * u + v * v
            if d < 1.04:
                a = alpha * clamp((1.0 - math.sqrt(d)) * min(rx, ry) / 1.6 + 0.5)
                blend(x, y, col, a)


def soft_ellipse(cx, cy, rx, ry, col, alpha):
    x0, x1 = max(0, int(cx - rx)), min(W - 1, int(cx + rx))
    y0, y1 = max(0, int(cy - ry)), min(H - 1, int(cy + ry))
    for y in range(y0, y1 + 1):
        v = (y - cy) / ry
        for x in range(x0, x1 + 1):
            u = (x - cx) / rx
            d = u * u + v * v
            if d < 1.0:
                blend(x, y, col, alpha * (1.0 - d) ** 1.6)


def rrect(cx, cy, hw, hh, rad, top, bottom=None, alpha=1.0, rot=0.0):
    if bottom is None:
        bottom = top
    cr, sr = math.cos(rot), math.sin(rot)
    ext = math.hypot(hw, hh) + 2
    x0, x1 = max(0, int(cx - ext)), min(W - 1, int(cx + ext))
    y0, y1 = max(0, int(cy - ext)), min(H - 1, int(cy + ext))
    for y in range(y0, y1 + 1):
        dy = y - cy
        for x in range(x0, x1 + 1):
            dx = x - cx
            u = dx * cr + dy * sr
            v = -dx * sr + dy * cr
            qx = abs(u) - (hw - rad)
            qy = abs(v) - (hh - rad)
            d = math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0) - rad
            if d < 1.5:
                col = mix(top, bottom, clamp((v / hh + 1.0) / 2.0))
                blend(x, y, col, alpha * clamp(0.5 - d / 1.6))


def polygon(points, top, bottom=None, alpha=1.0):
    if bottom is None:
        bottom = top
    ys = [p[1] for p in points]
    y0, y1 = max(0, int(min(ys))), min(H - 1, int(max(ys)))
    span = max(1.0, max(ys) - min(ys))
    n = len(points)
    for y in range(y0, y1 + 1):
        nodes = []
        for i in range(n):
            x_a, y_a = points[i]
            x_b, y_b = points[(i + 1) % n]
            if (y_a <= y < y_b) or (y_b <= y < y_a):
                nodes.append(x_a + (y - y_a) * (x_b - x_a) / (y_b - y_a))
        nodes.sort()
        col = mix(top, bottom, clamp((y - min(ys)) / span))
        for i in range(0, len(nodes) - 1, 2):
            xa, xb = int(round(nodes[i])), int(round(nodes[i + 1]))
            for x in range(max(0, xa), min(W - 1, xb) + 1):
                blend(x, y, col, alpha)


def bezier(p0, p1, p2, p3, steps=28):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        s = 1.0 - t
        pts.append((s ** 3 * p0[0] + 3 * s * s * t * p1[0] +
                    3 * s * t * t * p2[0] + t ** 3 * p3[0],
                    s ** 3 * p0[1] + 3 * s * s * t * p1[1] +
                    3 * s * t * t * p2[1] + t ** 3 * p3[1]))
    return pts


def thick_path(points, width, col, alpha=1.0, taper=1.0):
    total = max(1, len(points) - 1)
    for i, (x, y) in enumerate(points):
        r = width * (1.0 - (1.0 - taper) * i / total)
        ellipse(x, y, r, r, col, col, alpha)


def line(x0, y0, x1, y1, width, col, alpha=1.0):
    steps = max(2, int(math.hypot(x1 - x0, y1 - y0) / 3))
    pts = [(x0 + (x1 - x0) * i / steps, y0 + (y1 - y0) * i / steps)
           for i in range(steps + 1)]
    thick_path(pts, width, col, alpha)


def arc(cx, cy, rx, ry, a0, a1, width, col, alpha=1.0):
    steps = max(8, int(abs(a1 - a0) * max(rx, ry) / 3))
    pts = [(cx + rx * math.cos(a0 + (a1 - a0) * i / steps),
            cy + ry * math.sin(a0 + (a1 - a0) * i / steps))
           for i in range(steps + 1)]
    thick_path(pts, width, col, alpha)


def scaled(points, cx, cy, fx, fy):
    return [(cx + (x - cx) * fx, cy + (y - cy) * fy) for x, y in points]


def speckles(seed, count, box, col, alpha, rmax=4.0):
    state = seed
    for _ in range(count):
        state = (state * 1103515245 + 12345) & 0x7FFFFFFF
        fx = state / 0x7FFFFFFF
        state = (state * 1103515245 + 12345) & 0x7FFFFFFF
        fy = state / 0x7FFFFFFF
        state = (state * 1103515245 + 12345) & 0x7FFFFFFF
        r = 1.0 + (state / 0x7FFFFFFF) * rmax
        ellipse(box[0] + fx * (box[2] - box[0]),
                box[1] + fy * (box[3] - box[1]), r, r * 0.8, col, col, alpha)


# Palette: warm bakery cream, terracotta, teal enamel, golden crust.
CREAM = (255, 241, 214)
PAPER = (255, 250, 238)
INK = (74, 44, 38)
TEAL = (38, 122, 120)
TEAL_D = (24, 82, 88)
AMBER = (255, 176, 66)
CRUST = (214, 132, 52)
CRUST_D = (150, 76, 34)
FLOUR = (255, 252, 244)


def kitchen():
    vgrad((246, 205, 150), (176, 92, 58))
    # Big arched window glow behind the hero, like a stage halo.
    ellipse(512, 470, 386, 430, (255, 226, 170), (244, 183, 116))
    ellipse(512, 470, 350, 396, (255, 240, 199), (250, 205, 145))
    soft_ellipse(512, 400, 330, 330, (255, 252, 230), 0.55)
    # Window frame and muntins, kept to the edges of the glow.
    arc(512, 470, 350, 396, math.pi, 2 * math.pi, 7, (146, 84, 52), 0.75)
    line(162, 470, 162, 850, 7, (146, 84, 52), 0.55)
    line(862, 470, 862, 850, 7, (146, 84, 52), 0.55)
    line(512, 78, 512, 300, 5, (170, 108, 66), 0.35)
    # Bunting of warm bulbs in the top corners.
    for side in (-1, 1):
        pts = bezier((512 + side * 500, 26), (512 + side * 360, 118),
                     (512 + side * 250, 96), (512 + side * 150, 40), 24)
        thick_path(pts, 2.5, (110, 62, 44), 0.8)
        for i in range(2, 24, 4):
            x, y = pts[i]
            soft_ellipse(x, y + 16, 30, 30, (255, 205, 110), 0.5)
            ellipse(x, y + 16, 9, 12, (255, 224, 150), (244, 170, 80))
    # Side shelves with jars, deliberately quiet silhouettes.
    for sx in (96, 928):
        rrect(sx, 560, 86, 10, 5, (128, 72, 46), (104, 56, 36))
        for j, (dx, hh, col) in enumerate(((-48, 58, (196, 112, 72)),
                                           (2, 76, (112, 158, 146)),
                                           (50, 50, (226, 176, 104)))):
            rrect(sx + dx, 560 - hh / 2 - 8, 21, hh / 2, 9,
                  mix(col, PAPER, 0.25), col, 0.92)
            rrect(sx + dx, 560 - hh - 12, 15, 7, 4, (122, 70, 44), (122, 70, 44))
    # Counter with plank lines and a warm front face.
    polygon([(0, 842), (1024, 842), (1024, 1024), (0, 1024)],
            (168, 102, 60), (112, 62, 38))
    polygon([(0, 842), (1024, 842), (1024, 872), (0, 872)],
            (205, 140, 84), (176, 110, 64))
    for x in range(90, 1024, 150):
        line(x, 884, x - 26, 1024, 3, (96, 54, 34), 0.45)
    soft_ellipse(512, 900, 430, 66, (70, 36, 26), 0.38)


def robot():
    # Raised arms first, so the body and head overlap their roots.
    for pts in ([(345, 665), (262, 525), (278, 352)],
                [(575, 655), (688, 505), (728, 318)]):
        for a, b in zip(pts, pts[1:]):
            line(a[0], a[1], b[0], b[1], 31, (96, 58, 48))
            line(a[0], a[1], b[0], b[1], 26, (244, 224, 196))
        ellipse(pts[1][0], pts[1][1], 30, 30, (64, 148, 142), TEAL_D)
        ellipse(pts[1][0] - 8, pts[1][1] - 9, 11, 9, (190, 232, 220), (190, 232, 220), 0.8)
    # Tiptoe legs: one planted, one heel kicked up with effort.
    line(408, 812, 396, 878, 25, (96, 58, 48))
    line(408, 812, 396, 878, 20, (232, 210, 182))
    line(522, 806, 566, 856, 25, (96, 58, 48))
    line(522, 806, 566, 856, 20, (232, 210, 182))
    ellipse(388, 892, 58, 24, (196, 84, 58), (146, 56, 40), rot=-0.06)
    ellipse(588, 866, 54, 23, (196, 84, 58), (146, 56, 40), rot=0.5)
    ellipse(372, 882, 24, 9, (255, 205, 170), (255, 205, 170), 0.55, rot=-0.1)
    # Round enamel body leaning away from the loaf's heavy side.
    ellipse(458, 706, 158, 148, (96, 58, 48), (96, 58, 48))
    ellipse(458, 702, 150, 140, (86, 172, 164), (34, 104, 106))
    soft_ellipse(398, 632, 86, 58, (220, 248, 238), 0.5)
    # Neckerchief knot under the chin.
    polygon([(392, 612), (528, 612), (462, 690)], (214, 84, 66), (168, 56, 46))
    ellipse(462, 618, 24, 19, (232, 104, 80), (190, 70, 54))
    # Apron with straps, pocket and a floury handprint.
    polygon([(366, 660), (552, 660), (578, 826), (340, 826)],
            (255, 246, 226), (238, 216, 184))
    line(380, 662, 420, 618, 9, (255, 246, 226))
    line(540, 662, 505, 618, 9, (255, 246, 226))
    rrect(462, 776, 52, 36, 12, (250, 238, 212), (232, 208, 172))
    line(412, 752, 512, 752, 4, (198, 168, 130), 0.8)
    ellipse(512, 706, 21, 25, FLOUR, FLOUR, 0.9, rot=0.3)
    for dx, dy in ((-20, -30), (-7, -38), (7, -38), (19, -28)):
        ellipse(512 + dx, 706 + dy, 7, 13, FLOUR, FLOUR, 0.9, rot=dx / 60)
    speckles(41, 46, (352, 664, 572, 824), FLOUR, 0.75, 3.2)
    # Head: big cream shell, teal ear caps, bent antenna with a flour puff.
    line(352, 356, 316, 292, 10, (96, 58, 48))
    line(352, 356, 316, 292, 7, (150, 104, 78))
    ellipse(310, 284, 22, 22, (255, 196, 92), (226, 140, 52))
    ellipse(302, 276, 8, 7, (255, 244, 205), (255, 244, 205), 0.9)
    ellipse(268, 492, 34, 52, (64, 148, 142), TEAL_D)
    ellipse(652, 492, 34, 52, (64, 148, 142), TEAL_D)
    ellipse(460, 486, 192, 166, (96, 58, 48), (96, 58, 48))
    ellipse(460, 480, 184, 158, (255, 240, 216), (238, 208, 170))
    soft_ellipse(388, 392, 105, 58, (255, 255, 248), 0.65)
    # Dark face screen.
    ellipse(460, 494, 150, 120, (46, 78, 84), (22, 42, 50))
    soft_ellipse(408, 430, 92, 46, (150, 205, 205), 0.28)
    # One wide eye glancing up at the sliding loaf, one proud squint.
    ellipse(398, 472, 25, 34, (255, 196, 92), (240, 138, 44))
    ellipse(406, 458, 10, 13, (255, 248, 220), (255, 248, 220))
    arc(528, 486, 34, 24, math.pi * 1.08, math.pi * 1.92, 10, AMBER)
    arc(398, 424, 34, 18, math.pi * 1.15, math.pi * 1.85, 7, (255, 214, 150), 0.9)
    arc(528, 436, 32, 16, math.pi * 1.15, math.pi * 1.85, 7, (255, 214, 150), 0.9)
    # Open delighted mouth with tongue, rosy cheeks.
    ellipse(464, 554, 27, 20, (112, 44, 44), (88, 32, 36))
    ellipse(464, 565, 16, 9, (244, 130, 138), (226, 104, 118))
    rrect(464, 541, 17, 5, 3, PAPER, PAPER)
    soft_ellipse(352, 532, 34, 20, (255, 150, 138), 0.75)
    soft_ellipse(574, 532, 34, 20, (255, 150, 138), 0.75)
    # Flour battle damage: a white splat across one side of the screen,
    # dusting on the shell, and specks everywhere.
    for x, y, r in ((592, 402, 24), (612, 430, 18), (566, 392, 16)):
        ellipse(x, y, r, r * 0.78, FLOUR, FLOUR, 0.9)
    speckles(7, 60, (292, 338, 632, 622), FLOUR, 0.8, 3.6)
    speckles(13, 26, (330, 400, 600, 600), FLOUR, 0.55, 2.4)


def loaf_and_board():
    # Wooden board tilted under the load, handle hole at the low end.
    board = [(216, 330), (800, 258), (814, 288), (234, 364)]
    polygon(scaled(board, 520, 310, 1.015, 1.14), (96, 58, 48))
    polygon(board, (206, 150, 92), (150, 98, 58))
    line(252, 342, 772, 272, 4, (128, 82, 48), 0.55)
    line(280, 356, 732, 292, 3, (128, 82, 48), 0.4)
    ellipse(258, 344, 13, 9, (96, 58, 36), (96, 58, 36), rot=-0.12)
    # The loaf: a tall proud boule whose right shoulder melts off the board.
    outline = []
    outline += bezier((282, 312), (276, 196), (372, 104), (512, 112))
    outline += bezier((512, 112), (640, 104), (730, 164), (772, 240))
    outline += bezier((772, 240), (876, 254), (920, 330), (898, 402))
    outline += bezier((898, 402), (884, 446), (838, 448), (806, 392))
    outline += bezier((806, 392), (772, 338), (740, 306), (706, 290))
    outline += [(540, 304), (400, 318)]
    polygon(scaled(outline, 560, 250, 1.018, 1.04), (96, 58, 48))
    polygon(outline, (238, 168, 78), CRUST_D)
    # Baked shading: dark belly, warm glow on the dome, pale droop tip.
    soft_ellipse(520, 302, 280, 60, (140, 70, 32), 0.5)
    soft_ellipse(452, 146, 175, 58, (255, 216, 144), 0.65)
    soft_ellipse(848, 352, 62, 84, (250, 198, 122), 0.55)
    soft_ellipse(322, 240, 56, 84, (168, 92, 44), 0.45)
    # Scoring slash opening to pale crumb, plus a smaller side slash.
    slash = bezier((352, 186), (452, 126), (584, 132), (668, 196), 30)
    thick_path(slash, 13, (255, 232, 190), 0.9)
    thick_path(slash, 6, (255, 246, 222), 0.9)
    slash2 = bezier((322, 258), (392, 220), (476, 224), (540, 256), 24)
    thick_path(slash2, 9, (250, 222, 172), 0.85)
    # Flour dusting settled on top, crackle specks on the crust.
    for x, y, rx, ry in ((430, 128, 112, 28), (596, 140, 88, 24),
                         (714, 196, 56, 22), (338, 196, 48, 24)):
        soft_ellipse(x, y, rx, ry, FLOUR, 0.75)
    speckles(23, 90, (282, 108, 900, 410), FLOUR, 0.65, 3.4)
    speckles(29, 70, (290, 130, 880, 400), (146, 76, 36), 0.5, 2.6)
    # Steam curls and one crumb escaping the drooping tip.
    for x0, bend in ((420, -46), (560, 40), (680, -34)):
        pts = bezier((x0, 96), (x0 + bend, 62), (x0 - bend, 40), (x0 + bend // 2, 12), 26)
        thick_path(pts, 9, (255, 250, 240), 0.4, taper=0.45)
    ellipse(862, 482, 13, 11, CRUST, CRUST_D)
    for i, y in enumerate((446, 462)):
        ellipse(866 - i * 3, y, 4, 6, (150, 92, 54), (150, 92, 54), 0.7)
    # Mitten hands gripping the board edge, fingers over the top.
    for hx, hy in ((282, 348), (730, 312)):
        ellipse(hx, hy, 34, 27, (255, 240, 216), (238, 208, 170))
        for dx in (-20, -7, 7, 20):
            ellipse(hx + dx, hy - 26, 9, 15, (255, 240, 216), (238, 208, 170))
        speckles(hx, 14, (hx - 30, hy - 38, hx + 30, hy + 22), FLOUR, 0.85, 2.6)


def flour_and_props():
    # Flour clouds still hanging in the air around the triumph.
    for cx, cy, r in ((196, 300, 44), (238, 262, 34), (164, 352, 36),
                      (842, 214, 34), (886, 262, 28), (330, 884, 40),
                      (620, 896, 44)):
        soft_ellipse(cx, cy, r, r * 0.72, FLOUR, 0.62)
        soft_ellipse(cx - r // 3, cy - r // 4, r // 2, r // 3, FLOUR, 0.7)
    speckles(31, 130, (90, 120, 950, 700), FLOUR, 0.5, 2.8)
    # Tipped flour sack spilling at bottom right.
    rrect(852, 882, 92, 70, 34, (96, 58, 48), (96, 58, 48), rot=-0.08)
    rrect(852, 880, 86, 64, 30, (244, 226, 196), (212, 188, 150), rot=-0.08)
    rrect(848, 830, 82, 24, 18, (255, 248, 232), (238, 220, 190), rot=-0.08)
    soft_ellipse(812, 896, 44, 40, (255, 252, 240), 0.5)
    ellipse(852, 884, 34, 26, (214, 164, 92), (196, 140, 72))
    line(852, 862, 852, 906, 5, (150, 102, 52))
    for dy in (-14, -2, 10):
        line(852, 884 + dy, 832, 872 + dy, 4, (150, 102, 52))
        line(852, 884 + dy, 872, 872 + dy, 4, (150, 102, 52))
    soft_ellipse(760, 938, 92, 26, FLOUR, 0.9)
    speckles(37, 40, (660, 896, 900, 968), FLOUR, 0.85, 3.4)
    # Rolling pin abandoned at bottom left.
    rrect(176, 918, 104, 27, 24, (222, 172, 112), (188, 134, 78), rot=0.1)
    rrect(58, 906, 34, 13, 11, (168, 106, 62), (140, 84, 48), rot=0.1)
    rrect(294, 930, 34, 13, 11, (168, 106, 62), (140, 84, 48), rot=0.1)
    speckles(43, 30, (84, 892, 268, 946), FLOUR, 0.8, 3.0)
    # Sparkles of pride around the loaf.
    for x, y, r in ((238, 168, 17), (788, 128, 14), (928, 420, 13), (150, 470, 12)):
        polygon([(x, y - r), (x + r * 0.28, y - r * 0.28), (x + r, y),
                 (x + r * 0.28, y + r * 0.28), (x, y + r),
                 (x - r * 0.28, y + r * 0.28), (x - r, y),
                 (x - r * 0.28, y - r * 0.28)], (255, 226, 150), (255, 200, 100), 0.92)
    # Gentle vignette to keep the eye in the middle.
    for cx, cy in ((0, 0), (1024, 0), (0, 1024), (1024, 1024)):
        soft_ellipse(cx, cy, 430, 430, (84, 40, 28), 0.3)


def write_png(path):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += PX[y * stride:(y + 1) * stride]

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data +
                struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
           chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    kitchen()
    robot()
    loaf_and_board()
    flour_and_props()
    out = os.environ.get("ENTRY_OUT", "/output/entry.png")
    size = write_png(out)
    print(f"wrote {out}: {W}x{H}, {size} bytes")


if __name__ == "__main__":
    main()

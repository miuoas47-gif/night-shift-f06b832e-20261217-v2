#!/usr/bin/env python3
"""Night Shift Operator - retro-futuristic mission patch emblem.

Pure standard library. Renders a bold circular sleeve patch:
dark navy field, stitched border ring, crescent moon and stars,
a robot operator head, an orbiting satellite, retro horizon
stripes, and crisp block lettering on straight banners.
Writes entry.png (1024x1024) to MAKEFUN_OUTPUT_DIR or /output.
Deterministic: identical bytes on every run.
"""

import math
import os
import struct
import zlib

W = 1024
H = 1024
CX = 512
CY = 512

# Flat screen-print palette
BG = (5, 12, 26)          # near-black navy backdrop
NAVY = (11, 32, 64)       # patch field
NAVY_2 = (16, 45, 86)     # sunburst alternate
CREAM = (244, 233, 210)
ORANGE = (232, 106, 44)
ORANGE_D = (196, 78, 30)
TEAL = (31, 168, 160)
TEAL_D = (18, 110, 108)
YELLOW = (242, 183, 5)
INK = (8, 22, 44)         # lettering / outlines
FACE = (13, 38, 72)

buf = bytearray(bytes(BG) * (W * H))


def _span(y, x0, x1, color):
    if y < 0 or y >= H:
        return
    x0 = max(0, x0)
    x1 = min(W - 1, x1)
    if x1 < x0:
        return
    start = (y * W + x0) * 3
    buf[start:start + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)


def fill_rect(x0, y0, x1, y1, color):
    for y in range(y0, y1 + 1):
        _span(y, x0, x1, color)


def fill_circle(cx, cy, r, color):
    r2 = r * r
    for y in range(cy - r, cy + r + 1):
        dy = y - cy
        dx = int(math.sqrt(max(0, r2 - dy * dy)))
        _span(y, cx - dx, cx + dx, color)


def ring(cx, cy, r_out, r_in, color):
    ro2 = r_out * r_out
    ri2 = r_in * r_in
    for y in range(cy - r_out, cy + r_out + 1):
        dy = y - cy
        dxo = int(math.sqrt(max(0, ro2 - dy * dy)))
        if abs(dy) < r_in:
            dxi = int(math.sqrt(max(0, ri2 - dy * dy)))
            _span(y, cx - dxo, cx - dxi - 1, color)
            _span(y, cx + dxi + 1, cx + dxo, color)
        else:
            _span(y, cx - dxo, cx + dxo, color)


def fill_polygon(points, color):
    ys = [p[1] for p in points]
    y_lo = max(0, int(math.floor(min(ys))))
    y_hi = min(H - 1, int(math.ceil(max(ys))))
    n = len(points)
    for y in range(y_lo, y_hi + 1):
        yc = y + 0.5
        nodes = []
        for i in range(n):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % n]
            if (y1 <= yc < y2) or (y2 <= yc < y1):
                nodes.append(x1 + (yc - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            _span(y, int(math.ceil(nodes[i])), int(math.floor(nodes[i + 1])), color)


def thick_line(x0, y0, x1, y1, width, color):
    dist = math.hypot(x1 - x0, y1 - y0)
    steps = max(1, int(dist * 2))
    r = max(1, width // 2)
    for i in range(steps + 1):
        t = i / steps
        fill_circle(int(round(x0 + (x1 - x0) * t)),
                    int(round(y0 + (y1 - y0) * t)), r, color)


def rounded_rect(x0, y0, x1, y1, rad, color):
    fill_rect(x0 + rad, y0, x1 - rad, y1, color)
    fill_rect(x0, y0 + rad, x1, y1 - rad, color)
    for cx, cy in ((x0 + rad, y0 + rad), (x1 - rad, y0 + rad),
                   (x0 + rad, y1 - rad), (x1 - rad, y1 - rad)):
        fill_circle(cx, cy, rad, color)


def star(cx, cy, r, color):
    """Four-point sparkle star, screen-print style."""
    pts = []
    for i in range(8):
        ang = math.pi / 2 + i * math.pi / 4
        rad = r if i % 2 == 0 else r * 0.32
        pts.append((cx + rad * math.cos(ang), cy - rad * math.sin(ang)))
    fill_polygon(pts, color)


# ---------------------------------------------------------------- font
# Simple 5x7 block font, rows top to bottom, '#' = filled cell.
FONT = {
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "F": ["#####", "#....", "#....", "####.", "#....", "#....", "#...."],
    "G": [".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."],
    "H": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "I": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####"],
    "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    " ": [".....", ".....", ".....", ".....", ".....", ".....", "....."],
}


def text_width(text, scale):
    return len(text) * 6 * scale - scale


def draw_text(text, cx, y_top, scale, color):
    x = cx - text_width(text, scale) // 2
    for ch in text:
        glyph = FONT[ch]
        for row_i, row in enumerate(glyph):
            for col_i, cell in enumerate(row):
                if cell == "#":
                    fill_rect(x + col_i * scale, y_top + row_i * scale,
                              x + (col_i + 1) * scale - 1,
                              y_top + (row_i + 1) * scale - 1, color)
        x += 6 * scale


# ---------------------------------------------------------------- scene
def draw_patch():
    # Patch body: cream rim, orange ring, navy field.
    fill_circle(CX, CY, 502, CREAM)
    fill_circle(CX, CY, 486, ORANGE)
    fill_circle(CX, CY, 438, NAVY)

    # Stitched border: cream dashes running around the orange ring.
    stitch_r = 462
    steps = 720
    for i in range(steps):
        if (i // 12) % 2 == 0:
            ang = 2 * math.pi * i / steps
            x = int(round(CX + stitch_r * math.cos(ang)))
            y = int(round(CY + stitch_r * math.sin(ang)))
            fill_circle(x, y, 7, CREAM)

    # Retro sunburst behind the operator, clipped to the navy field.
    burst_cx, burst_cy = CX, 560
    for k in range(24):
        if k % 2 == 0:
            continue
        a0 = 2 * math.pi * k / 24
        a1 = 2 * math.pi * (k + 1) / 24
        pts = [(burst_cx, burst_cy)]
        for a in (a0, (a0 + a1) / 2, a1):
            pts.append((burst_cx + 620 * math.cos(a),
                        burst_cy + 620 * math.sin(a)))
        fill_polygon(pts, NAVY_2)
    # Clip the burst to the patch: repaint the backdrop outside r=502
    # and restore the rings outside the navy field.
    for y in range(H):
        dy = y - CY
        if abs(dy) <= 502:
            dx = int(math.sqrt(502 * 502 - dy * dy))
            _span(y, 0, CX - dx - 1, BG)
            _span(y, CX + dx + 1, W - 1, BG)
        else:
            _span(y, 0, W - 1, BG)
    ring(CX, CY, 502, 438, ORANGE)
    ring(CX, CY, 502, 487, CREAM)
    for i in range(steps):
        if (i // 12) % 2 == 0:
            ang = 2 * math.pi * i / steps
            x = int(round(CX + stitch_r * math.cos(ang)))
            y = int(round(CY + stitch_r * math.sin(ang)))
            fill_circle(x, y, 7, CREAM)

    # Horizon stripes across the lower field, clipped to the circle.
    stripe_bands = [(648, 676, TEAL), (682, 710, ORANGE),
                    (716, 738, YELLOW), (744, 762, CREAM)]
    for y0, y1, color in stripe_bands:
        for y in range(y0, y1 + 1):
            dy = y - CY
            if abs(dy) < 438:
                dx = int(math.sqrt(438 * 438 - dy * dy))
                _span(y, CX - dx, CX + dx, color)

    # Stars in the night field.
    for sx, sy, sr in [(218, 330, 20), (300, 268, 13), (742, 300, 15),
                       (806, 420, 20), (188, 470, 13), (842, 560, 12),
                       (660, 262, 11), (372, 300, 10)]:
        star(sx, sy, sr, CREAM)
    for sx, sy in [(258, 560), (768, 640), (700, 392), (330, 420),
                   (596, 300), (452, 262), (150, 620), (880, 470)]:
        fill_circle(sx, sy, 6, YELLOW)

    # Orbit path (dashed ellipse) sweeping around the operator,
    # drawn before the moon and head so it passes behind them.
    for i in range(360):
        if (i // 9) % 2 == 0:
            ang = 2 * math.pi * i / 360
            x = CX + 356 * math.cos(ang)
            y = 520 + 150 * math.sin(ang) - 60 * math.cos(ang)
            fill_circle(int(round(x)), int(round(y)), 5, TEAL)

    # Crescent moon, upper left: scanline outer disc minus an offset
    # inner disc, so no cut-out disc shows against the sunburst.
    moon_cx, moon_cy, moon_r = 268, 392, 76
    cut_cx, cut_cy, cut_r = 304, 376, 64
    for y in range(moon_cy - moon_r, moon_cy + moon_r + 1):
        dy = y - moon_cy
        dx = int(math.sqrt(moon_r * moon_r - dy * dy))
        if abs(y - cut_cy) < cut_r:
            cdy = y - cut_cy
            cdx = int(math.sqrt(cut_r * cut_r - cdy * cdy))
            _span(y, moon_cx - dx, cut_cx - cdx - 1, YELLOW)
            _span(y, cut_cx + cdx + 1, moon_cx + dx, YELLOW)
        else:
            _span(y, moon_cx - dx, moon_cx + dx, YELLOW)
    star(356, 458, 16, CREAM)

    # Satellite on the orbit, upper right.
    sat_x, sat_y = 786, 372
    fill_polygon([(sat_x - 96, sat_y - 26), (sat_x - 40, sat_y - 44),
                  (sat_x - 30, sat_y + 6), (sat_x - 86, sat_y + 24)], TEAL)
    fill_polygon([(sat_x + 40, sat_y - 44), (sat_x + 96, sat_y - 26),
                  (sat_x + 86, sat_y + 24), (sat_x + 30, sat_y + 6)], TEAL)
    for off in (-72, -54):
        thick_line(sat_x + off, sat_y - 34, sat_x + off + 10, sat_y + 16, 5, NAVY)
        thick_line(sat_x - off, sat_y - 34, sat_x - off - 10, sat_y + 16, 5, NAVY)
    rounded_rect(sat_x - 34, sat_y - 40, sat_x + 34, sat_y + 40, 12, CREAM)
    fill_circle(sat_x, sat_y - 8, 15, ORANGE)
    fill_rect(sat_x - 20, sat_y + 16, sat_x + 20, sat_y + 26, NAVY)

    # Shoulders / torso trapezoid over the horizon stripes.
    fill_polygon([(356, 788), (412, 664), (612, 664), (668, 788)], TEAL_D)
    fill_polygon([(356, 788), (412, 664), (448, 664), (404, 788)], TEAL)
    # Chest badge: cream ring with a star, low on the uniform.
    fill_circle(CX, 742, 30, CREAM)
    fill_circle(CX, 742, 22, TEAL_D)
    star(CX, 742, 15, YELLOW)

    # Neck and a neat V collar under the chin.
    fill_rect(478, 620, 546, 676, ORANGE)
    fill_polygon([(452, 664), (512, 716), (488, 664)], CREAM)
    fill_polygon([(572, 664), (512, 716), (536, 664)], CREAM)

    # Ear caps (headphones) behind the head.
    rounded_rect(330, 452, 386, 574, 24, ORANGE)
    rounded_rect(638, 452, 694, 574, 24, ORANGE)
    fill_rect(348, 486, 368, 540, ORANGE_D)
    fill_rect(656, 486, 676, 540, ORANGE_D)

    # Robot head: cream shell, navy face plate.
    rounded_rect(368, 356, 656, 646, 72, CREAM)
    rounded_rect(398, 392, 626, 612, 54, FACE)

    # Antenna with signal ball.
    thick_line(CX, 356, CX, 292, 14, CREAM)
    fill_circle(CX, 278, 24, ORANGE)
    fill_circle(CX - 7, 270, 8, CREAM)
    # signal arcs flanking the ball, kept clear of the top banner
    for r_arc in (42, 60):
        for i in range(26):
            ang = math.radians(150 + i * 3.0)
            x = CX + r_arc * math.cos(ang)
            y = 278 + r_arc * math.sin(ang)
            fill_circle(int(round(x)), int(round(y)), 5, TEAL)
            ang2 = math.radians(30 - i * 3.0)
            x2 = CX + r_arc * math.cos(ang2)
            y2 = 278 + r_arc * math.sin(ang2)
            fill_circle(int(round(x2)), int(round(y2)), 5, TEAL)

    # Eyes: big glowing teal ovals with cream pupils.
    for ex in (462, 562):
        fill_circle(ex, 486, 34, TEAL)
        fill_circle(ex, 486, 17, CREAM)
        fill_circle(ex, 486, 8, INK)
    # Brow bar.
    fill_rect(428, 430, 596, 446, ORANGE)

    # Mouth: speaker grille slits.
    for i in range(4):
        y = 548 + i * 16
        fill_rect(462, y, 562, y + 8, TEAL)
    # Cheek lights.
    fill_circle(430, 552, 10, ORANGE)
    fill_circle(594, 552, 10, ORANGE)

    # ---------------------------------------------------------- banners
    # Top banner: cream ribbon, navy block lettering.
    fill_polygon([(96, 128), (928, 128), (928, 248), (96, 248)], INK)
    fill_polygon([(108, 140), (916, 140), (916, 236), (108, 236)], CREAM)
    # ribbon fold notches
    fill_polygon([(96, 128), (140, 188), (96, 248)], ORANGE)
    fill_polygon([(928, 128), (884, 188), (928, 248)], ORANGE)
    draw_text("NIGHT SHIFT", CX, 152, 10, INK)

    # Bottom banner: orange ribbon, cream block lettering.
    fill_polygon([(150, 792), (874, 792), (874, 912), (150, 912)], INK)
    fill_polygon([(162, 804), (862, 804), (862, 900), (162, 900)], ORANGE)
    fill_polygon([(150, 792), (192, 852), (150, 912)], TEAL)
    fill_polygon([(874, 792), (832, 852), (874, 912)], TEAL)
    draw_text("OPERATOR", CX, 816, 10, CREAM)
    # small stars flanking the bottom word
    star(252, 852, 17, CREAM)
    star(772, 852, 17, CREAM)


def write_png(path):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw.extend(buf[y * stride:(y + 1) * stride])

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    draw_patch()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "entry.png")
    write_png(out_path)
    os.chmod(out_path, 0o644)


if __name__ == "__main__":
    main()

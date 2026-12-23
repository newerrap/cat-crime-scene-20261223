#!/usr/bin/env python3
"""
Cat Crime Scene: Wordless Comedy
---------------------------------
Renders a single 1024x1024 PNG: a detective cat stands over the scene of its
own crime (an overturned fish bowl, treats scattered everywhere), magnifying
glass in paw, pretending to investigate the mess it obviously made. Paw
prints lead away from the wreckage, caution tape frames the scene, and a
hard spotlight picks out the cat like a stage interrogation. No text, no
captions -- the joke is staged entirely through posture, props and light.

This renderer uses ONLY the Python standard library: all drawing primitives
(ellipse/polygon/line fill, alpha compositing, Gaussian-style box blur for
the spotlight glow) are hand-written over a flat RGB bytearray, and the PNG
file itself is encoded manually (zlib deflate + PNG chunk/CRC framing via
the `struct`/`zlib`/`binascii` modules). No Pillow/PIL import anywhere.

Output: /output/entry.png (PNG, 1024x1024, well under 1 MiB).
"""

import math
import os
import random
import struct
import zlib

W = H = 1024
OUT_DIR = "/output"
OUT_PATH = os.path.join(OUT_DIR, "entry.png")

random.seed(1337)


# ---------------------------------------------------------------------------
# framebuffer: flat bytearray, 3 bytes/pixel (RGB), row-major
# ---------------------------------------------------------------------------

class Canvas:
    __slots__ = ("w", "h", "buf")

    def __init__(self, w, h, bg=(0, 0, 0)):
        self.w = w
        self.h = h
        row = bytes(bg) * w
        self.buf = bytearray(row * h)

    def set_px(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.buf[i] = color[0]
            self.buf[i + 1] = color[1]
            self.buf[i + 2] = color[2]

    def blend_px(self, x, y, color, alpha):
        """alpha in 0..255"""
        if not (0 <= x < self.w and 0 <= y < self.h) or alpha <= 0:
            return
        if alpha >= 255:
            self.set_px(x, y, color)
            return
        i = (y * self.w + x) * 3
        buf = self.buf
        a = alpha / 255.0
        buf[i] = int(buf[i] * (1 - a) + color[0] * a)
        buf[i + 1] = int(buf[i + 1] * (1 - a) + color[1] * a)
        buf[i + 2] = int(buf[i + 2] * (1 - a) + color[2] * a)

    def get_px(self, x, y):
        i = (y * self.w + x) * 3
        return (self.buf[i], self.buf[i + 1], self.buf[i + 2])

    def hline(self, x0, x1, y, color, alpha=255):
        if x1 < x0:
            x0, x1 = x1, x0
        for x in range(max(0, x0), min(self.w, x1 + 1)):
            self.blend_px(x, y, color, alpha)

    def rect(self, x0, y0, x1, y1, color, alpha=255):
        if x1 < x0:
            x0, x1 = x1, x0
        if y1 < y0:
            y0, y1 = y1, y0
        for y in range(max(0, y0), min(self.h, y1 + 1)):
            self.hline(x0, x1, y, color, alpha)

    def line(self, x0, y0, x1, y1, color, width=1, alpha=255):
        x0, y0, x1, y1 = int(round(x0)), int(round(y0)), int(round(x1)), int(round(y1))
        dx = x1 - x0
        dy = y1 - y0
        steps = max(abs(dx), abs(dy), 1)
        r = max(1, width) / 2.0
        ir = int(math.ceil(r))
        for i in range(steps + 1):
            t = i / steps
            px = x0 + dx * t
            py = y0 + dy * t
            if ir <= 1:
                self.blend_px(int(round(px)), int(round(py)), color, alpha)
            else:
                self.fill_ellipse(px, py, r, r, color, alpha)

    def fill_ellipse(self, cx, cy, rx, ry, color, alpha=255):
        if rx <= 0 or ry <= 0:
            return
        x0 = int(math.floor(cx - rx))
        x1 = int(math.ceil(cx + rx))
        y0 = int(math.floor(cy - ry))
        y1 = int(math.ceil(cy + ry))
        rx2 = rx * rx
        ry2 = ry * ry
        for y in range(max(0, y0), min(self.h, y1 + 1)):
            dy = (y + 0.5 - cy)
            term = 1 - (dy * dy) / ry2
            if term < 0:
                continue
            dx = rx * math.sqrt(term)
            self.hline(int(round(cx - dx)), int(round(cx + dx)), y, color, alpha)

    def ellipse_outline(self, cx, cy, rx, ry, color, width=2, alpha=255):
        steps = max(64, int((rx + ry)))
        for i in range(steps):
            a = 2 * math.pi * i / steps
            x = cx + rx * math.cos(a)
            y = cy + ry * math.sin(a)
            self.fill_ellipse(x, y, max(1, width / 2.0), max(1, width / 2.0), color, alpha)

    def polygon(self, pts, color, alpha=255):
        """Scanline polygon fill (even-odd), pts = [(x,y), ...]."""
        if len(pts) < 3:
            return
        ys = [p[1] for p in pts]
        y0 = max(0, int(math.floor(min(ys))))
        y1 = min(self.h - 1, int(math.ceil(max(ys))))
        n = len(pts)
        for y in range(y0, y1 + 1):
            yc = y + 0.5
            xs = []
            for i in range(n):
                x1_, y1_ = pts[i]
                x2_, y2_ = pts[(i + 1) % n]
                if (y1_ <= yc < y2_) or (y2_ <= yc < y1_):
                    t = (yc - y1_) / (y2_ - y1_)
                    xs.append(x1_ + t * (x2_ - x1_))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.hline(int(round(xs[i])), int(round(xs[i + 1])), y, color, alpha)

    def polygon_outline(self, pts, color, width=2, alpha=255):
        n = len(pts)
        for i in range(n):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % n]
            self.line(x0, y0, x1, y1, color, width=width, alpha=alpha)

    def box_blur(self, radius):
        """In-place separable box blur, approximating a soft Gaussian glow."""
        if radius <= 0:
            return
        w, h, buf = self.w, self.h, self.buf
        for _ in range(2):
            # horizontal pass
            out = bytearray(len(buf))
            for y in range(h):
                row_off = y * w * 3
                for c in range(3):
                    acc = 0
                    win = 2 * radius + 1
                    for x in range(-radius, radius + 1):
                        xi = min(max(x, 0), w - 1)
                        acc += buf[row_off + xi * 3 + c]
                    out[row_off + c] = acc // win
                    for x in range(1, w):
                        x_add = min(x + radius, w - 1)
                        x_sub = max(x - radius - 1, 0)
                        acc += buf[row_off + x_add * 3 + c] - buf[row_off + x_sub * 3 + c]
                        out[row_off + x * 3 + c] = max(0, min(255, acc // win))
            buf = out
            # vertical pass
            out2 = bytearray(len(buf))
            for x in range(w):
                for c in range(3):
                    col_base = x * 3 + c
                    acc = 0
                    win = 2 * radius + 1
                    for y in range(-radius, radius + 1):
                        yi = min(max(y, 0), h - 1)
                        acc += buf[yi * w * 3 + col_base]
                    out2[col_base] = acc // win
                    for y in range(1, h):
                        y_add = min(y + radius, h - 1)
                        y_sub = max(y - radius - 1, 0)
                        acc += buf[y_add * w * 3 + col_base] - buf[y_sub * w * 3 + col_base]
                        out2[y * w * 3 + col_base] = max(0, min(255, acc // win))
            buf = out2
        self.buf = buf

    def save_png(self, path):
        """Encode this RGB canvas as a PNG using only zlib + struct (stdlib)."""
        w, h = self.w, self.h
        raw = bytearray()
        stride = w * 3
        for y in range(h):
            raw.append(0)  # filter type 0 (None) per scanline
            start = y * stride
            raw += self.buf[start:start + stride]
        compressed = zlib.compress(bytes(raw), 9)

        def chunk(tag, data):
            out = struct.pack(">I", len(data))
            out += tag + data
            crc = zlib.crc32(tag + data) & 0xffffffff
            out += struct.pack(">I", crc)
            return out

        sig = b"\x89PNG\r\n\x1a\n"
        ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)  # 8-bit, color type 2 = RGB
        png = sig + chunk(b"IHDR", ihdr) + chunk(b"IDAT", compressed) + chunk(b"IEND", b"")
        with open(path, "wb") as f:
            f.write(png)


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------

def lerp(a, b, t):
    return a + (b - a) * t


def lerp_color(c1, c2, t):
    return tuple(int(lerp(c1[i], c2[i], t)) for i in range(3))


def vertical_gradient(cv, box, top_color, bottom_color):
    x0, y0, x1, y1 = box
    height = y1 - y0
    for i in range(height):
        t = i / max(1, height - 1)
        cv.hline(x0, x1, y0 + i, lerp_color(top_color, bottom_color, t))


def radial_spotlight(cv, center, radius, color, max_alpha):
    """Additively blend a soft radial glow straight onto the canvas."""
    cx, cy = center
    steps = 48
    for i in range(steps, 0, -1):
        t = i / steps
        r = radius * t
        alpha = int(max_alpha * (1 - t) ** 1.6)
        if alpha <= 0:
            continue
        cv.fill_ellipse(cx, cy, r, r, color, alpha)


def paw_print(cv, cx, cy, scale=1.0, angle=0.0, color=(40, 32, 30), alpha=180):
    def rot(px, py):
        rad = math.radians(angle)
        dx, dy = px - cx, py - cy
        rx = dx * math.cos(rad) - dy * math.sin(rad)
        ry = dx * math.sin(rad) + dy * math.cos(rad)
        return cx + rx, cy + ry

    pad_w, pad_h = 30 * scale, 24 * scale
    pad_cx, pad_cy = rot(cx, cy + 10 * scale)
    cv.fill_ellipse(pad_cx, pad_cy, pad_w / 2, pad_h / 2, color, alpha)

    toe_positions = [(-16, -16), (-5.5, -22), (5.5, -22), (16, -16)]
    for (ox, oy) in toe_positions:
        tx, ty = cx + ox * scale, cy + oy * scale
        rx, ry = rot(tx, ty)
        r = 8.5 * scale
        cv.fill_ellipse(rx, ry, r, r, color, alpha)


def soft_shadow(cv, cx, cy, rx, ry, alpha=70):
    cv.fill_ellipse(cx, cy, rx, ry, (0, 0, 0), alpha)


# ---------------------------------------------------------------------------
# scene pieces
# ---------------------------------------------------------------------------

def draw_wall_and_floor(cv):
    vertical_gradient(cv, (0, 0, W, 560), (58, 50, 66), (86, 74, 92))
    draw_floor_region(cv)


def draw_floor_region(cv):
    plank_h = 56
    base = (118, 92, 72)
    y0 = 540
    for i, y in enumerate(range(0, H - y0, plank_h)):
        shade = 1.0 if i % 2 == 0 else 0.90
        col = tuple(int(c * shade) for c in base)
        cv.rect(0, y0 + y, W, y0 + y + plank_h - 4, col)
        cv.hline(0, W, y0 + y + plank_h - 3, (66, 50, 38))
        seam_x = (i * 211 + 40) % W
        cv.line(seam_x, y0 + y, seam_x, y0 + y + plank_h - 4, (96, 74, 56), width=2)


def draw_baseboard(cv):
    cv.rect(0, 530, W, 556, (40, 34, 46))
    cv.hline(0, W, 556, (20, 16, 26))
    cv.hline(0, W, 557, (20, 16, 26))


def draw_caution_tape(cv, y, band_h=90):
    """Yellow/black hazard tape band across the full width."""
    cv.rect(0, y, W, y + band_h, (235, 180, 30))
    stripe_w = 46
    x = -stripe_w
    while x < W + band_h:
        pts = [(x, y), (x + stripe_w, y), (x + stripe_w - band_h, y + band_h), (x - band_h, y + band_h)]
        cv.polygon(pts, (25, 22, 20))
        x += stripe_w * 2
    cv.hline(0, W, y + 6, (25, 22, 20), alpha=180)
    cv.hline(0, W, y + band_h - 6, (25, 22, 20), alpha=180)


def draw_fishbowl_wreckage(cv, cx, base_y):
    puddle_pts = []
    n = 26
    for i in range(n):
        ang = 2 * math.pi * i / n
        rx = 150 + random.uniform(-18, 22)
        ry = 70 + random.uniform(-10, 14)
        puddle_pts.append((cx + math.cos(ang) * rx, base_y + 18 + math.sin(ang) * ry))
    cv.polygon(puddle_pts, (40, 150, 185), alpha=210)

    for _ in range(5):
        hx = cx + random.uniform(-110, 110)
        hy = base_y + random.uniform(-10, 30)
        cv.fill_ellipse(hx, hy, 10, 4, (170, 225, 235), alpha=150)

    bowl_cx, bowl_cy = cx - 60, base_y - 10
    cv.ellipse_outline(bowl_cx, bowl_cy, 95, 70, (30, 110, 130), width=7, alpha=255)
    cv.fill_ellipse(bowl_cx, bowl_cy, 93, 68, (60, 150, 175), alpha=130)
    cv.ellipse_outline(bowl_cx + 76, bowl_cy, 41, 38, (20, 90, 108), width=6, alpha=255)
    cv.line(bowl_cx - 55, bowl_cy - 40, bowl_cx - 15, bowl_cy - 55, (235, 250, 252), width=6, alpha=190)

    for _ in range(10):
        px = bowl_cx + random.uniform(-70, 90)
        py = bowl_cy + random.uniform(20, 70)
        r = random.uniform(3, 7)
        shade = random.choice([(150, 120, 95), (170, 140, 110), (120, 95, 75)])
        cv.fill_ellipse(px, py, r, r, shade)

    fish_positions = [
        (cx + 140, base_y + 40, 0.9, -20),
        (cx + 210, base_y + 10, 0.7, 35),
        (cx + 60, base_y + 95, 0.8, 70),
        (cx - 170, base_y + 60, 0.75, 160),
        (cx + 260, base_y + 80, 0.6, -40),
    ]
    for (fx, fy, scale, ang) in fish_positions:
        draw_fish_treat(cv, fx, fy, scale, ang)


def draw_fish_treat(cv, cx, cy, scale, angle):
    rad = math.radians(angle)

    def rot(px, py):
        dx, dy = px - cx, py - cy
        rx = dx * math.cos(rad) - dy * math.sin(rad)
        ry = dx * math.sin(rad) + dy * math.cos(rad)
        return cx + rx, cy + ry

    length = 46 * scale
    width = 20 * scale
    body = [
        (cx - length / 2, cy),
        (cx - length / 6, cy - width / 2),
        (cx + length / 3, cy - width / 3),
        (cx + length / 2, cy),
        (cx + length / 3, cy + width / 3),
        (cx - length / 6, cy + width / 2),
    ]
    body = [rot(x, y) for x, y in body]
    cv.polygon(body, (214, 150, 70))
    cv.polygon_outline(body, (150, 100, 40), width=2)
    tail = [(cx - length / 2, cy), (cx - length / 2 - 16 * scale, cy - 14 * scale),
            (cx - length / 2 - 16 * scale, cy + 14 * scale)]
    tail = [rot(x, y) for x, y in tail]
    cv.polygon(tail, (214, 150, 70))
    cv.polygon_outline(tail, (150, 100, 40), width=2)
    eye = rot(cx + length / 3, cy - 2)
    cv.fill_ellipse(eye[0], eye[1], 2.4, 2.4, (60, 30, 10))


def draw_paw_trail(cv, start, end, n=7, scale=1.0):
    sx, sy = start
    ex, ey = end
    for i in range(n):
        t = i / (n - 1)
        x = lerp(sx, ex, t)
        y = lerp(sy, ey, t)
        side = 1 if i % 2 == 0 else -1
        x += side * 26
        heading = math.degrees(math.atan2(ey - sy, ex - sx)) + 90
        fade = int(190 * (1 - 0.55 * t))
        paw_print(cv, x, y, scale=scale * (1.0 - 0.1 * t), angle=heading,
                  color=(45, 35, 32), alpha=max(60, fade))


# ---------------------------------------------------------------------------
# the cat (detective, magnifying glass, deerstalker hat)
# ---------------------------------------------------------------------------

def draw_cat(cv, cx, cy, scale=1.0):
    fur_main = (72, 70, 92)
    fur_dark = (50, 48, 66)
    fur_light = (102, 98, 124)
    cream = (235, 222, 196)

    def S(v):
        return v * scale

    soft_shadow(cv, cx, cy + S(167), S(150), S(18), alpha=90)

    tail_pts = [
        (cx + S(95), cy + S(120)),
        (cx + S(170), cy + S(100)),
        (cx + S(205), cy + S(40)),
        (cx + S(175), cy - S(5)),
        (cx + S(140), cy + S(15)),
        (cx + S(160), cy + S(55)),
        (cx + S(120), cy + S(95)),
    ]
    cv.polygon(tail_pts, fur_main)
    cv.fill_ellipse(cx + S(173), cy - S(2), S(23), S(20), fur_dark)

    body_cx, body_cy = cx, cy + S(45)
    cv.fill_ellipse(body_cx, body_cy, S(110), S(105), fur_main)
    cv.fill_ellipse(cx, cy + S(65), S(55), S(75), cream)

    cv.fill_ellipse(cx - S(26), cy + S(139), S(20), S(21), cream)
    cv.fill_ellipse(cx + S(26), cy + S(139), S(20), S(21), cream)
    cv.fill_ellipse(cx - S(26), cy + S(145), S(20), S(5), (210, 196, 170))
    cv.fill_ellipse(cx + S(26), cy + S(145), S(20), S(5), (210, 196, 170))

    head_cy = cy - S(95)
    cv.fill_ellipse(cx, head_cy, S(85), S(78), fur_main)

    left_ear = [(cx - S(70), head_cy - S(60)), (cx - S(100), head_cy - S(140)), (cx - S(25), head_cy - S(95))]
    right_ear = [(cx + S(70), head_cy - S(60)), (cx + S(100), head_cy - S(140)), (cx + S(25), head_cy - S(95))]
    cv.polygon(left_ear, fur_main)
    cv.polygon(right_ear, fur_main)
    inner_l = [(cx - S(72), head_cy - S(68)), (cx - S(90), head_cy - S(122)), (cx - S(42), head_cy - S(92))]
    inner_r = [(cx + S(72), head_cy - S(68)), (cx + S(90), head_cy - S(122)), (cx + S(42), head_cy - S(92))]
    cv.polygon(inner_l, (150, 110, 120))
    cv.polygon(inner_r, (150, 110, 120))

    cv.fill_ellipse(cx, head_cy + S(40), S(50), S(30), cream)

    eye_y = head_cy - S(6)
    cv.fill_ellipse(cx - S(28), eye_y + S(2), S(18), S(12), (235, 225, 120))
    cv.fill_ellipse(cx + S(28), eye_y + S(2), S(18), S(12), (235, 225, 120))
    cv.fill_ellipse(cx - S(27), eye_y + S(2), S(3), S(6), (20, 20, 20))
    cv.fill_ellipse(cx + S(27), eye_y + S(2), S(3), S(6), (20, 20, 20))
    cv.line(cx - S(47), eye_y - S(9), cx - S(9), eye_y - S(13), fur_dark, width=int(max(2, S(4))))
    cv.line(cx + S(9), eye_y - S(13), cx + S(47), eye_y - S(9), fur_dark, width=int(max(2, S(4))))

    nose_y = head_cy + S(26)
    cv.polygon([(cx - S(8), nose_y), (cx + S(8), nose_y), (cx, nose_y + S(10))], (170, 110, 120))
    cv.line(cx - S(18), nose_y + S(10), cx, nose_y + S(22), (40, 36, 34), width=int(max(2, S(3))))
    cv.line(cx, nose_y + S(22), cx + S(18), nose_y + S(10), (40, 36, 34), width=int(max(2, S(3))))

    for dy in (-10, 0, 10):
        cv.line(cx - S(48), nose_y + S(dy * 0.6), cx - S(100), nose_y + S(dy), (230, 230, 230), width=2, alpha=200)
        cv.line(cx + S(48), nose_y + S(dy * 0.6), cx + S(100), nose_y + S(dy), (230, 230, 230), width=2, alpha=200)

    hat_cy = head_cy - S(62)
    cv.fill_ellipse(cx, hat_cy + S(4), S(80), S(22), (96, 64, 44))
    cv.fill_ellipse(cx, hat_cy - S(26), S(66), S(32), (118, 80, 54))
    cv.fill_ellipse(cx, hat_cy - S(44), S(66), S(14), (96, 64, 44))
    cv.polygon([(cx - S(78), hat_cy + S(2)), (cx - S(40), hat_cy - S(6)), (cx - S(40), hat_cy + S(20))],
               (96, 64, 44))
    cv.polygon([(cx + S(78), hat_cy + S(2)), (cx + S(40), hat_cy - S(6)), (cx + S(40), hat_cy + S(20))],
               (96, 64, 44))

    glass_cx, glass_cy = cx + S(150), cy - S(70)
    handle_end = (cx + S(90), cy + S(10))
    cv.line(glass_cx + S(26), glass_cy + S(26), handle_end[0], handle_end[1], (70, 46, 30),
            width=int(max(4, S(10))))
    cv.fill_ellipse(glass_cx, glass_cy, S(46), S(46), (190, 225, 235), alpha=110)
    cv.ellipse_outline(glass_cx, glass_cy, S(46), S(46), (40, 32, 26), width=int(max(3, S(6))))
    cv.ellipse_outline(glass_cx, glass_cy, S(44), S(44), (230, 240, 245), width=int(max(1, S(2))), alpha=160)
    cv.fill_ellipse(handle_end[0], handle_end[1], S(22), S(18), fur_main)

    for _ in range(14):
        tx = cx + random.uniform(-80, 80) * scale
        ty = cy + random.uniform(-150, 120) * scale
        cv.line(tx, ty, tx + random.uniform(-6, 6), ty - random.uniform(4, 10), fur_light, width=1)


# ---------------------------------------------------------------------------
# main composition
# ---------------------------------------------------------------------------

def render():
    cv = Canvas(W, H, bg=(60, 52, 68))
    draw_wall_and_floor(cv)
    draw_baseboard(cv)

    floor_y = 790
    draw_fishbowl_wreckage(cv, cx=W // 2 + 290, base_y=floor_y)

    draw_paw_trail(cv, (W // 2 + 420, floor_y + 60), (W - 60, H - 80), n=5, scale=1.1)
    draw_paw_trail(cv, (W // 2 + 60, floor_y + 90), (W // 2 + 260, floor_y - 40), n=4, scale=0.95)

    draw_cat(cv, cx=W // 2 - 270, cy=740, scale=1.15)

    # dramatic interrogation spotlight, widened to wash over both the cat's
    # face (the suspect) and the wreckage beside it (the evidence) so the
    # whole gag reads as one clearly lit stage rather than one blown-up subject
    radial_spotlight(cv, center=(W // 2, 680), radius=680, color=(255, 248, 210), max_alpha=95)
    radial_spotlight(cv, center=(W // 2 - 270, 600), radius=260, color=(255, 252, 225), max_alpha=65)
    radial_spotlight(cv, center=(W // 2 + 290, 790), radius=260, color=(255, 252, 225), max_alpha=55)

    # vignette: darken the corners to focus the eye on the lit stage
    vignette = Canvas(W, H, bg=(0, 0, 0))
    # start from a copy of the rendered scene so we can blend a dark frame on top
    for i in range(40, 0, -1):
        t = i / 40
        alpha = int(120 * t * t)
        inset = int((1 - t) * 520)
        if alpha <= 0:
            continue
        cv.rect(inset, inset, inset + 14, H - inset, (5, 4, 10), alpha=alpha)
        cv.rect(W - inset - 14, inset, W - inset, H - inset, (5, 4, 10), alpha=alpha)
        cv.rect(inset, inset, W - inset, inset + 14, (5, 4, 10), alpha=alpha)
        cv.rect(inset, H - inset - 14, W - inset, H - inset, (5, 4, 10), alpha=alpha)

    # caution tape bands, framing the scene without crowding the dark corners
    draw_caution_tape(cv, y=118)
    draw_caution_tape(cv, y=916)

    return cv


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    cv = render()
    cv.save_png(OUT_PATH)
    size = os.path.getsize(OUT_PATH)
    print(f"Saved {OUT_PATH}: {cv.w}x{cv.h} px, {size} bytes")


if __name__ == "__main__":
    main()

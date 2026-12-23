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

Output: /output/entry.png (PNG, 1024x1024, well under 1 MiB).
"""

import math
import os
import random
from PIL import Image, ImageDraw, ImageFilter

W = H = 1024
OUT_DIR = "/output"
OUT_PATH = os.path.join(OUT_DIR, "entry.png")

random.seed(1337)


# ---------------------------------------------------------------------------
# small drawing helpers
# ---------------------------------------------------------------------------

def lerp(a, b, t):
    return a + (b - a) * t


def lerp_color(c1, c2, t):
    return tuple(int(lerp(c1[i], c2[i], t)) for i in range(3))


def vertical_gradient(draw, box, top_color, bottom_color):
    x0, y0, x1, y1 = box
    height = y1 - y0
    for i in range(height):
        t = i / max(1, height - 1)
        draw.line([(x0, y0 + i), (x1, y0 + i)], fill=lerp_color(top_color, bottom_color, t))


def radial_spotlight(size, center, radius, color, max_alpha):
    """Return an RGBA layer with a soft radial glow."""
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx, cy = center
    steps = 60
    for i in range(steps, 0, -1):
        t = i / steps
        r = radius * t
        alpha = int(max_alpha * (1 - t) ** 1.6)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(*color, alpha))
    return layer


def paw_print(draw, cx, cy, scale=1.0, angle=0.0, color=(40, 32, 30, 180)):
    """Draw a single cat paw print made of one pad + four toes, rotated."""
    def rot(px, py):
        rad = math.radians(angle)
        dx, dy = px - cx, py - cy
        rx = dx * math.cos(rad) - dy * math.sin(rad)
        ry = dx * math.sin(rad) + dy * math.cos(rad)
        return cx + rx, cy + ry

    pad_w, pad_h = 30 * scale, 24 * scale
    bbox = [cx - pad_w / 2, cy - pad_h / 2 + 10 * scale, cx + pad_w / 2, cy + pad_h / 2 + 10 * scale]
    corners = [(bbox[0], bbox[1]), (bbox[2], bbox[1]), (bbox[2], bbox[3]), (bbox[0], bbox[3])]
    poly = [rot(x, y) for x, y in corners]
    draw.ellipse([min(p[0] for p in poly), min(p[1] for p in poly),
                  max(p[0] for p in poly), max(p[1] for p in poly)], fill=color)

    toe_positions = [(-16, -16), (-5.5, -22), (5.5, -22), (16, -16)]
    for (ox, oy) in toe_positions:
        tx, ty = cx + ox * scale, cy + oy * scale
        rx, ry = rot(tx, ty)
        r = 8.5 * scale
        draw.ellipse([rx - r, ry - r, rx + r, ry + r], fill=color)


def soft_shadow(draw, box, color=(0, 0, 0, 70)):
    draw.ellipse(box, fill=color)


# ---------------------------------------------------------------------------
# scene pieces
# ---------------------------------------------------------------------------

def draw_floorboards(draw):
    plank_h = 64
    base = (120, 96, 78)
    for i, y in enumerate(range(0, H, plank_h)):
        shade = 1.0 if i % 2 == 0 else 0.92
        col = tuple(int(c * shade) for c in base)
        draw.rectangle([0, y, W, y + plank_h - 4], fill=col)
        draw.line([(0, y + plank_h - 3), (W, y + plank_h - 3)], fill=(70, 54, 42), width=3)
        # subtle plank seams
        seam_x = (i * 137) % W
        draw.line([(seam_x, y), (seam_x, y + plank_h - 4)], fill=(95, 74, 58), width=2)


def draw_wall_and_floor(img):
    draw = ImageDraw.Draw(img)
    vertical_gradient(draw, (0, 0, W, 560), (58, 50, 66), (86, 74, 92))
    draw_floor_region(img)


def draw_floor_region(img):
    floor = Image.new("RGB", (W, H - 540))
    fd = ImageDraw.Draw(floor)
    plank_h = 56
    base = (118, 92, 72)
    for i, y in enumerate(range(0, floor.height, plank_h)):
        shade = 1.0 if i % 2 == 0 else 0.90
        col = tuple(int(c * shade) for c in base)
        fd.rectangle([0, y, W, y + plank_h - 4], fill=col)
        fd.line([(0, y + plank_h - 3), (W, y + plank_h - 3)], fill=(66, 50, 38), width=2)
        seam_x = (i * 211 + 40) % W
        fd.line([(seam_x, y), (seam_x, y + plank_h - 4)], fill=(96, 74, 56), width=2)
    img.paste(floor, (0, 540))


def draw_baseboard(draw):
    draw.rectangle([0, 530, W, 556], fill=(40, 34, 46))
    draw.line([(0, 556), (W, 556)], fill=(20, 16, 26), width=4)


def draw_caution_tape(img, y, wobble, label_gap=46):
    """Diagonal yellow/black hazard tape band across the image, slightly sagging."""
    tape = Image.new("RGBA", (W, 130), (0, 0, 0, 0))
    td = ImageDraw.Draw(tape)
    band_h = 130
    td.rectangle([0, 0, W, band_h], fill=(235, 180, 30, 255))
    stripe_w = 46
    offset = 0
    x = -stripe_w
    while x < W + band_h:
        pts = [(x, 0), (x + stripe_w, 0), (x + stripe_w - band_h, band_h), (x - band_h, band_h)]
        td.polygon(pts, fill=(25, 22, 20, 255))
        x += stripe_w * 2
    # thin edge lines for a printed-tape look
    td.line([(0, 6), (W, 6)], fill=(25, 22, 20, 180), width=3)
    td.line([(0, band_h - 6), (W, band_h - 6)], fill=(25, 22, 20, 180), width=3)

    # slight sag via a sinusoidal vertical shift per column (simulate by rotating small amount)
    tape = tape.rotate(wobble, resample=Image.BICUBIC, expand=False)
    img.alpha_composite(tape, (0, y))


def draw_fishbowl_wreckage(draw, cx, base_y):
    """Overturned fishbowl, water puddle, scattered fish-shaped treats and shards."""
    # water puddle (irregular blob) under/around the bowl
    puddle_pts = []
    n = 26
    for i in range(n):
        ang = 2 * math.pi * i / n
        rx = 150 + random.uniform(-18, 22)
        ry = 70 + random.uniform(-10, 14)
        puddle_pts.append((cx + math.cos(ang) * rx, base_y + 18 + math.sin(ang) * ry))
    draw.polygon(puddle_pts, fill=(120, 190, 210, 120))
    draw.polygon(puddle_pts, outline=(150, 210, 225, 160))

    # a few puddle highlights
    for _ in range(5):
        hx = cx + random.uniform(-110, 110)
        hy = base_y + random.uniform(-10, 30)
        draw.ellipse([hx - 10, hy - 4, hx + 10, hy + 4], fill=(205, 235, 240, 90))

    # the fishbowl itself, lying on its side (an ellipse "mouth" + curved body)
    bowl_cx, bowl_cy = cx - 60, base_y - 10
    # body (glass, semi-transparent look via light blue-grey with outline)
    draw.ellipse([bowl_cx - 95, bowl_cy - 70, bowl_cx + 95, bowl_cy + 70],
                 outline=(210, 230, 235, 230), width=6)
    draw.ellipse([bowl_cx - 95, bowl_cy - 70, bowl_cx + 95, bowl_cy + 70],
                 fill=(225, 240, 245, 40))
    # bowl mouth (rim) as an ellipse near the open edge
    draw.ellipse([bowl_cx + 35, bowl_cy - 38, bowl_cx + 118, bowl_cy + 38],
                 outline=(180, 205, 212, 255), width=5)
    # glass shine streak
    draw.line([(bowl_cx - 55, bowl_cy - 40), (bowl_cx - 15, bowl_cy - 55)],
              fill=(255, 255, 255, 160), width=6)

    # little pebbles spilled from the bowl
    for _ in range(10):
        px = bowl_cx + random.uniform(-70, 90)
        py = bowl_cy + random.uniform(20, 70)
        r = random.uniform(3, 7)
        shade = random.choice([(150, 120, 95), (170, 140, 110), (120, 95, 75)])
        draw.ellipse([px - r, py - r, px + r, py + r], fill=shade)

    # scattered fish-shaped treats / toy fish, flung outward
    fish_positions = [
        (cx + 140, base_y + 40, 0.9, -20),
        (cx + 210, base_y + 10, 0.7, 35),
        (cx + 60, base_y + 95, 0.8, 70),
        (cx - 170, base_y + 60, 0.75, 160),
        (cx + 260, base_y + 80, 0.6, -40),
    ]
    for (fx, fy, scale, ang) in fish_positions:
        draw_fish_treat(draw, fx, fy, scale, ang)


def draw_fish_treat(draw, cx, cy, scale, angle):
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
    draw.polygon(body, fill=(214, 150, 70, 255), outline=(150, 100, 40, 255))
    tail = [(cx - length / 2, cy), (cx - length / 2 - 16 * scale, cy - 14 * scale),
            (cx - length / 2 - 16 * scale, cy + 14 * scale)]
    tail = [rot(x, y) for x, y in tail]
    draw.polygon(tail, fill=(214, 150, 70, 255), outline=(150, 100, 40, 255))
    eye = rot(cx + length / 3, cy - 2)
    draw.ellipse([eye[0] - 2.4, eye[1] - 2.4, eye[0] + 2.4, eye[1] + 2.4], fill=(60, 30, 10, 255))


def draw_paw_trail(draw, start, end, n=7, scale=1.0):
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
        paw_print(draw, x, y, scale=scale * (1.0 - 0.1 * t), angle=heading,
                  color=(45, 35, 32, max(60, fade)))


# ---------------------------------------------------------------------------
# the cat (detective, magnifying glass, trench-coat vibe via collar+hat)
# ---------------------------------------------------------------------------

def draw_cat(img, cx, cy, scale=1.0):
    draw = ImageDraw.Draw(img, "RGBA")

    fur_main = (72, 70, 92)
    fur_dark = (50, 48, 66)
    fur_light = (102, 98, 124)
    cream = (235, 222, 196)

    def S(v):
        return v * scale

    # ---- contact shadow ----
    soft_shadow(draw, [cx - S(150), cy + S(150), cx + S(150), cy + S(185)], (10, 8, 14, 90))

    # ---- tail, curled proudly around the paws ----
    tail_pts = [
        (cx + S(95), cy + S(120)),
        (cx + S(170), cy + S(100)),
        (cx + S(205), cy + S(40)),
        (cx + S(175), cy - S(5)),
        (cx + S(140), cy + S(15)),
        (cx + S(160), cy + S(55)),
        (cx + S(120), cy + S(95)),
    ]
    draw.polygon(tail_pts, fill=fur_main)
    draw.ellipse([cx + S(150), cy - S(22), cx + S(196), cy + S(18)], fill=fur_dark)

    # ---- body (sitting, chest puffed out proudly) ----
    body_box = [cx - S(110), cy - S(60), cx + S(110), cy + S(150)]
    draw.ellipse(body_box, fill=fur_main)
    # chest patch
    draw.ellipse([cx - S(55), cy - S(10), cx + S(55), cy + S(140)], fill=cream)

    # ---- front paws together (prim, "who, me?" pose) ----
    draw.ellipse([cx - S(46), cy + S(118), cx - S(6), cy + S(160)], fill=cream)
    draw.ellipse([cx + S(6), cy + S(118), cx + S(46), cy + S(160)], fill=cream)
    draw.ellipse([cx - S(46), cy + S(140), cx - S(6), cy + S(150)], fill=(210, 196, 170))
    draw.ellipse([cx + S(6), cy + S(140), cx + S(46), cy + S(150)], fill=(210, 196, 170))

    # ---- head ----
    head_cy = cy - S(95)
    head_box = [cx - S(85), head_cy - S(78), cx + S(85), head_cy + S(78)]
    draw.ellipse(head_box, fill=fur_main)

    # ears
    left_ear = [(cx - S(70), head_cy - S(60)), (cx - S(100), head_cy - S(140)), (cx - S(25), head_cy - S(95))]
    right_ear = [(cx + S(70), head_cy - S(60)), (cx + S(100), head_cy - S(140)), (cx + S(25), head_cy - S(95))]
    draw.polygon(left_ear, fill=fur_main)
    draw.polygon(right_ear, fill=fur_main)
    inner_l = [(cx - S(72), head_cy - S(68)), (cx - S(90), head_cy - S(122)), (cx - S(42), head_cy - S(92))]
    inner_r = [(cx + S(72), head_cy - S(68)), (cx + S(90), head_cy - S(122)), (cx + S(42), head_cy - S(92))]
    draw.polygon(inner_l, fill=(150, 110, 120))
    draw.polygon(inner_r, fill=(150, 110, 120))

    # face markings (lighter muzzle)
    draw.ellipse([cx - S(50), head_cy + S(10), cx + S(50), head_cy + S(70)], fill=cream)

    # eyes: narrowed, smug "I regret nothing" look -- key comedic beat
    eye_y = head_cy - S(6)
    draw.ellipse([cx - S(46), eye_y - S(10), cx - S(10), eye_y + S(14)], fill=(235, 225, 120))
    draw.ellipse([cx + S(10), eye_y - S(10), cx + S(46), eye_y + S(14)], fill=(235, 225, 120))
    # narrowed pupils (slits), giving a relaxed / unbothered expression
    draw.ellipse([cx - S(30), eye_y - S(4), cx - S(24), eye_y + S(8)], fill=(20, 20, 20))
    draw.ellipse([cx + S(24), eye_y - S(4), cx + S(30), eye_y + S(8)], fill=(20, 20, 20))
    # heavy-lidded upper eyelids for smugness
    draw.line([(cx - S(47), eye_y - S(9)), (cx - S(9), eye_y - S(13))], fill=fur_dark, width=int(max(2, S(4))))
    draw.line([(cx + S(9), eye_y - S(13)), (cx + S(47), eye_y - S(9))], fill=fur_dark, width=int(max(2, S(4))))

    # nose + mouth (small, closed, innocent)
    nose_y = head_cy + S(26)
    draw.polygon([(cx - S(8), nose_y), (cx + S(8), nose_y), (cx, nose_y + S(10))], fill=(170, 110, 120))
    draw.arc([cx - S(20), nose_y, cx, nose_y + S(24)], start=10, end=90, fill=(40, 36, 34), width=int(max(2, S(3))))
    draw.arc([cx, nose_y, cx + S(20), nose_y + S(24)], start=90, end=170, fill=(40, 36, 34), width=int(max(2, S(3))))

    # whiskers
    for dy in (-10, 0, 10):
        draw.line([(cx - S(48), nose_y + S(dy * 0.6)), (cx - S(100), nose_y + S(dy))], fill=(230, 230, 230, 200), width=2)
        draw.line([(cx + S(48), nose_y + S(dy * 0.6)), (cx + S(100), nose_y + S(dy))], fill=(230, 230, 230, 200), width=2)

    # ---- detective hat (deerstalker-ish, instantly reads as "investigator") ----
    hat_cy = head_cy - S(62)
    draw.ellipse([cx - S(80), hat_cy - S(18), cx + S(80), hat_cy + S(26)], fill=(96, 64, 44))
    draw.ellipse([cx - S(66), hat_cy - S(58), cx + S(66), hat_cy + S(6)], fill=(118, 80, 54))
    draw.ellipse([cx - S(66), hat_cy - S(58), cx + S(66), hat_cy - S(30)], fill=(96, 64, 44))
    # front flap brim peak
    draw.polygon([(cx - S(78), hat_cy + S(2)), (cx - S(40), hat_cy - S(6)), (cx - S(40), hat_cy + S(20))],
                 fill=(96, 64, 44))
    draw.polygon([(cx + S(78), hat_cy + S(2)), (cx + S(40), hat_cy - S(6)), (cx + S(40), hat_cy + S(20))],
                 fill=(96, 64, 44))

    # ---- magnifying glass held up near a paw, pointed at the wreckage (off to the right) ----
    glass_cx, glass_cy = cx + S(150), cy - S(70)
    handle_end = (cx + S(90), cy + S(10))
    draw.line([glass_cx + S(26), glass_cy + S(26), handle_end[0], handle_end[1]], fill=(70, 46, 30), width=int(max(4, S(10))))
    draw.ellipse([glass_cx - S(46), glass_cy - S(46), glass_cx + S(46), glass_cy + S(46)],
                 fill=(190, 225, 235, 110), outline=(40, 32, 26), width=int(max(3, S(6))))
    draw.ellipse([glass_cx - S(46), glass_cy - S(46), glass_cx + S(46), glass_cy + S(46)],
                 outline=(230, 240, 245, 160), width=int(max(1, S(2))))
    # little paw gripping the handle
    draw.ellipse([handle_end[0] - S(22), handle_end[1] - S(16), handle_end[0] + S(22), handle_end[1] + S(20)],
                 fill=fur_main)

    # subtle fur texture flicks on head/body for charm
    for _ in range(14):
        tx = cx + random.uniform(-80, 80) * scale
        ty = cy + random.uniform(-150, 120) * scale
        draw.line([(tx, ty), (tx + random.uniform(-6, 6), ty - random.uniform(4, 10))],
                  fill=fur_light, width=1)


# ---------------------------------------------------------------------------
# main composition
# ---------------------------------------------------------------------------

def render():
    img = Image.new("RGB", (W, H), (60, 52, 68))
    draw_wall_and_floor(img)
    draw = ImageDraw.Draw(img, "RGBA")
    draw_baseboard(draw)

    # crime scene wreckage sits behind/around the cat, floor-level
    floor_y = 760
    draw_fishbowl_wreckage(draw, cx=W // 2 + 40, base_y=floor_y)

    # paw print trail leading from the wreckage off toward the edge (the "getaway" route)
    draw_paw_trail(draw, (W // 2 + 260, floor_y + 70), (W - 70, H - 90), n=6, scale=1.15)
    draw_paw_trail(draw, (W // 2 - 40, floor_y + 40), (260, H - 60), n=5, scale=1.05)

    img = img.convert("RGBA")

    # the cat itself, front and center, sitting smugly just behind the mess
    draw_cat(img, cx=W // 2 - 30, cy=720, scale=1.55)

    # dramatic interrogation spotlight -- widened and recentered so it washes
    # over BOTH the cat's face and the wreckage below it (the punchline needs
    # to be as legible as the suspect)
    spot = radial_spotlight((W, H), center=(W // 2, 660), radius=640,
                             color=(255, 248, 210), max_alpha=165)
    img.alpha_composite(spot)
    # second, tighter hot-spot on the face only, for a stage-interrogation accent
    face_spot = radial_spotlight((W, H), center=(W // 2 - 30, 560), radius=300,
                                  color=(255, 252, 225), max_alpha=90)
    img.alpha_composite(face_spot)

    # vignette to focus the eye and sell the "spotlight in a dark room" mood
    vignette = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    vd = ImageDraw.Draw(vignette)
    for i in range(40, 0, -1):
        t = i / 40
        alpha = int(150 * t ** 2)
        inset = int((1 - t) * 520)
        vd.rectangle([inset, inset, W - inset, H - inset], outline=(5, 4, 10, alpha), width=14)
    vignette = vignette.filter(ImageFilter.GaussianBlur(40))
    img.alpha_composite(vignette)

    # caution tape bands, crossing the frame near top and lower-mid for a "scene
    # sealed off" read. The lower band sits just BELOW the wreckage but well
    # above the bottom edge so it frames the mess without crowding into the
    # dark corner vignette (which was muddying it into a brown smear).
    draw_caution_tape(img, y=120, wobble=-4)
    draw_caution_tape(img, y=915, wobble=3)

    # final flatten to RGB for a lean PNG
    final = Image.new("RGB", (W, H), (0, 0, 0))
    final.paste(img, (0, 0), img)
    return final


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    img = render()
    img.save(OUT_PATH, format="PNG", optimize=True)
    size = os.path.getsize(OUT_PATH)
    print(f"Saved {OUT_PATH}: {img.size[0]}x{img.size[1]} px, {size} bytes")


if __name__ == "__main__":
    main()

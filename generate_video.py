#!/usr/bin/env python3
"""Astral Age — One Minute of Star Magic.

Generates video.mp4: a 60-second vertical (720x1280, 24 fps) pilot for an
80s New Age space magic fantasy series. Everything is procedural and
original: nebula skies, chrome geometry, glowing sigils, a hooded
traveller who opens the film and returns to close it, and a synth-pad
score. Stdlib + numpy + Pillow for the frames, ffmpeg for the encode.

Usage:
    python3 generate_video.py            # full 60 s render -> video.mp4
    python3 generate_video.py --stills   # render only the 8 judge-sample
                                         # frames (t = 3.75, 11.25, ...) to
                                         # still-0.png .. still-7.png

The video is deterministic (fixed seed 1987): two runs are byte-identical
apart from encoder timestamps.
"""

import math
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

W, H = 720, 1280
FPS = 24
DUR = 60
NFRAMES = FPS * DUR
SEED = 1987

# 80s New Age palette
INDIGO = (11, 6, 32)
VIOLET = (124, 58, 237)
MAGENTA = (255, 46, 136)
CYAN = (34, 211, 238)
GOLD = (251, 191, 36)
TEAL = (45, 212, 191)
WHITE = (255, 255, 255)

rng = np.random.default_rng(SEED)


# ---------------------------------------------------------------- helpers
# Static backgrounds are rebuilt from scratch on every frame unless cached:
# the gradient + nebula blobs cost ~0.4 s per call, which would make the
# 1440-frame render take ~10 minutes. Cache them and hand out a copy per
# frame (drawing into the image must never mutate the cached array).
_CACHE = {}


def _cached(key, build):
    if key not in _CACHE:
        _CACHE[key] = build()
    return _CACHE[key].copy()


def vgrad(w, h, stops):
    """Vertical gradient through (pos, color) stops -> (h, w, 3) uint8."""
    ys = np.linspace(0.0, 1.0, h)
    out = np.zeros((h, w, 3), dtype=np.float64)
    for i in range(len(stops) - 1):
        p0, c0 = stops[i]
        p1, c1 = stops[i + 1]
        m = (ys >= p0) & (ys <= p1)
        t = np.clip((ys[m] - p0) / max(p1 - p0, 1e-9), 0, 1)[:, None]
        c0 = np.array(c0, dtype=np.float64)
        c1 = np.array(c1, dtype=np.float64)
        out[m] = (c0[None, :] * (1 - t) + c1[None, :] * t)[:, None, :]
    out[ys < stops[0][0]] = stops[0][1]
    out[ys > stops[-1][0]] = stops[-1][1]
    return np.clip(out, 0, 255).astype(np.uint8)


def add_blobs(arr, blobs, w, h):
    """Add soft radial colour blobs. blobs: (cx, cy, radius, color, alpha)."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    out = arr.astype(np.float64)
    for cx, cy, r, color, a in blobs:
        d2 = ((xx - cx) ** 2 + (yy - cy) ** 2) / (r * r)
        g = np.exp(-d2 * 2.2)[..., None]
        out += g * (np.array(color, dtype=np.float64) - out) * a
    return np.clip(out, 0, 255).astype(np.uint8)


def stars_layer(w, h, count, seed):
    """Return (rgb array, list of (x, y, r, brightness)) starfield."""
    r = np.random.default_rng(seed)
    xs = r.uniform(0, w, count)
    ys = r.uniform(0, h, count)
    rs = r.uniform(0.6, 2.2, count)
    br = r.uniform(0.35, 1.0, count)
    return list(zip(xs, ys, rs, br))


def glow_sprite(size, color, core=0.25):
    """Radial glow sprite (RGBA) with a bright core.

    Alpha is a pure radial falloff: exactly 0 at the sprite's edge, so
    the sprite never shows its square bounding box when composited.
    """
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float64)
    cx = cy = size / 2
    dist = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / (size / 2)
    fall = np.clip(1 - dist, 0, 1) ** 2.2
    core_g = np.clip(1 - dist / core, 0, 1) ** 2
    alpha = np.clip(fall * 0.85 + core_g * 0.9, 0, 1)
    rgb = np.zeros((size, size, 3), dtype=np.uint8)
    rgb[...] = color
    out = np.dstack([rgb, (alpha * 255).astype(np.uint8)])
    return Image.fromarray(out, "RGBA")


def paste_glow(base, sprite, cx, cy, scale=1.0, alpha=1.0):
    """Paste a glow sprite centred at (cx, cy), scaled, screen-blended."""
    w, h = sprite.size
    nw, nh = max(2, int(w * scale)), max(2, int(h * scale))
    s = sprite.resize((nw, nh), Image.BILINEAR)
    if alpha < 1.0:
        a = s.split()[3].point(lambda v: int(v * alpha))
        s.putalpha(a)
    x0, y0 = int(cx - nw / 2), int(cy - nh / 2)
    base.alpha_composite(s, (x0, y0))


def traveller_sprite():
    """The hooded traveller: dark violet cloak, cyan orb staff, magenta rim.

    One sprite, reused in shots 1, 4 and 6 so the character is the same
    figure every time the viewer meets them.
    """
    S = 460
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx = S // 2
    # cloak: wide hooded silhouette, hem flaring to the ground
    cloak = [
        (cx - 58, 118), (cx - 46, 96), (cx - 30, 84), (cx, 78),
        (cx + 30, 84), (cx + 46, 96), (cx + 58, 118),
        (cx + 74, 210), (cx + 96, 330), (cx + 118, 430),
        (cx + 96, 438), (cx + 70, 420), (cx + 52, 436), (cx + 26, 424),
        (cx, 438), (cx - 26, 424), (cx - 52, 436), (cx - 70, 420),
        (cx - 96, 438), (cx - 118, 430), (cx - 96, 330), (cx - 74, 210),
    ]
    d.polygon(cloak, fill=(16, 8, 42, 255))
    # hood shadow over the face
    d.ellipse([cx - 34, 92, cx + 34, 156], fill=(5, 2, 16, 255))
    d.arc([cx - 34, 92, cx + 34, 156], 200, 340, fill=(255, 46, 136, 220), width=3)
    # two faint eyes
    d.ellipse([cx - 13, 122, cx - 5, 128], fill=(34, 211, 238, 255))
    d.ellipse([cx + 5, 122, cx + 13, 128], fill=(34, 211, 238, 255))
    # chest sigil: small glowing diamond
    d.polygon([(cx, 176), (cx + 12, 192), (cx, 208), (cx - 12, 192)],
              fill=(34, 211, 238, 255))
    # staff, right hand, with a glowing orb at its top
    d.line([(cx + 62, 150), (cx + 78, 430)], fill=(38, 20, 70, 255), width=7)
    d.ellipse([cx + 50, 128, cx + 74, 152], fill=(34, 211, 238, 255))
    d.ellipse([cx + 56, 134, cx + 68, 146], fill=(255, 255, 255, 255))
    # magenta rim light down the cloak's left edge
    d.line([(cx - 58, 118), (cx - 74, 210), (cx - 96, 330), (cx - 118, 430)],
           fill=(255, 46, 136, 200), width=3)
    return img


def sigil_sprite(size=560):
    """Concentric rune rings: the glowing sigil, rotated per frame."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = size // 2
    for r, col, wd in [(250, (34, 211, 238, 230), 4),
                       (208, (255, 46, 136, 200), 3),
                       (150, (251, 191, 36, 220), 3),
                       (96, (34, 211, 238, 200), 2)]:
        d.ellipse([c - r, c - r, c + r, c + r], outline=col, width=wd)
    # radial ticks on the outer ring
    for k in range(24):
        a = 2 * math.pi * k / 24
        x0 = c + 232 * math.cos(a)
        y0 = c + 232 * math.sin(a)
        x1 = c + 250 * math.cos(a)
        y1 = c + 250 * math.sin(a)
        d.line([(x0, y0), (x1, y1)], fill=(34, 211, 238, 220), width=3)
    # rune marks: small triangles and bars between rings
    for k in range(12):
        a = 2 * math.pi * k / 12 + 0.26
        x = c + 179 * math.cos(a)
        y = c + 179 * math.sin(a)
        s = 16
        if k % 2 == 0:
            d.polygon([(x, y - s), (x + s, y + s), (x - s, y + s)],
                      outline=(251, 191, 36, 230), width=2)
        else:
            d.line([(x - s, y), (x + s, y)], fill=(255, 46, 136, 230), width=3)
            d.line([(x, y - s), (x, y + s)], fill=(255, 46, 136, 230), width=3)
    # centre star
    for k in range(8):
        a = math.pi * k / 4
        x0 = c + 30 * math.cos(a)
        y0 = c + 30 * math.sin(a)
        x1 = c + 96 * math.cos(a)
        y1 = c + 96 * math.sin(a)
        d.line([(x0, y0), (x1, y1)], fill=(255, 255, 255, 220), width=2)
    return img


def chrome_icosahedron():
    """Icosahedron vertices and edges, unit size."""
    t = (1 + math.sqrt(5)) / 2
    v = [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0),
         (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t),
         (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]
    v = [np.array(p, dtype=float) / np.linalg.norm(p) for p in v]
    edges = set()
    for i in range(len(v)):
        for j in range(i + 1, len(v)):
            if abs(np.linalg.norm(v[i] - v[j]) - 2 / t) < 0.35:
                edges.add((i, j))
    return v, sorted(edges)


def project(points, ang_x, ang_y, scale, cx, cy, persp=3.2):
    """Rotate points and project to 2D. Returns list of (x, y, z)."""
    rx = np.array([[1, 0, 0],
                   [0, math.cos(ang_x), -math.sin(ang_x)],
                   [0, math.sin(ang_x), math.cos(ang_x)]])
    ry = np.array([[math.cos(ang_y), 0, math.sin(ang_y)],
                   [0, 1, 0],
                   [-math.sin(ang_y), 0, math.cos(ang_y)]])
    out = []
    for p in points:
        q = ry @ (rx @ p)
        z = q[2]
        f = persp / (persp - z * 0.55)
        out.append((cx + q[0] * scale * f, cy - q[1] * scale * f, z))
    return out


# ---------------------------------------------------------------- backgrounds
def nebula_base(w, h):
    return _cached(("nebula", w, h), lambda: _nebula_base_uncached(w, h))


def _nebula_base_uncached(w, h):
    arr = vgrad(w, h, [(0.0, (8, 4, 26)), (0.45, (38, 12, 74)),
                       (0.75, (96, 18, 96)), (1.0, (16, 8, 40))])
    arr = add_blobs(arr, [
        (w * 0.22, h * 0.20, 300, MAGENTA, 0.55),
        (w * 0.80, h * 0.32, 340, VIOLET, 0.55),
        (w * 0.55, h * 0.62, 380, (20, 90, 160), 0.45),
        (w * 0.15, h * 0.78, 260, (200, 40, 120), 0.35),
        (w * 0.85, h * 0.85, 300, TEAL, 0.30),
    ], w, h)
    return arr


def draw_stars(draw, starlist, twinkle=0.0, t=0.0):
    for x, y, r, br in starlist:
        b = br * (0.75 + 0.25 * math.sin(t * 2.0 + x * 0.05 + y * 0.03))
        v = int(255 * b)
        draw.ellipse([x - r, y - r, x + r, y + r], fill=(v, v, min(255, v + 20)))
        if r > 1.8 and b > 0.85:
            draw.line([(x - r * 3, y), (x + r * 3, y)], fill=(v, v, 255), width=1)
            draw.line([(x, y - r * 3), (x, y + r * 3)], fill=(v, v, 255), width=1)


def ridge_poly(w, h, ybase, amp, seed):
    r = np.random.default_rng(seed)
    xs = np.linspace(0, w, 14)
    ys = ybase + r.uniform(-amp, amp, 14)
    pts = [(float(x), float(y)) for x, y in zip(xs, ys)]
    pts += [(w, h), (0, h)]
    return pts


# ---------------------------------------------------------------- shots
TRAVELLER = traveller_sprite()
SIGIL = sigil_sprite()
GLOW_CYAN = glow_sprite(220, CYAN)
GLOW_MAG = glow_sprite(220, MAGENTA)
GLOW_GOLD = glow_sprite(200, GOLD)
GLOW_WHITE = glow_sprite(160, WHITE)
ICO_V, ICO_E = chrome_icosahedron()
VIGNETTE = None  # built lazily


def vignette():
    global VIGNETTE
    if VIGNETTE is None:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float64)
        dx = (xx - W / 2) / (W / 2)
        dy = (yy - H / 2) / (H / 2)
        d = np.sqrt(dx ** 2 + dy ** 2)
        VIGNETTE = np.clip(1 - 0.32 * np.clip(d - 0.55, 0, None) ** 2, 0.55, 1.0)
    return VIGNETTE


def finish(img):
    """Apply the vignette; return an RGB image."""
    rgb = img.convert("RGB")
    arr = np.asarray(rgb).astype(np.float64)
    arr *= vignette()[..., None]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def shot1(t, frame):
    """0-10 s: the traveller on a ridge under a huge nebula. Slow push-in."""
    bg = Image.fromarray(nebula_base(900, 1600)).convert("RGBA")
    d = ImageDraw.Draw(bg, "RGBA")
    draw_stars(d, stars_layer(900, 1600, 260, 11), t=t)
    # giant planet glow low on the horizon
    paste_glow(bg, GLOW_MAG, 700, 1180, scale=2.6, alpha=0.5)
    d.ellipse([560, 1040, 840, 1320], fill=(40, 8, 60, 255),
              outline=(255, 46, 136, 160), width=3)
    # ridges
    d.polygon(ridge_poly(900, 1600, 1180, 60, 5), fill=(10, 4, 26, 255))
    d.polygon(ridge_poly(900, 1600, 1330, 70, 6), fill=(6, 2, 16, 255))
    # push-in crop
    z = 1.0 + 0.10 * (t / 10.0)
    cw, ch = int(900 / z), int(1600 / z)
    x0 = (900 - cw) // 2
    y0 = int((1600 - ch) * 0.42)
    img = bg.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.BILINEAR)
    img = img.convert("RGBA")
    # traveller, centre-left, slight bob, orb glow
    bob = 3 * math.sin(t * 1.4)
    tx, ty = 300, 700 + bob
    img.alpha_composite(TRAVELLER, (int(tx - 230), int(ty - 230)))
    paste_glow(img, GLOW_CYAN, tx + 78, ty + 40, scale=0.9, alpha=0.9)
    paste_glow(img, GLOW_MAG, tx - 60, ty - 60, scale=0.7, alpha=0.35)
    return finish(img)


def shot2(t, frame):
    """10-20 s: chrome icosahedron over a synthwave grid, striped sun."""
    bg = Image.fromarray(_cached(("shot2bg", 900, 1600), lambda: vgrad(
        900, 1600, [(0.0, (10, 4, 34)), (0.5, (90, 16, 110)),
                    (0.62, (255, 90, 140)), (1.0, (8, 4, 24))]))).convert("RGBA")
    d = ImageDraw.Draw(bg, "RGBA")
    draw_stars(d, stars_layer(900, 1600, 200, 22), t=t)
    # striped sun
    sx, sy, sr = 450, 780, 260
    sun = Image.new("RGBA", (900, 1600), (0, 0, 0, 0))
    ds = ImageDraw.Draw(sun)
    ds.ellipse([sx - sr, sy - sr, sx + sr, sy + sr],
               fill=(255, 120, 60, 255))
    for i, gap in enumerate([0, 26, 54, 86, 122, 162]):
        y = sy + 40 + gap
        ds.rectangle([sx - sr, y, sx + sr, y + 10 + i * 3], fill=(0, 0, 0, 0))
    # punch the stripes out with destination-out via a mask
    mask = Image.new("L", (900, 1600), 0)
    dm = ImageDraw.Draw(mask)
    for i, gap in enumerate([0, 26, 54, 86, 122, 162]):
        y = sy + 40 + gap
        dm.rectangle([sx - sr, y, sx + sr, y + 10 + i * 3], fill=255)
    sun.putalpha(ImageChops.subtract(sun.split()[3], mask))
    bg.alpha_composite(sun)
    paste_glow(bg, GLOW_MAG, sx, sy, scale=2.4, alpha=0.45)
    # perspective grid floor
    horizon = 1050
    for i in range(-8, 9):
        x_bottom = 450 + i * 260
        d.line([(450 + i * 34, horizon), (x_bottom, 1600)],
               fill=(34, 211, 238, 130), width=2)
    for k in range(9):
        y = horizon + (1600 - horizon) * (k / 8) ** 2
        d.line([(0, y), (900, y)], fill=(34, 211, 238, 90), width=2)
    img = bg.resize((W, H), Image.BILINEAR).convert("RGBA")
    # chrome icosahedron, rotating
    pts = project(ICO_V, t * 0.35, t * 0.55, 250, 360, 560)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    do = ImageDraw.Draw(ov)
    for i, j in ICO_E:
        x0, y0, z0 = pts[i]
        x1, y1, z1 = pts[j]
        bright = int(90 + 165 * max(0.0, (z0 + z1) / 2 + 0.4))
        do.line([(x0, y0), (x1, y1)], fill=(bright, min(255, bright + 60), 255, 255), width=4)
    for x, y, z in pts:
        r = 7 if z > 0.3 else 4
        do.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, 255))
    img.alpha_composite(ov)
    paste_glow(img, GLOW_CYAN, 360, 560, scale=1.6, alpha=0.35)
    paste_glow(img, GLOW_WHITE, 360, 560, scale=0.5, alpha=0.5)
    return finish(img)


def shot3(t, frame):
    """20-30 s: the sigil ring ignites; the traveller reaches for it."""
    bg = Image.fromarray(nebula_base(900, 1600)).convert("RGBA")
    d = ImageDraw.Draw(bg, "RGBA")
    draw_stars(d, stars_layer(900, 1600, 240, 33), t=t)
    d.polygon(ridge_poly(900, 1600, 1400, 60, 7), fill=(6, 2, 16, 255))
    img = bg.resize((W, H), Image.BILINEAR).convert("RGBA")
    # sigil, rotating slowly, scaling up as it ignites
    ang = t * 14
    scale = 0.85 + 0.35 * (t / 10.0)
    sig = SIGIL.rotate(ang, resample=Image.BICUBIC, center=(280, 280))
    sig = sig.resize((int(560 * scale), int(560 * scale)), Image.BILINEAR)
    img.alpha_composite(sig, (360 - sig.width // 2, 480 - sig.height // 2))
    paste_glow(img, GLOW_GOLD, 360, 480, scale=1.8, alpha=0.5 + 0.3 * math.sin(t * 2))
    paste_glow(img, GLOW_CYAN, 360, 480, scale=1.1, alpha=0.6)
    # traveller, smaller, reaching up from below
    bob = 3 * math.sin(t * 1.4)
    tx, ty = 360, 1080 + bob
    small = TRAVELLER.resize((300, 300), Image.BILINEAR)
    img.alpha_composite(small, (int(tx - 150), int(ty - 150)))
    paste_glow(img, GLOW_CYAN, tx + 52, ty + 26, scale=0.6, alpha=0.8)
    return finish(img)


def shot4(t, frame):
    """30-40 s: warp corridor — the traveller rides the light streaks."""
    bg = Image.fromarray(_cached(("shot4bg", 900, 1600), lambda: vgrad(
        900, 1600, [(0.0, (4, 2, 20)), (0.5, (30, 8, 70)),
                    (1.0, (70, 10, 90))]))).convert("RGBA")
    img = bg.resize((W, H), Image.BILINEAR).convert("RGBA")
    d = ImageDraw.Draw(img, "RGBA")
    cx, cy = 360, 640
    r = np.random.default_rng(44)
    for k in range(150):
        a = r.uniform(0, 2 * math.pi)
        speed = r.uniform(0.4, 1.0)
        p = ((t * speed) % 1.0) ** 2
        r0 = 30 + p * 900
        r1 = r0 + 40 + p * 160
        x0, y0 = cx + r0 * math.cos(a), cy + r0 * math.sin(a) * 1.6
        x1, y1 = cx + r1 * math.cos(a), cy + r1 * math.sin(a) * 1.6
        col = (34, 211, 238) if k % 3 else ((255, 46, 136) if k % 3 == 1 else (255, 255, 255))
        d.line([(x0, y0), (x1, y1)], fill=col + (int(200 * (1 - p) + 40),), width=3)
    # traveller, centre, growing as they ride toward the viewer
    s = 1.05 + 0.35 * (t / 10.0)
    tr = TRAVELLER.resize((int(460 * s), int(460 * s)), Image.BILINEAR)
    img.alpha_composite(tr, (int(cx - tr.width / 2), int(cy - tr.height / 2 + 20)))
    paste_glow(img, GLOW_WHITE, cx, cy, scale=1.2, alpha=0.5)
    paste_glow(img, GLOW_CYAN, cx + 60, cy + 40, scale=0.8, alpha=0.8)
    return finish(img)


def shot5(t, frame):
    """40-50 s: a chrome ringed planet rises over a nebula sea."""
    bg = Image.fromarray(nebula_base(900, 1600)).convert("RGBA")
    d = ImageDraw.Draw(bg, "RGBA")
    draw_stars(d, stars_layer(900, 1600, 260, 55), t=t)
    # planet, rising slowly (smaller, so the traveller stays in frame)
    px, py, pr = 470, 1060 - t * 6, 300
    paste_glow(bg, GLOW_MAG, px, py, scale=3.0, alpha=0.5)
    # ring, back half (passes behind the planet)
    d.ellipse([px - pr - 200, py - 44, px + pr + 200, py + 44],
              outline=(251, 191, 36, 200), width=9)
    # disc with chord bands that follow the sphere
    planet = Image.new("RGBA", (900, 1600), (0, 0, 0, 0))
    dp = ImageDraw.Draw(planet)
    dp.ellipse([px - pr, py - pr, px + pr, py + pr], fill=(158, 168, 198, 255))
    for dy, col, wd in [(-150, (205, 214, 238), 40),
                        (-55, (126, 136, 176), 52),
                        (55, (96, 106, 146), 46),
                        (150, (150, 158, 186), 34)]:
        half = int(math.sqrt(max(pr * pr - dy * dy, 0)))
        dp.rectangle([px - half, py + dy - wd // 2, px + half, py + dy + wd // 2],
                     fill=col + (210,))
    # terminator shading on the dark side
    shade = Image.new("RGBA", (900, 1600), (0, 0, 0, 0))
    ds = ImageDraw.Draw(shade)
    ds.ellipse([px - pr, py - pr, px + pr, py + pr], fill=(8, 6, 30, 90))
    ds.ellipse([px - pr - 130, py - pr - 40, px + pr - 60, py + pr + 40],
               fill=(0, 0, 0, 0))
    planet.alpha_composite(shade)
    dp.ellipse([px - pr, py - pr, px + pr, py + pr],
               outline=(255, 255, 255, 200), width=3)
    bg.alpha_composite(planet)
    # ring, front half (passes in front of the planet's lower half)
    d2 = ImageDraw.Draw(bg)
    d2.arc([px - pr - 200, py - 44, px + pr + 200, py + 44], 0, 180,
           fill=(251, 191, 36, 230), width=9)
    d2.arc([px - pr - 200, py - 44, px + pr + 200, py + 44], 0, 180,
           fill=(255, 255, 255, 150), width=3)
    # floating rock + traveller, fully in frame
    d.polygon([(330, 1430), (480, 1430), (520, 1540), (290, 1540)],
              fill=(14, 6, 30, 255))
    img = bg.resize((W, H), Image.BILINEAR).convert("RGBA")
    small = TRAVELLER.resize((260, 260), Image.BILINEAR)
    img.alpha_composite(small, (340 - 130, 1144 - 260))
    paste_glow(img, GLOW_CYAN, 340 + 40, 1144 - 170, scale=0.5, alpha=0.8)
    return finish(img)


def shot6(t, frame):
    """50-60 s: the traveller returns to the ridge; the sigil flares."""
    bg = Image.fromarray(nebula_base(900, 1600)).convert("RGBA")
    d = ImageDraw.Draw(bg, "RGBA")
    draw_stars(d, stars_layer(900, 1600, 260, 11), t=t)
    paste_glow(bg, GLOW_MAG, 700, 1180, scale=2.6, alpha=0.5)
    d.ellipse([560, 1040, 840, 1320], fill=(40, 8, 60, 255),
              outline=(255, 46, 136, 160), width=3)
    d.polygon(ridge_poly(900, 1600, 1180, 60, 5), fill=(10, 4, 26, 255))
    d.polygon(ridge_poly(900, 1600, 1330, 70, 6), fill=(6, 2, 16, 255))
    # slow pull-back crop (mirror of shot 1's push-in)
    z = 1.10 - 0.10 * (t / 10.0)
    cw, ch = int(900 / z), int(1600 / z)
    x0 = (900 - cw) // 2
    y0 = int((1600 - ch) * 0.42)
    img = bg.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.BILINEAR)
    img = img.convert("RGBA")
    # traveller, centre now, sigil flaring at the end
    bob = 3 * math.sin(t * 1.4)
    tx, ty = 360, 700 + bob
    img.alpha_composite(TRAVELLER, (int(tx - 230), int(ty - 230)))
    flare = max(0.0, (t - 6.0) / 4.0)
    paste_glow(img, GLOW_CYAN, tx + 78, ty + 40, scale=0.9 + flare * 1.6,
               alpha=0.9)
    paste_glow(img, GLOW_GOLD, tx, ty - 40, scale=0.6 + flare * 1.4,
               alpha=0.3 + 0.6 * flare)
    if flare > 0:
        d2 = ImageDraw.Draw(img)
        for k in range(12):
            a = 2 * math.pi * k / 12 + t * 0.4
            r0 = 60 + flare * 40
            r1 = 150 + flare * 160
            d2.line([(tx + r0 * math.cos(a), ty - 40 + r0 * math.sin(a)),
                     (tx + r1 * math.cos(a), ty - 40 + r1 * math.sin(a))],
                    fill=(251, 191, 36, int(200 * flare)), width=3)
    return finish(img)


SHOTS = [shot1, shot2, shot3, shot4, shot5, shot6]


def render_frame(idx):
    t_global = idx / FPS
    shot_i = min(5, int(t_global // 10))
    t = t_global - shot_i * 10
    return SHOTS[shot_i](t, idx)


# ---------------------------------------------------------------- audio
def synth_audio(path, dur=DUR, sr=44100):
    """Original synth-pad score: slow chord pads, pentatonic arpeggio, wind."""
    n = int(dur * sr)
    t = np.arange(n) / sr
    out = np.zeros(n)
    # chord pads: Am9 - Fmaj7 - Cmaj7 - G6, 15 s each
    chords = [
        [110.00, 164.81, 196.00, 246.94, 293.66],   # A2 E3 G3 B3 D4 (Am9)
        [87.31, 130.81, 174.61, 220.00, 329.63],    # F2 C3 F3 A3 E4 (Fmaj7)
        [130.81, 164.81, 196.00, 246.94, 329.63],   # C3 E3 G3 B3 E4 (Cmaj7)
        [98.00, 146.83, 196.00, 246.94, 293.66],    # G2 D3 G3 B3 D4 (G6)
    ]
    for ci, freqs in enumerate(chords):
        s0, s1 = int(ci * 15 * sr), int(min((ci + 1) * 15, dur) * sr)
        seg = np.zeros(s1 - s0)
        tt = np.arange(s1 - s0) / sr
        for f in freqs:
            for det in (-1.5, 0.0, 1.5):
                seg += np.sin(2 * np.pi * f * (1 + det / 1200) * tt) * 0.10
                seg += np.sin(2 * np.pi * f * 2 * tt) * 0.02
        env = np.minimum(1, tt / 3.0) * np.minimum(1, (15 - tt) / 3.0)
        env = np.clip(env, 0, 1)
        out[s0:s1] += seg * env
    # pentatonic arpeggio, one note per 0.5 s, with echo
    scale = [440.00, 523.25, 587.33, 659.25, 783.99, 880.00]
    arp = np.zeros(n)
    for k in range(int(dur * 2)):
        f = scale[(k * 5 + 2) % len(scale)] * (1 if k % 8 < 6 else 0.5)
        s0 = int(k * 0.5 * sr)
        L = int(1.4 * sr)
        tt = np.arange(L) / sr
        note = np.sin(2 * np.pi * f * tt) * np.exp(-tt * 2.2)
        note += 0.4 * np.sin(2 * np.pi * f * 2 * tt) * np.exp(-tt * 3.0)
        avail = min(L, n - s0)
        arp[s0:s0 + avail] += note[:avail] * 0.16
    out += arp
    # wind: smoothed noise, very quiet
    noise = rng.standard_normal(n)
    kernel = np.ones(4096) / 4096
    wind = np.convolve(noise, kernel, mode="same") * 90
    wind *= 0.5 + 0.5 * np.sin(2 * np.pi * t / 23.0)
    out += wind * 0.05
    # master fade + normalise
    fade = np.minimum(1, t / 2.0) * np.minimum(1, (dur - t) / 3.0)
    out *= np.clip(fade, 0, 1)
    peak = np.max(np.abs(out))
    out = (out / peak * 0.75) if peak > 0 else out
    stereo = np.stack([out, out * 0.94], axis=1)
    pcm = (np.clip(stereo, -1, 1) * 32767).astype(np.int16)
    import wave
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


# ---------------------------------------------------------------- main
def main():
    here = os.path.dirname(os.path.abspath(__file__))
    stills_only = "--stills" in sys.argv
    if stills_only:
        for i in range(8):
            idx = int(((i + 0.5) * DUR / 8) * FPS)
            img = render_frame(idx)
            p = os.path.join(here, f"still-{i}.png")
            img.save(p)
            print(p)
        return
    audio = os.path.join(here, "audio.wav")
    synth_audio(audio)
    video = os.path.join(here, "video.mp4")
    cmd = [
        "ffmpeg", "-v", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
        "-r", str(FPS), "-i", "-",
        "-i", audio,
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
        "-preset", "medium",
        "-c:a", "aac", "-b:a", "128k",
        "-movflags", "+faststart", "-shortest",
        video,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for idx in range(NFRAMES):
        img = render_frame(idx)
        proc.stdin.write(img.tobytes())
        if idx % 240 == 0:
            print(f"frame {idx}/{NFRAMES}", flush=True)
    proc.stdin.close()
    proc.wait()
    if proc.returncode != 0:
        raise SystemExit(f"ffmpeg failed with code {proc.returncode}")
    print(video)


if __name__ == "__main__":
    main()

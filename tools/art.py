"""Phazes artwork that is not part of the rendered panel, drawn from code (Pillow + NumPy).

What shows in the big LCD: the picture of each line's wave (one per wave x how far it is bent, sixty-four in all), the
lines' loudness meters, the captions; the small pictures of the choices in the read-outs; and the Sounds mode tile's
background. The panel itself is tools/panel_paint.py + tools/render_plates.py.
"""
import math
from functools import lru_cache
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import panel
import panel_geom as G

HERE = Path(__file__).resolve().parent
LCD = (104, 214, 206)             # the lit blue-green of the displays
INK = (8, 40, 48)                 # what is written on them
FAINT = (78, 176, 170)            # an unlit segment, the grid
CAPTION = (20, 78, 86)
METER_FRAMES = 16
SEGMENTS = 14
VIEW_STEPS = panel.VIEW_STEPS


@lru_cache(None)
def font(size, kind="semi"):
    name = {"semi": "BarlowSemiCondensed-SemiBold.ttf", "medium": "BarlowSemiCondensed-Medium.ttf",
            "black": "TitilliumWeb-Black.ttf", "bold": "TitilliumWeb-Bold.ttf"}[kind]
    return ImageFont.truetype(str(HERE / "fonts" / name), size)


def text(im, xy, s, size=24, col=INK, anchor="lm", kind="semi", track=0.0):
    d = ImageDraw.Draw(im)
    f = font(size, kind)
    if not track:
        d.text(xy, s, font=f, fill=col, anchor=anchor)
        return
    widths = [d.textlength(ch, font=f) for ch in s]
    total = sum(widths) + track * (len(s) - 1)
    x, y = xy
    x -= total / 2 if anchor[0] == "m" else total if anchor[0] == "r" else 0
    for ch, w in zip(s, widths):
        d.text((x, y), ch, font=f, fill=col, anchor="l" + anchor[1])
        x += w + track


def strip(frames):
    w, h = frames[0].size
    im = Image.new("RGBA", (w, h * len(frames)))
    for i, f in enumerate(frames):
        im.paste(f, (0, i * h))
    return im


# ---- the waves, as the engine makes them (src/ph_engine.h, pdWave) --------------------------------------------------
def ncos(x):
    return -math.cos(2 * math.pi * x)


def pd(w, p, k):
    """One sample of wave w at phase p (0..1), shape k (0..1)."""
    k *= 0.985
    m = 0.002
    if w == 0:
        d = min(0.5, max(0.5 * (1 - k), m))
        return ncos(p * 0.5 / d if p < d else 0.5 + (p - d) * 0.5 / (1 - d))
    if w == 1:
        d = min(0.5, max(0.5 * (1 - k), m))
        q = p - 0.5 if p >= 0.5 else p
        return ncos((q * 0.5 / d if q < d else 0.5) + (0.5 if p >= 0.5 else 0.0))
    if w == 2:
        d = min(1.0, max(1 - k, 0.05))
        return ncos(p / d) if p < d else -1.0
    if w == 3:
        s = 0.5 * k
        d = 1 - s
        if p < d:
            return ncos(p / d)
        return ncos((p - d) / s) if s > m else -1.0
    if w == 4:
        e = 1 - 0.5 * k
        if p >= e:
            return -1.0
        q = p / e
        d = min(0.5, max(0.5 * (1 - k), m))
        return ncos(q * 0.5 / d if q < d else 0.5 + (q - d) * 0.5 / (1 - d))
    r = 1 + 15 * k
    win = 1 - p if w == 5 else 1 - abs(2 * p - 1) if w == 6 else min(1.0, 2 * (1 - p))
    y = win * (-ncos(r * p) - 1) + (0.75 if w == 7 else 0.5)
    b = k * 8
    return ncos(p) + b * (y - ncos(p)) if b < 1 else y


def trace(pts, size, width=2.0, colour=INK):
    """A dark line through pts (in final pixels) on a clear picture of `size`, as an LCD draws it."""
    s = 4
    w, h = size
    im = Image.new("RGBA", (w * s, h * s))
    ImageDraw.Draw(im).line([(x * s, y * s) for x, y in pts], fill=colour + (255,), width=int(width * s), joint="curve")
    return im.resize((w, h), Image.LANCZOS)


def scope_strip():
    """Sixty-four pictures of two turns of a wave. Frame = wave x 8 + how far it is bent (0..7)."""
    w, h = G.SCOPE_W, G.SCOPE_H
    frames = []
    n = 640
    for wv in range(len(panel.WAVES)):
        for step in range(VIEW_STEPS):
            k = step / (VIEW_STEPS - 1.0)
            ys = [pd(wv, (2.0 * i / n) % 1.0, k) for i in range(n + 1)]
            lo, hi = min(ys), max(ys)
            mid, half = (hi + lo) / 2.0, max((hi - lo) / 2.0, 0.6)
            pts = [(4 + i / n * (w - 8), h / 2.0 - (y - mid) / half * (h / 2.0 - 5)) for i, y in enumerate(ys)]
            frames.append(trace(pts, (w, h), 2.4))
    return strip(frames)


def meter_strip():
    """A line's loudness: fourteen segments, sixteen frames, dark on the lit LCD."""
    w, h = G.METER_W, G.METER_H
    seg = w / float(SEGMENTS)
    frames = []
    for f in range(METER_FRAMES):
        lit = int(round(f / (METER_FRAMES - 1.0) * SEGMENTS))
        s = 4
        im = Image.new("RGBA", (w * s, h * s))
        d = ImageDraw.Draw(im)
        for k in range(SEGMENTS):
            box = [(k * seg + 1.5) * s, 3 * s, ((k + 1) * seg - 1.5) * s, (h - 3) * s]
            d.rounded_rectangle(box, radius=2 * s, fill=(INK if k < lit else FAINT) + (255,))
        frames.append(im.resize((w, h), Image.LANCZOS))
    return strip(frames)


def field():
    """What is printed on the big LCD and never changes: a zero line under each wave, the captions, the rules.
    Clear everywhere else: the lit glass is part of the rendered plate."""
    x0, y0, x1, y1 = G.LAMP_GLASS
    im = Image.new("RGBA", (x1 - x0, y1 - y0))
    d = ImageDraw.Draw(im)
    grid = FAINT + (255,)
    for n, cy in enumerate(G.LINE_Y):
        cy -= y0
        text(im, (74 - x0, cy), "LINE %d" % (n + 1), 21, CAPTION, "lm", track=2.0)
        sx, sy = G.SCOPE_X - x0, cy + G.SCOPE_DY
        d.line([sx, sy + G.SCOPE_H / 2.0, sx + G.SCOPE_W, sy + G.SCOPE_H / 2.0], fill=grid)
        d.line([sx + G.SCOPE_W / 2.0, sy + 4, sx + G.SCOPE_W / 2.0, sy + G.SCOPE_H - 4], fill=grid)
        text(im, (74 - x0, cy + G.METER_DY), "OUT", 19, CAPTION, "lm", track=1.6)
        d.line([74 - x0, cy + G.RULE_DY, x1 - x0 - 12, cy + G.RULE_DY], fill=CAPTION + (255,))
    for (col, row), s in zip(((0, 0), (1, 0), (0, 1), (1, 1)), ("TWIN", "RING", "CROSS", "NOISE")):
        text(im, (G.BLEND_X[col] - x0, G.BLEND_Y[row] - y0), s, 21, CAPTION, "lm", track=2.0)
    return im


# ---- small pictures of the choices ------------------------------------------------------------------------------
def _rand(i):
    x = (i * 2654435761 + 12345) & 0xffffffff
    x ^= x >> 16; x = (x * 0x7feb352d) & 0xffffffff; x ^= x >> 15
    return (x & 0xffff) / 32767.5 - 1


def curve_icon(ys, size, colour, steps=False):
    s = 4
    im = Image.new("RGBA", (size * s, size * s))
    d = ImageDraw.Draw(im)
    n = len(ys)
    lo, hi = min(min(ys), 0), max(max(ys), 1e-6)
    pad = 8 * s
    pts = [(pad + i * (size * s - 2 * pad) / (n - 1), size * s - pad - (y - lo) / (hi - lo) * (size * s - 2 * pad)) for i, y in enumerate(ys)]
    if steps:
        pts = [q for a, b in zip(pts, pts[1:]) for q in (a, (b[0], a[1]))] + [pts[-1]]
    d.line(pts, fill=colour + (255,), width=int(2.2 * s), joint="curve")
    return im.resize((size, size), Image.Resampling.LANCZOS)


def icons(kind, size, colour):
    """A film strip of pictures, one per choice of the parameter `kind`."""
    f = []
    m = 64
    if kind == "lshape":
        tri = lambda p: 4 * p if p < 0.25 else 2 - 4 * p if p < 0.75 else 4 * p - 4
        f = [curve_icon([math.sin(2 * math.pi * i / m) for i in range(m + 1)], size, colour),
             curve_icon([tri(i / m) for i in range(m + 1)], size, colour),
             curve_icon([1 - 2 * ((2 * i / m) % 1) for i in range(m + 1)], size, colour),
             curve_icon([1.0 if (2 * i / m) % 1 < 0.5 else -1.0 for i in range(m + 1)], size, colour),
             curve_icon([_rand(k + 3) for k in range(7)], size, colour, steps=True),
             curve_icon([sum(math.sin(2 * math.pi * (a * i / m + b)) * c for a, b, c in ((1, .1, .6), (2.3, .4, .3), (3.7, .7, .2))) for i in range(m + 1)], size, colour)]
    else:                                   # a wave at most of its shape; Wave B's list starts with Off (a flat line)
        m = 160
        f = [curve_icon([pd(k, i / m, 0.32 if k >= 5 else 0.86) for i in range(m + 1)], size, colour) for k in range(len(panel.WAVES))]
        if kind == "waveb":
            f.insert(0, curve_icon([0.0, 0.0], size, colour))
    return strip(f)


# ---- the Sounds mode tile ------------------------------------------------------------------------------------------
def tile_art(w=810, h=330):
    """Background for the Sounds mode tile: the lit LCD with a sine bending into a saw across it."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    u, v = xx / w, yy / h
    a, b = (np.array(k, np.float32) for k in ((86, 206, 196), (40, 150, 160)))
    rgb = a[None, None, :] * (1 - v)[:, :, None] + b[None, None, :] * v[:, :, None]
    rgb *= (1 - 0.25 * (u - 0.5) ** 2)[:, :, None]
    im = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    d = ImageDraw.Draw(im)
    for i in range(1, 12):
        d.line([i * w / 12.0, 0, i * w / 12.0, h], fill=(30, 120, 124, 70))
    for j in range(1, 5):
        d.line([0, j * h / 5.0, w, j * h / 5.0], fill=(30, 120, 124, 70))
    pts = []
    turns, n = 5, 1500
    for i in range(n + 1):
        t = i / n * turns
        y = pd(0, t % 1.0, min(1.0, int(t) / (turns - 1.0)))
        pts.append((10 + i / n * (w - 20), h / 2.0 - y * (h / 2.0 - 40)))
    im.alpha_composite(trace(pts, (w, h), 6.0, (6, 52, 60)))
    return im.convert("RGB")

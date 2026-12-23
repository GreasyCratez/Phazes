"""panel_paint.py - the silk-screen print on Phazes's panel, one picture per page, drawn from code.

    python tools/panel_paint.py          writes tools/chassis/print_<page>.png (3 x screen pixels)

Green ink on mid-grey enamel, after the digital polysynths of the 1980s: the Greasy.wtf mark and the PHAZES wordmark
in white in the header, a thin frame with a green header tab round every Q-Link column, a ring of scale marks round
every knob, the names in green, the notes, and on PHAZE the frame of the big LCD and its legend. One accent, the
LCD's blue-green, for the page marker and the bipolar zeros. Original lettering; no maker's marks but our own.
"""
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gc_mark  # noqa: E402
import panel  # noqa: E402
import panel_geom as G  # noqa: E402

S = 3
PANEL = (84, 86, 90)
IVORY = (128, 228, 152)       # the ink: green
WHITE = (236, 240, 234)       # the header
SOFT = (178, 198, 184)        # notes and the page's description
RULE = (132, 138, 134)        # frames and the small scale marks
TICK = (216, 222, 216)        # the long scale marks
TABINK = (20, 30, 24)         # letters on a green tab
GREEN = (104, 214, 206)       # the accent: the LCD's blue-green
OUT = os.path.join(HERE, "chassis")


def font(size, kind="semi"):
    name = {"semi": "BarlowSemiCondensed-SemiBold.ttf", "medium": "BarlowSemiCondensed-Medium.ttf",
            "black": "TitilliumWeb-Black.ttf", "bold": "TitilliumWeb-Bold.ttf"}[kind]
    return ImageFont.truetype(os.path.join(HERE, "fonts", name), int(round(size * S)))


def text(d, x, y, s, size, fill=IVORY, anchor="lm", track=0.0, kind="semi"):
    """Text at screen pixel x, y. Returns its width in screen pixels."""
    f = font(size, kind)
    if not track:
        d.text((x * S, y * S), s, font=f, fill=fill, anchor=anchor)
        return f.getlength(s) / S
    w = sum(f.getlength(c) for c in s) / S + track * (len(s) - 1)
    cx = x - w / 2.0 if anchor[0] == "m" else x - w if anchor[0] == "r" else x
    for c in s:
        d.text((cx * S, y * S), c, font=f, fill=fill, anchor="l" + anchor[1])
        cx += f.getlength(c) / S + track
    return w


def frame(d, box, title):
    """A thin rounded frame; its title sits in an ivory tab at the top left, dark letters on light."""
    x0, y0, x1, y1 = box
    d.rounded_rectangle([x0 * S, y0 * S, x1 * S, y1 * S], radius=9 * S, outline=RULE, width=int(1.4 * S))
    f = font(19)
    w = sum(f.getlength(c) for c in title) / S + 1.8 * (len(title) - 1)
    d.rounded_rectangle([x0 * S, y0 * S, (x0 + w + 30) * S, (y0 + G.TAB_H) * S], radius=9 * S, fill=IVORY)
    d.rectangle([x0 * S, (y0 + 12) * S, (x0 + 12) * S, (y0 + G.TAB_H) * S], fill=IVORY)          # square where it meets the frame
    d.rectangle([(x0 + w + 18) * S, y0 * S, (x0 + w + 30) * S, (y0 + 12) * S], fill=IVORY)
    text(d, x0 + 15, y0 + G.TAB_H / 2.0 - 0.5, title, 19, TABINK, "lm", 1.8)


def scale(d, x, y, bipolar, steps=0):
    """Scale marks round a knob: eleven (the ends and the middle longer), or one per choice of a short list."""
    r = G.KNOB[0] * G.PPU
    n = steps if 2 <= steps <= 9 else 11
    for i in range(n):
        a = math.radians(-G.SWEEP / 2 + G.SWEEP * i / (n - 1))
        major = i in (0, n - 1) or (n % 2 == 1 and i == n // 2) or steps
        r0, r1 = r + 5, r + (12 if major else 9.5)
        p = [(x + q * math.sin(a), y - q * math.cos(a)) for q in (r0, r1)]
        col = GREEN if bipolar and n % 2 == 1 and i == n // 2 else TICK if major else RULE
        d.line([(p[0][0] * S, p[0][1] * S), (p[1][0] * S, p[1][1] * S)], fill=col, width=int((2.2 if major else 1.5) * S))


def wordmark(d, x, y):
    """PHAZES: heavy, wide-set letters. Returns the right edge."""
    return x + text(d, x, y, "PHAZES", 31, WHITE, "lm", 5.4, "black")


def header(im, d, page):
    gc_mark.stamp(im, 64 * S, int((G.HEADER_Y - 100 / gc_mark.ASPECT / 2) * S), 100 * S, WHITE)
    x = wordmark(d, 182, G.HEADER_Y - 1) + 22
    d.line([x * S, (G.HEADER_Y - 14) * S, x * S, (G.HEADER_Y + 14) * S], fill=RULE, width=int(1.4 * S))
    text(d, x + 20, G.HEADER_Y, G.SUBTITLE[page], 22, SOFT, "lm", 0.4, "medium")
    w = text(d, G.W - 74, G.HEADER_Y, page, 22, WHITE, "rm", 3.2)
    d.rounded_rectangle([(G.W - 74 - w - 30) * S, (G.HEADER_Y - 5) * S, (G.W - 74 - w - 14) * S, (G.HEADER_Y + 5) * S], radius=5 * S, fill=GREEN)
    d.line([44 * S, 57 * S, (G.W - 44) * S, 57 * S], fill=RULE, width=int(1.2 * S))


def paint(page):
    im = Image.new("RGB", (G.W * S, G.H * S), PANEL)
    d = ImageDraw.Draw(im)
    header(im, d, page)
    for caption, box, col in G.columns(page):
        frame(d, box, caption)
    if page == "PHAZE":
        frame(d, G.LAMP_FRAME, "WAVES")
        x, y, lines = G.LEGEND
        for line in lines:
            text(d, x, y, line, 22, SOFT, "lm", 0.2, "medium")
            y += 29
    for i, cell in G.cells(page):
        p = G.parts(cell)
        par = panel.params[i]
        choices = len(par[7]) if par[6] == "choice" else 0
        scale(d, p["knob"][0], p["knob"][1], par[3] < 0, choices)
        text(d, p["name"][0], p["name"][1], G.short(i), 22, IVORY, "lm", 1.5)
    for box, title, x, y, lines in G.notes(page):
        if box:
            frame(d, box, title)
        for line in lines:
            text(d, x, y, line, 22, SOFT, "lm", 0.2, "medium")
            y += 29
    im.save(os.path.join(OUT, "print_%s.png" % page.lower().replace(" ", "")))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for page in G.PAGES:
        paint(page)
    print("print: %d pages" % len(G.PAGES))

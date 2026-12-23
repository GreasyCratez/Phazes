"""panel_geom.py - where everything sits on Phazes's six pages, in final screen pixels (1280 x 628).

The print painter (panel_paint.py), the Blender bake (render_plates.py) and the skin (make_skin.py) all read this one
file, so the art, the hardware and the touch areas cannot drift apart. It needs only panel.py (the parameter contract).

The bake's camera is orthographic and tilted TILT degrees, so a rectangle on the panel stays a rectangle on the screen
and a point of the panel's top lands exactly where it is written here. Only things that stand up shift upwards, by
height * sin(TILT) * PPU pixels (a knob's cap: about 9 px).

The instrument: a mid-grey enamelled panel with green print between two walnut cheeks. Every Q-Link column is a
printed frame with a green header tab; in it up to four cells, each a knob on the left, its name in print and its
live value in a small blue-green LCD. PHAZE adds the big LCD on the left: both lines' waves as they are bent right
now, their loudness, and the blend settings.
"""
import math

import panel

W, H = 1280, 628
PPU = 100.0
TILT = 15.0
CT = math.cos(math.radians(TILT))    # a circle on the panel is this much flatter on the screen
PANEL_Z = 0.42                    # top of the panel over the chassis
CHEEK = 36                        # each wooden cheek, in screen pixels
KNOB = (0.33, 0.37)               # skirt radius and height, in units (1 unit = PPU pixels)
CAP = 0.56                        # the cap's radius, in skirt radii
SWEEP = 270.0                     # a knob's travel in degrees, centred on 12 o'clock

HEADER_Y = 32                     # centre line of the header print
COL_TOP, COL_BOT = 64, 620        # a column's printed frame
TAB_H = 26                        # its header tab
ROW0, PITCH, CELL_H = 98, 129, 124
WIN_H = 42                        # a read-out's glass


def columns_x(page):
    """(x of the first column, column width, gap)."""
    return (470, 250, 8) if page == "PHAZE" else (44, 292, 8)


def cell_rect(page, c, r):
    x0, w, gap = columns_x(page)
    x = x0 + (w + gap) * c
    return (x + 5, ROW0 + PITCH * r, x + w - 5, ROW0 + PITCH * r + CELL_H)


def parts(cell):
    """Where a cell's parts are: knob centre on the panel, the name's left-middle point, the read-out's glass."""
    x0, y0, x1, y1 = cell
    return dict(knob=(x0 + 50, y0 + 66), name=(x0 + 104, y0 + 36), window=(x0 + 100, y0 + 56, x1 - 5, y0 + 56 + WIN_H))


# ---- PHAZE's left side: the big LCD ------------------------------------------------------------------------------------
LAMP_FRAME = (44, COL_TOP, 462, COL_BOT)
LAMP_GLASS = (62, 104, 444, 500)          # the LCD's glass
SCOPE_W, SCOPE_H = 336, 60                # the picture of a line's wave (two turns)
SCOPE_X = 85
LINE_Y = (120, 244)                       # centre line of each line's caption; the rest of a line hangs below it
SCOPE_DY, METER_DY, RULE_DY = 14, 90, 108
METER_X, METER_W, METER_H = 124, 196, 20  # a line's loudness
VALUE_X, VALUE_W, VALUE_H = 322, 112, 30  # the live values at the right edge
BLEND_Y = (392, 444)                      # two rows of blend settings, two to a row
BLEND_X = (74, 262)
LEGEND = (62, 530, ["A sine, read at an uneven speed.", "Shape says how uneven: 0 is the", "pure sine, 100 the whole wave."])


# ---- what is on each page -------------------------------------------------------------------------------------------
SUBTITLE = {
    "PHAZE": "two lines of phase distortion",
    "LINE 1": "tuning, envelopes and what moves the shape",
    "LINE 2": "tuning, envelopes and what moves the shape",
    "MOD": "vibrato, the shape LFO, pitch and touch",
    "FX": "effects",
    "PLAY": "playing",
}
# Notes: (column, lines). A column the page does not have becomes a NOTES frame of its own (first line = its title);
# otherwise the lines go under that column's cells.
NOTES = {
    "PLAY": [(2, ["HOW IT WORKS", "A line reads a sine wave,", "but not at an even speed.", "Shape is how uneven: it", "turns the sine into a saw,", "a square, a pulse or a", "resonant sweep.", "",
                  "The shape envelope does", "what a filter envelope", "does on other synths.", "",
                  "Wave B takes every second", "turn: two waves at once,", "and an octave below."]),
             (3, ["TRY THIS", "Reso waves with a slow", "shape envelope: a filter", "sweep with no filter.", "",
                  "Twin for width. Ring and", "Cross with line 2 tuned a", "fifth or more away: bells.", "",
                  "Noise shakes line 2's", "pitch: breath and wind.", "",
                  "LFO Sync follows the", "MPC's tempo."])],
}
PREFIX = ("L1 Shape ", "L2 Shape ", "L1 Amp ", "L2 Amp ", "L1 ", "L2 ", "Vibrato ", "LFO ", "Pitch ", "Chorus ", "Delay ", "Reverb ")
NAMES = {"vib": "DEPTH", "vellevel": "VELOCITY", "presslevel": "PRESS LEVEL", "wheelvib": "WHEEL VIB", "pdest": "GOES TO", "kenv": "ENV KEYS",
         "pshape": "PRESS SHAPE", "wshape": "WHEEL SHAPE", "tune": "FINE TUNE", "l1slfo": "LFO", "l2slfo": "LFO"}
ICONS = {"l1wave": "wave", "l2wave": "wave", "l1waveb": "waveb", "l2waveb": "waveb", "vshape": "lshape", "sshape": "lshape"}
PAGES = [t[0] for t in panel.TABS]


def short(i):
    """A cell's printed name drops the column's own word: 'Amp Attack' under LOUDNESS reads 'ATTACK'."""
    if panel.params[i][0] in NAMES:
        return NAMES[panel.params[i][0]]
    n = panel.params[i][1]
    for pre in PREFIX:
        if n.startswith(pre) and len(n) > len(pre):
            n = n[len(pre):]
            break
    return n.upper()


def columns(page):
    """[(caption, frame rectangle, [(parameter index, cell rectangle)])] for a page's Q-Link columns."""
    x0, w, gap = columns_x(page)
    out = []
    for c, (caption, ids) in enumerate(panel.pages[page]):
        x = x0 + (w + gap) * c
        out.append((caption, (x, COL_TOP, x + w, COL_BOT), [(i, cell_rect(page, c, r)) for r, i in enumerate(ids)]))
    return out


def cells(page):
    """Every knob cell of a page: (parameter index, cell rectangle)."""
    return [q for _, _, col in columns(page) for q in col]


def notes(page):
    """(frame rectangle or None, title or None, x, first baseline y, lines) for each block of notes."""
    x0, w, gap = columns_x(page)
    n = len(panel.pages[page])
    out = []
    for c, lines in NOTES.get(page, []):
        x = x0 + (w + gap) * c
        if c >= n:
            out.append(((x, COL_TOP, x + w, COL_BOT), lines[0], x + 16, COL_TOP + 58, lines[1:]))
        else:
            rows = len(panel.pages[page][c][1])
            out.append((None, None, x + 16, ROW0 + PITCH * rows + 22, lines))
    return out

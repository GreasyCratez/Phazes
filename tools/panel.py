"""One ordered contract for Phazes: the parameter list (order and ids are permanent once released), which page and
Q-Link column each parameter is on, and src/ph_params.h for the engine. tools/make_skin.py imports it to draw the skin.

    python tools/panel.py        writes src/ph_params.h and refreshes plugin.json
"""
import json, pathlib

VERSION = "0.1.0"
UID = "Phzs"
DESCRIPTION = ("Phase distortion synthesizer in the manner of the 1980s digital polysynths. A sine wave is read at an "
               "uneven speed, and how uneven is the Shape: at zero a pure sine, at full a saw, a square, a pulse or a "
               "resonant sweep, with no filter anywhere. Two lines a voice, each with two waves that can alternate "
               "cycle by cycle, its own shape and loudness envelopes, tuning and pan; a detuned twin of every line, "
               "ring and cross modulation, noise, a sub oscillator, vibrato, a shape LFO in time with the MPC, "
               "chorus, delay and reverb. Eight voices, 100 programs.")
root = pathlib.Path(__file__).resolve().parents[1]

WAVES = ["Saw", "Square", "Pulse", "Double", "Saw Pulse", "Reso Saw", "Reso Tri", "Reso Trap"]
WAVES_B = ["Off"] + WAVES
LSHAPES = ["Sine", "Triangle", "Saw", "Square", "Steps", "Drift"]
SYNC = ["Free", "8 Bars", "4 Bars", "2 Bars", "1 Bar", "1/2", "1/4", "1/8", "1/16"]
DIVS = ["1/16", "1/8 T", "1/8", "1/8 D", "1/4", "1/4 D", "1/2"]
VOICES = ["Mono", "Legato", "4", "6", "8"]
PDEST = ["Both", "Line 1", "Line 2"]

pages = {}      # page -> list of columns, each (caption, [parameter indices])
params = []     # (id, name, default, lo, hi, unit, kind, choices, decimals)


def page(label):
    global cols
    cols = pages.setdefault(label, [])


def col(caption):
    global slots
    slots = []
    cols.append((caption, slots))


def add(id, name, val, lo=0, hi=100, unit="%", kind="float", choices=None, dec=0):
    slots.append(len(params))
    params.append((id, name, val, lo, hi, unit, kind, choices, dec))


def choice(id, name, opts, index=0):
    add(id, name, index, 0, len(opts) - 1, "", "choice", opts)


def whole(id, name, val, lo, hi, unit=""):
    add(id, name, val, lo, hi, unit, "int")


def adsr(pre, name, a, d, s, r):
    add(pre + "atk", name + " Attack", a, 1, 8000, "ms", "log")
    add(pre + "dec", name + " Decay", d, 5, 10000, "ms", "log")
    add(pre + "sus", name + " Sustain", s)
    add(pre + "rel", name + " Release", r, 5, 12000, "ms", "log")


# Parameter 0 is the master volume: the MPC nudges parameter 0 on every load. It is drawn on the FX page (TONE).
page("FX")
col("TONE")
add("volume", "Volume", -8, -40, 6, "dB", dec=1)
tone = slots

page("PHAZE")
for n, (wave, shape, level) in enumerate(((0, 0, 100), (0, 0, 0)), 1):
    col("LINE %d" % n)
    choice("l%dwave" % n, "L%d Wave" % n, WAVES, wave)
    choice("l%dwaveb" % n, "L%d Wave B" % n, WAVES_B, 0)       # not Off: the two waves take turns, cycle by cycle
    add("l%dshape" % n, "L%d Shape" % n, shape)                 # how far the sine is bent before the envelope adds to it
    add("l%dlevel" % n, "L%d Level" % n, level)
col("BLEND")
add("twin", "Twin", 0)             # a detuned copy of every line, left and right
add("ring", "Ring", 0)             # line 2 becomes line 1 x line 2
add("cross", "Cross", 0)           # line 2 pushes line 1's phase
add("noise", "Noise", 0)           # noise shakes line 2's pitch

for n in (1, 2):
    page("LINE %d" % n)
    p = "l%d" % n
    col("TUNE")
    whole(p + "oct", "L%d Octave" % n, 0, -2, 2)
    whole(p + "semi", "L%d Semi" % n, 0, -12, 12, "st")
    add(p + "fine", "L%d Fine" % n, 0, -50, 50, "ct", dec=1)
    add(p + "pan", "L%d Pan" % n, 0, -100, 100)
    col("SHAPE ENVELOPE")
    adsr(p + "s", "L%d Shape" % n, 2, 600, 20, 400)
    col("LOUDNESS")
    adsr(p + "a", "L%d Amp" % n, 3, 600, 85, 300)
    col("SHAPE MOVES")
    add(p + "senv", "L%d Env Amount" % n, 60, -100, 100)
    add(p + "skey", "L%d Key Follow" % n, 20)
    add(p + "svel", "L%d Velocity" % n, 30)
    add(p + "slfo", "L%d LFO" % n, 0, -100, 100)

page("MOD")
col("VIBRATO")
add("vib", "Vibrato", 0)
add("vrate", "Vibrato Rate", 5.5, 0.1, 20, "Hz", "log", dec=2)
choice("vshape", "Vibrato Shape", LSHAPES, 0)
add("vdelay", "Vibrato Delay", 300, 0, 5000, "ms")
col("SHAPE LFO")
add("srate", "LFO Rate", 0.8, 0.02, 30, "Hz", "log", dec=2)
choice("sshape", "LFO Shape", LSHAPES, 1)
choice("ssync", "LFO Sync", SYNC, 0)
add("sphase", "LFO Spread", 0, 0, 180, "deg")
col("PITCH ENVELOPE")
add("pamt", "Pitch Amount", 0, -24, 24, "st", dec=1)
add("ptime", "Pitch Time", 80, 2, 5000, "ms", "log")
choice("pdest", "Pitch To", PDEST, 0)
add("drift", "Drift", 8)
col("TOUCH")
add("pshape", "Press Shape", 0)
add("wshape", "Wheel Shape", 0)
add("wheelvib", "Wheel Vibrato", 40)
add("presslevel", "Pressure Level", 0)

page("FX")
col("CHORUS")
add("chorus", "Chorus", 20)
add("chrate", "Chorus Rate", 0.5, 0.05, 8, "Hz", "log", dec=2)
add("chdepth", "Chorus Depth", 50)
add("width", "Width", 100, 0, 200)
col("DELAY")
add("dmix", "Delay", 0)
choice("dtime", "Delay Time", DIVS, 3)
add("dfb", "Delay Repeat", 40, 0, 95)
add("dtone", "Delay Tone", 60)
col("REVERB")
add("rmix", "Reverb", 18)
add("rsize", "Reverb Size", 60)
add("rdamp", "Reverb Damp", 45)
add("rmod", "Reverb Mod", 30)
slots = tone
add("drive", "Drive", 0)
add("low", "Low", 0, -12, 12, "dB", dec=1)
add("high", "High", 0, -12, 12, "dB", dec=1)
# on screen TONE is the last column, with Volume at the bottom
pages["FX"] = pages["FX"][1:] + [("TONE", tone[1:] + tone[:1])]

page("PLAY")
col("KEYS")
choice("voices", "Voices", VOICES, 4)
add("glide", "Glide", 0, 0, 2000, "ms")
whole("bend", "Bend", 2, 1, 24, "st")
add("vellevel", "Vel Level", 45)
col("BODY")
whole("octave", "Octave", 0, -3, 3)
add("tune", "Fine Tune", 0, -100, 100, "ct")
add("sub", "Sub", 0)
add("kenv", "Env Key Follow", 25)       # higher keys run their envelopes faster, as strings and bars do

# Display parameters, appended after the sound: which picture of each line's wave to show (wave x how far it is bent
# right now) and how loud each line is. Not on a Q-Link, not automatable, no value text. The engine sets them
# (Phazes.cpp, show()).
VIEW_STEPS = 8
page("LIVE")
col("LIVE")
add("view1", "View 1", 0, 0, 1, "")
add("view2", "View 2", 0, 0, 1, "")
add("lamp1", "Meter 1", 0, 0, 1, "")
add("lamp2", "Meter 2", 0, 0, 1, "")

ID = {p[0]: i for i, p in enumerate(params)}
SOUND = ID["view1"]      # number of sound parameters (programs set these)
TABS = [("PHAZE", 0, 0), ("LINE 1", 1, 0), ("LINE 2", 2, 0), ("MOD", 3, 0), ("FX", 4, 0), ("PLAY", 5, 0)]


def generate():
    path = root / "plugin.json"
    p = json.loads(path.read_text())
    p.update(version=VERSION, uid=UID, url="https://greasy.wtf/cratez", description=DESCRIPTION)
    path.write_text(json.dumps(p, indent=2) + "\n")
    enum = ", ".join("k" + a[0] for a in params)
    counts = "constexpr int kSound = k%s, kViewSteps = %d;" % (params[SOUND][0], VIEW_STEPS)
    src = ["// Written by tools/panel.py: do not edit. The order and the ids are permanent.", "#pragma once",
           '#include "mpc_plugin.h"', "namespace ph {", "enum Param { " + enum + ", Count };", counts,
           "inline mpc::Param descriptor(int i) {", "    switch (i) {"]
    for i, (id, name, v, lo, hi, u, k, c, dec) in enumerate(params):
        a = '%s,%s,%s,"%s"' % (lo, hi, v, u)
        if k in ("float", "log"):
            a += ",%d" % dec
        if k == "choice":
            a = "{" + ",".join(json.dumps(t) for t in c) + "}," + str(v)
        src.append('    case %d: return mpc::%sParam("%s","%s",%s);' % (i, k, id, name, a))
    (root / "src/ph_params.h").write_text("\n".join(src + ["    default: return {};", "    }", "}", "}"]) + "\n")
    print("panel: %d parameters (%d sound + %d display), %d pages" % (len(params), SOUND, len(params) - SOUND, len(TABS)))


if __name__ == "__main__":
    generate()

"""Phazes factory programs: the source of truth. Writes src/ph_bank.h.

    python tools/bank.py            write the header (uses tools/bank_levels.json when it is there)
    python tools/bank.py --level    read build/levels.txt (written by the probe) and store a Volume for every program
                                    so they all play at about the same loudness, then write the header

A program is a name plus the parameters that differ from the defaults (ids from tools/panel.py; a choice may be given
by its name). Names are moods and plain words, never brands or artists.
"""
import json, sys, pathlib
import panel

root = pathlib.Path(__file__).resolve().parents[1]
TARGET_DB = -19.0       # RMS of the probe's four-note chord (or its one bass note) over three seconds
PEAK_MAX = 0.62         # ... but never a peak above this


def prog(name, **kw):
    v = {}
    for k, x in kw.items():
        assert k in panel.ID, (name, k)
        p = panel.params[panel.ID[k]]
        if isinstance(x, str):
            assert p[6] == "choice" and x in p[7], (name, k, x)
            x = p[7].index(x)
        v[k] = x
    return name, v


def L(n, s=None, a=None, **kw):
    """One line's settings: wave, waveb, shape, level, oct, semi, fine, pan, senv, skey, svel, slfo; s / a = the shape
    and loudness envelopes as (attack ms, decay ms, sustain %, release ms)."""
    v = {"l%d%s" % (n, k): x for k, x in kw.items()}
    for pre, e in (("s", s), ("a", a)):
        if e:
            v.update({"l%d%s%s" % (n, pre, k): x for k, x in zip(("atk", "dec", "sus", "rel"), e)})
    return v


def P(name, *parts, **kw):
    v = {}
    for part in parts:
        v.update(part)
    v.update(kw)
    return prog(name, **v)


DRY = dict(chorus=0, rmix=0, dmix=0)
MONO = dict(voices="Mono")
LEG = dict(voices="Legato")
ROOM = dict(rmix=22, rsize=45)
HALL = dict(rmix=38, rsize=78, rdamp=35)
WIDE = dict(chorus=45, chdepth=60, width=140)
ECHO = dict(dmix=22, dtime="1/8 D", dfb=42)
PADA = (500, 1500, 85, 1800)        # a pad's loudness
ORG = (4, 200, 100, 120)            # an organ's
PLK = (2, 900, 0, 700)              # a pluck's
KEYA = (2, 2400, 0, 600)            # a struck key's


def bass(name, *parts, **kw):
    base = dict(voices="Mono", chorus=0, rmix=6, octave=-1, kenv=0, drift=4, vellevel=35)
    base.update(kw)
    return P(name, *parts, **base)


PROGRAMS = [
    # ---- 1-8: the instrument at a glance ----
    P("Phaze One", L(1, shape=5, senv=70, s=(2, 700, 15, 400), a=(3, 900, 70, 350)), twin=25),
    P("Glass Tines", L(1, wave="Double", shape=0, senv=45, svel=70, s=(1, 350, 0, 300), a=KEYA),
      L(2, wave="Saw", level=45, oct=2, shape=0, senv=30, svel=80, skey=40, s=(1, 120, 0, 120), a=(1, 500, 0, 400)),
      twin=15, chorus=35, rmix=24, kenv=45, vellevel=60),
    P("Brass Section", L(1, shape=8, senv=62, svel=45, skey=25, s=(70, 500, 55, 250), a=(25, 300, 90, 220)),
      L(2, level=80, fine=8, shape=8, senv=55, svel=45, skey=25, s=(95, 600, 50, 250), a=(35, 300, 90, 220), pan=20),
      L(1, pan=-20), twin=22, chorus=18, **ROOM),
    P("Rubber Bass", L(1, wave="Reso Saw", shape=8, senv=55, svel=50, skey=0, s=(1, 220, 5, 120), a=(1, 500, 70, 110)),
      sub=45, **MONO, **DRY, octave=-1, kenv=0, glide=25),
    P("Slow Strings", L(1, shape=50, senv=18, s=(600, 1500, 70, 1500), a=PADA, slfo=10, pan=-25),
      L(2, level=75, oct=1, fine=-6, shape=38, senv=20, s=(800, 1500, 60, 1500), a=(650, 1500, 85, 2000), slfo=-10, pan=25),
      twin=48, srate=0.35, sphase=90, **WIDE, **HALL, vellevel=25),
    P("Sweep Lead", L(1, wave="Reso Saw", shape=18, senv=70, svel=20, skey=10, s=(4, 900, 25, 400), a=(3, 400, 90, 250)),
      **LEG, glide=60, vib=6, vdelay=450, wshape=35, **ECHO, rmix=18, chorus=12),
    P("Cathedral Bell", L(1, shape=0, senv=20, s=(1, 2500, 0, 2500), a=(1, 5000, 0, 4000)),
      L(2, level=85, semi=7, oct=1, fine=14, shape=0, senv=10, s=(1, 900, 0, 900), a=(1, 3800, 0, 3500)),
      ring=100, cross=25, twin=12, kenv=35, **HALL, chorus=15, vellevel=55),
    P("Vowel Pad", L(1, wave="Reso Tri", shape=30, senv=0, slfo=45, a=PADA, pan=-30),
      L(2, wave="Reso Trap", level=85, shape=45, senv=0, slfo=-45, fine=7, a=PADA, pan=30),
      srate=0.18, sphase=120, twin=35, **WIDE, **HALL, vellevel=20),

    # ---- 9-24: bass ----
    bass("Square Deal", L(1, wave="Square", shape=35, senv=50, s=(1, 260, 10, 120), a=(1, 600, 75, 100)), sub=30),
    bass("Saw Floor", L(1, shape=30, senv=62, s=(1, 320, 12, 140), a=(1, 700, 80, 120)),
         L(2, level=70, fine=9, shape=25, senv=60, s=(1, 380, 10, 140), a=(1, 700, 80, 120)), sub=35),
    bass("Acid Squelch", L(1, wave="Reso Saw", shape=12, senv=80, svel=75, s=(1, 180, 0, 90), a=(1, 420, 55, 80)),
         glide=45, voices="Legato", drive=35, sub=15),
    bass("Wow Bass", L(1, wave="Reso Trap", shape=10, senv=65, s=(60, 300, 20, 150), a=(2, 500, 85, 120)), sub=40, glide=20),
    bass("Deep Sine", L(1, shape=0, senv=12, s=(1, 150, 0, 100), a=(2, 900, 85, 160)), sub=70, drive=15),
    bass("Pick Bass", L(1, wave="Saw Pulse", shape=25, senv=60, svel=60, s=(1, 140, 8, 100), a=(1, 900, 30, 140)),
         L(2, wave="Pulse", level=40, oct=1, shape=20, senv=60, s=(1, 60, 0, 60), a=(1, 120, 0, 90)), sub=25),
    bass("Slap Happy", L(1, wave="Pulse", waveb="Saw", shape=30, senv=65, svel=80, s=(1, 110, 5, 80), a=(1, 700, 35, 120)),
         sub=30, octave=0, high=3),
    bass("Fretless", L(1, wave="Double", shape=8, senv=30, s=(40, 500, 20, 200), a=(8, 900, 80, 220)),
         voices="Legato", glide=90, vib=4, vdelay=500, sub=20, rmix=14, chorus=15),
    bass("Octave Bounce", L(1, wave="Saw", waveb="Square", shape=55, senv=35, s=(1, 220, 10, 120), a=(1, 500, 70, 100)),
         octave=0, sub=0, drive=20),
    bass("Reso Growl", L(1, wave="Reso Saw", shape=22, senv=0, slfo=38, a=(2, 600, 90, 150)),
         L(2, wave="Square", level=60, shape=40, senv=20, a=(2, 600, 90, 150)), srate=5.5, ssync="1/8", sub=30, drive=40),
    bass("Wobble Deep", L(1, wave="Reso Trap", shape=32, senv=0, slfo=60, a=(2, 600, 100, 140)),
         ssync="1/4", sshape="Sine", sub=55, drive=25),
    bass("Metal Bass", L(1, shape=20, senv=55, s=(1, 260, 10, 140), a=(1, 700, 70, 120)),
         L(2, level=0, semi=7, oct=1, shape=0, senv=40, s=(1, 200, 0, 150)), cross=62, sub=30),
    bass("Sub Stab", L(1, wave="Square", shape=60, senv=30, s=(1, 90, 0, 80), a=(1, 240, 0, 140)), sub=60, drive=20),
    bass("Twin Engine", L(1, shape=40, senv=45, s=(1, 400, 20, 160), a=(1, 600, 85, 140)), twin=45, sub=40, chorus=10),
    bass("Clav Bass", L(1, wave="Pulse", shape=45, senv=40, svel=60, s=(1, 150, 15, 100), a=(1, 800, 40, 100)),
         L(2, wave="Saw Pulse", level=60, oct=1, shape=35, senv=50, s=(1, 120, 0, 90), a=(1, 500, 0, 100)), octave=0),
    bass("Dub Pressure", L(1, shape=4, senv=25, s=(1, 400, 0, 200), a=(3, 1200, 80, 260)), sub=80, low=3, high=-4, rmix=10),

    # ---- 25-36: brass and wind ----
    P("Soft Horns", L(1, shape=4, senv=45, svel=55, s=(110, 700, 55, 300), a=(60, 400, 90, 300), pan=-18),
      L(2, level=70, fine=-7, shape=4, senv=40, svel=55, s=(140, 700, 50, 300), a=(80, 400, 90, 300), pan=18),
      twin=18, **ROOM, chorus=22),
    P("Stab Brass", L(1, shape=12, senv=75, svel=55, s=(25, 220, 30, 160), a=(6, 260, 70, 160)),
      L(2, level=85, oct=-1, fine=6, shape=10, senv=70, svel=55, s=(35, 260, 30, 160), a=(8, 260, 70, 160)), twin=30, **ROOM),
    P("Fanfare", L(1, shape=10, senv=65, svel=50, s=(55, 400, 62, 220), a=(18, 300, 92, 200)),
      L(2, level=75, semi=7, shape=6, senv=55, svel=50, s=(70, 450, 55, 220), a=(22, 300, 92, 200)), twin=20, chorus=15, **ROOM),
    P("Swell Brass", L(1, shape=6, senv=70, s=(900, 1200, 70, 500), a=(350, 500, 95, 450)),
      L(2, level=80, fine=9, shape=6, senv=62, s=(1200, 1200, 65, 500), a=(450, 500, 95, 450)), twin=35, **HALL, chorus=25, pshape=25),
    P("Muted Trumpet", L(1, wave="Pulse", shape=30, senv=38, svel=50, s=(25, 300, 45, 160), a=(12, 300, 85, 160)),
      **LEG, glide=25, vib=5, vdelay=500, **ROOM, chorus=8),
    P("Low Tuba", L(1, wave="Saw Pulse", shape=10, senv=48, s=(60, 400, 40, 200), a=(30, 400, 90, 200)), octave=-1, sub=25,
      **MONO, **ROOM, chorus=8),
    P("Air Flute", L(1, wave="Double", shape=6, senv=18, s=(60, 400, 30, 200), a=(45, 400, 85, 220)),
      L(2, wave="Reso Tri", level=30, oct=1, shape=60, senv=-30, s=(5, 120, 0, 100), a=(10, 140, 12, 160)), noise=55,
      vib=7, vdelay=350, **LEG, glide=15, **HALL, chorus=10),
    P("Reed Pipe", L(1, wave="Square", shape=42, senv=22, svel=40, s=(30, 400, 60, 200), a=(18, 300, 90, 180)),
      vib=5, vdelay=600, **LEG, glide=20, **ROOM, pshape=20),
    P("Tin Whistle", L(1, wave="Double", shape=10, senv=15, s=(5, 200, 20, 150), a=(25, 300, 85, 160)),
      octave=1, pamt=-1.2, ptime=60, vib=8, vdelay=300, **LEG, **ROOM, noise=0),
    P("Sax Section", L(1, wave="Saw Pulse", shape=22, senv=48, svel=55, s=(40, 500, 50, 220), a=(20, 300, 88, 200), pan=-15),
      L(2, wave="Square", level=55, fine=6, shape=30, senv=30, s=(60, 500, 50, 220), a=(26, 300, 88, 200), pan=15),
      twin=15, vib=4, vdelay=500, **ROOM, chorus=14),
    P("Pan Pipes", L(1, wave="Double", shape=4, senv=25, s=(2, 180, 5, 150), a=(18, 700, 60, 400)),
      L(2, wave="Reso Saw", level=35, shape=70, senv=0, a=(4, 90, 0, 90)), noise=75, pamt=-0.8, ptime=40, **HALL, chorus=18),
    P("Bag Drone", L(1, wave="Saw Pulse", waveb="Square", shape=55, senv=10, a=ORG),
      L(2, wave="Square", level=70, oct=1, semi=7, shape=45, senv=0, a=ORG), twin=25, **ROOM, chorus=20, octave=-1),

    # ---- 37-50: strings, choirs and pads ----
    P("Silk Strings", L(1, shape=42, senv=22, s=(400, 1200, 70, 900), a=(260, 900, 88, 900), pan=-30),
      L(2, level=80, fine=11, shape=42, senv=22, s=(520, 1200, 70, 900), a=(320, 900, 88, 1100), pan=30),
      twin=55, **WIDE, **HALL, vib=3, vdelay=700),
    P("Digital Strings", L(1, shape=68, senv=12, a=(120, 800, 90, 600)),
      L(2, wave="Pulse", level=60, oct=1, shape=35, senv=10, a=(160, 800, 90, 700)), twin=40, **WIDE, rmix=28, high=2),
    P("Pizzicato", L(1, shape=45, senv=35, svel=50, s=(1, 160, 0, 160), a=(1, 320, 0, 300)),
      L(2, level=50, oct=1, shape=30, senv=30, s=(1, 90, 0, 90), a=(1, 200, 0, 200)), twin=15, **HALL, kenv=50),
    P("Tremolo Strings", L(1, shape=35, senv=0, slfo=40, a=(80, 800, 90, 500), pan=-25),
      L(2, level=80, fine=8, shape=35, senv=0, slfo=40, a=(100, 800, 90, 600), pan=25), srate=6.5, sshape="Triangle",
      twin=45, **WIDE, **HALL),
    P("Choir Aah", L(1, wave="Reso Tri", shape=34, senv=8, s=(300, 900, 60, 900), a=(350, 900, 90, 1100), slfo=6, pan=-25),
      L(2, wave="Reso Trap", level=75, shape=18, senv=8, fine=-8, s=(400, 900, 60, 900), a=(420, 900, 90, 1300), slfo=-6, pan=25),
      twin=50, srate=0.4, vib=4, vdelay=600, **WIDE, **HALL, drift=20),
    P("Choir Ooh", L(1, wave="Reso Tri", shape=14, senv=6, a=(400, 900, 90, 1300)),
      L(2, wave="Double", level=60, shape=20, senv=5, fine=6, a=(450, 900, 90, 1400)), twin=55, **WIDE, **HALL, drift=22, high=-3),
    P("Warm Blanket", L(1, shape=14, senv=22, s=(1500, 2500, 60, 2000), a=(900, 2000, 90, 2500), pan=-20),
      L(2, wave="Double", level=70, shape=25, senv=15, fine=-9, s=(2000, 2500, 60, 2000), a=(1100, 2000, 90, 2800), pan=20),
      twin=45, sub=20, **WIDE, **HALL, high=-2),
    P("Glass Pad", L(1, wave="Reso Saw", shape=45, senv=-30, s=(1800, 2500, 50, 2500), a=(700, 2000, 90, 2600), pan=-35),
      L(2, wave="Double", level=70, oct=1, shape=30, senv=20, fine=5, s=(900, 2500, 40, 2500), a=(900, 2000, 85, 3000), pan=35),
      twin=40, **WIDE, **HALL, dmix=15),
    P("Tide Pad", L(1, wave="Reso Trap", shape=40, senv=0, slfo=55, a=PADA, pan=-35),
      L(2, wave="Reso Saw", level=85, shape=40, senv=0, slfo=55, a=PADA, fine=6, pan=35),
      ssync="2 Bars", sshape="Sine", sphase=180, twin=30, **WIDE, **HALL),
    P("Night Organ Pad", L(1, wave="Double", shape=55, senv=10, a=(300, 900, 95, 1200)),
      L(2, wave="Square", level=55, oct=-1, shape=22, senv=10, a=(400, 900, 95, 1400)), twin=35, **WIDE, **HALL, drift=15),
    P("Polar Light", L(1, wave="Reso Tri", waveb="Double", shape=50, senv=0, slfo=35, a=(1200, 2000, 90, 3000), pan=-30),
      L(2, wave="Reso Saw", level=70, oct=1, shape=35, senv=0, slfo=-50, a=(1600, 2000, 85, 3500), pan=30),
      srate=0.11, sshape="Drift", twin=40, **WIDE, rmix=50, rsize=90, rdamp=25, dmix=18, dtime="1/4 D"),
    P("Fifth Wave", L(1, shape=28, senv=30, s=(700, 1500, 50, 1200), a=(300, 1200, 90, 1200), pan=-20),
      L(2, level=70, semi=7, shape=22, senv=30, s=(1000, 1500, 50, 1200), a=(380, 1200, 90, 1400), pan=20),
      twin=35, **WIDE, **HALL),
    P("Shimmer Bed", L(1, wave="Double", shape=70, senv=0, slfo=20, a=(900, 1500, 90, 2600), pan=-30),
      L(2, wave="Pulse", level=55, oct=2, shape=20, senv=0, slfo=35, a=(1400, 1500, 80, 3000), pan=30),
      srate=3.2, sshape="Steps", sphase=90, twin=45, **WIDE, rmix=48, rsize=88, dmix=20),
    P("Pressure Pad", L(1, shape=10, senv=15, a=(400, 1200, 90, 1500), pan=-20),
      L(2, wave="Reso Saw", level=65, shape=8, senv=10, fine=7, a=(500, 1200, 90, 1700), pan=20),
      pshape=65, wshape=50, presslevel=25, twin=40, **WIDE, **HALL),

    # ---- 51-64: keys ----
    P("Tine Piano", L(1, wave="Double", shape=2, senv=40, svel=80, s=(1, 500, 0, 300), a=(1, 3000, 0, 500)),
      L(2, level=40, oct=2, semi=0, fine=3, shape=0, senv=20, svel=90, s=(1, 90, 0, 90), a=(1, 260, 0, 200)),
      cross=18, kenv=45, chorus=40, chdepth=40, rmix=20, vellevel=65),
    P("Wurly Bark", L(1, wave="Saw Pulse", shape=6, senv=55, svel=85, s=(1, 380, 5, 250), a=(1, 2200, 0, 350)),
      twin=10, kenv=40, drive=30, chorus=25, rmix=16, vellevel=60),
    P("Dyno Keys", L(1, wave="Double", shape=10, senv=50, svel=75, s=(1, 260, 0, 200), a=KEYA),
      L(2, wave="Pulse", level=50, oct=1, shape=15, senv=45, svel=85, s=(1, 70, 0, 70), a=(1, 400, 0, 300)),
      kenv=45, chorus=50, chdepth=55, width=140, rmix=22, vellevel=60, high=2),
    P("Digital Grand", L(1, shape=12, senv=58, svel=70, skey=45, s=(1, 600, 4, 400), a=(1, 3600, 0, 500), pan=-12),
      L(2, wave="Saw Pulse", level=70, fine=4, shape=8, senv=50, svel=70, skey=45, s=(1, 900, 4, 400), a=(1, 4200, 0, 500), pan=12),
      kenv=55, twin=10, rmix=24, rsize=65, chorus=10, vellevel=65),
    P("Harpsi", L(1, wave="Pulse", waveb="Saw Pulse", shape=62, senv=25, skey=30, s=(1, 500, 20, 200), a=(1, 1800, 0, 180)),
      L(2, wave="Pulse", level=60, oct=1, shape=55, senv=20, skey=30, s=(1, 400, 10, 200), a=(1, 1400, 0, 180)),
      kenv=40, rmix=22, chorus=8, vellevel=15),
    P("Funk Clav", L(1, wave="Pulse", shape=50, senv=40, svel=70, s=(1, 130, 8, 90), a=(1, 900, 0, 90)),
      L(2, wave="Saw Pulse", level=55, shape=45, senv=45, svel=70, fine=5, s=(1, 100, 0, 90), a=(1, 700, 0, 90)),
      kenv=35, rmix=10, chorus=0, drive=25, wshape=40, vellevel=55),
    P("Toy Piano", L(1, wave="Double", shape=30, senv=40, s=(1, 120, 0, 120), a=(1, 700, 0, 400)),
      L(2, level=45, oct=2, semi=5, shape=0, senv=0, a=(1, 300, 0, 300)), ring=70, octave=1, kenv=40, **ROOM, chorus=10),
    P("Music Box", L(1, shape=0, senv=30, svel=60, s=(1, 200, 0, 200), a=(1, 1600, 0, 1400)),
      L(2, level=50, oct=2, fine=6, shape=0, senv=20, s=(1, 80, 0, 80), a=(1, 600, 0, 600)), octave=1, kenv=50, **HALL, dmix=14,
      chorus=12, vellevel=55),
    P("Church Organ", L(1, wave="Square", shape=55, senv=0, a=ORG, pan=-20),
      L(2, wave="Double", level=85, oct=1, shape=85, senv=0, a=ORG, pan=20), twin=20, sub=35, **HALL, chorus=15, vellevel=0),
    P("Drawbar Organ", L(1, wave="Double", shape=70, senv=0, a=(2, 100, 100, 60)),
      L(2, wave="Pulse", level=60, semi=7, oct=1, shape=10, senv=25, s=(1, 80, 0, 80), a=(1, 140, 55, 60)),
      chorus=55, chrate=5.5, chdepth=35, width=150, drive=30, rmix=14, vellevel=0, wshape=30),
    P("Combo Organ", L(1, wave="Square", shape=75, senv=0, a=(2, 100, 100, 70)),
      L(2, wave="Pulse", level=70, oct=1, shape=60, senv=0, a=(2, 100, 100, 70)), vib=9, vrate=6.2, vdelay=0, rmix=16, chorus=10,
      vellevel=0, high=3),
    P("Accordion", L(1, wave="Saw Pulse", waveb="Square", shape=48, senv=10, a=(35, 300, 95, 160), pan=-15),
      L(2, wave="Square", level=75, oct=1, fine=12, shape=42, senv=10, a=(45, 300, 95, 160), pan=15), twin=30, **ROOM, chorus=12,
      presslevel=35, vellevel=20),
    P("Vibes", L(1, shape=0, senv=25, svel=70, s=(1, 300, 0, 300), a=(1, 3200, 0, 2200)),
      L(2, level=45, oct=2, shape=0, senv=0, a=(1, 500, 0, 500)), twin=12, chorus=40, chrate=4.5, chdepth=25, **HALL, kenv=35,
      vellevel=60),
    P("Marimba", L(1, wave="Double", shape=0, senv=40, svel=60, s=(1, 60, 0, 60), a=(1, 600, 0, 500)),
      L(2, level=50, oct=2, shape=0, senv=0, a=(1, 110, 0, 110)), kenv=45, **ROOM, chorus=6, vellevel=60),

    # ---- 65-74: bells and metal ----
    P("Tubular", L(1, shape=0, senv=0, a=(1, 4500, 0, 4000)),
      L(2, level=90, semi=5, oct=1, fine=9, shape=10, senv=30, s=(1, 1500, 0, 1500), a=(1, 4000, 0, 3500)), ring=100, cross=30,
      kenv=30, **HALL, vellevel=55),
    P("Glocken", L(1, shape=0, senv=20, s=(1, 150, 0, 150), a=(1, 1500, 0, 1500)),
      L(2, level=70, oct=2, semi=4, fine=0, shape=0, senv=0, a=(1, 700, 0, 700)), cross=35, octave=1, kenv=45, **HALL, chorus=15,
      vellevel=60),
    P("Steel Pan", L(1, wave="Double", shape=20, senv=55, svel=70, s=(1, 260, 5, 260), a=(1, 1500, 0, 900)),
      L(2, level=55, oct=1, semi=0, fine=10, shape=0, senv=30, s=(8, 200, 0, 200), a=(1, 900, 0, 700)), cross=28, pamt=0.4, ptime=40,
      kenv=35, **ROOM, chorus=22, vellevel=60),
    P("Gamelan", L(1, shape=0, senv=30, s=(1, 400, 0, 400), a=(1, 2600, 0, 2000), pan=-20),
      L(2, level=80, semi=8, oct=1, fine=-22, shape=0, senv=20, s=(1, 700, 0, 700), a=(1, 3000, 0, 2400), pan=20),
      ring=85, cross=45, twin=18, kenv=30, **HALL, dmix=12),
    P("Ice Bell", L(1, wave="Reso Saw", shape=70, senv=-40, s=(1, 1500, 0, 1500), a=(1, 3500, 0, 3000)),
      L(2, level=60, oct=2, semi=7, shape=0, senv=0, a=(1, 2000, 0, 2000)), ring=60, twin=25, octave=1, kenv=30, rmix=45, rsize=85,
      dmix=20, chorus=20),
    P("Chime Garden", L(1, shape=0, senv=0, a=(1, 3000, 0, 3000), pan=-12),
      L(2, level=85, semi=10, oct=1, fine=18, shape=0, senv=0, a=(1, 2200, 0, 2200), pan=12), ring=100, twin=20, kenv=40,
      dmix=32, dtime="1/8 D", dfb=55, rmix=40, rsize=80, vellevel=55),
    P("Anvil", L(1, shape=30, senv=60, s=(1, 90, 0, 90), a=(1, 500, 0, 400)),
      L(2, level=90, semi=6, oct=1, fine=31, shape=25, senv=50, s=(1, 200, 0, 200), a=(1, 700, 0, 500)), ring=100, cross=70,
      kenv=20, **ROOM, drive=20),
    P("Bowl", L(1, shape=0, senv=10, a=(900, 3000, 80, 4000), pan=-10),
      L(2, level=75, semi=7, oct=1, fine=6, shape=0, senv=0, a=(1400, 3000, 70, 4500), pan=10), ring=50, cross=20, twin=30,
      vib=2, vdelay=0, vrate=0.6, rmix=50, rsize=90, chorus=25, drift=25),
    P("Kalimba", L(1, wave="Double", shape=8, senv=60, svel=70, s=(1, 50, 0, 50), a=(1, 900, 0, 700)),
      L(2, wave="Pulse", level=35, oct=2, semi=3, shape=30, senv=0, a=(1, 40, 0, 40)), kenv=45, **ROOM, dmix=14, vellevel=60),
    P("Crystal Rain", L(1, shape=0, senv=30, s=(1, 100, 0, 100), a=(1, 900, 0, 900)),
      L(2, level=70, oct=2, semi=7, shape=0, senv=0, a=(1, 500, 0, 500)), cross=30, twin=15, octave=1, kenv=50, dmix=38,
      dtime="1/8 T", dfb=60, dtone=75, rmix=42, rsize=85),

    # ---- 75-86: leads ----
    P("Solo Saw", L(1, shape=55, senv=30, s=(2, 400, 40, 250), a=(2, 300, 95, 200)), twin=30, **LEG, glide=40, vib=6, vdelay=400,
      **ECHO, rmix=16, wshape=30),
    P("Reso Singer", L(1, wave="Reso Tri", shape=25, senv=45, s=(150, 700, 45, 300), a=(15, 300, 92, 250)), **LEG, glide=70,
      vib=7, vdelay=350, pshape=40, wshape=40, **ECHO, rmix=20),
    P("Square Hero", L(1, wave="Square", shape=70, senv=15, a=(2, 300, 95, 180)),
      L(2, wave="Square", level=60, oct=1, fine=7, shape=50, senv=15, a=(2, 300, 95, 180)), **LEG, glide=35, vib=6, vdelay=300,
      **ECHO, rmix=14),
    P("Sync Scream", L(1, wave="Reso Saw", shape=30, senv=65, s=(3, 1400, 30, 500), a=(2, 300, 95, 220)),
      L(2, wave="Reso Saw", level=70, fine=9, shape=38, senv=60, s=(3, 1800, 30, 500), a=(2, 300, 95, 220)),
      **LEG, glide=45, drive=45, wshape=45, vib=5, vdelay=500, **ECHO, rmix=16),
    P("Whistler", L(1, shape=0, senv=6, a=(25, 300, 95, 200)), **LEG, glide=80, vib=9, vdelay=250, vrate=5.8, pamt=-1.5, ptime=70,
      octave=1, **HALL, dmix=18),
    P("Chiptune", L(1, wave="Square", shape=98, senv=0, skey=0, a=(1, 100, 100, 40)), **MONO, vib=0, **DRY, pamt=12, ptime=12,
      vellevel=0, kenv=0, drift=0),
    P("Talk Box", L(1, wave="Reso Trap", shape=20, senv=0, slfo=0, a=(4, 300, 95, 160)),
      L(2, wave="Saw", level=55, oct=-1, shape=60, senv=0, a=(4, 300, 95, 160)), wshape=70, pshape=60, **LEG, glide=30, drive=35,
      **ROOM, chorus=10),
    P("Fat Fifths", L(1, shape=60, senv=20, a=(2, 400, 90, 200), pan=-20),
      L(2, level=85, semi=7, shape=55, senv=20, a=(2, 400, 90, 200), pan=20), twin=40, **LEG, glide=30, **ECHO, rmix=18, drive=20),
    P("Laser Harp", L(1, wave="Reso Saw", shape=60, senv=-55, s=(1, 500, 0, 300), a=(1, 1200, 20, 500)), twin=25, dmix=22, dtime="1/8 D", dfb=55,
      rmix=26, kenv=30),
    P("Theremin", L(1, wave="Double", shape=12, senv=0, a=(120, 300, 95, 350)), **LEG, glide=220, vib=10, vrate=5.2, vdelay=150,
      **HALL, chorus=8, presslevel=40),
    P("Noise Lead", L(1, wave="Square", shape=60, senv=20, a=(2, 300, 95, 150)),
      L(2, wave="Reso Saw", level=65, shape=55, senv=20, a=(2, 300, 95, 150)), noise=40, cross=30, **LEG, glide=25, drive=40,
      **ECHO, rmix=12),
    P("Octave Run", L(1, wave="Saw", waveb="Double", shape=70, senv=25, s=(1, 300, 30, 200), a=(1, 400, 85, 160)), twin=20,
      octave=1, **MONO, **ECHO, rmix=14),

    # ---- 87-94: plucks and sequences ----
    P("Phase Pluck", L(1, shape=10, senv=75, svel=60, s=(1, 220, 0, 220), a=PLK), twin=25, kenv=35, **ECHO, rmix=22, chorus=20),
    P("Reso Pluck", L(1, wave="Reso Saw", shape=5, senv=80, svel=60, s=(1, 260, 0, 260), a=PLK), twin=20, kenv=35,
      dmix=26, dtime="1/8 D", dfb=48, rmix=24),
    P("Koto", L(1, wave="Saw Pulse", shape=15, senv=65, svel=70, s=(1, 140, 4, 140), a=(1, 1500, 0, 500)), pamt=0.6, ptime=120,
      kenv=45, **HALL, vellevel=60),
    P("Nylon", L(1, wave="Double", shape=10, senv=55, svel=70, s=(1, 180, 0, 180), a=(1, 1600, 0, 400)),
      L(2, wave="Saw Pulse", level=45, shape=10, senv=50, s=(1, 80, 0, 80), a=(1, 600, 0, 300)), kenv=45, **ROOM, chorus=10,
      vellevel=60),
    P("Harp Glass", L(1, shape=0, senv=45, svel=60, s=(1, 400, 0, 400), a=(1, 2800, 0, 1800)), twin=20, kenv=40, **HALL, chorus=20,
      dmix=12),
    P("Trance Gate", L(1, shape=45, senv=0, slfo=90, a=(2, 300, 100, 200), pan=-20),
      L(2, level=80, oct=1, fine=8, shape=45, senv=0, slfo=90, a=(2, 300, 100, 200), pan=20), ssync="1/16", sshape="Square",
      twin=40, **WIDE, dmix=24, dtime="1/8 D", rmix=24),
    P("Step Dancer", L(1, wave="Reso Saw", shape=40, senv=0, slfo=80, a=(2, 300, 100, 220)), ssync="1/16", sshape="Steps",
      twin=25, dmix=28, dtime="1/8 D", dfb=50, rmix=22, chorus=20),
    P("Pulse Arp", L(1, wave="Pulse", shape=40, senv=45, svel=50, s=(1, 120, 5, 120), a=(1, 300, 0, 200)),
      L(2, wave="Square", level=50, oct=1, shape=40, senv=30, s=(1, 90, 0, 90), a=(1, 200, 0, 150)), dmix=30, dtime="1/8 D", dfb=52,
      rmix=20, kenv=20),

    # ---- 95-100: effects and odd ones ----
    P("Wind Tunnel", L(1, level=0), L(2, wave="Reso Saw", level=100, shape=50, senv=0, slfo=60, skey=0, a=(900, 1500, 100, 2500)),
      noise=100, srate=0.15, sshape="Drift", twin=35, **WIDE, rmix=45, rsize=85),
    P("Drop Zone", L(1, wave="Reso Saw", shape=80, senv=-60, s=(1, 1500, 0, 800), a=(1, 1800, 0, 900)), pamt=24, ptime=600,
      twin=30, dmix=30, dfb=55, rmix=35, vellevel=20),
    P("Robot Choir", L(1, wave="Reso Trap", waveb="Reso Tri", shape=45, senv=0, slfo=70, a=(30, 400, 95, 400)),
      L(2, wave="Square", level=50, oct=-1, shape=50, senv=0, a=(30, 400, 95, 400)), ssync="1/8", sshape="Steps", ring=40, twin=25,
      **ROOM, chorus=25),
    P("Broken Radio", L(1, wave="Pulse", shape=50, senv=30, a=(2, 600, 80, 300)),
      L(2, wave="Reso Saw", level=70, semi=1, shape=60, senv=0, slfo=80, a=(2, 600, 80, 300)), noise=65, ring=80, cross=55,
      srate=7.5, sshape="Steps", drive=45, dmix=20, rmix=18),
    P("Sea Organ", L(1, wave="Double", waveb="Reso Tri", shape=40, senv=0, slfo=50, a=(1500, 2000, 95, 4000), pan=-35),
      L(2, wave="Reso Trap", waveb="Double", level=85, oct=-1, shape=40, senv=0, slfo=50, a=(2000, 2000, 95, 4500), pan=35),
      srate=0.07, sshape="Drift", sphase=90, twin=45, sub=25, **WIDE, rmix=55, rsize=92, rdamp=30, dmix=15, dtime="1/2"),
    P("Zero Shape", L(1, shape=0, senv=0, skey=0, svel=0, a=(3, 300, 100, 200)), drift=0, vellevel=0, **DRY),
]


def main():
    levels_file = root / "tools/bank_levels.json"
    levels = json.loads(levels_file.read_text()) if levels_file.exists() else {}
    if "--level" in sys.argv:
        import math
        for line in (root / "build/levels.txt").read_text().splitlines():
            parts = line.split("\t")
            if len(parts) < 4 or parts[0] != "LEVEL":
                continue
            name, rms, peak = parts[1], float(parts[2]), float(parts[3])
            now = levels.get(name, panel.params[0][2])
            step = min(TARGET_DB - rms, 20 * math.log10(PEAK_MAX / max(peak, 1e-6)))
            levels[name] = round(max(-30.0, min(3.0, now + step)), 1)
        levels_file.write_text(json.dumps(levels, indent=1) + "\n")
    names = [n for n, _ in PROGRAMS]
    assert len(set(names)) == len(names)
    out = ["// Written by tools/bank.py: do not edit.", "#pragma once", '#include "ph_params.h"', "namespace ph {",
           "struct BankValue { int id; float value; };", "struct BankProgram { const char* name; int count; BankValue values[56]; };",
           "static const BankProgram factoryBank[] = {"]
    for name, v in PROGRAMS:
        v = dict(v)
        if name in levels:
            v["volume"] = levels[name]
        for k, x in v.items():
            _, _, _, lo, hi, _, _, _, _ = panel.params[panel.ID[k]]
            assert lo <= x <= hi, (name, k, x)
        assert len(v) <= 56 and len(name) <= 24, name
        items = ", ".join("{k%s, %gf}" % (k, x) if isinstance(x, float) and x != int(x) else "{k%s, %d}" % (k, x)
                          for k, x in v.items())
        out.append('    {"%s", %d, {%s}},' % (name, len(v), items))
    out += ["};", "}"]
    (root / "src/ph_bank.h").write_text("\n".join(out) + "\n")
    print("bank: %d programs%s" % (len(PROGRAMS), "" if levels else " (not levelled yet)"))


if __name__ == "__main__":
    main()

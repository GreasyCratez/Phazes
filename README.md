# GreasyCratez Phazes 0.1.0

![Phazes](docs/screenshots/phazes.png)

Standalone instrument • own skin • standard MIDI • version 0.1.0, 22 December 2026

A phase distortion synthesizer for Akai MPC standalones, in the manner of the digital polysynths of the mid 1980s.
A **line** reads a sine wave, but not at an even speed: it rushes through part of the turn and crawls through the
rest. How uneven is the **Shape**. At 0 every wave is a pure sine; turned up, the sine becomes a saw, a square, a
pulse, a doubled sine or a resonant sweep. Nothing is filtered: the wave itself changes, so the **shape envelope**
does what a filter envelope does on other synths. Each voice has two lines.

It goes past the originals in a few places: a detuned **Twin** of every line spread left and right, **Cross**
(line 2 pushes line 1's phase), a **Sub** oscillator, a tempo-synced shape LFO with a spread between the lines,
pressure and wheel to Shape, drift, and chorus, delay and reverb. The engine, the 100 programs and the panel are our
own; the idea is the classic one.

## Status (honest)

- **Released: 0.1.0, tested on an MPC Key 61 (MPC OS 3.11).** Not tried on a 64-bit MPC.
- **Built and tested on the PC** (2026-12-21): engine probe (A4 plays at 440.000 Hz; at Shape 0 all eight waves are
  a sine with harmonics below -60 dB; a saw at full Shape has every harmonic and a square only the odd ones; the
  resonant peak sits at 1 + 15 x Shape times the pitch; Wave B puts an octave below; the shape envelope closes a
  wave down to a sine; Twin, Ring, Cross and Sub do what they say; every program finite, under full scale, balanced
  left / right and silent after release; display limits; played-again notes do not pop; a random stress run at
  44.1 / 48 / 96 kHz), SDK validator 0 errors / 0 warnings, host simulator 19 passed / 0 warnings / 0 failures,
  preset report PASS, logo check PASS, native + arm32 + arm64 builds, previews of all six pages looked at.
- **How clean** (power between the harmonics at full Shape, the worst setting): about -57 dB for a saw at A4 and C6,
  -61 dB for a resonant saw at C5, -49 dB for a pulse at C5, -48 dB for a square at C7. The voices run at twice the
  sample rate and a knee is never narrower than four of those samples, so very high notes are a little rounder than
  low ones.
- The 100 programs were written from how the engine works and **levelled by measurement** (-19 dB RMS for a held
  chord; plucked ones are held to the same peak instead). **None has been auditioned by ear.** Expect some to need
  tuning once heard. Demo renders: `python tools/build_all.py --wav` writes one WAV per program to `build/demo/`.
- CPU on the PC: four voices of one line use about 1.4 % of one core; the heaviest setting tried (eight voices,
  both lines, Twin, Cross, Ring, Noise, Sub) 3.6 %. The MPC's processor is several times slower and no hardware
  figure is claimed. If the CPU meter climbs: lower **Voices** (PLAY), turn **Twin** to 0 (it doubles the
  oscillators), or turn a line's Level to 0.
- Worth watching on an MPC: the big LCD (four pictures the plugin moves at most 12 times a second, and only when one
  changes), and the skin's film strips, which unpack to 7.6 MB.

## Pages

| Key | Page | What is on it |
|---|---|---|
| 1 | **PHAZE** | The big LCD (each line's wave as it is bent right now, its loudness, its wave and Shape, the blend settings). LINE 1 and LINE 2: Wave (Saw, Square, Pulse, Double, Saw Pulse, Reso Saw, Reso Tri, Reso Trap), Wave B (Off or a second wave that takes every other turn), Shape, Level. BLEND: Twin, Ring, Cross, Noise |
| 2 | **LINE 1** | TUNE: Octave, Semi, Fine, Pan. SHAPE ENVELOPE: Attack, Decay, Sustain, Release. LOUDNESS: the same. SHAPE MOVES: Env Amount, Key Follow, Velocity, LFO |
| 3 | **LINE 2** | The same for line 2 |
| 4 | **MOD** | VIBRATO: Depth, Rate, Shape, Delay. SHAPE LFO: Rate, Shape, Sync (to the MPC's tempo), Spread (between the lines). PITCH ENVELOPE: Amount, Time, Goes To, Drift. TOUCH: Press Shape, Wheel Shape, Wheel Vib, Press Level |
| 5 | **FX** | Chorus, delay (in time with the MPC), reverb, Drive, Low, High, Volume |
| 6 | **PLAY** | Voices (Mono, Legato, 4, 6, 8), Glide, Bend, Velocity; Octave, Fine Tune, Sub, Env Keys; two short notes on how it works |

Every page is laid out in vertical columns of four for the Q-Links.

## Playing it

- **Shape is the filter.** Line page, SHAPE ENVELOPE and Env Amount: a fast decay is a pluck, a slow attack is a
  brass swell. Key Follow makes high notes rounder, Velocity makes hard notes brighter.
- **The resonant waves** (Reso Saw, Reso Tri, Reso Trap) sweep like a resonant filter as Shape moves. Sweep them with
  the envelope, the shape LFO, the wheel or pressure.
- **Wave B** not Off: the two waves take turns, turn by turn. That is two timbres in one line, and an octave below.
- **Line 2** is silent in the first program: turn its Level up. Tune it a few cents away for width, an octave or a
  fifth for organs and brass.
- **Bells**: Ring (line 2 becomes line 1 x line 2) and Cross, with line 2 tuned a fifth, a sixth or more away.
- **Noise** shakes line 2's pitch: a little is breath, a lot is wind.
- **Env Keys** (PLAY) makes high notes run their envelopes faster, as strings and bars do.

## Not in this version

No MPE, no eight-step envelopes (each line has two four-stage ones and a
shared pitch envelope), no arpeggiator, no loading of patch files from the original instruments, no desktop
(MPC software) layout (the desktop shows the touch pages side by side), no BENT page, no hardware-controller CC map.
One-sided waves (Pulse, the resonant ones) carry an offset; a 12 Hz filter at the output removes it.

## Install

Copy the folder `GreasyCratez - VST - Phazes` into a `VST2 Plugins` folder on a drive of your MPC. The MPC needs
MPC OS 3.10.1 or later, and External plugins switched on: Preferences → Enhancements (Beta) → Enable Enhancements and
External Plugin Support. It is an instrument, so it does not run on the MPC Sample.

## Building

`python tools/build_all.py` from this folder (inside the MPC Plugin SDK at `plugins/Phazes`): parameter contract,
factory bank, engine probe, native build, skin, logo check, tile, arm32 + arm64, host simulator, preset report,
previews, zip. The panel plates in `tools/chassis/` are baked art: `python tools/panel_paint.py`, then
`blender -b -P tools/render_plates.py -- --page <PAGE>` for each page (Blender 5.x); the normal build never runs Blender.

All DSP is our own; no code, tables or samples from anyone else.

## Changes

- **0.1.0** (2026-12-22): first release.

## Contact

Found a bug? Open an issue here with the plugin version, your MPC model and MPC OS version.
Anything else: [support@greasy.wtf](mailto:support@greasy.wtf). New releases and announcements:
[Discord](https://greasy.wtf/discord). Made something with it? We love being tagged:
[X @GreasyCratez](https://x.com/GreasyCratez) · [Instagram @greasy.wtf](https://instagram.com/greasy.wtf) ·
[Reddit u/GreasyCratez](https://www.reddit.com/user/GreasyCratez/),
or post it in #show-and-tell on [Discord](https://greasy.wtf/discord).
All GreasyCratez plugins: [greasy.wtf/cratez](https://greasy.wtf/cratez) and [mpcplug.com](https://mpcplug.com).
The plugins are free. [Leave a tip](https://ko-fi.com/greazy).

## Licence

MIT, Copyright (c) 2026 GreasyCratez. Fonts: Barlow Semi Condensed and Titillium Web (SIL Open Font License, see
`tools/fonts/`).

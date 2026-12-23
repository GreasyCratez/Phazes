// Phazes engine: phase distortion voices (two lines a voice, each with a detuned twin), envelopes, LFOs, the
// 2x oversampling filter and the effects. No allocation, locks, files or logging anywhere in here; buffers are members
// sized in the constructor and the tables are built once, before any audio runs. Original code (MIT).
//
// How a line works.
//   A phase runs 0..1 at the pitch of the note and reads one turn of a sine (-cos, so a turn starts at its lowest
//   point). PHASE DISTORTION bends that phase before the sine is read: it rushes through part of the turn and crawls
//   through the rest, in straight pieces with knees. How far it is bent is the SHAPE, 0..1 (the knob, plus the shape
//   envelope, velocity, the LFO, pressure and the wheel, less key follow). At 0 every wave is the plain sine; turning
//   Shape up is what opening a filter is on other synths, but nothing is filtered: the wave itself changes.
//     Saw        the first half of the sine in a short time, the second half in the rest
//     Square     each half: a fast swing, then a hold
//     Pulse      the whole turn squeezed into the start, then a hold
//     Double     a second turn squeezed in after the first: at full, the octave above
//     Saw Pulse  a saw that finishes early and holds
//     Reso Saw / Tri / Trap   a sine at 1..16 times the pitch, restarted every turn, under a window that falls (saw),
//                rises and falls (triangle) or holds and falls (trapezoid): the sweep of a resonant filter
//   WAVE B, when it is not Off, takes every second turn: two waves in turn, which also puts an octave below.
//   A knee never gets narrower than four samples of the doubled rate, so high notes stay clean; the voices run at
//   twice the sample rate and one 95-tap half-band filter brings their sum back down.
//   TWIN adds a detuned copy of each line, the pair spread left and right. RING turns line 2 into line 1 x line 2,
//   CROSS lets line 2 push line 1's phase, NOISE shakes line 2's pitch, SUB is a sine an octave under line 1.
#pragma once
#include "ph_params.h"
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <vector>

namespace ph {
constexpr int TICK = 64, OS = 2, MAXV = 8, NL = 2, NWAVE = 8, COS_N = 2048, HB_N = 95;
constexpr float kPi = 3.14159265358979f, kTwoPi = 6.28318530717959f, kShapeMax = 0.985f;
typedef std::array<float, Count> Patch;

inline float clampf(float x, float lo, float hi) { return x < hi ? (x > lo ? x : lo) : hi; } // NaN comes out as hi
inline float sat(float x) { return clampf(x, 0.0f, 1.0f); }
inline float lerp(float a, float b, float t) { return a + t * (b - a); }
inline float softClip(float x) {
    x = clampf(x, -1.5f, 1.5f);
    return x - (4.0f / 27.0f) * x * x * x; // reaches 1.0 at 1.5, slope 1 at 0
}
inline float fastSin(float phase01) { // sin(2 pi phase), parabolic, within about 0.1 %
    float x = phase01 - std::floor(phase01);
    x = 2.0f * x - 1.0f;
    float y = 4.0f * x * (1.0f - std::fabs(x));
    return -(0.225f * (y * std::fabs(y) - y) + y);
}
inline uint32_t hash32(uint32_t x) {
    x ^= x >> 16; x *= 0x7feb352dU; x ^= x >> 15; x *= 0x846ca68bU; x ^= x >> 16;
    return x;
}
inline float hashBi(uint32_t x) { return float(hash32(x) >> 8) * (2.0f / 16777216.0f) - 1.0f; }   // -1..1
inline float envCoef(float ms, float sr) { return 1.0f - std::exp(-float(TICK) / (sr * 0.001f * ms * 0.35f)); }

// One turn of -cos, and the half-band filter's taps.
struct Tables {
    float ncos[COS_N + 2], hb[HB_N];
    Tables() {
        for (int i = 0; i <= COS_N + 1; i++) ncos[i] = float(-std::cos(2 * 3.14159265358979323846 * i / COS_N));
        auto bessel = [](double x) { double s = 1, t = 1; for (int k = 1; k < 40; k++) { t *= (x / (2 * k)) * (x / (2 * k)); s += t; } return s; };
        const double beta = 8.0, pi = 3.14159265358979323846;
        double sum = 0;
        for (int n = 0; n < HB_N; n++) {
            int d = n - HB_N / 2;
            double s = d == 0 ? 0.5 : (d & 1) ? std::sin(pi * d / 2) / (pi * d) : 0.0;
            double u = 2.0 * n / (HB_N - 1) - 1.0;
            hb[n] = float(s * bessel(beta * std::sqrt(1 - u * u)) / bessel(beta));
            sum += hb[n];
        }
        for (float& v : hb) v = float(v / sum);
    }
};
inline const Tables& tables() { static const Tables t; return t; }

// -cos(2 pi x) for x >= 0
inline float ncosAt(const float* T, float x) {
    x -= float(int(x));
    float f = x * COS_N;
    int i = int(f);
    return T[i] + (f - i) * (T[i + 1] - T[i]);
}
// One sample of a wave: p = phase 0..1, k = shape 0..kShapeMax, m = the narrowest piece allowed, inc = phase a sample.
inline float pdWave(const float* T, int w, float p, float k, float m, float inc) {
    switch (w) {
    case 0: {       // Saw
        float d = clampf(0.5f * (1 - k), m, 0.5f);
        return ncosAt(T, p < d ? p * (0.5f / d) : 0.5f + (p - d) * (0.5f / (1 - d)));
    }
    case 1: {       // Square
        float d = clampf(0.5f * (1 - k), m, 0.5f);
        bool second = p >= 0.5f;
        float q = second ? p - 0.5f : p;
        return ncosAt(T, (q < d ? q * (0.5f / d) : 0.5f) + (second ? 0.5f : 0.0f));
    }
    case 2: {       // Pulse
        float d = clampf(1 - k, std::max(2 * m, 0.05f), 1.0f);
        return p < d ? ncosAt(T, p / d) : -1.0f;
    }
    case 3: {       // Double
        float s = 0.5f * k, d = 1 - s;
        if (p < d) return ncosAt(T, p / d);
        float a = sat((s - m) / m);                    // a second turn too short to draw cleanly fades out
        return a > 0 ? -1.0f + a * (ncosAt(T, (p - d) / s) + 1.0f) : -1.0f;
    }
    case 4: {       // Saw Pulse
        float e = 1 - 0.5f * k;
        if (p >= e) return -1.0f;
        float q = p / e, d = clampf(0.5f * (1 - k), std::min(0.5f, m / e), 0.5f);
        return ncosAt(T, q < d ? q * (0.5f / d) : 0.5f + (q - d) * (0.5f / (1 - d)));
    }
    default: {      // the three resonant waves
        float r = std::min(1 + 15 * k, std::max(1.0f, 0.2f / inc));
        float win = w == 5 ? 1 - p : w == 6 ? 1 - std::fabs(2 * p - 1) : std::min(1.0f, 2 * (1 - p));
        float y = win * (-ncosAt(T, r * p) - 1) + (w == 7 ? 0.75f : 0.5f);
        float b = k * 8;                               // below an eighth it is on its way to the plain sine
        return b < 1 ? lerp(ncosAt(T, p), y, b) : y;
    }
    }
}

struct Env { float atk, dec, sus, rel; };
struct Lfo { float inc; int shape; float fadeTicks; };
struct LineSet {
    int wave = 0, waveB = -1;
    float shape = 0, level = 1, tune = 0, pan = 0, senv = 0, skey = 0, svel = 0, slfo = 0;
    Env s{}, a{};
};

// Everything the voices need, worked out from the parameters once a block.
struct Ctl {
    float sr = 44100;
    LineSet line[NL];
    float twin = 0, ring = 0, cross = 0, noise = 0, sub = 0;
    float vib = 0, pamt = 0, pcoef = 1, drift = 0, pshape = 0, wshape = 0, wheelVib = 0, pressLevel = 0;
    int pdest = 0;
    Lfo lfo{};
    float glfo[NL] = {0, 0};                 // the shape LFO, one value a line (the engine steps it)
    int limit = 8; bool mono = false, legato = false;
    float octave = 0, glide = 0, bendRange = 2, fine = 0, velLevel = 0.4f, kenv = 0;
};
struct Controls { float bend = 0, wheel = 0, pressure = 0; bool pedal = false; };

// A free-running LFO shared by all voices (the shape LFO), stepped once a chunk.
struct FreeLfo {
    float phase = 0, a = 0, b = 0;
    uint32_t n = 1;
    static float shapeAt(int shape, float p) {
        switch (shape) {
        case 0: return fastSin(p);
        case 1: return p < 0.25f ? 4 * p : p < 0.75f ? 2 - 4 * p : 4 * p - 4;
        case 2: return 1 - 2 * p;
        default: return p < 0.5f ? 1.0f : -1.0f;
        }
    }
    void step(float inc, int shape, float spread, float* out) {
        phase += inc;
        if (phase >= 1) { phase -= std::floor(phase); a = b; b = hashBi(n++ * 2654435761u); }
        for (int q = 0; q < NL; q++) {
            float p = phase + q * spread;
            p -= std::floor(p);
            if (shape == 4) out[q] = q ? -b : b;
            else if (shape == 5) { float t = phase * phase * (3 - 2 * phase); out[q] = (q ? -1.0f : 1.0f) * lerp(a, b, t); }
            else out[q] = shapeAt(shape, p);
        }
    }
};

struct Osc { float ph = 0.25f; int par = 0; };

struct Voice {
    int index = 0, note = -1, ch = 0;
    float vel = 0, pitch = 60, target = 60, glideCoef = 1;
    float aLv[NL] = {0, 0}, sLv[NL] = {0, 0}, pLv = 0;
    int aSt[NL] = {0, 0}, sSt[NL] = {0, 0};          // 0 idle, 1 attack, 2 decay / sustain, 3 release
    bool down = false, releasing = false, held = false, fresh = true;
    unsigned stamp = 0;
    Osc osc[NL][2];
    float inc[NL][2] = {{0.01f, 0.01f}, {0.01f, 0.01f}}, subPh = 0, subInc = 0;
    float kNow[NL] = {0, 0}, kTo[NL] = {0, 0}, ampNow[NL] = {0, 0}, ampTo[NL] = {0, 0}, subNow = 0, subTo = 0;
    float gl[NL][2] = {{1, 1}, {1, 1}}, gr[NL][2] = {{1, 1}, {1, 1}};
    float level = 0;                                  // the louder line's envelope: for voice stealing and the display
    int left = 0, age = 0;
    uint32_t rng = 1;
    float lfoPhase = 0, lfoVal = 0, lfoA = 0, lfoB = 0;
    float driftTo[NL] = {0, 0}, driftNow[NL] = {0, 0};

    bool active() const { return aSt[0] != 0 || aSt[1] != 0; }
    bool sounding() const { return active() || left > 0; }
    void kill() {
        for (int q = 0; q < NL; q++) { aSt[q] = sSt[q] = 0; aLv[q] = sLv[q] = 0; ampNow[q] = ampTo[q] = 0; }
        level = 0; note = -1; down = releasing = held = false; left = 0; fresh = true; subNow = subTo = 0;
    }
    void off(bool pedal) {
        down = false;
        if (pedal) { held = true; return; }
        held = false;
        for (int q = 0; q < NL; q++) { if (aSt[q]) aSt[q] = 3; if (sSt[q]) sSt[q] = 3; }
        releasing = true;
    }
    void start(const Ctl& c, int nn, int channel, int velocity, unsigned seq, float from, bool tie) {
        bool was = active();
        note = nn; ch = channel; stamp = seq; down = true; held = false; releasing = false;
        target = float(nn);
        if (from >= 0 && c.glide > 0) {
            pitch = from;
            glideCoef = 1.0f - std::exp(-float(TICK) / (c.sr * 0.001f * c.glide * 0.33f));
        } else { pitch = target; glideCoef = 1; }
        if (tie) return;                                   // legato: the envelopes carry on, only the pitch moves
        vel = velocity / 127.0f;
        if (!was) {
            rng = hash32(seq * 2246822519u + uint32_t(nn)) | 1u;
            for (int q = 0; q < NL; q++) {
                osc[q][0] = Osc{}; osc[q][1] = Osc{}; osc[q][1].ph = 0.25f + 0.5f * rnd();
                aLv[q] = sLv[q] = 0; driftNow[q] = driftTo[q] = 0;
            }
            subPh = 0; age = 0; lfoPhase = 0; lfoA = lfoB = 0; left = 0; fresh = true;
        }
        pLv = 1;
        for (int q = 0; q < NL; q++) { aSt[q] = 1; sSt[q] = 1; }
    }

    static float envStep(float& lv, int& st, const Env& e, float speed) {
        if (st == 1) { lv += std::min(1.0f, e.atk * speed) * (1.3f - lv); if (lv >= 1) { lv = 1; st = 2; } }
        else if (st == 2) lv += std::min(1.0f, e.dec * speed) * (e.sus - lv);
        else if (st == 3) { lv += std::min(1.0f, e.rel * speed) * (0 - lv); if (lv < 1e-4f) { lv = 0; st = 0; } }
        return lv;
    }
    float lfoStep(const Lfo& l) {
        float p = lfoPhase + l.inc;
        bool wrap = p >= 1;
        if (wrap) p -= std::floor(p);
        lfoPhase = p;
        float y;
        if (l.shape < 4) y = FreeLfo::shapeAt(l.shape, p);
        else if (l.shape == 4) {
            if (wrap || age == 0) lfoA = hashBi(stamp * 31u + uint32_t(age) * 7u);
            y = lfoA;
        } else {
            if (wrap || age == 0) { lfoA = age == 0 ? 0 : lfoB; lfoB = hashBi(stamp * 17u + uint32_t(age) * 3u); }
            float t = p * p * (3 - 2 * p);
            y = lerp(lfoA, lfoB, t);
        }
        float fade = l.fadeTicks > 0 ? std::min(1.0f, age / l.fadeTicks) : 1.0f;
        return lfoVal = y * fade;
    }
    float rnd() { rng = rng * 1664525u + 1013904223u; return float(rng >> 8) * (1.0f / 16777216.0f); }   // 0..1

    // ---- once a tick (64 samples): envelopes, LFOs, pitch, shape and loudness of each line ---------------------
    void tick(const Ctl& c, const Controls& kc) {
        float lf = lfoStep(c.lfo);
        if ((age & 127) == 0)
            for (int q = 0; q < NL; q++) driftTo[q] = 2 * rnd() - 1;
        age++;
        pitch += glideCoef * (target - pitch);
        pLv += c.pcoef * (0 - pLv);
        float speed = std::exp2(c.kenv * (float(note) - 60.0f) * (1.0f / 24.0f));
        float base = pitch + kc.bend * c.bendRange + c.fine + 12.0f * c.octave + (c.vib + c.wheelVib * kc.wheel) * lf;
        float velGain = 1 - c.velLevel + c.velLevel * vel * vel;
        float pressGain = 1 - c.pressLevel + c.pressLevel * kc.pressure;
        float det = (0.03f + 0.17f * c.twin) * c.twin;            // semitones each side
        bool twin = c.twin > 0;
        float spread = twin ? 0.7f * sat(c.twin * 4) : 0.0f;
        float twinGain = twin ? 0.75f : 1.0f;
        level = 0;
        for (int q = 0; q < NL; q++) {
            const LineSet& s = c.line[q];
            float se = envStep(sLv[q], sSt[q], s.s, speed);
            float ae = envStep(aLv[q], aSt[q], s.a, speed);
            if (s.level > 0) level = std::max(level, ae);
            driftNow[q] += 0.03f * (driftTo[q] - driftNow[q]);
            float p = base + s.tune + 0.12f * c.drift * driftNow[q];
            if (c.pdest == 0 || c.pdest == q + 1) p += c.pamt * pLv;
            for (int t = 0; t < 2; t++) {
                float hz = 440.0f * std::exp2((p + (t ? det : -det) - 69.0f) * (1.0f / 12.0f));
                inc[q][t] = clampf(hz / (c.sr * OS), 1e-6f, 0.24f);
                float a = (clampf(s.pan + (t ? spread : -spread), -1.0f, 1.0f) + 1) * 0.125f;   // an eighth of a turn at the centre
                gl[q][t] = 1.41421356f * fastSin(a + 0.25f) * twinGain;
                gr[q][t] = 1.41421356f * fastSin(a) * twinGain;
            }
            float k = s.shape + s.senv * se * (1 - s.svel + s.svel * vel) + 0.5f * s.slfo * c.glfo[q] + c.pshape * kc.pressure +
                      c.wshape * kc.wheel - s.skey * clampf((p - 48.0f) * (1.0f / 60.0f), -0.2f, 1.0f);
            kTo[q] = sat(k) * kShapeMax;
            ampTo[q] = ae * ae * s.level * s.level * 0.30f * velGain * pressGain * (c.mono ? 2.0f : 1.0f);   // one voice alone: 6 dB up
        }
        subInc = 0.5f * inc[0][0] * std::exp2(det * (1.0f / 12.0f));
        subTo = c.sub * c.sub * 0.45f * aLv[0] * aLv[0] * velGain * (c.mono ? 2.0f : 1.0f);
        // a line that is silent on purpose does not keep the voice alive
        bool heard = false;
        for (int q = 0; q < NL; q++) heard = heard || (aSt[q] && (c.line[q].level > 0 || (q == 0 && c.sub > 0)));
        if (!heard) for (int q = 0; q < NL; q++) { aSt[q] = sSt[q] = 0; ampTo[q] = 0; subTo = 0; }
        if (fresh) { for (int q = 0; q < NL; q++) kNow[q] = kTo[q]; fresh = false; }
    }

    static inline float run(const float* T, Osc& o, float inc, int wa, int wb, float k, float push) {
        float p = o.ph + inc;
        if (p >= 1) { p -= 1; if (p >= 1) p = 0; o.par ^= 1; }
        o.ph = p;
        if (push != 0) { p += push; p -= std::floor(p); }
        return pdWave(T, (o.par && wb >= 0) ? wb : wa, p, k, std::min(0.5f, 4 * inc), inc);
    }

    // Adds nframes x OS samples of this voice to L and R (the doubled rate).
    void render(const Ctl& c, const Controls& kc, float* L, float* R, int nframes) {
        const float* T = tables().ncos;
        int done = 0;
        while (done < nframes) {
            if (left == 0) {
                for (int q = 0; q < NL; q++) { ampNow[q] = ampTo[q]; kNow[q] = kTo[q]; }
                subNow = subTo;
                tick(c, kc);
                if (!active() && ampNow[0] <= 0 && ampNow[1] <= 0 && subNow <= 0) return;
                left = TICK;
            }
            int m = std::min(nframes - done, left);
            const float inv = 1.0f / (TICK * OS);
            float t = float(TICK - left) / TICK;
            const LineSet& s1 = c.line[0];
            const LineSet& s2 = c.line[1];
            const bool twin = c.twin > 0, subOn = subNow > 0 || subTo > 0;
            const bool on1 = ampNow[0] > 0 || ampTo[0] > 0;
            const bool out2 = ampNow[1] > 0 || ampTo[1] > 0;
            const float cross = c.cross * c.cross * 0.75f, ring = c.ring, shake = c.noise * c.noise * 3.0f;
            const bool on2 = out2 || (cross > 0 && on1);
            float* l = L + done * OS;
            float* r = R + done * OS;
            for (int i = 0; i < m * OS; i++, t += inv) {
                float y2a = 0, y2b = 0, outL = 0, outR = 0;
                if (on2) {
                    float k2 = lerp(kNow[1], kTo[1], t), ia = inc[1][0], ib = inc[1][1];
                    if (shake > 0) {
                        rng = rng * 1664525u + 1013904223u;
                        float nz = 1 + shake * (float(rng >> 8) * (2.0f / 16777216.0f) - 1.0f);
                        ia = clampf(ia * nz, 0.0f, 0.24f); ib = clampf(ib * nz, 0.0f, 0.24f);
                    }
                    y2a = run(T, osc[1][0], ia, s2.wave, s2.waveB, k2, 0);
                    if (twin && out2) y2b = run(T, osc[1][1], ib, s2.wave, s2.waveB, k2, 0);
                }
                float y1a = 0, y1b = 0;
                if (on1 || (ring > 0 && out2)) {
                    float k1 = lerp(kNow[0], kTo[0], t);
                    y1a = run(T, osc[0][0], inc[0][0], s1.wave, s1.waveB, k1, cross * y2a);
                    if (twin) y1b = run(T, osc[0][1], inc[0][1], s1.wave, s1.waveB, k1, cross * y2a);
                    float a1 = lerp(ampNow[0], ampTo[0], t);
                    outL = (y1a * gl[0][0] + y1b * gl[0][1]) * a1;
                    outR = (y1a * gr[0][0] + y1b * gr[0][1]) * a1;
                }
                if (out2) {
                    if (ring > 0) { y2a += ring * (y1a * y2a - y2a); y2b += ring * ((twin ? y1b : y1a) * y2b - y2b); }
                    float a2 = lerp(ampNow[1], ampTo[1], t);
                    outL += (y2a * gl[1][0] + y2b * gl[1][1]) * a2;
                    outR += (y2a * gr[1][0] + y2b * gr[1][1]) * a2;
                }
                if (subOn) {
                    subPh += subInc;
                    if (subPh >= 1) subPh -= 1;
                    float sb = ncosAt(T, subPh) * lerp(subNow, subTo, t);
                    outL += sb; outR += sb;
                }
                l[i] += outL; r[i] += outR;
            }
            left -= m; done += m;
        }
    }
};

// Brings the doubled rate back down: a 95-tap half-band filter (every second tap but the middle one is zero).
struct Halfband {
    float buf[2][128] = {{0}, {0}};
    int w = 0;
    void clear() { std::memset(buf, 0, sizeof(buf)); w = 0; }
    // in: 2 n samples a channel, out: n
    void process(const float* inL, const float* inR, float* outL, float* outR, int n) {
        const float* h = tables().hb;
        for (int j = 0; j < n; j++) {
            buf[0][w] = inL[2 * j]; buf[1][w] = inR[2 * j]; w = (w + 1) & 127;
            buf[0][w] = inL[2 * j + 1]; buf[1][w] = inR[2 * j + 1]; w = (w + 1) & 127;
            for (int chn = 0; chn < 2; chn++) {
                const float* b = buf[chn];
                float acc = h[HB_N / 2] * b[(w - 1 - HB_N / 2) & 127];
                for (int k = 0; k < HB_N; k += 2) acc += h[k] * b[(w - 1 - k) & 127];
                (chn ? outR : outL)[j] = acc;
            }
        }
    }
};

// Chorus, tempo delay, reverb, drive and two shelves on the sum of the voices (the family's shared block).
struct Fx {
    static constexpr int kCh = 8192, kDl = 1 << 18, kRv = 16384;
    std::vector<float> ch[2], dl[2], rv[8], ap[4];
    int chW = 0, dlW = 0, rvW = 0, apW = 0;
    float chPh = 0, dlLp[2] = {0, 0}, rvLp[8] = {0}, rvPh = 0, lowS[2] = {0, 0}, highS[2] = {0, 0}, dlTime = 0, dc[2] = {0, 0};
    float sr = 44100;
    Fx() {
        for (auto& b : ch) b.assign(kCh, 0.0f);
        for (auto& b : dl) b.assign(kDl, 0.0f);
        for (auto& b : rv) b.assign(kRv, 0.0f);
        for (auto& b : ap) b.assign(2048, 0.0f);
    }
    void clear() {
        for (auto& b : ch) std::fill(b.begin(), b.end(), 0.0f);
        for (auto& b : dl) std::fill(b.begin(), b.end(), 0.0f);
        for (auto& b : rv) std::fill(b.begin(), b.end(), 0.0f);
        for (auto& b : ap) std::fill(b.begin(), b.end(), 0.0f);
        dlLp[0] = dlLp[1] = lowS[0] = lowS[1] = highS[0] = highS[1] = dc[0] = dc[1] = 0;
        for (float& v : rvLp) v = 0;
        dlTime = 0;
    }
    static float tap(const std::vector<float>& b, int w, float d, int mask) {
        int i = int(d);
        float f = d - i;
        float a = b[(w - i) & mask], c = b[(w - i - 1) & mask];
        return a + f * (c - a);
    }
    struct Set {
        float drive, chorus, chRate, chDepth, width, dMix, dSamples, dFb, dTone, rMix, rSize, rDamp, rMod, low, high, volume;
    };
    void process(float* L, float* R, int n, const Set& s) {
        const float k = sr / 44100.0f;
        static const float len[8] = {1423, 1637, 1877, 2141, 2399, 2687, 2957, 3251};
        static const float apLen[4] = {347, 113, 397, 131};
        float scale = (0.45f + 0.75f * s.rSize) * k;
        float t60 = 0.5f * std::pow(24.0f, s.rSize);
        float fb[8];
        for (int i = 0; i < 8; i++) fb[i] = std::pow(10.0f, -3.0f * len[i] * scale / (sr * t60));
        float damp = 0.08f + 0.8f * (1 - s.rDamp) * (1 - s.rDamp);
        damp = 1.0f - std::exp(-damp * 3.0f * 44100.0f / sr);
        float dCoef = 1.0f - std::exp(-kTwoPi * (300.0f * std::pow(40.0f, s.dTone)) / sr);
        float lowC = 1.0f - std::exp(-kTwoPi * 180.0f / sr), highC = 1.0f - std::exp(-kTwoPi * 4200.0f / sr);
        float dcC = 1.0f - std::exp(-kTwoPi * 12.0f / sr);
        float drv = 1.0f + 5.0f * s.drive * s.drive, comp = 1.0f / (1.0f + 1.6f * s.drive * s.drive);
        if (dlTime <= 0) dlTime = s.dSamples;
        for (int i = 0; i < n; i++) {
            float l = L[i], r = R[i];
            dc[0] += dcC * (l - dc[0]); dc[1] += dcC * (r - dc[1]);       // the drive can leave a little DC: block it
            l -= dc[0]; r -= dc[1];
            float mid = 0.5f * (l + r), side = 0.5f * (l - r) * s.width;
            l = mid + side; r = mid - side;
            if (s.drive > 0) { l = softClip(l * drv) * comp; r = softClip(r * drv) * comp; }
            lowS[0] += lowC * (l - lowS[0]); lowS[1] += lowC * (r - lowS[1]);
            highS[0] += highC * (l - highS[0]); highS[1] += highC * (r - highS[1]);
            l += s.low * lowS[0] + s.high * (l - highS[0]);
            r += s.low * lowS[1] + s.high * (r - highS[1]);
            ch[0][chW] = l; ch[1][chW] = r;
            if (s.chorus > 0) {
                chPh += s.chRate / sr;
                if (chPh > 1) chPh -= 1;
                float base = 0.012f * sr, dep = 0.0045f * sr * s.chDepth;
                float a = tap(ch[0], chW, base + dep * fastSin(chPh), kCh - 1);
                float b = tap(ch[1], chW, base + dep * fastSin(chPh + 0.333f), kCh - 1);
                float c = tap(ch[0], chW, 1.6f * base + dep * fastSin(chPh + 0.666f), kCh - 1);
                float d = tap(ch[1], chW, 1.6f * base + dep * fastSin(chPh + 0.5f), kCh - 1);
                l = l * (1 - 0.3f * s.chorus) + s.chorus * 0.55f * (a + 0.6f * d);
                r = r * (1 - 0.3f * s.chorus) + s.chorus * 0.55f * (b + 0.6f * c);
            }
            chW = (chW + 1) & (kCh - 1);
            dlTime += (s.dSamples - dlTime) * 0.0005f;
            float dL = tap(dl[0], dlW, dlTime, kDl - 1), dR = tap(dl[1], dlW, dlTime, kDl - 1);
            dlLp[0] += dCoef * (dL - dlLp[0]); dlLp[1] += dCoef * (dR - dlLp[1]);
            dl[0][dlW] = (l + r) * 0.5f * (s.dMix > 0 ? 1.0f : 0.0f) + s.dFb * dlLp[1] + 1e-20f;
            dl[1][dlW] = s.dFb * dlLp[0] + 1e-20f;
            dlW = (dlW + 1) & (kDl - 1);
            l += s.dMix * dlLp[0]; r += s.dMix * dlLp[1];
            {
                float in[2] = {l, r};
                for (int q = 0; q < 4; q++) {
                    float d = apLen[q] * k;
                    float o = tap(ap[q], apW, d, 2047);
                    float v = in[q & 1] - 0.6f * o;
                    ap[q][apW] = v + 1e-20f;
                    in[q & 1] = o + 0.6f * v;
                }
                rvPh += 0.31f / sr;
                if (rvPh > 1) rvPh -= 1;
                float o[8];
                for (int q = 0; q < 8; q++) {
                    float d = len[q] * scale + s.rMod * 9.0f * k * (1.0f + fastSin(rvPh + q * 0.125f));
                    float v = tap(rv[q], rvW, d, kRv - 1);
                    rvLp[q] += damp * (v - rvLp[q]);
                    o[q] = rvLp[q];
                }
                float wl = 0.5f * (o[0] - o[2] + o[4] - o[6]), wr = 0.5f * (o[1] - o[3] + o[5] - o[7]);
                for (int step = 1; step < 8; step <<= 1)
                    for (int a = 0; a < 8; a += step << 1)
                        for (int b = a; b < a + step; b++) {
                            float u = o[b], v = o[b + step];
                            o[b] = u + v; o[b + step] = u - v;
                        }
                for (int q = 0; q < 8; q++) rv[q][rvW] = in[q & 1] * 0.5f + o[q] * 0.35355339f * fb[q] + 1e-20f;
                l += s.rMix * wl; r += s.rMix * wr;
            }
            apW = (apW + 1) & 2047;
            rvW = (rvW + 1) & (kRv - 1);
            L[i] = softClip(l * s.volume);
            R[i] = softClip(r * s.volume);
        }
    }
};
} // namespace ph

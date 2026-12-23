// Phazes engine probe: runs the real plugin class with no host.   build/probe [--wav]
// Checks the pitch, that Shape 0 is a pure sine for every wave, what Shape does to the spectrum, how clean high notes
// are (power between the harmonics), Wave B, the resonant waves, Twin, Ring, Cross, Sub, every factory program (finite,
// bounded, audible, balanced left/right, ends after release), the live display's limits, played-again notes, a
// random-parameter stress run at three sample rates and block sizes from 1 to 512, and prints how fast it runs.
// Writes build/levels.txt for tools/bank.py --level.
#define GC_PLUGIN_ENTRY(X)
#include "../src/Phazes.cpp"
#include <chrono>
#include <cstdio>
#include <cstdlib>
using E = mpc::MidiEvent;
using Clock = std::chrono::steady_clock;

static void check(bool ok, const char* label) {
    if (!ok) { std::fprintf(stderr, "FAIL %s\n", label); std::exit(1); }
}
static Phazes* plugin;
static float L[512], R[512], *out[] = {L, R};
static double rate = 44100, spent = 0, bpm = 120, ppq = 0;
static bool playing = false;
static long rendered = 0;
static std::vector<float> tape;      // interleaved, when recording
static bool record = false;

static void block(int n, std::initializer_list<E> events = {}) {
    mpc::ProcessContext c;
    c.outputs = out; c.numOutputs = 2; c.numFrames = n;
    c.midi = events.begin(); c.numMidiEvents = int(events.size());
    c.sampleRate = rate;
    c.transport.valid = true; c.transport.tempoValid = true; c.transport.bpm = bpm;
    c.transport.playing = playing; c.transport.ppqValid = playing; c.transport.ppqPos = ppq;
    auto start = Clock::now();
    plugin->process(c);
    spent += std::chrono::duration<double>(Clock::now() - start).count();
    rendered += n;
    if (playing) ppq += n * bpm / (60.0 * rate);
    for (int j = 0; j < n; j++) {
        check(std::isfinite(L[j]) && std::isfinite(R[j]), "finite");
        check(std::fabs(L[j]) <= 1.0f && std::fabs(R[j]) <= 1.0f, "bounded");
        if (record) { tape.push_back(L[j]); tape.push_back(R[j]); }
    }
}
static void fresh(int program) {
    delete plugin;
    plugin = new Phazes();
    plugin->prepare(rate, 512);
    plugin->setProgram(program);
    plugin->reset();
    playing = false; ppq = 0;
}
static void setp(int id, float v) { plugin->set(id, v); }
static void wav(const char* path) {
    FILE* f = std::fopen(path, "wb");
    check(f, "wav file");
    uint32_t bytes = uint32_t(tape.size() * 2), sr = uint32_t(rate);
    auto u32 = [&](uint32_t v) { std::fwrite(&v, 4, 1, f); };
    auto u16 = [&](uint16_t v) { std::fwrite(&v, 2, 1, f); };
    std::fwrite("RIFF", 4, 1, f); u32(36 + bytes); std::fwrite("WAVEfmt ", 8, 1, f); u32(16); u16(1); u16(2);
    u32(sr); u32(sr * 4); u16(4); u16(16); std::fwrite("data", 4, 1, f); u32(bytes);
    for (float s : tape) { int16_t v = int16_t(std::lround(clampf(s, -1, 1) * 32767)); std::fwrite(&v, 2, 1, f); }
    std::fclose(f);
}
static int programCalled(const char* name) {
    for (int i = 0; i < plugin->numPrograms(); i++)
        if (!std::strcmp(plugin->programName(i), name)) return i;
    check(false, name);
    return 0;
}
// One line and nothing else: no effects, no movement, a held sine.
static void bare() {
    fresh(0);
    for (int id : {kchorus, krmix, kdmix, kdrift, kl1senv, kl1skey, kl1svel, kvellevel, kl1shape, kl2level, ktwin, kring, kcross, knoise, ksub, kvib, kwheelvib})
        setp(id, 0);
    setp(kvolume, -6); setp(kl1aatk, 1); setp(kl1asus, 100); setp(kl1level, 100); setp(kl1wave, 0); setp(kl1waveb, 0); setp(kvoices, 4);
}
static double measureHz(double seconds) {
    double first = -1, last = -1; int n = 0; float prev = 0; long pos = 0;
    for (int s = 0; s < int(seconds * rate); s += 128) {
        block(128);
        for (int i = 0; i < 128; i++, pos++) {
            if (prev <= 0 && L[i] > 0) {
                double t = pos - 1 + (0 - prev) / double(L[i] - prev);
                if (first < 0) first = t; else { last = t; n++; }
            }
            prev = L[i];
        }
    }
    return n ? n * rate / (last - first) : 0;
}
static std::vector<double> capture(int N) {
    std::vector<double> x(N);
    for (int s = 0; s < N; s += 128) { block(128); for (int i = 0; i < 128; i++) x[s + i] = L[i]; }
    return x;
}
static double power(const std::vector<double>& x, double hz) {       // Blackman-Harris window, one DFT bin
    const double pi = 3.14159265358979323846;
    int N = int(x.size());
    double re = 0, im = 0, w = 2 * pi * hz / rate;
    for (int i = 0; i < N; i++) {
        double a = 2 * pi * i / N, v = x[i] * (0.35875 - 0.48829 * std::cos(a) + 0.14128 * std::cos(2 * a) - 0.01168 * std::cos(3 * a));
        re += v * std::cos(w * i); im -= v * std::sin(w * i);
    }
    return re * re + im * im;
}

static double hz(int note) { return 440.0 * std::pow(2.0, (note - 69) / 12.0); }
static std::vector<double> held(int note) {
    block(128, {E::noteOn(0, note, 100)});
    for (int i = 0; i < 80; i++) block(128);
    return capture(16384);
}
static double db(double p) { return 10 * std::log10(p + 1e-30); }
// power between the harmonics of f0, next to the power on them
static double between(const std::vector<double>& x, double f0) {
    const int N = int(x.size());
    double on = 0, off = 0;
    for (int bin = 8; bin < N / 2; bin++) {
        double f = bin * rate / N, nearest = std::round(f / f0) * f0;
        bool harmonic = std::fabs(f - nearest) < 8 * rate / N;
        if (!harmonic && (bin % 3)) continue;           // a third of the bins between harmonics is enough
        (harmonic ? on : off) += power(x, f) * (harmonic ? 1 : 3);
    }
    return db(off / on);
}

static void pitch() {
    bare();
    block(128, {E::noteOn(0, 69, 100)});
    for (int i = 0; i < 40; i++) block(128);
    double f = measureHz(2);
    std::printf("pitch: A4 with Shape 0 plays at %.3f Hz\n", f);
    check(std::fabs(f - 440) < 0.3, "A4 = 440 Hz");
    // Shape 0: every wave is the plain sine
    for (int w = 0; w < NWAVE; w++) {
        bare(); setp(kl1wave, float(w));
        auto x = held(69);
        double h2 = db(power(x, 880) / power(x, 440)), h3 = db(power(x, 1320) / power(x, 440));
        std::printf("sine: wave %d at Shape 0: 2nd harmonic %.1f dB, 3rd %.1f dB\n", w, h2, h3);
        check(h2 < -60 && h3 < -60, "Shape 0 is a pure sine");
    }
    // Shape up: the harmonics come in. A saw has every harmonic, a square only the odd ones.
    bare(); setp(kl1shape, 100);
    auto saw = held(45);
    double s2 = db(power(saw, 220) / power(saw, 110)), s8 = db(power(saw, 880) / power(saw, 110));
    bare(); setp(kl1wave, 1); setp(kl1shape, 100);
    auto sq = held(45);
    double q2 = db(power(sq, 220) / power(sq, 110)), q3 = db(power(sq, 330) / power(sq, 110));
    std::printf("shape: A2 at Shape 100: saw 2nd harmonic %.1f dB, 8th %.1f dB; square 2nd %.1f dB, 3rd %.1f dB\n", s2, s8, q2, q3);
    check(s2 > -10 && s8 > -24, "a saw at full Shape has every harmonic");
    check(q2 < -40 && q3 > -14, "a square at full Shape has the odd harmonics only");
    // how clean: power between the harmonics
    struct Case { int note, wave; double limit; const char* what; };
    for (const Case& c : {Case{69, 0, -54, "A4 saw"}, Case{84, 0, -53, "C6 saw"}, Case{96, 1, -45, "C7 square"}, Case{72, 2, -46, "C5 pulse"},
                          Case{72, 5, -55, "C5 resonant saw"}, Case{84, 3, -60, "C6 double"}, Case{60, 4, -54, "C4 saw pulse"}}) {
        bare(); setp(kl1wave, float(c.wave)); setp(kl1shape, 100);
        auto x = held(c.note);
        double d = between(x, hz(c.note));
        std::printf("purity: %s at Shape 100: power between the harmonics %.1f dB\n", c.what, d);
        check(d < c.limit, "high notes stay on their harmonics");
    }
}

static void lines() {
    // Wave B takes every second turn: the note gains an octave below
    bare(); setp(kl1shape, 100); setp(kl1waveb, 2);       // saw, then square
    auto x = held(69);
    double under = db(power(x, 220) / power(x, 440));
    std::printf("wave B: saw and square in turn at A4: 220 Hz is %.1f dB next to 440 Hz\n", under);
    check(under > -20, "two waves in turn put an octave below");
    // a resonant wave: the strongest harmonic climbs with Shape (1 + 15 x Shape times the pitch)
    for (float shape : {30.0f, 60.0f}) {
        bare(); setp(kl1wave, 5); setp(kl1shape, shape);
        auto y = held(45);
        double best = 0; int at = 0;
        for (int h = 2; h < 40; h++) { double p = power(y, 110.0 * h); if (p > best) { best = p; at = h; } }
        double want = 1 + 15 * shape * 0.01 * kShapeMax;
        std::printf("resonant: Shape %.0f at A2: strongest harmonic above the first is number %d (%.1f expected)\n", shape, at, want);
        check(std::fabs(at - want) <= 1.6, "the resonant peak follows Shape");
    }
    // the shape envelope: bright at the start, a sine at the end
    bare(); setp(kl1senv, 100); setp(kl1sdec, 300); setp(kl1ssus, 0);
    block(128, {E::noteOn(0, 45, 100)});
    block(128); block(128);
    auto early = capture(4096);
    for (int i = 0; i < 400; i++) block(128);
    auto late = capture(4096);
    double e5 = db(power(early, 550) / power(early, 110)), l5 = db(power(late, 550) / power(late, 110));
    std::printf("shape envelope: 5th harmonic %.1f dB at the start, %.1f dB two seconds on\n", e5, l5);
    check(e5 > -30 && l5 < -60, "the shape envelope closes the wave down to a sine");
    // Twin: two copies, apart in pitch and place
    bare(); setp(kl1shape, 60); setp(ktwin, 60);
    block(128, {E::noteOn(0, 57, 100)});
    double diff = 0, sum = 0;
    for (int s = 0; s < int(3 * rate); s += 128) { block(128); for (int i = 0; i < 128; i++) { diff += (L[i] - R[i]) * (L[i] - R[i]); sum += L[i] * L[i] + R[i] * R[i]; } }
    std::printf("twin: side signal is %.1f dB next to the whole\n", db(diff / sum));
    check(diff > 0.05 * sum, "Twin spreads the pair left and right");
    // Ring: line 1 x line 2 puts sum and difference tones where neither line has one
    bare(); setp(kl2level, 100); setp(kl2senv, 0); setp(kl2skey, 0); setp(kl2svel, 0); setp(kl2asus, 100); setp(kl2semi, 7); setp(kl1level, 0); setp(kring, 100);
    auto rg = held(69);
    double f1 = 440, f2 = hz(76);
    double tones = db((power(rg, f2 - f1) + power(rg, f2 + f1)) / (power(rg, f2) + 1e-30));
    std::printf("ring: sum and difference tones are %.1f dB next to line 2's own pitch\n", tones);
    check(tones > 20, "Ring makes line 1 x line 2");
    // Cross: line 2 pushes line 1's phase: sidebands appear on a sine
    bare(); setp(kl2semi, 12); setp(kcross, 80);
    auto cr = held(57);
    double side = db(power(cr, 660) / power(cr, 220));
    std::printf("cross: a sine pushed by its octave: 3rd harmonic %.1f dB\n", side);
    check(side > -30, "Cross adds sidebands");
    // Sub: an octave under line 1
    bare(); setp(ksub, 100);
    auto sb = held(69);
    std::printf("sub: 220 Hz is %.1f dB next to 440 Hz\n", db(power(sb, 220) / power(sb, 440)));
    check(power(sb, 220) > 0.1 * power(sb, 440), "Sub is an octave down");
}

static void programs(bool wavs) {
    FILE* levels = std::fopen("build/levels.txt", "w");
    check(levels, "build/levels.txt");
    int count = plugin->numPrograms();
    for (int index = 0; index < count; index++) {
        fresh(index);
        std::string name = plugin->programName(index);
        bool mono = plugin->get(kvoices) < 1.5f;
        double eL = 0, eR = 0, tail = 0; float peak = 0;
        const int hold = int(3.0 * rate), total = int(5.0 * rate);
        record = wavs; tape.clear();
        for (int s = 0; s < total; s += 128) {
            if (s == 0 && mono) block(128, {E::noteOn(0, 36, 100)});
            else if (s == 0) block(128, {E::noteOn(0, 48, 100), E::noteOn(0, 55, 100), E::noteOn(0, 60, 100), E::noteOn(0, 64, 100)});
            else if (mono && s / 128 == hold / 256) block(128, {E::noteOn(0, 41, 100), E::noteOff(0, 36)});
            else if (s / 128 == hold / 128) block(128, {E::noteOff(0, 41), E::noteOff(0, 36), E::noteOff(0, 48), E::noteOff(0, 55), E::noteOff(0, 60), E::noteOff(0, 64)});
            else block(128);
            if (s < hold)
                for (int i = 0; i < 128; i++) {
                    eL += L[i] * L[i]; eR += R[i] * R[i];
                    peak = std::max(peak, std::max(std::fabs(L[i]), std::fabs(R[i])));
                }
        }
        if (wavs) { wav(("build/demo/" + name + ".wav").c_str()); }
        record = false;
        for (int s = 0; s < int(40 * rate); s += 512) block(512);
        for (int i = 0; i < 512; i++) tail = std::max(tail, double(std::fabs(L[i]) + std::fabs(R[i])));
        double rms = 10 * std::log10((eL + eR) / (2.0 * hold) + 1e-20), bal = 10 * std::log10((eL + 1e-20) / (eR + 1e-20));
        std::printf("%-18s RMS %6.1f dB  peak %5.2f  L-R %+4.1f dB  rest %.1e\n", name.c_str(), rms, peak, bal, tail);
        std::fprintf(levels, "LEVEL\t%s\t%.2f\t%.3f\t%.2f\n", name.c_str(), rms, peak, bal);
        check(rms > -45, "audible");
        check(peak < 0.98f, "under full scale");
        check(std::fabs(bal) < 3.0, "balanced left and right");
        check(tail < 2e-3, "silent 40 s after release");
    }
    std::fclose(levels);
}

static void display() {
    fresh(0);
    float last[Count];
    auto snap = [&] { for (int j = kSound; j < Count; j++) last[j] = plugin->get(j); };
    auto changed = [&] { int n = 0; for (int j = kSound; j < Count; j++) n += plugin->get(j) != last[j]; return n; };
    snap();
    block(128, {E::noteOn(0, 60, 100), E::noteOn(0, 67, 100)});
    for (int s = 0; s < int(1.9 * rate); s += 128) block(128);
    check(changed() == 0, "display quiet for 2 s after a load");
    int most = 0, total = 0;
    for (int s = 0; s < int(4 * rate); s += 128) {
        if (s / 128 == 300) block(128, {E::noteOn(0, 72, 110)});
        snap(); block(128); int n = changed(); most = std::max(most, n); total += n;
        for (int q = 0; q < 2; q++) {
            float f = plugin->get(kview1 + q) * (NWAVE * kViewSteps - 1), m = plugin->get(klamp1 + q) * 15;
            check(std::fabs(f - std::round(f)) < 1e-3f && std::fabs(m - std::round(m)) < 1e-3f, "display values sit on film-strip frames");
        }
    }
    std::printf("display: %d reports in 4 s of playing, at most %d in a block\n", total, most);
    check(total >= 2, "display moves while notes play");
    check(most <= 4 && total <= 4 * 50, "display stays inside its budget");
    block(128, {E::noteOff(0, 60), E::noteOff(0, 67), E::noteOff(0, 72)});
    for (int s = 0; s < int(30 * rate); s += 512) block(512);
    for (int q = 0; q < 2; q++) check(plugin->get(klamp1 + q) == 0.0f, "meters are dark in silence");
}

static void stress() {
    uint32_t r = 22222;
    auto rnd = [&] { r = r * 1664525u + 1013904223u; return (r >> 8) * (1.0f / 16777216.0f); };
    for (double sr : {44100.0, 48000.0, 96000.0}) {
        rate = sr;
        fresh(0);
        int held[8] = {0};
        for (long s = 0; s < long(12 * sr);) {
            int n = 1 + int(rnd() * rnd() * 511);
            for (int k = 0; k < 6; k++) {
                int j = int(rnd() * kSound);
                const auto& d = plugin->param(j);
                setp(j, d.min + rnd() * (d.max - d.min));
            }
            if (rnd() < 0.02f) plugin->setProgram(int(rnd() * plugin->numPrograms()));
            if (rnd() < 0.004f) plugin->reset();
            if (rnd() < 0.01f) { playing = !playing; ppq = rnd() * 64; }
            if (rnd() < 0.01f) bpm = 30 + rnd() * 300;
            int slot = int(rnd() * 8), note = 12 + int(rnd() * 108);
            if (rnd() < 0.5f) {
                if (held[slot]) block(n, {E::noteOff(0, held[slot])});
                else block(n, {E::noteOn(0, note, 1 + int(rnd() * 126), int(rnd() * n)), E::cc(0, 1, int(rnd() * 127)), E::cc(0, 64, rnd() < 0.3f ? 127 : 0)});
                held[slot] = held[slot] ? 0 : note;
            } else block(n);
            s += n;
        }
    }
    rate = 44100; bpm = 120; playing = false;
    std::printf("stress: random parameters, programs, resets, tempo, transport and notes at 44.1 / 48 / 96 kHz passed\n");
}

static void retrigger() {
    fresh(0);
    float worst = 0, prev = 0, peak = 0;
    for (int hit = 0; hit < 12; hit++) {
        block(128, {E::noteOn(0, 57, 120)});
        for (int k = 0; k < 20; k++) {
            if (k) block(128);
            for (int i = 0; i < 128; i++) { worst = std::max(worst, std::fabs(L[i] - prev)); peak = std::max(peak, std::fabs(L[i])); prev = L[i]; }
        }
    }
    std::printf("played again: largest step %.4f against a peak of %.3f\n", worst, peak);
    check(worst < 0.5f * peak + 0.02f, "notes played again do not pop");
}

static void speed() {
    struct Case { const char* what; int voices; bool all; };
    for (const Case& c : {Case{"4 voices, one line", 2, false}, Case{"8 voices, both lines, Twin, Cross, Ring, Noise, Sub", 4, true}}) {
        fresh(0);
        setp(kvoices, float(c.voices)); setp(kl1asus, 100);
        if (c.all) {
            setp(kl2level, 100); setp(kl2asus, 100); setp(ktwin, 50); setp(kcross, 30); setp(kring, 30); setp(knoise, 10); setp(ksub, 50);
            setp(kl1wave, 5); setp(kl2wave, 3); setp(kl1waveb, 2);
        }
        block(128);
        std::vector<E> on;
        for (int i = 0; i < 8; i++) on.push_back(E::noteOn(0, 36 + 5 * i, 100));
        mpc::ProcessContext cx;
        cx.outputs = out; cx.numOutputs = 2; cx.numFrames = 128; cx.midi = on.data(); cx.numMidiEvents = 8; cx.sampleRate = rate;
        plugin->process(cx);
        spent = 0; rendered = 0;
        for (int s = 0; s < int(8 * rate); s += 128) block(128);
        std::printf("speed: %s: %.2f %% of one core of this computer (%.0f x real time)\n", c.what,
                    100 * spent / (rendered / rate), rendered / rate / spent);
    }
}

int main(int argc, char** argv) {
    bool wavs = argc > 1 && !std::strcmp(argv[1], "--wav");
    plugin = new Phazes();
    pitch();
    lines();
    programs(wavs);
    display();
    retrigger();
    stress();
    speed();
    std::printf("probe: all checks passed\n");
    return 0;
}

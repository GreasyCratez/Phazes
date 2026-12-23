// GreasyCratez Phazes: a phase distortion synthesizer.
//
// Signal flow:
//   MIDI -> up to eight voices. A voice is two LINES (src/ph_engine.h). A line reads a sine at an uneven speed: the
//   SHAPE says how uneven, and that turns the sine into a saw, a square, a pulse, a doubled sine or a resonant sweep
//   (Wave), with a second wave that can take every other cycle (Wave B). Each line has its own shape envelope (what
//   a filter envelope is elsewhere), loudness envelope, tuning and pan.
//   Twin adds a detuned copy of each line left and right; Ring makes line 2 = line 1 x line 2; Cross lets line 2 push
//   line 1's phase; Noise shakes line 2's pitch; Sub is a sine an octave under line 1.
//   -> the voices are summed at twice the sample rate -> half-band filter -> width -> drive -> low / high shelves
//      -> chorus -> ping-pong delay (in time with the MPC) -> reverb -> volume -> soft clip -> out.
//
// Parameters (the list, order and ids live in tools/panel.py, which writes src/ph_params.h; never reorder them):
//   0 Volume (the MPC nudges parameter 0 on every load, so it is the harmless one), then PHAZE (both lines' waves,
//   shape and level, and the blend column), LINE 1 and LINE 2 (tuning, the two envelopes, what moves the shape),
//   MOD (vibrato, the shape LFO, the pitch envelope, touch), FX, PLAY. The last 4 are display parameters (View 1-2:
//   which picture of each line's wave to show; Meter 1-2: how loud each line is). They are worked out once a block on
//   the audio thread and reported about 12 times a second, only when a picture would change, never in the two seconds
//   after a load. Nothing in the sound reads them.
#include "ph_engine.h"
#include "ph_bank.h"
#include "gc_preset_report.h"

using namespace ph;

class Phazes : public mpc::Plugin {
    Ctl ctl;
    Fx fx;
    Halfband down;
    FreeLfo shapeLfo;
    Voice voice[MAXV];
    Controls ctrl[16]{};
    std::atomic<bool> clear{true};
    float sr = 44100, lastPitch = -1, volume = 0, bpm = 120;
    float lfoInc = 0, lfoSpread = 0; int lfoShape = 0;
    unsigned sequence = 0;
    int stack[16]{}, stackCh[16]{}, stackN = 0;       // held notes, for Mono and Legato
    // live display
    static constexpr int kMeterFrames = 16, kShow = 4;
    int shown[kShow], liveClock = 0, liveQuiet = 0;
    float lampLevel[NL]{};

    static mpc::PluginInfo infoForHost() {
        mpc::PluginInfo i;
        i.name = "Phazes";
        i.vendor = "GreasyCratez";
        i.isInstrument = true;
        i.uniqueId = MPC_FOURCC('P', 'h', 'z', 's');
        i.version = 1000;                               // 0.1.0 = X*10000 + Y*1000 + Z*10
        i.numInputs = 0;
        i.numOutputs = 2;
        i.tailSamples = 441000;
        return i;
    }

    void bank() {
        Patch seedPatch{};
        for (int j = 0; j < Count; j++) {
            auto d = descriptor(j);
            if (j >= kSound) d.automatable = false;
            addParam(d);
            seedPatch[j] = d.def;
        }
        for (const auto& program : factoryBank) {
            Patch p = seedPatch;
            for (int j = 0; j < program.count; j++) p[program.values[j].id] = program.values[j].value;
            addProgram(program.name, std::vector<float>(p.begin(), p.end()));
        }
    }

    static int pick(float x, int n) { return std::min(n - 1, std::max(0, int(x + 0.5f))); }
    static int whole(float x) { return int(std::floor(x + 0.5f)); }

    // ---- parameters -> engine settings, once a block ------------------------------------------------------
    void derive(const Patch& p, const mpc::ProcessContext& ctx) {
        Ctl& c = ctl;
        c.sr = sr;
        bpm = float(ctx.transport.bpm);
        if (!ctx.transport.tempoValid || !(bpm >= 20 && bpm <= 400)) bpm = 120;
        for (int q = 0; q < NL; q++) {
            int o = q * (kl2oct - kl1oct), w = q * (kl2wave - kl1wave);
            LineSet& s = c.line[q];
            s.wave = pick(p[kl1wave + w], NWAVE);
            s.waveB = pick(p[kl1waveb + w], NWAVE + 1) - 1;
            s.shape = p[kl1shape + w] * 0.01f; s.level = p[kl1level + w] * 0.01f;
            s.tune = 12.0f * whole(p[kl1oct + o]) + whole(p[kl1semi + o]) + p[kl1fine + o] * 0.01f;
            s.pan = p[kl1pan + o] * 0.01f;
            s.s = {envCoef(p[kl1satk + o], sr), envCoef(p[kl1sdec + o], sr), p[kl1ssus + o] * 0.01f, envCoef(p[kl1srel + o], sr)};
            s.a = {envCoef(p[kl1aatk + o], sr), envCoef(p[kl1adec + o], sr), p[kl1asus + o] * 0.01f, envCoef(p[kl1arel + o], sr)};
            s.senv = p[kl1senv + o] * 0.01f; s.skey = p[kl1skey + o] * 0.01f; s.svel = p[kl1svel + o] * 0.01f; s.slfo = p[kl1slfo + o] * 0.01f;
        }
        c.twin = p[ktwin] * 0.01f; c.ring = p[kring] * 0.01f; c.cross = p[kcross] * 0.01f; c.noise = p[knoise] * 0.01f;
        c.sub = p[ksub] * 0.01f;
        c.vib = p[kvib] * 0.01f;
        c.lfo = {p[kvrate] * TICK / sr, pick(p[kvshape], 6), p[kvdelay] * 0.001f * sr / TICK};
        static const float beats[] = {0, 32, 16, 8, 4, 2, 1, 0.5f, 0.25f};
        int sync = pick(p[kssync], 9);
        lfoInc = (sync > 0 ? bpm / (60.0f * beats[sync]) : p[ksrate]) / sr;        // a sample
        lfoShape = pick(p[ksshape], 6); lfoSpread = p[ksphase] * (1.0f / 360.0f);
        c.pamt = p[kpamt]; c.pcoef = 1.0f - std::exp(-float(TICK) / (sr * 0.001f * p[kptime] * 0.35f));
        c.pdest = pick(p[kpdest], 3); c.drift = p[kdrift] * 0.01f;
        c.pshape = p[kpshape] * 0.01f; c.wshape = p[kwshape] * 0.01f; c.wheelVib = p[kwheelvib] * 0.01f; c.pressLevel = p[kpresslevel] * 0.01f;
        static const int limits[] = {1, 1, 4, 6, 8};
        int mode = pick(p[kvoices], 5);
        c.limit = limits[mode]; c.mono = mode < 2; c.legato = mode == 1;
        c.octave = float(whole(p[koctave]));
        c.glide = p[kglide]; c.bendRange = p[kbend]; c.fine = p[ktune] * 0.01f;
        c.velLevel = p[kvellevel] * 0.01f; c.kenv = p[kkenv] * 0.01f;
    }
    Fx::Set effects(const Patch& p) const {
        Fx::Set s;
        static const float beats[] = {0.25f, 1.0f / 3, 0.5f, 0.75f, 1.0f, 1.5f, 2.0f};
        s.drive = p[kdrive] * 0.01f;
        s.chorus = p[kchorus] * 0.01f; s.chRate = p[kchrate]; s.chDepth = p[kchdepth] * 0.01f;
        s.width = p[kwidth] * 0.01f;
        s.dMix = p[kdmix] * 0.01f;
        s.dSamples = clampf(beats[pick(p[kdtime], 7)] * 60.0f / bpm * sr, 64.0f, Fx::kDl - 4.0f);
        s.dFb = p[kdfb] * 0.01f; s.dTone = p[kdtone] * 0.01f;
        s.rMix = p[krmix] * 0.01f * 0.9f; s.rSize = p[krsize] * 0.01f; s.rDamp = p[krdamp] * 0.01f; s.rMod = p[krmod] * 0.01f;
        s.low = std::pow(10.0f, p[klow] / 20.0f) - 1.0f; s.high = std::pow(10.0f, p[khigh] / 20.0f) - 1.0f;
        s.volume = std::pow(10.0f, p[kvolume] / 20.0f);
        return s;
    }

    // ---- notes ---------------------------------------------------------------------------------------------
    void noteOn(int ch, int n, int vel) {
        const Ctl& c = ctl;
        float from = c.glide > 0 ? lastPitch : -1.0f;
        lastPitch = float(n);
        if (c.mono) {
            if (stackN < 16) { stack[stackN] = n; stackCh[stackN++] = ch; }
            Voice& v = voice[0];
            bool tie = c.legato && v.active() && v.down;
            if (v.active() && c.glide > 0) from = v.pitch;
            v.start(c, n, ch, vel, ++sequence, from, tie);
            return;
        }
        Voice* pick = nullptr;
        for (int i = 0; i < c.limit && !pick; i++)
            if (voice[i].active() && voice[i].note == n && voice[i].ch == ch) pick = &voice[i];   // played again: same voice
        for (int i = 0; i < c.limit && !pick; i++)
            if (!voice[i].sounding()) pick = &voice[i];
        if (!pick) {
            pick = &voice[0];
            for (int i = 1; i < c.limit; i++) {
                Voice& v = voice[i];
                bool better = v.releasing != pick->releasing ? v.releasing
                              : v.releasing ? v.level < pick->level : v.stamp < pick->stamp;
                if (better) pick = &v;
            }
        }
        pick->start(c, n, ch, vel, ++sequence, from, false);
    }
    void noteOff(int ch, int n) {
        const Ctl& c = ctl;
        if (c.mono) {
            for (int i = 0; i < stackN; i++)
                if (stack[i] == n && stackCh[i] == ch) {
                    for (int j = i; j + 1 < stackN; j++) { stack[j] = stack[j + 1]; stackCh[j] = stackCh[j + 1]; }
                    stackN--;
                    break;
                }
            Voice& v = voice[0];
            if (!v.active() || v.note != n) return;
            if (stackN > 0) {       // fall back to the key still held
                float from = v.pitch;
                v.start(c, stack[stackN - 1], stackCh[stackN - 1], int(v.vel * 127), ++sequence,
                        c.glide > 0 ? from : -1.0f, true);
                return;
            }
            v.off(ctrl[ch].pedal);
            return;
        }
        for (auto& v : voice)
            if (v.active() && v.ch == ch && v.note == n && v.down) v.off(ctrl[ch].pedal);
    }
    void midi(const mpc::MidiEvent& e) {
        int ch = e.channel();
        Controls& k = ctrl[ch];
        if (e.isNoteOn()) { noteOn(ch, e.note(), e.velocity()); return; }
        if (e.isNoteOff()) { noteOff(ch, e.note()); return; }
        if (e.isPitchBend()) k.bend = e.pitchBend() / 8192.0f;
        if (e.isAftertouch()) k.pressure = e.data[1] / 127.0f;
        if (e.isController()) {
            int cc = e.controller();
            float x = e.controllerValue() / 127.0f;
            if (cc == 1) k.wheel = x;
            if (cc == 64) {
                k.pedal = x >= 0.5f;
                if (!k.pedal)
                    for (auto& v : voice)
                        if (v.active() && v.ch == ch && v.held) v.off(false);
            }
            if (cc == 121) k = Controls{};
            if (cc == 123 || cc == 120) {
                stackN = 0;
                for (auto& v : voice)
                    if (v.sounding() && v.ch == ch) {
                        if (cc == 120) v.kill(); else v.off(false);
                    }
            }
        }
    }

    // ---- the live picture: audio thread, once a block, bounded ---------------------------------------------
    void show(int frames) {
        const Voice* newest = nullptr;
        for (const auto& v : voice)
            if (v.active() && (!newest || v.stamp > newest->stamp)) newest = &v;
        float rate = std::min(1.0f, frames / (0.03f * sr));
        for (int q = 0; q < NL; q++) {
            float x = newest ? sat(newest->aLv[q] * ctl.line[q].level) : 0.0f;
            lampLevel[q] += rate * (x - lampLevel[q]);
        }
        if (liveQuiet > 0) { liveQuiet -= frames; return; }
        if ((liveClock -= frames) > 0) return;
        liveClock = int(sr / 12);
        int want[kShow];
        for (int q = 0; q < NL; q++) {
            float k = newest ? newest->kTo[q] / kShapeMax : sat(ctl.line[q].shape);
            want[q] = ctl.line[q].wave * kViewSteps + std::min(kViewSteps - 1, int(k * (kViewSteps - 1) + 0.5f));
            want[NL + q] = int(sat(lampLevel[q]) * (kMeterFrames - 1) + 0.5f);
        }
        for (int j = 0; j < kShow; j++) {
            if (want[j] == shown[j]) continue;
            shown[j] = want[j];
            set(kview1 + j, want[j] / float(j < NL ? NWAVE * kViewSteps - 1 : kMeterFrames - 1));
            notifyHostParameterChanged(kview1 + j);
        }
    }

  public:
    Phazes() : mpc::Plugin(infoForHost()) {
        tables();                                      // build the sine and filter tables now, not in process()
        for (int i = 0; i < MAXV; i++) { voice[i].index = i; voice[i].kill(); }
        bank();
        std::fill(shown, shown + kShow, -1);
    }
    bool formatValue(int index, float value, std::string& out) override {
        if (index >= kSound) { out.clear(); return true; }               // pictures: no text
        char b[16];
        if (index == koctave || index == kl1oct || index == kl2oct || index == kl1semi || index == kl2semi) {
            if (whole(value) == 0) out = "0"; else { std::snprintf(b, sizeof(b), "%+d", whole(value)); out = b; }
            return true;
        }
        if (index == kl1pan || index == kl2pan) {
            int v = whole(value);
            if (v == 0) out = "Centre"; else { std::snprintf(b, sizeof(b), "%c %d", v < 0 ? 'L' : 'R', std::abs(v)); out = b; }
            return true;
        }
        return false;
    }
    void prepare(double, int) override { reset(); }
    void reset() override { clear.store(true, std::memory_order_release); }

    void process(mpc::ProcessContext& ctx) override {
        if (ctx.numOutputs < 1) return;
        Patch p;
        for (int j = 0; j < Count; j++) {
            float x = get(j);
            p[j] = std::isfinite(x) ? x : param(j).def;
        }
        float rate = ctx.sampleRate >= 16000 && ctx.sampleRate <= 192000 ? float(ctx.sampleRate) : 44100;
        if (clear.exchange(false, std::memory_order_acq_rel) || sr != rate) {
            sr = rate;
            fx.sr = sr;
            fx.clear();
            down.clear();
            shapeLfo = FreeLfo{};
            for (auto& v : voice) v.kill();
            for (auto& k : ctrl) k = Controls{};
            stackN = 0; sequence = 0; lastPitch = -1; volume = 0;
            std::fill(shown, shown + kShow, -1);
            std::fill(lampLevel, lampLevel + NL, 0.0f);
            liveQuiet = int(2 * sr);
        }
        derive(p, ctx);
        Fx::Set set = effects(p);
        float volumeTarget = set.volume;
        if (volume <= 0) volume = volumeTarget;
        int event = 0, done = 0;
        while (done < ctx.numFrames) {
            while (event < ctx.numMidiEvents && ctx.midi[event].sampleOffset <= done) midi(ctx.midi[event++]);
            int n = std::min(TICK, ctx.numFrames - done);
            if (event < ctx.numMidiEvents) n = std::min(n, std::max(1, ctx.midi[event].sampleOffset - done));
            shapeLfo.step(lfoInc * n, lfoShape, lfoSpread, ctl.glfo);
            float osL[TICK * OS], osR[TICK * OS], l[TICK], r[TICK];
            for (int i = 0; i < n * OS; i++) osL[i] = osR[i] = 0;
            for (int i = 0; i < MAXV; i++) {
                Voice& v = voice[i];
                if (!v.sounding()) continue;
                if (i >= ctl.limit && v.active() && !v.releasing) v.off(false);      // voices beyond a lowered limit let go
                v.render(ctl, ctrl[v.ch], osL, osR, n);
            }
            down.process(osL, osR, l, r, n);
            volume += (volumeTarget - volume) * std::min(1.0f, n / (0.01f * sr));
            set.volume = volume;
            fx.process(l, r, n, set);
            for (int i = 0; i < n; i++) {
                ctx.outputs[0][done + i] = l[i];
                if (ctx.numOutputs > 1) ctx.outputs[1][done + i] = r[i];
            }
            done += n;
        }
        while (event < ctx.numMidiEvents) midi(ctx.midi[event++]);
        show(ctx.numFrames);
    }
};
GC_PLUGIN_ENTRY(Phazes)

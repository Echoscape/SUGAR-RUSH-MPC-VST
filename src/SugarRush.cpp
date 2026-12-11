// Sugar Rush - one-click, pre-automated transition effects for MPC standalone. By ECHOSCAPE.
// SPDX-License-Identifier: MIT
//
// Pick one of 16 effects with a tap: it plays its own built-in automation, locked to the MPC's
// tempo, so there is nothing to draw. The candy wheel (Speed) sets how long the move takes,
// Mix sets how much of it you hear.
//
//   Effect    Off + 16 effects (one at a time; selecting starts it, Off stops it)
//   Speed     length of the move: 1/4, 1/2, 1, 2, 4 or 8 bars
//   Mix       dry / effect
//   Mode      One-Shot (play once, then hold the end) or Loop (repeat the move)
//   Quantize  start on the next beat / bar, or right away
//   Output    level
//
// Effects: Tape Stop, Rise, Fall, Yo-Yo, Stutter, Slow Stutter, Stutter Verb, Verb Swell,
//          Low Sweep, High Sweep, Opener, Crusher, Delay Rise, Ping Pong, Rewind, Whoosh.
// Reverb and delay tails ring out naturally after an effect stops.

#include "mpc_plugin.h"
#include "dsp/math.h"

#include <cmath>
#include <vector>

using namespace mpc::dsp;

namespace {

constexpr double kSR = 44100.0;   // MPC host rate (fixed)
constexpr int kCtrl = 32;
enum P { pOutput = 0, pEffect, pMix, pSpeed, pMode, pQuant, kNumP };
enum Fx { fOff = 0, fTapeStop, fRise, fFall, fYoYo, fStutter, fSlowStutter, fStutterVerb, fVerbSwell,
          fLowSweep, fHighSweep, fOpener, fCrusher, fDelayRise, fPingPong, fRewind, fWhoosh, kNumFx };
static const double kSpeedBeats[] = { 1.0, 2.0, 4.0, 8.0, 16.0, 32.0 };

inline float ease(float t) { return t * t * (3.0f - 2.0f * t); }   // smoothstep

// ---- building blocks -------------------------------------------------------------------------
struct Svf
{
    float ic1 = 0, ic2 = 0, a1 = 1, a2 = 0, a3 = 0, k = 1.4f;
    void reset() { ic1 = ic2 = 0.0f; }
    void set(float fc, float kk)
    {
        const float g = std::tan(kPi * clamp(fc, 20.0f, 19500.0f) / (float)kSR);
        k = kk; a1 = 1.0f / (1.0f + g * (g + k)); a2 = g * a1; a3 = g * a2;
    }
    inline void run(float x, float& lp, float& hp)
    {
        const float v3 = x - ic2;
        const float v1 = a1 * ic1 + a2 * v3;
        const float v2 = ic2 + a2 * ic1 + a3 * v3;
        ic1 = 2.0f * v1 - ic1; ic2 = 2.0f * v2 - ic2;
        lp = v2; hp = x - k * v1 - v2;
    }
};

// Stereo circular capture buffer (8 s) with fractional reads
struct Capture
{
    std::vector<float> l, r;
    int w = 0, n = 1;
    void prepare(int frames) { n = frames; l.assign((size_t)n, 0.0f); r.assign((size_t)n, 0.0f); w = 0; }
    void reset() { std::fill(l.begin(), l.end(), 0.0f); std::fill(r.begin(), r.end(), 0.0f); w = 0; }
    inline void push(float a, float b) { l[(size_t)w] = a; r[(size_t)w] = b; if (++w >= n) w = 0; }
    // absolute position counted in samples since start (double), wrapped into the ring
    inline void read(double pos, float& a, float& b) const
    {
        double p = std::fmod(pos, (double)n); if (p < 0.0) p += n;
        const int i0 = (int)p; const int i1 = (i0 + 1) % n; const float f = (float)(p - i0);
        a = l[(size_t)i0] + (l[(size_t)i1] - l[(size_t)i0]) * f;
        b = r[(size_t)i0] + (r[(size_t)i1] - r[(size_t)i0]) * f;
    }
};

// Granular (two-tap) pitch shifter, stereo
struct PitchShifter
{
    std::vector<float> l, r;
    int w = 0, n = 8192;
    float phase = 0.0f, win = 2205.0f;   // 50 ms window
    void prepare() { l.assign((size_t)n, 0.0f); r.assign((size_t)n, 0.0f); w = 0; phase = 0.0f; }
    void reset() { std::fill(l.begin(), l.end(), 0.0f); std::fill(r.begin(), r.end(), 0.0f); phase = 0.0f; }
    inline float tap(const std::vector<float>& b, float d) const
    {
        float p = (float)w - d; while (p < 0.0f) p += (float)n;
        const int i0 = (int)p; const int i1 = (i0 + 1) % n; const float f = p - (float)i0;
        return b[(size_t)i0] + (b[(size_t)i1] - b[(size_t)i0]) * f;
    }
    inline void process(float inL, float inR, float ratio, float& outL, float& outR)
    {
        l[(size_t)w] = inL; r[(size_t)w] = inR;
        phase += (1.0f - ratio) / win;
        phase -= std::floor(phase);
        const float p2 = phase + 0.5f - std::floor(phase + 0.5f);
        const float d1 = 2.0f + phase * win, d2 = 2.0f + p2 * win;
        const float g1 = std::sin(kPi * phase), g2 = std::sin(kPi * p2);
        outL = tap(l, d1) * g1 + tap(l, d2) * g2;
        outR = tap(r, d1) * g1 + tap(r, d2) * g2;
        if (++w >= n) w = 0;
    }
};

struct Comb
{
    std::vector<float> buf; int idx = 0; float store = 0.0f;
    void prepare(int s) { buf.assign((size_t)s, 0.0f); idx = 0; }
    void reset() { std::fill(buf.begin(), buf.end(), 0.0f); store = 0.0f; }
    inline float run(float x, float fb, float damp)
    {
        const float o = buf[(size_t)idx];
        store = o + (store - o) * damp;
        buf[(size_t)idx] = x + store * fb;
        if (++idx >= (int)buf.size()) idx = 0;
        return o;
    }
};
struct Allpass
{
    std::vector<float> buf; int idx = 0;
    void prepare(int s) { buf.assign((size_t)s, 0.0f); idx = 0; }
    void reset() { std::fill(buf.begin(), buf.end(), 0.0f); }
    inline float run(float x)
    {
        const float b = buf[(size_t)idx];
        buf[(size_t)idx] = x + b * 0.5f;
        if (++idx >= (int)buf.size()) idx = 0;
        return b - x;
    }
};

} // namespace

// =============================================================================================
class SugarRush : public mpc::Plugin
{
public:
    static mpc::PluginInfo makeInfo()
    {
        mpc::PluginInfo i;
        i.name = "Sugar Rush"; i.vendor = "ECHOSCAPE";
        i.uniqueId = MPC_FOURCC(kUid[0], kUid[1], kUid[2], kUid[3]);
        i.version = 1000; i.isInstrument = false; i.numInputs = 2; i.numOutputs = 2;
        i.tailSamples = (int)(kSR * 6);
        return i;
    }

    SugarRush() : mpc::Plugin(makeInfo())
    {
        using namespace mpc;
        addParam(floatParam ("output",   "Output",   -24.0f, 6.0f, 0.0f, "dB", 1));
        addParam(choiceParam("effect",   "Effect",   { "Off", "Tape Stop", "Rise", "Fall", "Yo-Yo", "Stutter", "Slow Stutter",
                                                       "Stutter Verb", "Verb Swell", "Low Sweep", "High Sweep", "Opener",
                                                       "Crusher", "Delay Rise", "Ping Pong", "Rewind", "Whoosh" }, 0));
        addParam(floatParam ("mix",      "Mix",      0.0f, 100.0f, 100.0f, "%", 0));
        addParam(choiceParam("speed",    "Speed",    { "1/4 Bar", "1/2 Bar", "1 Bar", "2 Bars", "4 Bars", "8 Bars" }, 2));
        addParam(choiceParam("mode",     "Mode",     { "One-Shot", "Loop" }, 0));
        addParam(choiceParam("quantize", "Quantize", { "Off", "Beat", "Bar" }, 1));
    }

    void prepare(double, int) override
    {
        cap_.prepare((int)(kSR * 8));
        shift_.prepare(); shift2_.prepare();
        delayL_.assign((size_t)(kSR * 2.0), 0.0f); delayR_.assign((size_t)(kSR * 2.0), 0.0f);
        static const int ct[4] = { 1116, 1277, 1422, 1557 }; static const int at[2] = { 556, 341 };
        for (int i = 0; i < 4; ++i) { combL_[i].prepare(ct[i]); combR_[i].prepare(ct[i] + 23); }
        for (int i = 0; i < 2; ++i) { apL_[i].prepare(at[i]); apR_[i].prepare(at[i] + 23); }
        fadeStep_ = 1.0f / (float)(0.012 * kSR);
        smooth_ = onePoleCoeff(15.0f, kSR);
    }

    void reset() override
    {
        cap_.reset(); shift_.reset(); shift2_.reset();
        std::fill(delayL_.begin(), delayL_.end(), 0.0f); std::fill(delayR_.begin(), delayR_.end(), 0.0f);
        dW_ = 0;
        for (int i = 0; i < 4; ++i) { combL_[i].reset(); combR_[i].reset(); }
        for (int i = 0; i < 2; ++i) { apL_[i].reset(); apR_[i].reset(); }
        svfL_.reset(); svfR_.reset();
        running_ = fOff; pending_ = -1; fade_ = 0.0f;
        lastEffectParam_ = getInt(pEffect);   // a project load doesn't fire an effect
        if (lastEffectParam_ != fOff) { pending_ = lastEffectParam_; }   // ...but a saved "on" state resumes
        clock_ = 0.0; sampleCount_ = 0.0;
        mix_ = get(pMix) * 0.01f; out_ = dbToGain(get(pOutput));
        ctr_ = 0; crushHoldL_ = crushHoldR_ = 0.0f; crushCnt_ = 0.0f;
    }

    void process(mpc::ProcessContext& ctx) override
    {
        const auto& tr = ctx.transport;
        bpm_ = (tr.tempoValid && tr.bpm > 1.0) ? tr.bpm : 120.0;
        const double bps = bpm_ / (60.0 * kSR);
        const bool synced = tr.playing && tr.ppqValid;
        double beat = synced ? tr.ppqPos : clock_;

        // effect selection
        const int sel = getInt(pEffect);
        if (sel != lastEffectParam_)
        {
            lastEffectParam_ = sel;
            pending_ = sel;
            pendingAt_ = -1.0;
            const int q = getInt(pQuant);
            if (sel != fOff && synced && q > 0)
            {
                const double grid = q == 1 ? 1.0 : (double)beatsPerBar(tr);
                pendingAt_ = std::ceil(beat / grid - 1.0e-6) * grid;
            }
        }
        lenBeats_ = kSpeedBeats[mpc::clamp(getInt(pSpeed), 0, 5)];
        loop_ = getInt(pMode) == 1;
        const float mixT = get(pMix) * 0.01f, outT = dbToGain(get(pOutput));

        const float* inL = ctx.inputs[0];
        const float* inR = ctx.numInputs > 1 ? ctx.inputs[1] : ctx.inputs[0];
        float* oL = ctx.outputs[0];
        float* oR = ctx.numOutputs > 1 ? ctx.outputs[1] : ctx.outputs[0];

        for (int i = 0; i < ctx.numFrames; ++i)
        {
            const float xl = inL[i], xr = inR[i];
            cap_.push(xl, xr);
            sampleCount_ += 1.0;

            // switching: fade the running effect out, then start the pending one
            if (pending_ >= 0)
            {
                const bool timeOk = pendingAt_ < 0.0 || beat >= pendingAt_;
                if (running_ == fOff || fade_ <= 0.0f)
                {
                    if (pending_ == fOff) { running_ = fOff; pending_ = -1; }
                    else if (timeOk) { start(pending_, beat); pending_ = -1; }
                }
            }
            const bool wantOn = running_ != fOff && pending_ < 0;
            fade_ = wantOn ? std::fmin(1.0f, fade_ + fadeStep_) : std::fmax(0.0f, fade_ - fadeStep_);

            // progress through the move
            double t = (beat - startBeat_) / lenBeats_;
            if (t < 0.0) t = 0.0;
            if (loop_) t -= std::floor(t); else if (t > 1.0) t = 1.0;
            const float tf = (float)t;
            elapsedBeats_ = beat - startBeat_;

            float wl = xl, wr = xr, sendV = 0.0f, sendD = 0.0f;
            busIn_ = 0.5f * (xl + xr);
            if (running_ != fOff) render(running_, tf, xl, xr, wl, wr, sendV, sendD);

            // FX buses run all the time, so reverb / delay tails ring out after an effect stops
            float dl, dr; delayBus(sendD * fade_, dl, dr);
            float vl, vr; reverbBus(sendV * fade_, vl, vr);

            mix_ += smooth_ * (mixT - mix_); out_ += smooth_ * (outT - out_);
            const float m = mix_ * fade_;
            const float yl = xl + (wl - xl) * m + (dl + vl) * mix_;
            const float yr = xr + (wr - xr) * m + (dr + vr) * mix_;
            oL[i] = softClip(yl * out_);
            oR[i] = softClip(yr * out_);

            beat += bps;
        }
        if (!synced) clock_ = beat;
    }

private:
    static int beatsPerBar(const mpc::Transport& tr)
    {
        const int d = tr.timeSigDenominator > 0 ? tr.timeSigDenominator : 4;
        return mpc::clamp(tr.timeSigNumerator * 4 / d, 1, 32);
    }

    void start(int fx, double beat)
    {
        running_ = fx;
        startBeat_ = beat;
        startSample_ = sampleCount_;
        readPos_ = sampleCount_;          // tape stop / rewind read head starts at "now"
        rate_ = 1.0;
        svfL_.reset(); svfR_.reset();
        lastSlice_ = -1;
    }

    // ---- the 16 effects ----------------------------------------------------------------------
    void render(int fx, float t, float xl, float xr, float& wl, float& wr, float& sendV, float& sendD)
    {
        const double spb = 60.0 / bpm_ * kSR;   // samples per beat
        switch (fx)
        {
        case fTapeStop:
        {
            const double rate = std::pow(1.0 - (double)t, 1.6);
            readPos_ += rate;
            cap_.read(readPos_ - 1.0, wl, wr);
            const float g = (float)std::fmin(1.0, (1.0 - t) * 10.0);
            wl *= g; wr *= g;
            if (t >= 1.0f && loop_) readPos_ = sampleCount_;
            break;
        }
        case fRise:
        case fFall:
        case fYoYo:
        {
            float semis;
            if (fx == fRise) semis = -12.0f * (1.0f - ease(t));
            else if (fx == fFall) semis = -12.0f * ease(t);
            else semis = -12.0f * (0.5f - 0.5f * std::cos(4.0f * kPi * t));
            shift_.process(xl, xr, std::exp2(semis / 12.0f), wl, wr);
            if (fx == fRise && t >= 1.0f && !loop_) { wl = xl; wr = xr; }   // landed: clean signal
            break;
        }
        case fStutter:
        case fSlowStutter:
        case fStutterVerb:
        {
            // slice length in beats
            double slice;
            if (fx == fStutter) slice = 0.5 * std::pow(0.5, std::floor(t * 4.0));        // 1/8 -> 1/64
            else if (fx == fSlowStutter) slice = 0.0625 * std::pow(2.0, std::floor(t * 4.0)); // 1/64 -> 1/8 ... slowing
            else slice = 0.25;
            bool stutterOn = true;
            if (fx == fStutterVerb)
            {
                const long seg = (long)std::floor(elapsedBeats_);   // alternate every beat
                stutterOn = (seg % 2) == 0;
                sendV = stutterOn ? 0.15f : 1.0f;
            }
            if (stutterOn)
            {
                const double sl = slice * spb;
                const double el = sampleCount_ - startSample_;
                const double inSlice = std::fmod(el, sl);
                cap_.read(startSample_ + inSlice - 1.0, wl, wr);
                // 2 ms fades at each repeat
                const float edge = (float)std::fmin(inSlice, sl - inSlice) / (float)(0.002 * kSR);
                const float g = std::fmin(1.0f, edge);
                wl *= g; wr *= g;
            }
            else { wl = xl * 0.25f; wr = xr * 0.25f; }
            break;
        }
        case fVerbSwell:
        {
            // reverb rises, pumping with the beat; dry ducks under it
            const float frac = (float)(elapsedBeats_ - std::floor(elapsedBeats_));
            const float pump = 0.35f + 0.65f * std::fmin(1.0f, frac * 3.0f);
            sendV = (0.2f + 1.3f * ease(t)) * pump;
            const float dry = 1.0f - 0.7f * ease(t);
            wl = xl * dry; wr = xr * dry;
            break;
        }
        case fLowSweep:
        case fHighSweep:
        case fOpener:
        {
            if (ctr_++ % kCtrl == 0)
            {
                float fc, k;
                if (fx == fLowSweep) { fc = 19000.0f * std::exp2(-7.8f * std::sin(kPi * t)); k = 0.7f; }
                else if (fx == fHighSweep) { fc = 20.0f * std::exp2(8.6f * std::sin(kPi * t)); k = 0.7f; }
                else { fc = 160.0f * std::exp2(6.9f * ease(t)); k = 1.0f - 0.45f * std::sin(kPi * t); }
                svfL_.set(fc, k); svfR_.set(fc, k);
            }
            float lp, hp, lp2, hp2;
            svfL_.run(xl, lp, hp); svfR_.run(xr, lp2, hp2);
            if (fx == fHighSweep) { wl = hp; wr = hp2; } else { wl = lp; wr = lp2; }
            if (fx == fOpener && t >= 1.0f && !loop_) { wl = xl; wr = xr; }
            break;
        }
        case fCrusher:
        {
            const float hold = 1.0f + 24.0f * t * t;
            const float levels = std::exp2(16.0f - 12.0f * t) * 0.5f;
            crushCnt_ += 1.0f;
            if (crushCnt_ >= hold)
            {
                crushCnt_ -= hold;
                crushHoldL_ = std::floor(xl * levels + 0.5f) / levels;
                crushHoldR_ = std::floor(xr * levels + 0.5f) / levels;
            }
            wl = crushHoldL_; wr = crushHoldR_;
            break;
        }
        case fDelayRise:
        {
            // ping-pong delay gets louder and longer; its returns climb in pitch
            sendD = 0.3f + 0.9f * ease(t);
            delayFb_ = 0.35f + 0.5f * t;
            delayPitch_ = std::exp2(5.0f * ease(t) / 12.0f);   // each echo climbs, up to a fourth per repeat
            const float dry = 1.0f - 0.5f * ease(t);
            wl = xl * dry; wr = xr * dry;
            break;
        }
        case fPingPong:
        {
            const double rate = 1.0 + 7.0 * (double)ease(t);                 // bounces per beat: 1 -> 8
            panPhase_ += rate / spb;
            const float p = std::sin(2.0f * kPi * (float)panPhase_);
            float gl, gr; equalPowerPan(p, gl, gr);
            const float mono = 0.5f * (xl + xr);
            wl = mono * gl * 1.41f; wr = mono * gr * 1.41f;
            break;
        }
        case fRewind:
        {
            // play backwards from the moment it was pressed, speeding up like a DJ rewind
            const double rate = 1.0 + 2.0 * (double)(t * t);
            readPos_ -= rate;
            const bool inRange = readPos_ > sampleCount_ - (double)cap_.n + 8.0;
            if (inRange) cap_.read(readPos_, wl, wr); else { wl = wr = 0.0f; }
            const float g = (float)std::fmin(1.0, (1.0 - t) * 12.0);
            wl *= g; wr *= g;
            if (t >= 1.0f && loop_) readPos_ = sampleCount_;
            break;
        }
        case fWhoosh:
        {
            // turns the sound into a riser: high-pass climbs, pitch lifts, reverb blooms
            if (ctr_++ % kCtrl == 0) { const float fc = 30.0f * std::exp2(7.5f * ease(t)); svfL_.set(fc, 0.9f); svfR_.set(fc, 0.9f); }
            float sl, sr; shift_.process(xl, xr, std::exp2(7.0f * ease(t) / 12.0f), sl, sr);
            float lp, hp, lp2, hp2; svfL_.run(sl, lp, hp); svfR_.run(sr, lp2, hp2);
            // make up the energy the high-pass removes, so the riser builds instead of fading
            const float lift = 1.0f + 3.0f * ease(t);
            wl = hp * lift; wr = hp2 * lift;
            busIn_ = 0.5f * (hp + hp2) * lift;
            sendV = 0.4f + 1.4f * ease(t);
            break;
        }
        default: wl = xl; wr = xr; break;
        }
        if (fx != fDelayRise) { delayPitch_ = 1.0f; delayFb_ = 0.45f; }
    }

    void delayBus(float send, float& outL, float& outR)
    {
        const int n = (int)delayL_.size();
        const int ds = mpc::clamp((int)(0.75 * 60.0 / bpm_ * kSR), 1, n - 1);   // dotted 8th
        int rp = dW_ - ds; if (rp < 0) rp += n;
        float dl = delayL_[(size_t)rp], dr = delayR_[(size_t)rp];
        // pitch and feedback glide (no jumps when an effect starts or stops; tails keep their colour)
        delayPitchCur_ += 0.0004f * (delayPitch_ - delayPitchCur_);
        delayFbCur_ += 0.0004f * (delayFb_ - delayFbCur_);
        shift2_.process(dl, dr, delayPitchCur_, dl, dr);
        // damping in the loop keeps climbing echoes from turning harsh
        dampL_ = flushDenormal(dampL_ + 0.45f * (dl - dampL_)); dampR_ = flushDenormal(dampR_ + 0.45f * (dr - dampR_));
        dl = dampL_; dr = dampR_;
        const float fb = delayFbCur_;
        delayL_[(size_t)dW_] = flushDenormal(busIn_ * send + dr * fb);
        delayR_[(size_t)dW_] = flushDenormal(dl * fb);
        if (++dW_ >= n) dW_ = 0;
        outL = dl; outR = dr;
    }

    void reverbBus(float send, float& outL, float& outR)
    {
        if (send <= 0.0f && verbTail_ <= 0) { outL = outR = 0.0f; return; }
        const float in = busIn_ * send * 0.02f;
        float vl = 0.0f, vr = 0.0f;
        for (int c = 0; c < 4; ++c) { vl += combL_[c].run(in, 0.86f, 0.3f); vr += combR_[c].run(in, 0.86f, 0.3f); }
        for (int a = 0; a < 2; ++a) { vl = apL_[a].run(vl); vr = apR_[a].run(vr); }
        outL = vl * 1.6f; outR = vr * 1.6f;
        verbTail_ = send > 0.0f ? (int)(kSR * 6) : verbTail_ - 1;
    }

    static constexpr char kUid[5] = "EqWb";

    Capture cap_;
    PitchShifter shift_, shift2_;
    Svf svfL_, svfR_;
    std::vector<float> delayL_, delayR_;
    int dW_ = 0, verbTail_ = 0, ctr_ = 0;
    Comb combL_[4], combR_[4];
    Allpass apL_[2], apR_[2];

    int running_ = fOff, pending_ = -1, lastEffectParam_ = 0;
    double pendingAt_ = -1.0, startBeat_ = 0.0, startSample_ = 0.0, sampleCount_ = 0.0, readPos_ = 0.0, rate_ = 1.0;
    double clock_ = 0.0, bpm_ = 120.0, lenBeats_ = 4.0, elapsedBeats_ = 0.0, panPhase_ = 0.0;
    long lastSlice_ = -1;
    bool loop_ = false;
    float fade_ = 0.0f, fadeStep_ = 0.002f, mix_ = 1.0f, out_ = 1.0f, smooth_ = 0.01f;
    float crushHoldL_ = 0, crushHoldR_ = 0, crushCnt_ = 0;
    float delayFb_ = 0.45f, delayPitch_ = 1.0f, delayFbCur_ = 0.45f, delayPitchCur_ = 1.0f, dampL_ = 0.0f, dampR_ = 0.0f;
    float busIn_ = 0.0f;     // what the effect sends to the reverb / delay buses (mono)
};

MPC_PLUGIN_ENTRY(SugarRush)

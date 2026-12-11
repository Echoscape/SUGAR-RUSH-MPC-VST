// render: drives an MPC SDK plugin (compiled in) over a generated 120 bpm loop with a parameter script.
//   render out.wav seconds "t:param=value" ...   (t in beats; value in plain units)
#include "mpc_plugin.h"
#undef MPC_PLUGIN_ENTRY
#define MPC_PLUGIN_ENTRY(C) using PluginClass = C;
#include PLUGIN_CPP
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <string>
#include <cmath>

static VstTimeInfo ti;
static VstIntPtr cb(AEffect*, VstInt32 op, VstInt32, VstIntPtr, void*, float) { if (op == audioMasterVersion) return 2400; if (op == audioMasterGetTime) return (VstIntPtr)&ti; return 0; }

struct Ev { double beat; int p; float v; };

static void writeWav(const char* path, const std::vector<float>& L, const std::vector<float>& R, int sr)
{
    FILE* f = fopen(path, "wb"); int n = (int)L.size(); int data = n * 4;
    auto w32 = [&](uint32_t v) { fwrite(&v, 4, 1, f); }; auto w16 = [&](uint16_t v) { fwrite(&v, 2, 1, f); };
    fwrite("RIFF", 1, 4, f); w32(36 + data); fwrite("WAVEfmt ", 1, 8, f); w32(16); w16(1); w16(2); w32(sr); w32(sr * 4); w16(4); w16(16);
    fwrite("data", 1, 4, f); w32(data);
    for (int i = 0; i < n; ++i) { int16_t a = (int16_t)std::lrint(std::max(-1.f, std::min(1.f, L[i])) * 32767), b = (int16_t)std::lrint(std::max(-1.f, std::min(1.f, R[i])) * 32767); fwrite(&a, 2, 1, f); fwrite(&b, 2, 1, f); }
    fclose(f);
}

int main(int argc, char** argv)
{
    const int sr = 44100; const double bpm = 120.0; const double spb = 60.0 / bpm * sr;
    double secs = atof(argv[2]); int N = (int)(secs * sr);
    std::vector<Ev> evs;
    for (int a = 3; a < argc; ++a) { double b; int p; float v; if (sscanf(argv[a], "%lf:%d=%f", &b, &p, &v) == 3) evs.push_back({ b, p, v }); }
    // ---- source music
    std::vector<float> sL(N), sR(N);
    const float chords[4][4] = { { 57, 60, 64, 67 }, { 53, 57, 60, 64 }, { 55, 59, 62, 66 }, { 52, 55, 59, 62 } };   // Am7 Fmaj7 G(add) Em7
    uint32_t rs = 1;
    double ph[8] = {}; double bph = 0, kph = 0;
    for (int i = 0; i < N; ++i)
    {
        double beat = i / spb; int bar = (int)(beat / 4) % 4; double bb = beat - std::floor(beat); double eighth = beat * 2 - std::floor(beat * 2);
        float l = 0, r = 0;
        // pad (detuned saws, soft)
        for (int k = 0; k < 4; ++k) { double hz = 440.0 * std::pow(2.0, (chords[bar][k] - 69) / 12.0); for (int d = 0; d < 2; ++d) { double& p = ph[k * 2 + d]; p += hz * (d ? 1.004 : 0.996) / sr; p -= std::floor(p); float s = (float)(2 * p - 1) * 0.035f; (d ? r : l) += s; } }
        // bass (sine, root, 8ths)
        { double hz = 440.0 * std::pow(2.0, (chords[bar][0] - 24 - 69) / 12.0); bph += hz / sr; float env = (float)std::exp(-eighth * 3.0); float s = (float)std::sin(2 * M_PI * bph) * 0.25f * env; l += s; r += s; }
        // kick
        { float t = (float)(bb * spb / sr); kph += (45.0 + 120.0 * std::exp(-t * 30.0)) / sr; float s = (float)std::sin(2 * M_PI * kph) * std::exp(-t * 7.0f) * 0.6f; l += s; r += s; }
        // snare on 2 and 4
        { int b = (int)beat % 4; if (b == 1 || b == 3) { float t = (float)(bb * spb / sr); rs ^= rs << 13; rs ^= rs >> 17; rs ^= rs << 5; float nz = ((rs >> 8) / 8388608.0f - 1.0f); float s = nz * std::exp(-t * 18.0f) * 0.25f; l += s; r += s; } }
        // hats
        { float t = (float)(eighth * spb / 2 / sr); rs ^= rs << 13; rs ^= rs >> 17; rs ^= rs << 5; float nz = ((rs >> 8) / 8388608.0f - 1.0f); static float hp = 0; float hpo = nz - hp; hp = nz; float s = hpo * std::exp(-t * 60.0f) * 0.08f; l += s * 0.8f; r += s; }
        { static float g = getenv("SRCGAIN") ? atof(getenv("SRCGAIN")) : 1.0f; sL[i] = l * g; sR[i] = r * g; }
    }
    // ---- plugin
    PluginClass* p = new PluginClass();
    AEffect* e = mpc::detail::createEffect(p, cb);
    p->internalSetSampleRate(sr); p->internalSetBlockSize(256); p->internalResume();
    std::vector<float> oL(N), oR(N);
    size_t ei = 0; int blk = 128; float peak = 0; double sumsq = 0; int nan = 0;
    for (int pos = 0; pos < N; pos += blk)
    {
        int n = std::min(blk, N - pos);
        double beat = pos / spb;
        while (ei < evs.size() && evs[ei].beat <= beat) { p->set(evs[ei].p, evs[ei].v); ++ei; }
        memset(&ti, 0, sizeof ti); ti.sampleRate = sr; ti.tempo = bpm; ti.ppqPos = beat; ti.samplePos = pos; ti.timeSigNumerator = 4; ti.timeSigDenominator = 4;
        ti.flags = kVstTempoValid | kVstPpqPosValid | kVstTransportPlaying | kVstTimeSigValid;
        float bl[512], br[512]; memcpy(bl, &sL[pos], n * 4); memcpy(br, &sR[pos], n * 4);
        float* io[2] = { bl, br };
        p->internalProcess(io, io, n);
        for (int i = 0; i < n; ++i) { oL[pos + i] = bl[i]; oR[pos + i] = br[i]; if (!std::isfinite(bl[i])) ++nan; peak = std::max(peak, std::fabs(bl[i])); sumsq += bl[i] * bl[i]; }
    }
    writeWav(argv[1], oL, oR, sr);
    // per-bar RMS difference vs dry, to see when the effect acts
    printf("peak %.2f dBFS nan %d\n", 20 * std::log10(peak + 1e-9), nan);
    int bars = (int)(N / (spb * 4));
    for (int b = 0; b < bars; ++b) { double d = 0, s = 0; int a = (int)(b * spb * 4), z = (int)((b + 1) * spb * 4); for (int i = a; i < z && i < N; ++i) { d += (oL[i] - sL[i]) * (oL[i] - sL[i]); s += oL[i] * oL[i]; } printf("bar %2d out %6.1f dB  diff %6.1f dB\n", b + 1, 10 * std::log10(s / (z - a) + 1e-12), 10 * std::log10(d / (z - a) + 1e-12)); }
    if (getenv("DRY")) writeWav(getenv("DRY"), sL, sR, sr);
    delete p; free(e);
    return 0;
}

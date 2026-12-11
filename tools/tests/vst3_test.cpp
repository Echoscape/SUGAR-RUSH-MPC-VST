// Native smoke test for the VST3 port: drives the plugin through the VST3 C API the way a host does.
//   g++ -std=c++17 -O1 -I<sdk>/framework -I<repo>/src -I<repo>/ports/vst3 -I<vst3_c_api> -DVST3_CPP='"../ports/vst3/x_vst3.cpp"' vst3_test.cpp
// (the port is included into this file, so GetPluginFactory is called directly)
#include VST3_CPP

#include <cmath>
#include <cstdio>

static int fails = 0;
#define CHECK(c, ...) do { if (!(c)) { ++fails; std::printf("FAIL  "); std::printf(__VA_ARGS__); std::printf("\n"); } else { std::printf("PASS  "); std::printf(__VA_ARGS__); std::printf("\n"); } } while (0)

// ---- host side objects
struct MemStream { Steinberg_IBStream is; std::vector<uint8_t> data; size_t pos = 0; };
static Steinberg_tresult m_qi(void*, const Steinberg_TUID, void** o) { *o = nullptr; return Steinberg_kNoInterface; }
static uint32_t m_ar(void*) { return 1; }
static Steinberg_tresult m_read(void* t, void* b, int32_t n, int32_t* r)
{ auto* m = (MemStream*)t; int32_t k = (int32_t)std::min<size_t>((size_t)n, m->data.size() - m->pos); std::memcpy(b, m->data.data() + m->pos, (size_t)k); m->pos += (size_t)k; if (r) *r = k; return 0; }
static Steinberg_tresult m_write(void* t, void* b, int32_t n, int32_t* w)
{ auto* m = (MemStream*)t; m->data.insert(m->data.end(), (uint8_t*)b, (uint8_t*)b + n); if (w) *w = n; return 0; }
static Steinberg_tresult m_seek(void*, int64_t, int32_t, int64_t*) { return 0; }
static Steinberg_tresult m_tell(void*, int64_t*) { return 0; }
static Steinberg_IBStreamVtbl gMemVtbl = { m_qi, m_ar, m_ar, m_read, m_write, m_seek, m_tell };

struct Queue { Steinberg_Vst_IParamValueQueue q; uint32_t id; int off; double v; };
struct Changes { Steinberg_Vst_IParameterChanges c; std::vector<Queue*> qs; };
static Steinberg_tresult q_qi(void*, const Steinberg_TUID, void** o) { *o = nullptr; return Steinberg_kNoInterface; }
static uint32_t q_id(void* t) { return ((Queue*)t)->id; }
static int32_t q_count(void*) { return 1; }
static Steinberg_tresult q_point(void* t, int32_t, int32_t* off, double* v) { *off = ((Queue*)t)->off; *v = ((Queue*)t)->v; return 0; }
static Steinberg_tresult q_add(void*, int32_t, double, int32_t*) { return 1; }
static Steinberg_Vst_IParamValueQueueVtbl gQVtbl = { q_qi, m_ar, m_ar, q_id, q_count, q_point, q_add };
static int32_t c_cnt(void* t) { return (int32_t)((Changes*)t)->qs.size(); }
static Steinberg_Vst_IParamValueQueue* c_get(void* t, int32_t i) { return &((Changes*)t)->qs[(size_t)i]->q; }
static Steinberg_Vst_IParamValueQueue* c_addq(void*, const uint32_t*, int32_t*) { return nullptr; }
static Steinberg_Vst_IParameterChangesVtbl gCVtbl = { q_qi, m_ar, m_ar, c_cnt, c_get, c_addq };

int main()
{
    using namespace mpc_vst3;
    Steinberg_IPluginFactory3* f = reinterpret_cast<Steinberg_IPluginFactory3*>(GetPluginFactory());
    CHECK(f && f->lpVtbl->countClasses(f) == 1, "factory has one class");
    Steinberg_PClassInfo2 ci {};
    CHECK(f->lpVtbl->getClassInfo2(f, 0, &ci) == 0 && !std::strcmp(ci.category, "Audio Module Class"), "class info: %s / %s / %s", ci.name, ci.subCategories, ci.vendor);
    Steinberg_PClassInfoW cw {};
    CHECK(f->lpVtbl->getClassInfoUnicode(f, 0, &cw) == 0 && cw.name[0] == (char16_t)ci.name[0], "unicode class info");
    Steinberg_PFactoryInfo fi {};
    f->lpVtbl->getFactoryInfo(f, &fi);
    CHECK(std::strstr(fi.vendor, "ECHOSCAPE") != nullptr, "factory vendor %s", fi.vendor);

    Steinberg_Vst_IComponent* comp = nullptr;
    CHECK(f->lpVtbl->createInstance(f, ci.cid, Steinberg_Vst_IComponent_iid, (void**)&comp) == 0 && comp, "createInstance(IComponent)");
    Steinberg_TUID bad = {};
    Steinberg_Vst_IComponent* none = nullptr;
    CHECK(f->lpVtbl->createInstance(f, bad, Steinberg_Vst_IComponent_iid, (void**)&none) != 0 && !none, "unknown class id is refused");
    Steinberg_Vst_IAudioProcessor* proc = nullptr;
    Steinberg_Vst_IEditController* ctrl = nullptr;
    CHECK(comp->lpVtbl->queryInterface(comp, Steinberg_Vst_IAudioProcessor_iid, (void**)&proc) == 0 && proc, "queryInterface(IAudioProcessor)");
    CHECK(comp->lpVtbl->queryInterface(comp, Steinberg_Vst_IEditController_iid, (void**)&ctrl) == 0 && ctrl, "queryInterface(IEditController)");
    CHECK(comp->lpVtbl->initialize(comp, nullptr) == 0, "initialize");

    CHECK(comp->lpVtbl->getBusCount(comp, 0, 0) == 1 && comp->lpVtbl->getBusCount(comp, 0, 1) == 1, "one audio in, one audio out");
    Steinberg_Vst_BusInfo bi {};
    comp->lpVtbl->getBusInfo(comp, 0, 1, 0, &bi);
    CHECK(bi.channelCount == 2, "output bus is stereo");
    Steinberg_Vst_SpeakerArrangement st = Steinberg_Vst_SpeakerArr_kStereo, mono = 1;
    CHECK(proc->lpVtbl->setBusArrangements(proc, &st, 1, &st, 1) == 0, "stereo arrangement accepted");
    CHECK(proc->lpVtbl->setBusArrangements(proc, &mono, 1, &st, 1) != 0, "mono input refused");
    CHECK(proc->lpVtbl->canProcessSampleSize(proc, 1) != 0, "64-bit refused");

    // parameters
    const int n = ctrl->lpVtbl->getParameterCount(ctrl);
    CHECK(n > 5, "parameter count %d", n);
    for (int i = 0; i < n; ++i)
    {
        Steinberg_Vst_ParameterInfo pi {};
        CHECK(ctrl->lpVtbl->getParameterInfo(ctrl, i, &pi) == 0, "param %d \"%s\" id=%u steps=%d", i, to8(pi.title).c_str(), pi.id, pi.stepCount);
        char16_t s[128];
        ctrl->lpVtbl->getParamStringByValue(ctrl, pi.id, pi.defaultNormalizedValue, s);
        double back = -1;
        bool ok = ctrl->lpVtbl->getParamValueByString(ctrl, pi.id, s, &back) == 0;
        std::printf("        default shows \"%s\" -> %s %.3f (default %.3f)\n", to8(s).c_str(), ok ? "back" : "no-parse", back, pi.defaultNormalizedValue);
    }

    // processing
    Steinberg_Vst_ProcessSetup su { 0, 0, 512, 44100.0 };
    CHECK(proc->lpVtbl->setupProcessing(proc, &su) == 0, "setupProcessing");
    CHECK(comp->lpVtbl->setActive(comp, 1) == 0 && proc->lpVtbl->setProcessing(proc, 1) == 0, "activate");

    const int N = 512;
    std::vector<float> inL(N), inR(N), outL(N), outR(N);
    for (int i = 0; i < N; ++i) { inL[i] = 0.3f * std::sin(i * 0.05f); inR[i] = 0.3f * std::sin(i * 0.07f); }
    float* inp[2] = { inL.data(), inR.data() };
    float* outp[2] = { outL.data(), outR.data() };
    Steinberg_Vst_AudioBusBuffers ib {}, ob {};
    ib.numChannels = 2; ib.Steinberg_Vst_AudioBusBuffers_channelBuffers32 = inp;
    ob.numChannels = 2; ob.Steinberg_Vst_AudioBusBuffers_channelBuffers32 = outp;
    Steinberg_Vst_ProcessContext ctx {};
    ctx.state = Steinberg_Vst_ProcessContext_StatesAndFlags_kPlaying | Steinberg_Vst_ProcessContext_StatesAndFlags_kTempoValid |
                Steinberg_Vst_ProcessContext_StatesAndFlags_kProjectTimeMusicValid;
    ctx.tempo = 120.0; ctx.sampleRate = 44100.0;
    Steinberg_Vst_ProcessData pd {};
    pd.numSamples = N; pd.numInputs = 1; pd.numOutputs = 1; pd.inputs = &ib; pd.outputs = &ob; pd.processContext = &ctx;
    pd.symbolicSampleSize = 0;

    auto maxDiff = [&]() { double m = 0; for (int i = 0; i < N; ++i) { m = std::max(m, (double)std::fabs(outL[i] - inL[i])); m = std::max(m, (double)std::fabs(outR[i] - inR[i])); } return m; };
    auto finite = [&]() { for (int i = 0; i < N; ++i) if (!std::isfinite(outL[i]) || !std::isfinite(outR[i])) return false; return true; };

    // block 1: no parameter changes (default). Report the difference and check the output is sane.
    CHECK(proc->lpVtbl->process(proc, &pd) == 0 && finite(), "process block, finite");
    std::printf("        default-state difference from the dry input: %.4f\n", maxDiff());

    // block 2: automate parameter 4 (Mix for Lift Off / Mix for Sugar Rush is 5): set a mid value at sample 100
    Queue q { { &gQVtbl }, 0, 100, 0.0 };
    Changes ch { { &gCVtbl }, { &q } };
    pd.inputParameterChanges = &ch.c;
    q.id = 0; q.v = 0.25;      // Output level (param 0)
    float before = 0;
    { Steinberg_Vst_ParameterInfo pi; ctrl->lpVtbl->getParameterInfo(ctrl, 0, &pi); before = (float)ctrl->lpVtbl->getParamNormalized(ctrl, 0); }
    CHECK(proc->lpVtbl->process(proc, &pd) == 0 && finite(), "process with a parameter change at sample 100");
    double after = ctrl->lpVtbl->getParamNormalized(ctrl, 0);
    CHECK(std::fabs(after - 0.25) < 1e-3 && std::fabs(after - before) > 1e-3, "automation reached the controller (%.3f -> %.3f)", before, after);
    pd.inputParameterChanges = nullptr;

    // preset change through the controller
    if (hasPresets())
    {
        double a0 = ctrl->lpVtbl->getParamNormalized(ctrl, 1);
        ctrl->lpVtbl->setParamNormalized(ctrl, kPresetParamId, 3.0 / (fromCtrl(ctrl)->p->numPrograms() - 1));
        double a1 = ctrl->lpVtbl->getParamNormalized(ctrl, 1);
        char16_t nm[128];
        ctrl->lpVtbl->getParamStringByValue(ctrl, kPresetParamId, ctrl->lpVtbl->getParamNormalized(ctrl, kPresetParamId), nm);
        CHECK(fromCtrl(ctrl)->program.load() == 3, "preset 3 selected: \"%s\"", to8(nm).c_str());
        std::printf("        param 1 %.3f -> %.3f after the preset\n", a0, a1);
    }

    // state round trip
    MemStream ms; ms.is.lpVtbl = &gMemVtbl;
    CHECK(comp->lpVtbl->getState(comp, &ms.is) == 0 && ms.data.size() > 12, "getState (%zu bytes)", ms.data.size());
    const double keep = ctrl->lpVtbl->getParamNormalized(ctrl, 2);
    ctrl->lpVtbl->setParamNormalized(ctrl, 2, keep > 0.5 ? 0.0 : 1.0);
    CHECK(std::fabs(ctrl->lpVtbl->getParamNormalized(ctrl, 2) - keep) > 1e-6, "param 2 changed");
    ms.pos = 0;
    CHECK(comp->lpVtbl->setState(comp, &ms.is) == 0, "setState");
    CHECK(std::fabs(ctrl->lpVtbl->getParamNormalized(ctrl, 2) - keep) < 1e-6, "state round trip restores param 2 (%.3f)", keep);
    MemStream junk; junk.is.lpVtbl = &gMemVtbl; junk.data = { 1, 2, 3 };
    CHECK(comp->lpVtbl->setState(comp, &junk.is) != 0, "garbage state refused");

    // a 4096-frame block (bigger than the setup maximum is chunked, not overrun)
    std::vector<float> bL(4096, 0.1f), bR(4096, 0.1f), oL(4096), oR(4096);
    float* bi2[2] = { bL.data(), bR.data() }; float* bo2[2] = { oL.data(), oR.data() };
    ib.Steinberg_Vst_AudioBusBuffers_channelBuffers32 = bi2; ob.Steinberg_Vst_AudioBusBuffers_channelBuffers32 = bo2;
    pd.numSamples = 4096;
    CHECK(proc->lpVtbl->process(proc, &pd) == 0, "oversized block handled");
    bool fin = true; for (int i = 0; i < 4096; ++i) fin = fin && std::isfinite(oL[i]) && std::isfinite(oR[i]);
    CHECK(fin, "oversized block output finite");

    proc->lpVtbl->setProcessing(proc, 0);
    comp->lpVtbl->setActive(comp, 0);
    comp->lpVtbl->terminate(comp);
    ctrl->lpVtbl->release(ctrl);
    proc->lpVtbl->release(proc);
    uint32_t last = comp->lpVtbl->release(comp);
    CHECK(last == 0, "all references released (object freed)");
    std::printf("\n%s (%d failure%s)\n", fails ? "FAILED" : "ALL PASSED", fails, fails == 1 ? "" : "s");
    return fails ? 1 : 0;
}

// clap_test: a minimal, plugin-agnostic CLAP host.   clap_test "Plugin.clap"
#include <clap/clap.h>
#include <dlfcn.h>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>

static int fails = 0;
#define CHECK(c, ...) do { if (c) { std::printf("PASS  "); } else { std::printf("FAIL  "); ++fails; } std::printf(__VA_ARGS__); std::printf("\n"); } while (0)

static int rescans = 0;
static void h_rescan(const clap_host_t*, clap_param_rescan_flags) { ++rescans; }
static void h_clear(const clap_host_t*, clap_id, clap_param_clear_flags) {}
static void h_req_flush(const clap_host_t*) {}
static const clap_host_params_t hostParams = { h_rescan, h_clear, h_req_flush };
static const void* h_ext(const clap_host_t*, const char* id) { return !std::strcmp(id, CLAP_EXT_PARAMS) ? &hostParams : nullptr; }
static void h_noop(const clap_host_t*) {}
static clap_host_t host = { CLAP_VERSION_INIT, nullptr, "clap_test", "ECHOSCAPE", "", "1.0", h_ext, h_noop, h_noop, h_noop };

// event lists
struct InEvents { std::vector<std::vector<uint8_t>> evs; clap_input_events_t list; };
static uint32_t in_size(const clap_input_events_t* l) { return (uint32_t)static_cast<InEvents*>(l->ctx)->evs.size(); }
static const clap_event_header_t* in_get(const clap_input_events_t* l, uint32_t i)
{ return reinterpret_cast<const clap_event_header_t*>(static_cast<InEvents*>(l->ctx)->evs[i].data()); }
struct OutEvents { int count = 0; std::vector<std::pair<clap_id, double>> values; clap_output_events_t list; };
static bool out_push(const clap_output_events_t* l, const clap_event_header_t* h)
{
    auto* o = static_cast<OutEvents*>(l->ctx);
    ++o->count;
    if (h->type == CLAP_EVENT_PARAM_VALUE) { auto* v = reinterpret_cast<const clap_event_param_value_t*>(h); o->values.push_back({ v->param_id, v->value }); }
    return true;
}
static void addParam(InEvents& in, clap_id id, double v, uint32_t time = 0)
{
    clap_event_param_value_t e {};
    e.header.size = sizeof e; e.header.time = time; e.header.space_id = CLAP_CORE_EVENT_SPACE_ID; e.header.type = CLAP_EVENT_PARAM_VALUE;
    e.param_id = id; e.note_id = -1; e.port_index = -1; e.channel = -1; e.key = -1; e.value = v;
    std::vector<uint8_t> b(sizeof e); std::memcpy(b.data(), &e, sizeof e); in.evs.push_back(b);
}

struct Buf { std::vector<uint8_t> d; size_t rd = 0; };
static int64_t os_write(const clap_ostream_t* s, const void* b, uint64_t n) { auto* B = static_cast<Buf*>(s->ctx); B->d.insert(B->d.end(), (const uint8_t*)b, (const uint8_t*)b + n); return (int64_t)n; }
static int64_t is_read(const clap_istream_t* s, void* b, uint64_t n)
{ auto* B = static_cast<Buf*>(s->ctx); size_t k = std::min<size_t>(n, B->d.size() - B->rd); std::memcpy(b, B->d.data() + B->rd, k); B->rd += k; return (int64_t)k; }

// preset-discovery indexer / receiver
static int locations = 0, presets = 0;
static std::vector<std::string> presetNames;
static bool ix_ft(const clap_preset_discovery_indexer_t*, const clap_preset_discovery_filetype_t*) { return true; }
static bool ix_loc(const clap_preset_discovery_indexer_t*, const clap_preset_discovery_location_t* l) { ++locations; return l->kind == CLAP_PRESET_DISCOVERY_LOCATION_PLUGIN && l->location == nullptr; }
static bool ix_sp(const clap_preset_discovery_indexer_t*, const clap_preset_discovery_soundpack_t*) { return true; }
static const void* ix_ext(const clap_preset_discovery_indexer_t*, const char*) { return nullptr; }
static void r_err(const clap_preset_discovery_metadata_receiver_t*, int32_t, const char*) {}
static bool r_begin(const clap_preset_discovery_metadata_receiver_t*, const char* name, const char*) { ++presets; presetNames.push_back(name); return true; }
static void r_pid(const clap_preset_discovery_metadata_receiver_t*, const clap_universal_plugin_id_t*) {}
static void r_str(const clap_preset_discovery_metadata_receiver_t*, const char*) {}
static void r_flags(const clap_preset_discovery_metadata_receiver_t*, uint32_t) {}
static void r_ts(const clap_preset_discovery_metadata_receiver_t*, clap_timestamp, clap_timestamp) {}
static void r_kv(const clap_preset_discovery_metadata_receiver_t*, const char*, const char*) {}

struct Run
{
    const clap_plugin_t* p; const clap_plugin_params_t* params;
    double sr; int64_t pos = 0;
    std::vector<float> L, R;
    // render n frames of input (in) with transport at 120 BPM playing
    void render(const std::vector<float>& inL, InEvents* ev = nullptr, OutEvents* outEv = nullptr)
    {
        const uint32_t B = 256;
        L.assign(inL.size(), 0); R.assign(inL.size(), 0);
        std::vector<float> iL(B), iR(B), oL(B), oR(B);
        InEvents empty; empty.list = { &empty, in_size, in_get };
        OutEvents dropOut; dropOut.list = { &dropOut, out_push };
        for (size_t i = 0; i < inL.size(); i += B)
        {
            uint32_t n = (uint32_t)std::min<size_t>(B, inL.size() - i);
            std::memcpy(iL.data(), &inL[i], n * 4); std::memcpy(iR.data(), &inL[i], n * 4);
            float* ip[2] = { iL.data(), iR.data() }; float* op[2] = { oL.data(), oR.data() };
            clap_audio_buffer_t ib {}; ib.data32 = ip; ib.channel_count = 2;
            clap_audio_buffer_t ob {}; ob.data32 = op; ob.channel_count = 2;
            clap_event_transport_t t {};
            t.header.size = sizeof t; t.header.type = CLAP_EVENT_TRANSPORT; t.header.space_id = CLAP_CORE_EVENT_SPACE_ID;
            t.flags = CLAP_TRANSPORT_HAS_TEMPO | CLAP_TRANSPORT_HAS_BEATS_TIMELINE | CLAP_TRANSPORT_IS_PLAYING | CLAP_TRANSPORT_HAS_TIME_SIGNATURE;
            t.tempo = 120.0; t.song_pos_beats = (clap_beattime)std::llround(pos / sr * 2.0 * CLAP_BEATTIME_FACTOR); t.tsig_num = 4; t.tsig_denom = 4;
            clap_process_t pr {};
            pr.steady_time = pos; pr.frames_count = n; pr.transport = &t;
            pr.audio_inputs = &ib; pr.audio_inputs_count = 1; pr.audio_outputs = &ob; pr.audio_outputs_count = 1;
            pr.in_events = (ev && i == 0) ? &ev->list : &empty.list;
            pr.out_events = outEv ? &outEv->list : &dropOut.list;
            p->process(p, &pr);
            std::memcpy(&L[i], oL.data(), n * 4); std::memcpy(&R[i], oR.data(), n * 4);
            pos += n;
        }
    }
};


int main(int argc, char** argv)
{
    void* h = dlopen(argv[1], RTLD_NOW | RTLD_LOCAL);
    CHECK(h, "dlopen");
    auto* entry = (const clap_plugin_entry_t*)dlsym(h, "clap_entry");
    CHECK(entry && entry->init(argv[1]), "clap_entry found and init");
    auto* fac = (const clap_plugin_factory_t*)entry->get_factory(CLAP_PLUGIN_FACTORY_ID);
    CHECK(fac && fac->get_plugin_count(fac) == 1, "one plugin in the factory");
    const clap_plugin_descriptor_t* d = fac->get_plugin_descriptor(fac, 0);
    CHECK(d && d->id && d->name, "descriptor: %s (%s) v%s by %s", d->name, d->id, d->version, d->vendor);
    const clap_plugin_t* p = fac->create_plugin(fac, &host, d->id);
    CHECK(p && p->init(p), "create + init");
    auto* params = (const clap_plugin_params_t*)p->get_extension(p, CLAP_EXT_PARAMS);
    auto* state = (const clap_plugin_state_t*)p->get_extension(p, CLAP_EXT_STATE);
    auto* ports = (const clap_plugin_audio_ports_t*)p->get_extension(p, CLAP_EXT_AUDIO_PORTS);
    CHECK(params && state && ports, "params, state, audio-ports extensions");
    CHECK(ports->count(p, true) == 1 && ports->count(p, false) == 1, "stereo in + out");

    const uint32_t n = params->count(p);
    CHECK(n > 5, "%u parameters", n);
    bool allInfo = true, textOk = true;
    for (uint32_t i = 0; i < n; ++i)
    {
        clap_param_info_t pi {};
        if (!params->get_info(p, i, &pi)) { allInfo = false; continue; }
        char t[64];
        bool ok = params->value_to_text(p, pi.id, pi.default_value, t, sizeof t);
        double back = 0;
        bool parsed = ok && params->text_to_value(p, pi.id, t, &back);
        bool bool_like = (pi.flags & CLAP_PARAM_IS_STEPPED) && pi.max_value == 1 && (!std::strcmp(t, "Off") || !std::strcmp(t, "On"));
        if (!ok) textOk = false;
        std::printf("INFO    %2u %-12s id=%-6u [%g..%g] def %g -> \"%s\"%s\n", i, pi.name, pi.id, pi.min_value, pi.max_value, pi.default_value, t,
                    parsed || bool_like ? "" : "   (text does not parse back)");
    }
    CHECK(allInfo && textOk, "every parameter has info and text");

    const double sr = 44100;
    CHECK(p->activate(p, sr, 32, 512) && p->start_processing(p), "activate + start");
    Run run { p, params, sr };
    std::vector<float> in(44100 / 2);
    for (size_t i = 0; i < in.size(); ++i) in[i] = 0.3f * std::sin(i * 0.05f);
    run.render(in);
    bool fin = true; for (float v : run.L) fin = fin && std::isfinite(v);
    CHECK(fin, "default render is finite");

    // automate every parameter to its max through one event each: nothing may blow up
    for (uint32_t i = 0; i < n; ++i)
    {
        clap_param_info_t pi {}; params->get_info(p, i, &pi);
        InEvents ev; ev.list = { &ev, in_size, in_get };
        addParam(ev, pi.id, pi.max_value, 40);
        run.render(in, &ev);
        bool f2 = true; double pk = 0; for (float v : run.L) { f2 = f2 && std::isfinite(v); pk = std::max(pk, (double)std::fabs(v)); }
        double got = 0; params->get_value(p, pi.id, &got);
        if (!f2 || pk > 8.0 || std::fabs(got - pi.max_value) > 1e-3) CHECK(false, "%s at max: finite=%d peak=%.2f value=%g", pi.name, (int)f2, pk, got);
        InEvents ev2; ev2.list = { &ev2, in_size, in_get };
        addParam(ev2, pi.id, pi.default_value, 0);
        run.render(in, &ev2);
    }
    CHECK(true, "every parameter driven to its maximum and back, output finite and bounded");

    // state round trip
    clap_param_info_t p2 {}; params->get_info(p, 2, &p2);
    double v2 = 0; params->get_value(p, p2.id, &v2);
    Buf buf; clap_ostream_t os { &buf, os_write };
    CHECK(state->save(p, &os) && buf.d.size() > 12, "state saved (%zu bytes)", buf.d.size());
    { InEvents ev; ev.list = { &ev, in_size, in_get }; addParam(ev, p2.id, p2.max_value > v2 + 0.5 ? p2.max_value : p2.min_value); run.render(std::vector<float>(64, 0.f), &ev); }
    double moved = 0; params->get_value(p, p2.id, &moved);
    clap_istream_t is { &buf, is_read };
    CHECK(state->load(p, &is), "state loaded");
    double restored = 0; params->get_value(p, p2.id, &restored);
    CHECK(moved != v2 && std::fabs(restored - v2) < 1e-6, "state round trip restores '%s' (%g -> %g -> %g)", p2.name, v2, moved, restored);
    Buf junk; junk.d = { 1, 2, 3 }; clap_istream_t js { &junk, is_read };
    CHECK(!state->load(p, &js), "garbage state refused");

    // presets
    const bool hasPresetParam = [&] { for (uint32_t i = 0; i < n; ++i) { clap_param_info_t pi {}; params->get_info(p, i, &pi); if (pi.id == 100000) return true; } return false; }();
    auto* pdf = (const clap_preset_discovery_factory_t*)entry->get_factory(CLAP_PRESET_DISCOVERY_FACTORY_ID);
    CHECK(hasPresetParam == (pdf != nullptr), "preset selector %s", hasPresetParam ? "present with a discovery factory" : "absent");
    if (pdf)
    {
        clap_preset_discovery_indexer_t ix { CLAP_VERSION_INIT, "t", "t", "", "1", nullptr, ix_ft, ix_loc, ix_sp, ix_ext };
        auto* prov = pdf->create(pdf, &ix, pdf->get_descriptor(pdf, 0)->id);
        CHECK(prov && prov->init(prov) && locations == 1, "preset provider declares one location");
        clap_preset_discovery_metadata_receiver_t rc { nullptr, r_err, r_begin, r_pid, r_str, r_flags, r_str, r_str, r_ts, r_str, r_kv };
        prov->get_metadata(prov, CLAP_PRESET_DISCOVERY_LOCATION_PLUGIN, nullptr, &rc);
        CHECK(presets > 5, "%d presets discovered (first: %s, last: %s)", presets, presetNames.front().c_str(), presetNames.back().c_str());
        auto* pl = (const clap_plugin_preset_load_t*)p->get_extension(p, CLAP_EXT_PRESET_LOAD);
        int before = rescans;
        char key[16]; std::snprintf(key, sizeof key, "%d", presets - 1);
        CHECK(pl && pl->from_location(p, CLAP_PRESET_DISCOVERY_LOCATION_PLUGIN, nullptr, key) && rescans > before, "preset-load('%s' = %s) and host rescan", key, presetNames.back().c_str());
        double pv = 0; params->get_value(p, 100000, &pv);
        CHECK((int)pv == presets - 1, "preset selector reports %d", (int)pv);
        // choose a preset through a parameter event: the plugin must report its new values back to the host
        InEvents ev; ev.list = { &ev, in_size, in_get }; addParam(ev, 100000, 1);
        OutEvents oe; oe.list = { &oe, out_push };
        run.render(std::vector<float>(256, 0.f), &ev, &oe);
        CHECK(oe.values.size() > 5, "preset change reports %zu parameter values", oe.values.size());
        prov->destroy(prov);
    }
    p->stop_processing(p); p->deactivate(p); p->destroy(p);
    entry->deinit();
    std::printf("\nRESULT: %s (%d failure%s)\n", fails ? "FAIL" : "PASS", fails, fails == 1 ? "" : "s");
    return fails ? 1 : 0;
}

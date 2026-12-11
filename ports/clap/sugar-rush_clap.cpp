// Sugar Rush as a CLAP plugin: the unchanged MPC plugin code (src/SugarRush.cpp) run by mpc_clap.h.
#include "mpc_plugin.h"

#undef MPC_PLUGIN_ENTRY
#define MPC_PLUGIN_ENTRY(C) using MpcClapPluginClass = C;   // (no VST2 entry point in the CLAP build)
#include "SugarRush.cpp"

#define MPC_CLAP_ID "com.echoscape.sugar-rush"
#define MPC_CLAP_NAME "Sugar Rush"
#define MPC_CLAP_VENDOR "ECHOSCAPE"
#define MPC_CLAP_URL "https://github.com/Echoscape/SUGAR-RUSH-MPC-VST"
#define MPC_CLAP_VERSION "1.0.0"
#define MPC_CLAP_DESCRIPTION "One-click ear candy: 16 pre-automated, tempo-synced transition effects (tape stop, rise, fall, stutters, sweeps, crush, delay rise, rewind, whoosh)."
#define MPC_CLAP_EFFECT_FEATURE CLAP_PLUGIN_FEATURE_GLITCH
#include "mpc_clap.h"

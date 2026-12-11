// Sugar Rush as a VST3 plugin: the unchanged MPC plugin code (src/SugarRush.cpp) run by mpc_vst3.h.
#include "mpc_plugin.h"

#undef MPC_PLUGIN_ENTRY
#define MPC_PLUGIN_ENTRY(C) using MpcVst3PluginClass = C;   // (no VST2 entry point in the VST3 build)
#include "SugarRush.cpp"

#define MPC_VST3_NAME "Sugar Rush"
#define MPC_VST3_VENDOR "ECHOSCAPE"
#define MPC_VST3_URL "https://www.thumpermusic.us"
#define MPC_VST3_VERSION "1.0.0"
#define MPC_VST3_SUBCATEGORIES "Fx|Modulation"
#define MPC_VST3_CID (0xE3A55A6C, 0x67414D77, 0x9494EB5F, 0x9426BAAE)
#include "mpc_vst3.h"

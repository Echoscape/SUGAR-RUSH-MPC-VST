# Tests

All three are plain C++ programs that load the plugin the way a host does. They are plugin-agnostic.

| File | What it checks | Build |
|---|---|---|
| `clap_test.cpp` | the Linux CLAP: descriptor, every parameter's info and text, automation, state round trip, preset discovery and loading | `g++ -std=c++17 -I<clap>/include clap_test.cpp -ldl -o clap_test && ./clap_test "dist/linux-clap/<Name>.clap"` |
| `vst3_test.cpp` | the VST3 port (built here as a native Linux program, same code as the Windows DLL): factory, buses, parameters, automation at a sample offset, presets, state round trip, oversized blocks, reference counting | `g++ -std=c++17 -fsanitize=address,undefined -I<sdk>/framework -Isrc -Iports/vst3 -I<vst3_c_api> -DVST3_CPP='"../ports/vst3/<slug>_vst3.cpp"' vst3_test.cpp` |
| `render.cpp` | renders a plugin offline over a generated 120 bpm loop with a parameter script, for listening and level checks | see the header comment in the file |

The MPC build is checked with the SDK's `tools/build.py` and `.sdk-tools/host_sim`.

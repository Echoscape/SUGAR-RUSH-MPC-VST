![Sugar Rush](docs/img/banner.png)

# Sugar Rush — by ECHOSCAPE

**One-click ear candy for MPC standalone, Windows and Linux.** Tap one of 16 candy buttons and the effect plays its own built-in automation, locked to the tempo, so there's nothing to draw. Spin the candy wheel to set how long the move takes, and set the amount with the Mix lollipop.

🌐 **More from ECHOSCAPE:** [www.thumpermusic.us](https://www.thumpermusic.us)

![The Sugar Rush touchscreen](docs/img/sugar-rush.png)

🔊 **Listen:** [demo (MP3)](docs/audio/sugar-rush-demo.mp3)

## Download

**[Sugar Rush 1.0.0 (zip)](releases/Sugar_Rush_1.0.0.zip)**: all three formats and the artwork.

| Format | File | For |
|---|---|---|
| MPC standalone | `MPC/ECHOSCAPE - VST - Sugar Rush/` | MPC Live III, Live II, One, X, Key 37/61, Force… (arm32 + arm64); also runs as Knob FX on the MPC Sample |
| Windows VST3 | `Windows VST3/Sugar Rush.vst3` | 64-bit Windows 10/11 VST3 hosts |
| Linux CLAP | `Linux CLAP/Sugar Rush.clap` | 64-bit Linux CLAP hosts (Bitwig, Reaper…) |

The MPC version has the touchscreen above. The Windows and Linux versions run the same sound engine but have **no custom window**: your host shows its own controls. The tempo-synced moves follow the host's transport.

## Controls

| Control | Does |
|---|---|
| 16 candy buttons | Pick an effect. Only one runs at a time, and pressing one starts its move. |
| OFF / DRY | Stops the effect. Reverb and delay tails ring out naturally. |
| Candy wheel (Speed) | Length of the move: 1/4, 1/2, 1, 2, 4 or 8 bars |
| Mix lollipop | Dry ↔ effect |
| Output lollipop | Level |
| One-Shot / Loop | Play the move once and hold the end, or repeat it |
| Now / Beat / Bar | Start right away, or on the next beat or bar, so it always lands in time |

**Q-Links (MPC):** the top row is Effect · Speed · Mix · Output, and the second row is Mode · Quantize. On the MPC Sample the Knob FX controls are Effect · Speed · Mix and, with shift, Mode · Quantize · Output.

## The 16 effects

| | | | |
|---|---|---|---|
| **Tape Stop**: slows to a halt | **Rise**: pitch climbs from −12 to 0 | **Fall**: pitch drops 12 semitones | **Yo-Yo**: pitch dips and rises twice |
| **Stutter**: beat-repeat, 1/8 → 1/64 | **Slow Stutter**: repeats get longer | **Stutter Verb**: stutter and reverb wash, alternating each beat | **Verb Swell**: pumping reverb rises while the dry ducks |
| **Low Sweep**: low-pass closes and reopens | **High Sweep**: high-pass rises and falls | **Opener**: low-pass opens up | **Crusher**: bits and sample rate crumble |
| **Delay Rise**: ping-pong echoes build and climb in pitch | **Ping Pong**: left/right bounce that speeds up | **Rewind**: plays backwards from the press, speeding up like a DJ rewind | **Whoosh**: turns the sound into a riser (high-pass, pitch lift, reverb bloom) |

**Automating it:** record or automate the Effect parameter, for example Off → Rise one bar before the drop.

## Install

See `README.txt` in the zip. In short:

- **MPC:** copy `ECHOSCAPE - VST - Sugar Rush` into a `VST2 Plugins` folder on a USB drive or SD card, turn on *Preferences → Enhancements (Beta) → Enable Enhancements and External Plugin Support*, restart. Needs MPC OS 3.10.1 or later.
- **Windows:** copy `Sugar Rush.vst3` (the whole folder) to `C:\Program Files\Common Files\VST3\`.
- **Linux:** copy `Sugar Rush.clap` to `~/.clap/`.

## Building

- **MPC:** with the [Akai MPC Plugin SDK](https://github.com/Echoscape/mpc-plugin-builder-sdk): copy this repo's `src/`, `skins/`, `plugin.json` and `ui.json` into `plugins/Sugar Rush/` and run `python tools/build.py "plugins/Sugar Rush"`.
- **Windows VST3 + Linux CLAP:** `ports/build_ports.sh <sdk> <clap headers> <vst3_c_api>` (uses zig; see the script header). `ports/clap/mpc_clap.h` and `ports/vst3/mpc_vst3.h` run the unchanged MPC plugin code as a CLAP / VST3 plugin.
- **Artwork:** the skin is drawn by `tools/skin_src/make_skin.py` (run from the SDK root; needs Pillow). The store art (tile, banner, social preview) comes from `tools/art/echoscape_skins.py`.
- **Release zip:** `tools/make_release.py`.

The VST3 wrapper is written against Steinberg's VST3 C API header (`vst3_c_api.h`, BSD-3-Clause style licence). The header is not copied into this repository; point the build script at your copy.

## Status

- MPC build: 0 errors and 0 warnings in `tools/build.py`; the SDK host simulator passes 20/20.
- Windows VST3: cross-compiled and checked with a host-style test of the same code run natively under AddressSanitizer (`tools/tests/vst3_test.cpp`). **Not yet loaded in a real Windows host.**
- Linux CLAP: loaded and exercised by a small CLAP host (`tools/tests/clap_test.cpp`). Not yet tried in Bitwig or Reaper.
- **Not yet run on MPC hardware**, and the custom skin hasn't been seen on an MPC screen.

## Licence

See [LICENSE](LICENSE). Original concept art, drawn in code. Not affiliated with Mors Beats or Ear Candy, and doesn't use their artwork.

## Support ECHOSCAPE

If you enjoy this, you can support ECHOSCAPE and find more music and plugins here:

- **Bandcamp:** [thumper1.bandcamp.com](https://thumper1.bandcamp.com/)
- **Ko-fi:** [ko-fi.com/jamiestarrmusic](https://ko-fi.com/jamiestarrmusic)

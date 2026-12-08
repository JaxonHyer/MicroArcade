# Dig-Dug for Thumby Color

A faithful full-color remake of the 1982 Namco arcade classic **Dig Dug**, built specifically for the **TinyCircuits Thumby Color** (`128×128` 16-bit RGB565 display, RP2350 MicroPython / Tiny Game Engine).

> **Note:** Uses only genuine **Thumby Color** Tiny Game Engine APIs (`engine_main`, `engine`, `engine_draw`, `engine_io`, `engine_audio`, `engine_resources`, `engine_save`, and `framebuf.RGB565`) — never the legacy monochrome Thumby library.

## Arcade-Faithful Features

- **Exact 1982 Arcade Proportions & Progressive Tunnel Carving**:
  - `16 × 14` underground `8×8` cell grid across **4 distinct colorful dirt strata** (`28 px` each) + royal-blue sky surface strip, helmet life icons, and **Big (`10`) & Small (`1`) Stage Flowers**.
  - Offscreen `framebuf.GS4_HMSB` 4-bit indexed underground surface + 16-entry `RGB565` palette carves smooth rounded octagonal tunnels pixel-by-pixel as you dig, running in native C at 60 FPS inside RP2350's ~200 KB MicroPython GC heap.
  - Snappy Namco-style rail alignment & automatic intersection cornering, with realistic slower jackhammer/shovel digging speed in solid dirt (`+10 pts`/cell) vs brisk walking speed in open tunnels.
- **Harpoon & Air Pump**:
  - Shoot your barbed harpoon + striped air hose (`A`) — including piercing thin `<=4 px` dirt membranes just like the arcade original!
  - Pump enemies through **4 inflation stages** until they **POP!**
  - Detach early (`D-Pad` or `B`) to use inflated enemies as tunnel blockers or walk harmlessly right through partially inflated monsters before they deflate stage-by-stage.
- **Authentic Enemies — Pooka & Fygar**:
  - **Pooka** & **Fygar** pursue along connected tunnels and periodically transform into flickering disembodied eyes to **ghost straight through solid dirt**, materializing only in open tunnels.
  - **Fygar** telegraphs with flashing orange/white wings before unleashing a **3-tile horizontal fire stream** — and awards **DOUBLE POINTS** (`400 / 600 / 800 / 1000`) when popped horizontally!
- **Falling Rocks & Bonus Vegetables**:
  - Undermine boulders to trigger a `0.84s` rumble/wobble before they plummet down dug shafts, pinning & flattening every enemy in their path for massive multi-kill bonuses (`1,000` / `2,500` / `4,000` / `6,000` up to `15,000` pts!).
  - Dropping **2 rocks** in a round spawns that round's **Bonus Vegetable** in the center chamber (`Carrot` 400 pts -> `Rutabaga` -> `Mushroom` -> `Cucumber` -> `Eggplant` -> `Pepper` -> `Tomato` -> `Garlic` -> `Watermelon` -> `Galaxian` -> `Pineapple` 8,000 pts).
- **Step-Synced Dig Dug Walking Music + Full Thumby Color Hardware Integration**:
  - Iconic bouncy pulse-wave walking melody plays **only while Dig Dug is actively moving**, pauses on the exact note the instant you stop, and shifts into frantic high-speed mode during **HURRY UP!** or **Last-Enemy Surface Escape**.
  - 4-channel 8-bit `22,050 Hz` WAV SFX, haptic `engine_io.rumble` feedback, reactive front RGB `engine_io.indicator` LED flashes, live `LB`/`RB` strata palette switching (`ARCADE`, `CLASSIC`, `DESERT`, `CRIMSON`, `MIDNIGHT`), live AI Attract Demo on the Title screen, and persistent `engine_save` High Score & settings.

## Directory Layout

- `MicroArcade/Dig-Dug/` — Complete Thumby Color game package (copy directly to `/Games/Dig-Dug/` on device):
  - `manifest.ini`, `icon.bmp` (`38×38` RGB565), `main.py`, `constants.py`, `sprites.py`, `levels.py`, `entities.py`, `digdug_engine.py`, `renderer.py`, `audio_haptics.py`, `storage.py`, and `sfx/*.wav`
- `Dig-Dug/emulator/` — **Headless Official Thumby Color IDE Emulator** (`headless_thumby_color.mjs`, `emulator_client.py`, `setup_emulator.py`, and `vendor/` containing the official WebAssembly MicroPython + C Tiny Game Engine simulator from [`TinyCircuits/TinyCircuits-MicroPython-Editor`](https://github.com/TinyCircuits/TinyCircuits-MicroPython-Editor) and [`TinyCircuits/TinyCircuits-Tiny-Game-Engine`](https://github.com/TinyCircuits/TinyCircuits-Tiny-Game-Engine))
- `Dig-Dug/tools/generate_assets.py` — Generates `game/icon.bmp` and `game/sfx/*.wav`
- `Dig-Dug/tests/` — Unit, gameplay simulation, factory-firmware API compatibility, and official headless WASM emulator integration tests

## Firmware API Compatibility

The hardware calls are audited against both the October 2024 production Tiny Game Engine API and current firmware. Rendering is based on the original `engine_draw.back_fb()` + `framebuf` interface; the newer `engine_draw.text()`/`rect()` helpers are feature-detected and have framebuffer fallbacks. Timing uses `engine.dt()` when available and falls back to MicroPython `time.ticks_ms()` on factory firmware. `WaveSoundResource(path)` uses the hardware's flash-backed resource scratch area; audio, save, button, rumble, and LED calls use their documented argument counts. On firmware whose indicator supports only on/off, RGB LED pulses simply degrade to no color without stopping the game.

## Controls

### Gameplay
- **D-Pad (`UP / DOWN / LEFT / RIGHT`)**: Move / Dig / Detach pump hose
- **A**: Throw Harpoon / Pump Air (tap rapidly for fast pumping, or hold)
- **B**: Detach pump hose immediately
- **LB / RB**: Cycle dirt strata color scheme live
- **MENU**: Pause Menu

### Menus
- **D-Pad Up / Down**: Navigate options
- **D-Pad Left / Right** or **A**: Change setting / Confirm (`ROUND: 1..16` selectable on Title)
- **B** or **MENU**: Back / Exit cleanly to Thumby Color OS

## Running Tests & Headless Official Emulator

Run the entire test suite (unit tests + official headless Thumby Color IDE WASM emulator tests):

```bash
python3 -m unittest discover -s Dig-Dug/tests -v
```

Run a standalone headless emulator session and export PNG screenshots:

```bash
node Dig-Dug/emulator/headless_thumby_color.mjs --frames 180 --screenshots /tmp/digdug_frames
```

# Micro Moto

A **Thumby Color**-only, 128×128 RGB565 arcade motorcycle game inspired by
**Moto X3M** — rendered in chunky 2px **pixel-art** style.

## Features

- 10 hand-authored stunt courses: ramps, pits, spikes, mines and oscillating saws
- Momentum physics: throttle, brake, slope gravity, crest launches, air rotation
- Moto X3M-style gas/brake air control, landings, and wipeout detection
- Flip bonuses: each full mid-air rotation shaves 1.0s off your race time
- 3-star par ratings, per-level best times, progressive level unlocks
- Title, level select, settings, pause, crash and finish states
- Pixelated renderer: 2px grid snapping, dithered skies, parallax blocky hills
- Persistent best times / stars / settings via `engine_save`
- Optional WAV SFX + rumble haptics (crash, flip, finish, menus)

## Controls

- **A / D-Pad Up**: Throttle (also gas-nudge in mid-air)
- **B / D-Pad Down**: Brake / reverse (air rotation the other way)
- **D-Pad Left / Right**: Lean back / forward (rotate while airborne)
- **MENU**: Pause/resume (quit from the title screen)
- **A**: Confirm / retry after a crash / next level
- **B**: Back

## Course roster

1. DUSTY TRAIL · 2. MINEFIELD · 3. SAW ALLEY · 4. RAMP RIDGE · 5. SPIKE RIDGE
6. GAP VALLEY · 7. THE WALL · 8. NIGHT RIDE · 9. CANYON LEAP · 10. PIXEL HELL

## Install

Copy `MicroArcade/Micro-Moto/` to `/Games/Micro-Moto/` on the Thumby Color. The
folder must contain:

- `main.py`
- `manifest.ini`
- `icon.bmp`
- `moto_engine.py`
- `levels.py`
- `renderer.py`
- `storage.py`
- `audio_haptics.py`
- `sfx/*.wav` (optional audio)

## Test

```bash
python3 -m unittest discover -s Micro-Moto/tests -v
python3 -m compileall -q MicroArcade/Micro-Moto tools
```

The suite drives the game through the shared headless Thumby Color emulator
(`tools/thumby_color.py`) across every state, hazard, and save-path.

## Generation

```bash
python3 Micro-Moto/tools/generate_assets.py
```

Regenerates `MicroArcade/Micro-Moto/icon.bmp` and all `sfx/*.wav` files.

# PAC-MAN for Thumby Color

An authentic full-color remake of the 1980 Namco arcade classic **PAC-MAN**, written
from scratch for the **TinyCircuits Thumby Color** (`128×128` 16-bit RGB565 display,
RP2350 MicroPython / Tiny Game Engine).

> Uses only genuine **Thumby Color** Tiny Game Engine APIs (`engine_main`, `engine`,
> `engine_draw`, `engine_io`, `engine_audio`, `engine_resources`, `engine_save`, and
> `framebuf`) — never the legacy monochrome `thumby` library.

## Arcade-Faithful Mechanics (*The Pac-Man Dossier*)

All game logic is written from scratch, parameterized directly from Jamey Pittman's
*The Pac-Man Dossier* (including full **Table A.1** across levels `1..21+`):

- **Exact 28×31 Classic Maze**: Horizontally symmetric arcade layout with **240 regular dots** (`10 pts`) + **4 blinking energizers** (`50 pts`) = **244 pellets**, ghost house + pink door, side warp tunnel on row 14, and all **4 red no-up-turn zones** `(12,11)`, `(15,11)`, `(12,23)`, `(15,23)` (enforced during Scatter/Chase, ignored during Frightened & Eaten Eyes).
- **Exact Speed & Level Table (Base 100% = `75.75757625 px/s` = `9.4697 tiles/s`)**:
  - **Pac-Man**: `80%` (L1), `90%` (L2–4), `100%` (L5–20), slowing back to `90%` on L21+. Frightened speed `90%` / `95%` / `100%` / `90%`.
  - **Authentic Eating Stalls**: `1` frame (`1/60 s`) pause per regular dot and `3` frames per energizer (yielding the original `~71% / ~79% / ~87%` dot-eating speeds without double-counting).
  - **Ghosts**: `75%` (L1), `85%` (L2–4), `95%` (L5+); Frightened `50% / 55% / 60%`; Warp Tunnel slowdown `40% / 45% / 50%` (Pac-Man is immune); Returning Eyes `160%`.
  - **Pre-turn & Post-turn Cornering**: Buffered D-Pad input with smooth `45°` diagonal corner cutting (`3/8`-tile window) and instant `180°` corridor reversal.
- **Four Distinct Ghost AI Personalities (`UP > LEFT > DOWN > RIGHT` tie-breaker)**:
  - **Blinky** (*Shadow*, Red): Direct chaser, plus **Cruise Elroy 1 & 2** speed boosts & Scatter override (suspended after losing a life until Clyde exits the pen!).
  - **Pinky** (*Speedy*, Pink): Ambusher targeting 4 tiles ahead — includes the authentic 1980 Z80 **UP-overflow quirk** (`-4, -4`), toggleable in Options.
  - **Inky** (*Bashful*, Cyan): Vector-doubling flanker using Blinky + 2 tiles ahead of Pac-Man (with UP-overflow quirk).
  - **Clyde** (*Pokey*, Orange): Chases when `≥ 8` tiles away, retreats to bottom-left scatter corner when closer.
- **Scatter / Chase Wave Schedules**:
  - **L1**: `7 / 20 / 7 / 20 / 5 / 20 / 5 / ∞` s
  - **L2–4**: `7 / 20 / 7 / 20 / 5 / 1033 / 1/60 / ∞` s
  - **L5+**: `5 / 20 / 5 / 20 / 5 / 1037 / 1/60 / ∞` s
  - Timer pauses during Frightened mode and resets on death / new level; transitions trigger ghost reversals.
- **Ghost House Exit System**:
  - Personal dot counters in priority order `Pinky → Inky → Clyde` (`0/30/60` on L1, `0/0/50` on L2, `0/0/0` on L3+).
  - Post-death **global dot counter** (`7 / 17 / 32`, deactivated only if Clyde is inside at `32`).
  - Dot inactivity release timer (`4.0 s` on L1–4, `3.0 s` on L5+).
- **Frightened Mode & Combos**: Exact per-level durations including classic ROM quirks (L6 `5s`, L10 `5s`, L14 `3s`, L17 `0s`, L18 `1s`, L19+ `0s`), end-of-fright blue/white warning flashes (`5` or `3`), reversal even on `0s` levels, and `200 → 400 → 800 → 1600` combo chain with cyan floating score popups.
- **Bonus Symbols, Extra Life & Coffee-Break Intermissions**:
  - Spawns below ghost house at **70** and **170** dots eaten (`9.0–10.0 s` lifetime): **Cherry** (`100`), **Strawberry** (`300`), **Peach** (`500`), **Apple** (`700`), **Grapes/Melon** (`1000`), **Galaxian** (`2000`), **Bell** (`3000`), **Key** (`5000`), with classic 7-symbol history display.
  - **1UP Extra Life** awarded once at `10,000` points.
  - **3 Classic Intermissions** after Levels `2` (Giant Pac-Man), `5` (Snagged Nail), and `9 / 13 / 17` (Patched Robe).

## Dual Live View Modes & Hardware Integration

- **`FULL` View (default)**: Entire `28×31` arcade maze visible at once (`4×4 px/tile` cached in a `6.7 KB` 4-bit indexed `framebuf.GS4_HMSB` surface with rounded neon walls), `7×7` sprites, stacked lives & 7-fruit history trays, and live Fright countdown bar / Cruise Elroy indicator.
- **`ZOOM` View (toggle live with `B`!)**: Exact **1:1 arcade scale (`8×8 px/tile`)** with smooth lookahead camera, chunky `13×13` sprites, and a smart-quadrant `28×31` mini-radar.
- **5 Live Arcade Themes (`LB` / `RB`)**: `ARCADE`, `MS.PAC`, `NEON`, `AMBER`, `EMERALD`.
- **4-Channel 8-bit 22,050 Hz PCM WAV Audio**: Startup fanfare, alternating `waka-waka` dot chomp, 4 escalating maze sirens, frightened warble, retreating eyes buzz, ghost gulp, fruit chime, descending death whistle, 1UP burst, stage clear, and intermission tune — loaded into RP2350 Flash Scratch (`WaveSoundResource(path)`) so zero sample bytes occupy MicroPython's GC heap.
- **Haptics, RGB LED & Saves**: `engine_io.rumble` bursts, reactive front RGB `engine_io.indicator` flashes, alternating Title AI Attract Demo & iconic Character/Nickname Cast Card, and persistent `engine_save` high score & preferences (`pacman.save`).

## Installation on Thumby Color

Copy the entire **`MicroArcade/Pacman/`** folder to **`/Games/Pacman/`** on your Thumby Color via the official Thumby Color Code Editor (`https://color.thumby.us/code/`) or Thonny:

```
/Games/Pacman/
  manifest.ini
  icon.bmp          (38x38 16-bit RGB565 launcher icon)
  main.py
  constants.py
  maze.py
  entities.py
  pacman_engine.py
  sprites.py
  renderer.py
  audio_haptics.py
  storage.py
  sfx/*.wav         (18 8-bit 22050 Hz mono PCM WAV files, ~233 KB total)
```

## Controls

### Gameplay
- **D-Pad (`UP / DOWN / LEFT / RIGHT`)**: Move / buffer next corner turn
- **B**: Toggle `FULL` (entire 28×31 maze) ↔ `ZOOM` (1:1 8×8 arcade camera + mini-radar)
- **A**: Skip startup fanfare or coffee-break intermission
- **LB / RB**: Cycle arcade maze color theme live
- **MENU**: Pause menu

### Menus
- **D-Pad Up / Down**: Navigate items
- **D-Pad Left / Right / A**: Change value / Confirm (`LEVEL: 01..21` selectable on Title)
- **B / MENU**: Back (on Title: exit cleanly to Thumby Color OS)

## Firmware & SDK Safety

- `engine_main` is imported strictly first in `main.py`.
- Supports both October 2024 factory firmware and current Tiny Game Engine builds: renders through `engine_draw.back_fb()` + `framebuf`, feature-detects `engine.dt()` (falling back to `time.ticks_ms()`), `engine_draw.rect()`, and `engine_io.release_all_buttons()`, and degrades RGB `engine_io.indicator()` safely on bool-only firmware.
- Strictly avoids CPython-only features (`math.hypot`, non-unit slice steps `[::-1]`, and integers beyond MicroPython's 31-bit small-int limit).
- Fits comfortably inside RP2350's ~200 KB MicroPython GC heap (`~143 KB` uncollected at boot; `gc.collect()` between imports on `sys.platform == "rp2"`).

## Regenerating Assets & Running Tests

From the repository root:

```bash
python3 Pacman/tools/generate_assets.py
python3 -m unittest discover -s Pacman/tests -v
```

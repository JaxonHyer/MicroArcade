# MicroArcade

A collection of small, full-color arcade games for the **TinyCircuits Thumby Color**
(128×128 RGB565, RP2350 MicroPython / Tiny Game Engine). Each game is a self-contained
folder you copy onto the Thumby Color's `/Games/` filesystem.

## Games

| Game | Genre | Highlights |
| --- | --- | --- |
| [ThumbPong](ThumbPong/README.md) | Pong | 1P vs AI (4 difficulties), 2P local, Arcade power-ups, 5 themes, SFX + haptics |
| [Micro-Moto](Micro-Moto/README.md) | Motorcycle platformer | 50-level roadmap, physics, ramps, checkpoints, hazards |
| [SpriteBound](SpriteBound/README.md) | Vertical platformer | 3 themed stages, 40 pre-generated BMP assets, gems, stompable enemies, moving / crumbling / spring platforms, coyote time + jump buffering, particles, SFX + haptics |
| [Dig-Dug](Dig-Dug/README.md) | Arcade action / maze digger | Authentic 1982 Namco mechanics, Pooka & Fygar AI, rocks, veggies, walk-synced music, official WASM headless emulator |
| [PAC-MAN](Pacman/README.md) | Arcade maze chase | Authentic 1980 Namco mechanics (Table A.1 speeds, 4 ghost AIs, Cruise Elroy, dot counters, 3 intermissions), dual FULL & 1:1 ZOOM views, 5 themes, 18 WAV SFX + haptics |
| [ScoundrelC](MicroArcade/ScoundrelC/README.md) | Solo card dungeon crawl | 44-card Scoundrel rules, binding weapons, one potion per room, room fleeing, Solitaire card sprites |

## Repository layout

```
MicroArcade/        runtime game sources — one folder per game (MicroArcade/<Game>/)
ThumbPong/          ThumbPong tests (tests/), asset generator (tools/), README.md
Micro-Moto/         Micro-Moto tests (tests/), asset generator (tools/), README.md
SpriteBound/        SpriteBound tests (tests/), asset builder (tools/), README.md
Dig-Dug/            Dig-Dug tests (tests/), asset generator (tools/), official headless emulator (emulator/), README.md
Pacman/             Pacman tests (tests/), asset generator (tools/), README.md
ScoundrelC/         ScoundrelC rules tests (tests/)
tools/              shared headless Thumby Color emulator + icon generator
```

Each game's runtime folder (`MicroArcade/ThumbPong/`, `MicroArcade/Micro-Moto/`, `MicroArcade/SpriteBound/`, `MicroArcade/Dig-Dug/`, `MicroArcade/Pacman/`, `MicroArcade/ScoundrelC/`)
is what you copy to `/Games/<GameName>/` on the device.

## Web Emulator

Open [`index.html`](index.html) in any modern browser to play any game in the
library on a 128×128 Thumby Color emulator — no hardware or install required.
Pick a cartridge, and the page mounts the game onto the official TinyCircuits
MicroPython/WASM runtime (bundled in [`vendor/`](vendor/)) and renders it to a
canvas, with keyboard and touch controls.

```bash
# Serve the repo root over HTTP (the emulator fetches game files + the WASM
# runtime, so it needs to run from a server, not file://):
python3 -m http.server 8000
# then open http://localhost:8000/
```

The emulator is verified headlessly with `node tests/run_emulator_tests.mjs`
(boots every game, checks rendering and input) and `tests/test_web_emulator.py`
(static manifest/wiring checks).

## Running the tests

Run all test suites from the repository root:

```bash
python3 -m unittest discover -s ThumbPong/tests -v
python3 -m unittest discover -s Micro-Moto/tests -v
python3 -m unittest discover -s SpriteBound/tests -v
python3 -m unittest discover -s Dig-Dug/tests -v
python3 -m unittest discover -s Pacman/tests -v
python3 -m unittest discover -s ScoundrelC/tests -v
```

Or run everything at once:

```bash
for t in ThumbPong/tests Micro-Moto/tests SpriteBound/tests Dig-Dug/tests Pacman/tests ScoundrelC/tests; do
  python3 -m unittest discover -s "$t" -v
done
```

## Building launcher icons

```bash
python3 tools/generate_thumby_icon.py MicroArcade/Micro-Moto/icon.bmp
# SpriteBound, ThumbPong, Dig-Dug and PAC-MAN also ship asset builders for icons, art and SFX:
python3 SpriteBound/tools/generate_assets.py
python3 ThumbPong/tools/generate_assets.py
python3 Dig-Dug/tools/generate_assets.py
python3 Pacman/tools/generate_assets.py
```

## Requirements

- Python 3.8+ for the local test suites and asset generators.
- A Thumby Color (Thumby Color OS) to run the games on-device, installed via
  Thonny or the Thumby Color Code Editor.

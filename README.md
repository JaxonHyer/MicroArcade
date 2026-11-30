# MicroArcade

A collection of small, full-color arcade games for the **TinyCircuits Thumby Color**
(128×128 RGB565, RP2350 MicroPython / Tiny Game Engine). Each game is a self-contained
folder you copy onto the Thumby Color's `/Games/` filesystem.

## Games

| Game | Genre | Highlights |
| --- | --- | --- |
| [ThumbPong](ThumbPong/README.md) | Pong | 1P vs AI (4 difficulties), 2P local, Arcade power-ups, 5 themes, SFX + haptics |
| [Micro-Moto](Micro-Moto/README.md) | Motorcycle platformer | 50-level roadmap, physics, ramps, checkpoints, hazards |
| [SpriteBound](SpriteBound/README.md) | Vertical platformer | 3 hand-authored stages, springs / vanishing / summit platforms |

## Repository layout

```
ThumbPong/          game sources (ThumbPong/), tests (tests/), asset generator (tools/)
Micro-Moto/         game sources (game/), tests (tests/)
SpriteBound/        game sources (game/), tests (tests/)
tools/              shared headless Thumby Color emulator + icon generator
```

Each game's runtime folder (`ThumbPong/`, `Micro-Moto/game/`, `SpriteBound/game/`)
is what you copy to `/Games/<GameName>/` on the device.

## Running the tests

All three suites use a headless mock of the Thumby Color engine (no hardware
required). Run them from the repository root:

```bash
python3 -m unittest discover -s ThumbPong/tests -v
python3 -m unittest discover -s Micro-Moto/tests -v
python3 -m unittest discover -s SpriteBound/tests -v
```

Or run everything at once:

```bash
for t in ThumbPong/tests Micro-Moto/tests SpriteBound/tests; do
  python3 -m unittest discover -s "$t" -v
done
```

## Building launcher icons

```bash
python3 tools/generate_thumby_icon.py SpriteBound/game/icon.bmp
python3 tools/generate_thumby_icon.py Micro-Moto/game/icon.bmp
# ThumbPong also ships an asset generator for its icon + SFX:
python3 ThumbPong/tools/generate_assets.py
```

## Requirements

- Python 3.8+ for the local test suites and asset generators.
- A Thumby Color (Thumby Color OS) to run the games on-device, installed via
  Thonny or the Thumby Color Code Editor.

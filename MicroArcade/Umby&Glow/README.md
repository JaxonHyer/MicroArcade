# Umby&Glow (Thumby Color port)

A parallax platformer ported from the TinyCircuits **Thumby** (1-bit grayscale)
game `Umby&Glow` to the **Thumby Color** engine. Umby crawls along the ground,
Glow grapples and roof-walks, rockets blast monsters, and the story advances
through seven chapters.

## Layout

| File | Role |
| --- | --- |
| `main.py` | Engine entry point. `emu_setup`/`emu_tick`/`run` drive the tick loop; exposes `_game.state` for the test harness. |
| `game.py` | Menu + gameplay state machine (`tick_once`). Menu choices pick character, difficulty, chapter. |
| `tape.py` | Parallax compositor. Maintains the 1-bit world/stage buffers (collision + sprites) and `comp()` renders them to the color framebuffer. |
| `player.py` | `Player` fixed-point physics: crawl, roof-walk, grappling, rockets, respawn. |
| `monsters.py`, `mons2-7.py` | Monster types, AI, bitmaps, and per-chapter behaviours. |
| `script.py`, `script.txt` | Chapter/event script and level progression. |
| `world1-7.py` | Per-chapter terrain pattern generators. |
| `display.py` | Color framebuffer access + RGB565 palette. |
| `audio.py` | `ToneSoundResource`-based sound effects. |
| `comms.py` | 2-player UART stub (single-player port; always reports no peer). |
| `umby_compat.py` | Shims for the missing viper/native types (`const`, `ptr8`, `ptr32`, `uint`, `reset`/`GameOver`). |

## Porting notes

The original targeted the Thumby's RP2350 firmware and relied heavily on
`@micropython.viper`/`@micropython.native`. The Thumby Color's vendored
MicroPython build has **no viper/native support** (the parser rejects those
decorators), so the port:

- **Strips all `@micropython.viper`/`@micropython.native` decorators** and runs
  the bit-twiddling as plain Python (fixed-point math is plain `int` arithmetic).
- **Replaces the viper `<<1|1` "encode-as-odd" idiom with `|1`**. Viper's
  `<<1|1` stores `value*2+1` as a marker; in plain Python that shift would
  double every position/velocity each tick. `|1` keeps the low-bit marker
  without the doubling.
- **Replaces `machine.Pin` buttons with `engine_io`** (`UP/DOWN/LEFT/RIGHT/A/B`,
  inverse-pressed to match the original `PULL_UP` reads).
- **Replaces the SPI grayscale `display.py`** with rendering to the 128×128
  RGB565 `engine_draw.back_fb()`; the 72×40 world is drawn centered with
  depth-coded terrain colors and a yellow HUD.
- **Replaces PWM `audio.py`** with `engine_audio` + `ToneSoundResource`.
- **Drops 2-player serial `comms`** (keeps an AI second player).
- **Refactors the blocking menu/gameplay `while` loops into tick-step functions**
  driven by the engine's `engine.tick()` loop.

## Testing

```
node tests/run_emulator_tests.mjs            # all games boot/render/A-start
node MicroArcade/Umby&Glow/tests/test_umby_glow.mjs   # extensive port checks
```

The extensive suite verifies title rendering, A-start, 120+ gameplay ticks,
varied input, and that all seven chapters load and play without errors.

## Origin

Ported from `TinyCircuits/TinyCircuits-Thumby-Games` (`Umby&Glow`, GPL v3,
John van Leeuwen / Auri; upstream `fuglaro/UmbyAndGlow`).

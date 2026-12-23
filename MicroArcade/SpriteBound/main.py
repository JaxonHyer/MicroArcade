# SpriteBound for Thumby Color (MicroPython / Tiny Game Engine).
import engine_main

import engine
import engine_draw
import engine_io

from save import SaveStore
from audio import Audio
from game_core import SpriteBoundGame, SPEED_SCALE
from renderer import Renderer


# Pre-allocated input dict: read_inputs() updates it in place every frame so
# the per-frame hot path never allocates a fresh dict (the WASM build's
# broken gc.collect() means transient objects leak and eventually exhaust heap).
_inp = {}


def read_inputs():
    _inp["left"] = engine_io.LEFT.is_pressed
    _inp["right"] = engine_io.RIGHT.is_pressed
    _inp["up"] = engine_io.UP.is_pressed
    _inp["down"] = engine_io.DOWN.is_pressed
    _inp["up_nav"] = engine_io.UP.is_pressed_autorepeat or engine_io.UP.is_just_pressed
    _inp["down_nav"] = engine_io.DOWN.is_pressed_autorepeat or engine_io.DOWN.is_just_pressed
    _inp["a_just"] = engine_io.A.is_just_pressed
    _inp["b_just"] = engine_io.B.is_just_pressed
    _inp["lb_just"] = engine_io.LB.is_just_pressed
    _inp["rb_just"] = engine_io.RB.is_just_pressed
    _inp["menu_just"] = engine_io.MENU.is_just_pressed
    return _inp


# Web-emulator components (module-level so the browser can drive one frame
# at a time via emu_setup()/emu_tick() without entering the infinite run loop).
_store = None
_audio = None
_game = None
_renderer = None


def _create():
    global _store, _audio, _game, _renderer
    engine.fps_limit(30)
    engine_draw.set_background_color(0)
    _store = SaveStore()
    _audio = Audio(sound_on=bool(_store.get("sound_on")))
    _game = SpriteBoundGame(_store, _audio)
    _renderer = Renderer()


def _frame():
    game, renderer = _game, _renderer
    dt = engine.dt()
    # Cap slow frames at 0.08s instead of collapsing to 1/30 (the 30 FPS
    # frame interval). Collapsing discards the surplus real time and makes the
    # game lag whenever a frame (render + sim) exceeds 80ms. game_core.step()
    # caps dt at 1/25 internally, above a 30 FPS frame, so steady-state frames
    # are never clamped and the 1.75x speed is preserved.
    if dt <= 0:
        dt = 1.0 / 30.0
    elif dt > 0.08:
        dt = 0.08
    game.step(dt, read_inputs(), speed=SPEED_SCALE)
    renderer.render(game)


def run():
    _create()
    try:
        while True:
            if engine.tick():
                _frame()
    finally:
        _audio.cleanup()


def emu_setup():
    """Initialize game state for the web emulator (no infinite loop)."""
    _create()


def emu_tick():
    """Advance exactly one emulated frame for the web emulator."""
    while not engine.tick():
        pass
    _frame()


if __name__ == "__main__":
    run()

# SpriteBound for Thumby Color (MicroPython / Tiny Game Engine).
import engine_main

import engine
import engine_draw
import engine_io

from save import SaveStore
from audio import Audio
from game_core import SpriteBoundGame, SPEED_SCALE
from renderer import Renderer


def read_inputs():
    return {
        "left": engine_io.LEFT.is_pressed,
        "right": engine_io.RIGHT.is_pressed,
        "up": engine_io.UP.is_pressed,
        "down": engine_io.DOWN.is_pressed,
        "up_nav": engine_io.UP.is_pressed_autorepeat or engine_io.UP.is_just_pressed,
        "down_nav": engine_io.DOWN.is_pressed_autorepeat or engine_io.DOWN.is_just_pressed,
        "a_just": engine_io.A.is_just_pressed,
        "b_just": engine_io.B.is_just_pressed,
        "lb_just": engine_io.LB.is_just_pressed,
        "rb_just": engine_io.RB.is_just_pressed,
        "menu_just": engine_io.MENU.is_just_pressed,
    }


# Web-emulator components (module-level so the browser can drive one frame
# at a time via emu_setup()/emu_tick() without entering the infinite run loop).
_store = None
_audio = None
_game = None
_renderer = None


def _create():
    global _store, _audio, _game, _renderer
    engine.fps_limit(60)
    engine_draw.set_background_color(0)
    _store = SaveStore()
    _audio = Audio(sound_on=bool(_store.get("sound_on")))
    _game = SpriteBoundGame(_store, _audio)
    _renderer = Renderer()


def _frame():
    game, renderer = _game, _renderer
    dt = engine.dt()
    if dt <= 0 or dt > 0.08:
        dt = 1.0 / 60.0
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

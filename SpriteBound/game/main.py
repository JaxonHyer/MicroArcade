# SpriteBound for Thumby Color.
import engine_main
import engine
import engine_io

from platform_engine import SpriteBoundGame
from renderer import Renderer


def read_inputs():
    return {
        "left": engine_io.LEFT.is_pressed,
        "right": engine_io.RIGHT.is_pressed,
        "a": engine_io.A.is_pressed,
        "b": engine_io.B.is_pressed,
        "a_just": engine_io.A.is_just_pressed,
        "b_just": engine_io.B.is_just_pressed,
        "menu_just": engine_io.MENU.is_just_pressed,
    }


# Web-emulator components (module-level so the browser can drive one frame at
# a time via emu_setup()/emu_tick() without entering the infinite run loop).
_game = None
_renderer = None


def _create():
    global _game, _renderer
    engine.fps_limit(60)
    _game = SpriteBoundGame()
    _renderer = Renderer()


def _frame():
    dt = engine.dt()
    if dt <= 0 or dt > 0.08:
        dt = 1.0 / 60.0
    inp = read_inputs()
    _game.step(dt, inp)
    _renderer.render(_game)


def run():
    _create()
    while True:
        if engine.tick():
            _frame()


# Web emulator hooks: the browser imports this module (so __name__ != "__main__"
# and run() does not auto-start) then drives frames via emu_tick().
def emu_setup():
    _create()


def emu_tick():
    while not engine.tick():
        pass
    _frame()


if __name__ == "__main__":
    run()

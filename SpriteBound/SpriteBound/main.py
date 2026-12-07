# SpriteBound for Thumby Color (MicroPython / Tiny Game Engine).
import engine_main

import engine
import engine_draw
import engine_io

from save import SaveStore
from audio import Audio
from game_core import SpriteBoundGame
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


def run():
    engine.fps_limit(60)
    engine_draw.set_background_color(0)

    store = SaveStore()
    audio = Audio(sound_on=bool(store.get("sound_on")))
    game = SpriteBoundGame(store, audio)
    renderer = Renderer()

    try:
        while True:
            if engine.tick():
                dt = engine.dt()
                if dt <= 0 or dt > 0.08:
                    dt = 1.0 / 60.0
                game.step(dt, read_inputs())
                renderer.render(game)
    finally:
        audio.cleanup()


run()

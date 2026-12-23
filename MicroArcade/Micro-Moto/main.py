# Micro Moto for Thumby Color (MicroPython / Tiny Game Engine).
import engine_main
import engine
import engine_io

from moto_engine import MotoGame
from renderer import Renderer
from storage import SaveStore
from audio_haptics import AudioHaptics


# Pre-allocated input dict: read_inputs() updates it in place every frame so
# the per-frame hot path never allocates a fresh 13-key dict (the WASM build's
# broken gc.collect() means transient objects leak and eventually exhaust heap).
_inp = {}


def read_inputs():
    _inp["up"] = engine_io.UP.is_pressed
    _inp["down"] = engine_io.DOWN.is_pressed
    _inp["left"] = engine_io.LEFT.is_pressed
    _inp["right"] = engine_io.RIGHT.is_pressed
    _inp["a"] = engine_io.A.is_pressed
    _inp["b"] = engine_io.B.is_pressed
    _inp["up_nav"] = engine_io.UP.is_pressed_autorepeat or engine_io.UP.is_just_pressed
    _inp["down_nav"] = engine_io.DOWN.is_pressed_autorepeat or engine_io.DOWN.is_just_pressed
    _inp["left_nav"] = engine_io.LEFT.is_pressed_autorepeat or engine_io.LEFT.is_just_pressed
    _inp["right_nav"] = engine_io.RIGHT.is_pressed_autorepeat or engine_io.RIGHT.is_just_pressed
    _inp["a_just"] = engine_io.A.is_just_pressed
    _inp["b_just"] = engine_io.B.is_just_pressed
    _inp["menu_just"] = engine_io.MENU.is_just_pressed
    return _inp


def handle_events(game, ah):
    for ev in game.drain_events():
        if ev in ("menu_move", "menu_ok", "deny", "launch", "land",
                  "flip", "crash", "finish"):
            ah.play(ev)
        if ev == "crash":
            ah.rumble(0.9, 350)
        elif ev == "finish":
            ah.rumble(0.6, 500)
        elif ev == "flip":
            ah.rumble(0.45, 150)
        elif ev == "land":
            ah.rumble(0.3, 80)
        elif ev == "launch":
            ah.rumble(0.5, 120)


# Web-emulator components (module-level so the browser can drive one frame
# at a time via emu_setup()/emu_tick() without entering the infinite run loop).
_store = None
_ah = None
_game = None
_renderer = None


def _create():
    global _store, _ah, _game, _renderer
    engine.fps_limit(30)
    _store = SaveStore()
    _ah = AudioHaptics(
        sound_on=bool(_store.get("sound_on")),
        rumble_on=bool(_store.get("rumble_on")),
    )
    _game = MotoGame(_store)
    _renderer = Renderer()


def _frame():
    store, ah, game, renderer = _store, _ah, _game, _renderer
    dt = engine.dt()
    # Cap slow frames at 0.08s instead of collapsing to 1/30 (the 30 FPS
    # frame interval). Collapsing discards the surplus real time and makes
    # the game lag/slow-motion whenever a frame (render + sim) exceeds 80ms.
    # At 30 FPS a steady-state frame is 1/30 (~0.033s), well below the 0.08s
    # cap, so the 1.0x real-time speed is preserved exactly.
    if dt <= 0.0:
        dt = 1.0 / 30.0
    elif dt > 0.08:
        dt = 0.08
    ah.update(dt * 1000.0)
    inp = read_inputs()
    game.step(dt, inp)
    handle_events(game, ah)
    renderer.render(game)
    if game.quit:
        return False
    return True


def run():
    _create()
    running = True
    try:
        while running:
            if engine.tick():
                running = _frame()
    finally:
        _store.save_all()
        _ah.cleanup()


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

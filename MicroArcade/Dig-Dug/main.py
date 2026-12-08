# Dig-Dug for Thumby Color (MicroPython / Tiny Game Engine)
import sys
import time
import engine_main

import engine
import engine_draw
import engine_io

try:
    import gc
except ImportError:
    gc = None


def _hw_gc():
    # On RP2350 hardware ("rp2"), collect transient parser ASTs between module imports
    # so the ~200 KB MicroPython GC heap stays largely free; skip on WASM Asyncify.
    if gc is not None and sys.platform == "rp2":
        gc.collect()


_hw_gc()
from constants import BLACK, PALETTE_MODE_NAMES
from storage import SaveStore
from audio_haptics import AudioHaptics
_hw_gc()
from digdug_engine import DigDugGame
_hw_gc()
from renderer import Renderer
_hw_gc()


# engine.dt() did not exist on early production firmware (it was added
# 2024-11-08).  Use it when available, otherwise derive dt from MicroPython's
# stable ticks_ms API.  The CPython fallback exists only for desktop tests.
_ENGINE_DT = getattr(engine, "dt", None)
_TICKS_MS = getattr(time, "ticks_ms", None)
_TICKS_DIFF = getattr(time, "ticks_diff", None)
if _TICKS_MS is None:
    _TICKS_MS = lambda: int(time.monotonic() * 1000.0)
if _TICKS_DIFF is None:
    _TICKS_DIFF = lambda new, old: new - old
_LAST_TICK_MS = _TICKS_MS()


def frame_dt():
    global _LAST_TICK_MS
    if _ENGINE_DT is not None:
        try:
            dt = float(_ENGINE_DT())
            if (1.0 / 120.0) <= dt <= 0.05:
                return dt
        except Exception:
            pass
    now = _TICKS_MS()
    elapsed_ms = _TICKS_DIFF(now, _LAST_TICK_MS)
    _LAST_TICK_MS = now
    dt = elapsed_ms * 0.001
    if dt < (1.0 / 120.0) or dt > 0.05:
        return 1.0 / 60.0
    return dt


def button_pressed(name):
    btn = getattr(engine_io, name, None)
    return bool(btn is not None and getattr(btn, "is_pressed", False))


def button_just_pressed(name):
    btn = getattr(engine_io, name, None)
    return bool(btn is not None and getattr(btn, "is_just_pressed", False))


def button_autorepeat(name):
    btn = getattr(engine_io, name, None)
    if btn is None:
        return False
    return bool(getattr(btn, "is_pressed_autorepeat", False) or getattr(btn, "is_just_pressed", False))


def release_buttons():
    try:
        rel = getattr(engine_io, "release_all_buttons", None)
        if rel is not None:
            rel()
    except Exception:
        pass


_INP = {
    "up": False,
    "down": False,
    "left": False,
    "right": False,
    "up_nav": False,
    "down_nav": False,
    "left_just": False,
    "right_just": False,
    "a": False,
    "b": False,
    "a_just": False,
    "b_just": False,
    "lb_just": False,
    "rb_just": False,
    "menu_just": False,
}


def read_inputs():
    inp = _INP
    inp["up"] = button_pressed("UP")
    inp["down"] = button_pressed("DOWN")
    inp["left"] = button_pressed("LEFT")
    inp["right"] = button_pressed("RIGHT")
    inp["up_nav"] = button_autorepeat("UP")
    inp["down_nav"] = button_autorepeat("DOWN")
    inp["left_just"] = button_just_pressed("LEFT")
    inp["right_just"] = button_just_pressed("RIGHT")
    inp["a"] = button_pressed("A")
    inp["b"] = button_pressed("B")
    inp["a_just"] = button_just_pressed("A")
    inp["b_just"] = button_just_pressed("B")
    inp["lb_just"] = button_just_pressed("LB")
    inp["rb_just"] = button_just_pressed("RB")
    inp["menu_just"] = button_just_pressed("MENU")
    return inp


def cycle_palette(game, store, ah, delta):
    game.palette_mode = (game.palette_mode + delta) % len(PALETTE_MODE_NAMES)
    store.set("palette_mode", game.palette_mode)
    ah.play("menu_move")


def handle_title(game, inp, store, ah):
    if inp["lb_just"]:
        cycle_palette(game, store, ah, -1)
    elif inp["rb_just"]:
        cycle_palette(game, store, ah, 1)

    if inp["up_nav"]:
        game.title_idx = (game.title_idx - 1) % 4
        ah.play("menu_move")
    elif inp["down_nav"]:
        game.title_idx = (game.title_idx + 1) % 4
        ah.play("menu_move")

    if game.title_idx == 1:
        if inp["left_just"]:
            game.selected_start_round = ((game.selected_start_round - 2) % 16) + 1
            ah.play("menu_move")
        elif inp["right_just"]:
            game.selected_start_round = (game.selected_start_round % 16) + 1
            ah.play("menu_move")

    if inp["menu_just"]:
        ah.play("menu_ok")
        return False

    if inp["a_just"]:
        ah.play("menu_ok")
        release_buttons()
        if game.title_idx in (0, 1):
            game.start_new_game(game.selected_start_round)
        elif game.title_idx == 2:
            game.opt_idx = 0
            game.state = "options"
        elif game.title_idx == 3:
            return False

    return True


def handle_options(game, inp, store, ah):
    if inp["up_nav"]:
        game.opt_idx = (game.opt_idx - 1) % 6
        ah.play("menu_move")
    elif inp["down_nav"]:
        game.opt_idx = (game.opt_idx + 1) % 6
        ah.play("menu_move")

    if inp["b_just"] or inp["menu_just"]:
        ah.play("menu_ok")
        release_buttons()
        game.state = "title"
        return

    delta = 0
    if inp["right_just"] or inp["a_just"]:
        delta = 1
    elif inp["left_just"]:
        delta = -1

    if delta != 0:
        if game.opt_idx == 0:
            cycle_palette(game, store, ah, delta)
        elif game.opt_idx == 1:
            game.difficulty = 1 - game.difficulty
            store.set("difficulty", game.difficulty)
            ah.play("menu_move")
        elif game.opt_idx == 2:
            game.start_lives = 5 if game.start_lives == 3 else 3
            store.set("start_lives", game.start_lives)
            ah.play("menu_move")
        elif game.opt_idx == 3:
            ah.sound_on = not ah.sound_on
            store.set("sound_on", 1 if ah.sound_on else 0)
            ah.play("menu_move")
        elif game.opt_idx == 4:
            ah.rumble_on = not ah.rumble_on
            store.set("rumble_on", 1 if ah.rumble_on else 0)
            if ah.rumble_on:
                ah.rumble(0.45, 45)
            ah.play("menu_move")
        elif game.opt_idx == 5 and inp["a_just"]:
            ah.play("menu_ok")
            release_buttons()
            game.state = "title"


def handle_pause(game, inp, store, ah):
    if inp["menu_just"] or inp["b_just"]:
        ah.play("menu_ok")
        release_buttons()
        game.state = "playing"
        return

    if inp["up_nav"]:
        game.pause_idx = (game.pause_idx - 1) % 6
        ah.play("menu_move")
    elif inp["down_nav"]:
        game.pause_idx = (game.pause_idx + 1) % 6
        ah.play("menu_move")

    delta = 0
    if inp["right_just"] or inp["a_just"]:
        delta = 1
    elif inp["left_just"]:
        delta = -1

    if delta != 0:
        if game.pause_idx == 0 and inp["a_just"]:
            ah.play("menu_ok")
            release_buttons()
            game.state = "playing"
        elif game.pause_idx == 1 and inp["a_just"]:
            ah.play("menu_ok")
            release_buttons()
            game.start_new_game(game.selected_start_round)
        elif game.pause_idx == 2:
            cycle_palette(game, store, ah, delta)
        elif game.pause_idx == 3:
            ah.sound_on = not ah.sound_on
            store.set("sound_on", 1 if ah.sound_on else 0)
            ah.play("menu_move")
        elif game.pause_idx == 4:
            ah.rumble_on = not ah.rumble_on
            store.set("rumble_on", 1 if ah.rumble_on else 0)
            if ah.rumble_on:
                ah.rumble(0.45, 45)
            ah.play("menu_move")
        elif game.pause_idx == 5 and inp["a_just"]:
            ah.play("menu_ok")
            release_buttons()
            store.record_score(game.score, game.round_num)
            game.start_attract_demo()


def handle_gameover(game, inp, ah):
    if inp["a_just"]:
        ah.play("menu_ok")
        release_buttons()
        game.start_new_game(game.selected_start_round)
    elif inp["b_just"] or inp["menu_just"]:
        ah.play("menu_ok")
        release_buttons()
        game.start_attract_demo()


# Web-emulator components (module-level so the browser can drive one frame
# at a time via emu_setup()/emu_tick() without entering the infinite run loop).
_store = None
_ah = None
_game = None
_renderer = None


def _create():
    global _store, _ah, _game, _renderer
    engine.fps_limit(60)
    try:
        engine_draw.set_background_color(BLACK)
    except Exception:
        pass

    _store = SaveStore()
    _ah = AudioHaptics(
        sound_on=bool(_store.get("sound_on")),
        rumble_on=bool(_store.get("rumble_on")),
    )
    _game = DigDugGame(_store, _ah)
    _hw_gc()
    _renderer = Renderer()
    _hw_gc()


def _frame():
    store, ah, game, renderer = _store, _ah, _game, _renderer
    dt = frame_dt()

    ah.update(dt * 1000.0)
    inp = read_inputs()

    running = True
    if game.state == "title":
        running = handle_title(game, inp, store, ah)
        if running:
            game.step_simulation(dt, inp)
    elif game.state == "options":
        handle_options(game, inp, store, ah)
        game.step_simulation(dt, inp)
    elif game.state == "playing":
        if inp["lb_just"]:
            cycle_palette(game, store, ah, -1)
        elif inp["rb_just"]:
            cycle_palette(game, store, ah, 1)

        if inp["menu_just"]:
            ah.stop_walk()
            ah.stop_rumble()
            ah.play("menu_ok")
            game.pause_idx = 0
            game.state = "paused"
        else:
            game.step_simulation(dt, inp)
    elif game.state == "paused":
        handle_pause(game, inp, store, ah)
    elif game.state == "gameover":
        handle_gameover(game, inp, ah)

    if running:
        renderer.render(game)
    return running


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

# PAC-MAN for Thumby Color (MicroPython / Tiny Game Engine)
# IMPORTANT: `engine_main` MUST be imported before any other `engine_*` module.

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
    # Collect transient parser ASTs between module imports on RP2350 hardware ("rp2")
    # to maximize free ~200 KB MicroPython GC heap; skip on WASM Asyncify.
    if gc is not None and sys.platform == "rp2":
        gc.collect()


_hw_gc()
from constants import BLACK, THEMES, SPEED_MODES
from storage import SaveStore
from audio_haptics import AudioHaptics
_hw_gc()
from pacman_engine import PacManGame
_hw_gc()
from renderer import Renderer
_hw_gc()


# engine.dt() was added 2024-11-08; keep time.ticks_ms() fallback for Oct 2024 factory firmware.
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
    # Cap slow frames at 0.05s (the same cap step_simulation enforces) instead of
    # collapsing to 1/60. Collapsing to 1/60 discards the surplus real time and makes
    # the game run in slow motion whenever a frame (e.g. the zoom render) exceeds 50ms.
    if dt < (1.0 / 120.0):
        return 1.0 / 60.0
    if dt > 0.05:
        return 0.05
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


# Preallocated input dict (zero per-frame allocation on RP2350!)
_INP = {
    "up": False,
    "down": False,
    "left": False,
    "right": False,
    "up_just": False,
    "down_just": False,
    "left_just": False,
    "right_just": False,
    "up_nav": False,
    "down_nav": False,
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
    inp["up_just"] = button_just_pressed("UP")
    inp["down_just"] = button_just_pressed("DOWN")
    inp["left_just"] = button_just_pressed("LEFT")
    inp["right_just"] = button_just_pressed("RIGHT")
    inp["up_nav"] = button_autorepeat("UP")
    inp["down_nav"] = button_autorepeat("DOWN")
    inp["a"] = button_pressed("A")
    inp["b"] = button_pressed("B")
    inp["a_just"] = button_just_pressed("A")
    inp["b_just"] = button_just_pressed("B")
    inp["lb_just"] = button_just_pressed("LB")
    inp["rb_just"] = button_just_pressed("RB")
    inp["menu_just"] = button_just_pressed("MENU")
    return inp


def cycle_theme(game, store, ah, delta):
    game.theme_idx = (game.theme_idx + delta) % len(THEMES)
    store.set("theme_idx", game.theme_idx)
    ah.play("menu_move")


def toggle_view(game, store, ah):
    game.view_mode ^= 1
    store.set("view_mode", game.view_mode)
    ah.play("menu_move")


def handle_title(game, inp, store, ah):
    # Pressing any navigation button while Cast Card is showing brings menu back
    if game.show_cast_card:
        if inp["menu_just"]:
            ah.play("menu_ok")
            return False
        if inp["a_just"]:
            ah.play("menu_ok")
            release_buttons()
            game.start_new_game(game.selected_start_level)
            return True
        if inp["up_nav"] or inp["down_nav"] or inp["left_just"] or inp["right_just"] or inp["b_just"]:
            game.attract_t = 0.0
            game.show_cast_card = False
            ah.play("menu_move")
            return True

    if inp["lb_just"]:
        cycle_theme(game, store, ah, -1)
    elif inp["rb_just"]:
        cycle_theme(game, store, ah, 1)

    if inp["up_nav"]:
        game.title_idx = (game.title_idx - 1) % 5
        game.attract_t = 0.0
        ah.play("menu_move")
    elif inp["down_nav"]:
        game.title_idx = (game.title_idx + 1) % 5
        game.attract_t = 0.0
        ah.play("menu_move")

    if game.title_idx == 1:
        if inp["left_just"]:
            game.selected_start_level = ((game.selected_start_level - 2) % 21) + 1
            game.attract_t = 0.0
            ah.play("menu_move")
        elif inp["right_just"]:
            game.selected_start_level = (game.selected_start_level % 21) + 1
            game.attract_t = 0.0
            ah.play("menu_move")
    elif game.title_idx == 2:
        if inp["left_just"] or inp["right_just"]:
            toggle_view(game, store, ah)
            game.attract_t = 0.0

    if inp["menu_just"]:
        ah.play("menu_ok")
        return False

    if inp["a_just"]:
        ah.play("menu_ok")
        release_buttons()
        if game.title_idx in (0, 1):
            game.start_new_game(game.selected_start_level)
        elif game.title_idx == 2:
            toggle_view(game, store, ah)
        elif game.title_idx == 3:
            game.opt_idx = 0
            game.state = "options"
        elif game.title_idx == 4:
            return False

    return True


def handle_options(game, inp, store, ah):
    if inp["up_nav"]:
        game.opt_idx = (game.opt_idx - 1) % 8
        ah.play("menu_move")
    elif inp["down_nav"]:
        game.opt_idx = (game.opt_idx + 1) % 8
        ah.play("menu_move")

    if inp["b_just"] or inp["menu_just"]:
        ah.play("menu_ok")
        release_buttons()
        game.state = "title"
        game.attract_t = 0.0
        return

    delta = 0
    if inp["right_just"] or inp["a_just"]:
        delta = 1
    elif inp["left_just"]:
        delta = -1

    if delta != 0:
        idx = game.opt_idx
        if idx == 0:
            toggle_view(game, store, ah)
        elif idx == 1:
            cycle_theme(game, store, ah, delta)
        elif idx == 2:
            game.start_lives = 5 if game.start_lives == 3 else 3
            store.set("start_lives", game.start_lives)
            ah.play("menu_move")
        elif idx == 3:
            game.speed_mode = (game.speed_mode + delta) % len(SPEED_MODES)
            store.set("speed_mode", game.speed_mode)
            ah.play("menu_move")
        elif idx == 4:
            game.up_bug = not game.up_bug
            store.set("up_bug", 1 if game.up_bug else 0)
            ah.play("menu_move")
        elif idx == 5:
            ah.sound_on = not ah.sound_on
            store.set("sound_on", 1 if ah.sound_on else 0)
            if not ah.sound_on:
                ah.stop_all_audio()
            ah.play("menu_move")
        elif idx == 6:
            ah.rumble_on = not ah.rumble_on
            store.set("rumble_on", 1 if ah.rumble_on else 0)
            if ah.rumble_on:
                ah.rumble(0.45, 45)
            ah.play("menu_move")
        elif idx == 7 and inp["a_just"]:
            ah.play("menu_ok")
            release_buttons()
            game.state = "title"
            game.attract_t = 0.0


def handle_pause(game, inp, store, ah):
    if inp["menu_just"] or inp["b_just"]:
        ah.play("menu_ok")
        release_buttons()
        game.state = "playing"
        return

    if inp["up_nav"]:
        game.pause_idx = (game.pause_idx - 1) % 7
        ah.play("menu_move")
    elif inp["down_nav"]:
        game.pause_idx = (game.pause_idx + 1) % 7
        ah.play("menu_move")

    delta = 0
    if inp["right_just"] or inp["a_just"]:
        delta = 1
    elif inp["left_just"]:
        delta = -1

    if delta != 0:
        idx = game.pause_idx
        if idx == 0 and inp["a_just"]:
            ah.play("menu_ok")
            release_buttons()
            game.state = "playing"
        elif idx == 1 and inp["a_just"]:
            ah.play("menu_ok")
            release_buttons()
            game.start_new_game(game.selected_start_level)
        elif idx == 2:
            toggle_view(game, store, ah)
        elif idx == 3:
            cycle_theme(game, store, ah, delta)
        elif idx == 4:
            ah.sound_on = not ah.sound_on
            store.set("sound_on", 1 if ah.sound_on else 0)
            if not ah.sound_on:
                ah.stop_all_audio()
            ah.play("menu_move")
        elif idx == 5:
            ah.rumble_on = not ah.rumble_on
            store.set("rumble_on", 1 if ah.rumble_on else 0)
            if ah.rumble_on:
                ah.rumble(0.45, 45)
            ah.play("menu_move")
        elif idx == 6 and inp["a_just"]:
            ah.play("menu_ok")
            release_buttons()
            store.record_score(game.score, game.level)
            game.high_score = store.get("high_score")
            game.start_attract_demo()


def handle_gameover(game, inp, ah):
    if inp["a_just"]:
        ah.play("menu_ok")
        release_buttons()
        game.start_new_game(game.selected_start_level)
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
    _game = PacManGame(_store, _ah)
    _hw_gc()
    _renderer = Renderer()
    _hw_gc()


def _frame():
    store, ah, game, renderer = _store, _ah, _game, _renderer
    dt = frame_dt()
    ah.update(dt * 1000.0)
    inp = read_inputs()

    running = True
    st = game.state
    if st == "title":
        running = handle_title(game, inp, store, ah)
        if running:
            game.step_simulation(dt, inp)
    elif st == "options":
        handle_options(game, inp, store, ah)
        game.step_simulation(dt, inp)
    elif st == "playing":
        if inp["lb_just"]:
            cycle_theme(game, store, ah, -1)
        elif inp["rb_just"]:
            cycle_theme(game, store, ah, 1)

        if inp["a_just"] and game.phase in ("intro", "intermission"):
            game.skip_intro_or_intermission()
        elif inp["b_just"] and game.phase in ("play", "ready", "eat_freeze"):
            toggle_view(game, store, ah)

        if inp["menu_just"]:
            ah.stop_ambient()
            ah.stop_rumble()
            ah.play("menu_ok")
            game.pause_idx = 0
            game.state = "paused"
        else:
            game.step_simulation(dt, inp)
    elif st == "paused":
        handle_pause(game, inp, store, ah)
    elif st == "gameover":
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

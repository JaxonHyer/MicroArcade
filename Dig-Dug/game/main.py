# Dig-Dug for Thumby Color (MicroPython / Tiny Game Engine)
import engine_main

import engine
import engine_draw
import engine_io

from constants import BLACK, PALETTE_MODE_NAMES
from storage import SaveStore
from audio_haptics import AudioHaptics
from digdug_engine import DigDugGame
from renderer import Renderer


def read_inputs():
    return {
        "up": engine_io.UP.is_pressed,
        "down": engine_io.DOWN.is_pressed,
        "left": engine_io.LEFT.is_pressed,
        "right": engine_io.RIGHT.is_pressed,
        "up_nav": engine_io.UP.is_pressed_autorepeat or engine_io.UP.is_just_pressed,
        "down_nav": engine_io.DOWN.is_pressed_autorepeat or engine_io.DOWN.is_just_pressed,
        "left_just": engine_io.LEFT.is_just_pressed,
        "right_just": engine_io.RIGHT.is_just_pressed,
        "a": engine_io.A.is_pressed,
        "b": engine_io.B.is_pressed,
        "a_just": engine_io.A.is_just_pressed,
        "b_just": engine_io.B.is_just_pressed,
        "lb_just": engine_io.LB.is_just_pressed,
        "rb_just": engine_io.RB.is_just_pressed,
        "menu_just": engine_io.MENU.is_just_pressed,
    }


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
        engine_io.release_all_buttons()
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
        engine_io.release_all_buttons()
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
            engine_io.release_all_buttons()
            game.state = "title"


def handle_pause(game, inp, store, ah):
    if inp["menu_just"] or inp["b_just"]:
        ah.play("menu_ok")
        engine_io.release_all_buttons()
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
            engine_io.release_all_buttons()
            game.state = "playing"
        elif game.pause_idx == 1 and inp["a_just"]:
            ah.play("menu_ok")
            engine_io.release_all_buttons()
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
            engine_io.release_all_buttons()
            store.record_score(game.score, game.round_num)
            game.start_attract_demo()


def handle_gameover(game, inp, ah):
    if inp["a_just"]:
        ah.play("menu_ok")
        engine_io.release_all_buttons()
        game.start_new_game(game.selected_start_round)
    elif inp["b_just"] or inp["menu_just"]:
        ah.play("menu_ok")
        engine_io.release_all_buttons()
        game.start_attract_demo()


def run():
    engine.fps_limit(60)
    engine_draw.set_background_color(BLACK)

    store = SaveStore()
    ah = AudioHaptics(
        sound_on=bool(store.get("sound_on")),
        rumble_on=bool(store.get("rumble_on")),
    )
    game = DigDugGame(store, ah)
    renderer = Renderer()

    running = True
    try:
        while running:
            if engine.tick():
                dt = engine.dt()
                if dt < (1.0 / 120.0) or dt > 0.05:
                    dt = 1.0 / 60.0

                ah.update(dt * 1000.0)
                inp = read_inputs()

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
    finally:
        store.save_all()
        ah.cleanup()


run()

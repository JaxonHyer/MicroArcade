## Umby&Glow game logic - Thumby Color port.
##
## The original ran blocking ``while`` loops for the menu and the gameplay
## loop. The Thumby Color engine drives the game one tick at a time, so those
## loops are refactored into step functions (``_menu_step`` / ``_game_step``)
## driven by ``tick_once``. All gameplay logic is otherwise unchanged.

from umby_compat import const, ptr8, ptr32, uint, GameOver
import gc
gc.threshold(2000)
gc.enable()
from monsters import Monsters, Bones
gc.collect()
from player import Player, bU, bD, bL, bR, bB, bA
gc.collect()
from display import display_update
from tape import Tape
gc.collect()
from os import mkdir
from time import ticks_ms
from audio import audio_tick
from comms import comms, inbuf, outbuf
from script import get_chapters, story_events, story_jump, state
import script
gc.collect()

_FPS = const(60)

tape = Tape()
mons = Monsters(tape)
tape.mons_clear = mons.clear
tape.mons_add = mons.add

## ---- Menu state ----
_state = "menu"
_menu_held = 0
_menu_t = 0
_menu_ch = None
_menu_menu_fn = None
_menu_chapters = None
_menu_start = 0
_menu_sav = ""
_menu_clip = False

## ---- Gameplay state ----
_g_p1 = None
_g_p2 = None
_g_mons2 = None
_g_t = 0
_g_savst = 0
_g_coop_px = 0
_g_sav = ""
_g_coop = False
_g_autotxt = False


def _menu_init():
    global _menu_held, _menu_t, _menu_ch, _menu_menu_fn, _menu_chapters
    _menu_held = 0
    _menu_t = 0
    # Umby/Glow, 1P/2P, Text/Talk, Easy/Hard, New/Load, Chapter, selection
    _menu_ch = [0, 0, 0, 0, 1, -1, 0]
    _menu_menu_fn = _update_main_menu
    story_jump(tape, mons, -999, False)
    mons.add(Bones, -970, 32)
    _menu_chapters = list(get_chapters())
    _update_main_menu()


def _sel(i):
    ch = _menu_ch
    left = "_" if ch[i] else "<"
    mid = ("_-" if ch[i] else "-_") if i == ch[6] else "__"
    right = ">" if ch[i] else "_"
    return left + mid + right


def _update_main_menu():
    ch = _menu_ch
    ch[6] = (ch[6] + (1 if not bD() else -1 if not bU() else 0)) % 5
    if not (bL() and bR()):
        ch[ch[6]] = 0 if not bL() else 1
    msg = "UMBY_"+_sel(0)+"_GLOW "
    msg += "__1P_"+_sel(1)+"_2P__ "
    msg += "TEXT_"+_sel(2)+"_TALK "
    msg += "EASY_"+_sel(3)+"_HARD "
    msg += "_NEW_"+_sel(4)+"_LOAD"
    tape.clear_overlay()
    tape.message(0, msg, 3)


def _update_chapter_menu():
    ch = _menu_ch
    if bU() and bD():
        return
    ch[5] = (ch[5] + (-1 if not bU() else 1)) % len(_menu_chapters)
    msg = _menu_chapters[ch[5]][0]
    tape.clear_overlay()
    tape.message(0, msg, 3)


def _menu_background():
    mons.tick(_menu_t)
    mons.draw_and_check_death(_menu_t, None, None)
    tape.auto_camera(mons.x[0], mons.y[0]-64, 1, _menu_t)
    tape.comp()
    display_update()
    tape.clear_stage()


def _menu_step():
    global _menu_held, _menu_t, _menu_menu_fn, _menu_start, _menu_sav, _menu_clip, _state
    menu = _menu_menu_fn
    if _menu_held == 0 and not (bU() and bD() and bL() and bR()):
        menu()
        _menu_held = 1
    elif bU() and bD() and bL() and bR() and bB() and bA():
        _menu_held = 0
    if not bA() and _menu_held != 2:
        if not (bD() or bA() or bB()):
            # Secret chapter menu (DOWN+B+A)
            _menu_menu_fn = _update_chapter_menu
            _menu_menu_fn()
            _menu_held = 2
        else:
            try:
                mkdir("/Saves")
            except:
                pass
            _menu_sav = "/Saves/Umby&Glow-"+("glow" if _menu_ch[0] else "umby")+".sav"
            # Find the starting position (of this player)
            if _menu_ch[5] == -1:
                _menu_start = 3
                if _menu_ch[4]:
                    try:
                        with open(_menu_sav, "r") as f:
                            _menu_start = int(f.read()) - 145
                    except:
                        pass
                _menu_start = _menu_start if _menu_start > 3 else 3
            else:  # Chapter selection
                _menu_start = _menu_chapters[_menu_ch[5]][1]
            _menu_menu_fn = None
    _menu_background()
    _menu_t += 1
    if _menu_menu_fn is None:
        # A was pressed to start -> transition to gameplay
        _menu_clip = not (bU() or bA() or bB())
        _start_game(_menu_ch[0], _menu_clip, _menu_ch[1], _menu_ch[2],
            _menu_ch[3], _menu_start, _menu_sav)


def _start_game(glow, clip, coop, autotxt, hard, start, sav):
    global _g_p1, _g_p2, _g_mons2, _g_t, _g_savst, _g_coop_px, _g_sav
    global _g_coop, _g_autotxt, _state
    p1 = Player(tape, mons,
        "Clip" if clip else "Glow" if glow else "Umby", start+10, 20, hard=hard)
    tape.player = p1
    tape.players.append(p1)
    story_jump(tape, mons, start, True)
    # Clear the menu/overlay text so it does not persist on screen when
    # gameplay begins.
    tape.clear_overlay()
    gc.collect()
    gc.threshold(16000)

    mons2 = Monsters(tape)
    mons.omons = mons2
    _g_mons2 = mons2
    p1.port_out(outbuf)  # Initialise coop send-buffer
    p2 = Player(tape, mons,
        "Umby" if glow else "Glow", start+10, 20, ai=not coop, coop=coop)
    tape.players.append(p2)

    _g_p1 = p1
    _g_p2 = p2
    _g_t = 0
    _g_savst = 0
    _g_coop_px = 0
    _g_sav = sav
    _g_coop = coop
    _g_autotxt = autotxt
    _state = "playing"


def _game_step():
    global _g_t, _g_savst, _g_coop_px, _state
    p1 = _g_p1
    p2 = _g_p2
    mons2 = _g_mons2
    t = _g_t
    ch = tape.check
    try:
        story_events(tape, mons, _g_coop_px, _g_autotxt, outbuf, inbuf)
        play = outbuf[14] and (not _g_coop or inbuf[14])
        # Update the game engine by a tick
        if play:
            p1.tick(t)
            p2.tick(t)
            mons.tick(t)
        # Make the camera follow the action
        tape.auto_camera(p1.x, p1.y, p1.dir, t)

        # Update coop networking (skipped in single-player)
        if _g_coop:
            if comms():
                _g_coop_px = p2.port_in(inbuf)
                mons2.port_in(inbuf)
                p1.port_out(outbuf)
                mons.port_out(outbuf)

        # Drawing and collisions
        tape.clear_stage()
        mons.draw_and_check_death(t, p1, p2)
        mons2.draw_and_check_death(t, None, None)

        # Check for death by monster
        if play and ch(p1.x-tape.x[0], p1.y, 224):
            p1.die("Umby became monster food!")
        # Draw the players
        p1.draw(t)
        p2.draw(t)

        # Composite everything together to the render buffer
        tape.comp()
        audio_tick()
        if play:
            t += 1

        # Save any script progress (script events function as save points)
        if (_g_savst != state[0]):
            f = open(_g_sav, "w")
            f.write(str(state[0]))
            f.close()
            _g_savst = state[0]

        # Flush to the display
        display_update()
        _g_t = t
    except GameOver:
        _state = "menu"
        _menu_init()


_gc_count = 0


def tick_once():
    global _gc_count
    _gc_count += 1
    if _state == "menu":
        _menu_step()
    elif _state == "playing":
        _game_step()
    # The pattern/compositor functions allocate many non-cached int objects
    # each tick. Explicit periodic collection keeps the WASM heap from
    # exhausting (the automatic gc.threshold is too coarse for the browser).
    if _gc_count >= 30:
        gc.collect()
        _gc_count = 0

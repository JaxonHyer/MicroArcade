## Umby&Glow - Thumby Color port entry point.
##
## The Thumby Color engine drives the game one frame at a time. ``emu_setup``
## initialises the menu, ``emu_tick`` advances exactly one emulated frame (the
## engine's ``tick`` presents the back framebuffer), and ``run`` is the
## browser's infinite loop. The ``_game`` object exposes the current
## ``state`` ("title" / "playing") for the web-emulator test harness.

import engine_main
import engine as _engine
import engine_io
import game


class _GameState:
    def __init__(self):
        self.state = "title"


_game = _GameState()


def _step():
    game.tick_once()
    _game.state = "title" if game._state == "menu" else "playing"


def run():
    emu_setup()
    try:
        while True:
            if _engine.tick():
                _step()
    except KeyboardInterrupt:
        pass


def emu_setup():
    """Initialise the game for the web emulator (no infinite loop)."""
    game._menu_init()
    _game.state = "title"


def emu_tick():
    """Advance exactly one emulated frame for the web emulator."""
    while not _engine.tick():
        pass
    _step()


if __name__ == "__main__":
    run()

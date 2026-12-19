# ScoundrelC — the 44-card dungeon game for Thumby Color.
import engine_main
import engine
import engine_io

from scoundrel import ScoundrelGame
from renderer import Renderer


def pressed(name):
    button = getattr(engine_io, name, None)
    return bool(button is not None and getattr(button, "is_pressed", False))


def just_pressed(name):
    button = getattr(engine_io, name, None)
    return bool(button is not None and getattr(button, "is_just_pressed", False))


class App:
    def __init__(self):
        self.game = ScoundrelGame()
        self.renderer = Renderer()
        self.state = "title"
        self.selected = 0
        self.bare_handed = False
        self.message = ""
        self.message_frames = 0

    def new_game(self):
        self.game.new_game()
        self.state = "playing"
        self.selected = 0
        self.bare_handed = False
        self.message = ""
        self.message_frames = 0

    def tick(self):
        if self.state == "title":
            if just_pressed("A"):
                self.new_game()
        elif self.state == "gameover":
            if just_pressed("A"):
                self.new_game()
            elif just_pressed("B"):
                self.state = "title"
        else:
            if just_pressed("MENU"):
                self.new_game()
            elif just_pressed("LEFT") and self.game.room:
                self.selected = (self.selected - 1) % len(self.game.room)
                self.bare_handed = False
            elif just_pressed("RIGHT") and self.game.room:
                self.selected = (self.selected + 1) % len(self.game.room)
                self.bare_handed = False
            elif just_pressed("UP"):
                if self.selected < len(self.game.room):
                    card = self.game.room[self.selected]
                    if card[0] in (1, 3) and self.game.weapon_can_fight(card):
                        self.bare_handed = not self.bare_handed
            elif just_pressed("B"):
                if self.game.flee():
                    self.message = "ROOM AVOIDED"
                    self.message_frames = 45
                    self.selected = 0
                else:
                    self.message = "CANNOT FLEE"
                    self.message_frames = 30
            elif just_pressed("A"):
                if self.selected < len(self.game.room):
                    card = self.game.room[self.selected]
                    use_weapon = not self.bare_handed
                    result = self.game.play(self.selected, use_weapon)
                    if result:
                        self.message = result
                        self.message_frames = 45
                        self.selected = min(self.selected, max(0, len(self.game.room) - 1))
                        self.bare_handed = False
                        if self.game.state == "gameover":
                            self.state = "gameover"
            if self.message_frames > 0:
                self.message_frames -= 1
            elif self.message:
                self.message = ""
        self.renderer.render(self.game, self.selected, self.bare_handed, self.message)


_app = None
_game = None


def emu_setup():
    global _app, _game
    try:
        engine.fps_limit(60)
    except Exception:
        pass
    _app = App()
    _game = _app
    print("__EMU_READY__")


def emu_tick():
    while not engine.tick():
        pass
    if _app is not None:
        _app.tick()


def run():
    emu_setup()
    while True:
        emu_tick()


if __name__ == "__main__":
    run()

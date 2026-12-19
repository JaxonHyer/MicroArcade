"""128x128 card-table renderer using Solitaire's original card sprite sheet."""
import engine_draw

try:
    import framebuf
except ImportError:
    framebuf = None

BLACK = 0x0000
WHITE = 0xFFFF
TABLE = 0x1265
TABLE_DARK = 0x0A43
GOLD = 0xFEC0
RED = 0xF986
GREEN = 0x57E8
MUTED = 0x9CF3
CARD_KEY = 0x0400
CARD_W = 18
CARD_H = 26

# Compact 3x5 font for the tiny screen.
_GLYPHS = {
    "0": (7,5,5,5,7), "1": (2,6,2,2,7), "2": (7,1,7,4,7),
    "3": (7,1,7,1,7), "4": (5,5,7,1,1), "5": (7,4,7,1,7),
    "6": (7,4,7,5,7), "7": (7,1,2,2,2), "8": (7,5,7,5,7),
    "9": (7,5,7,1,7), "A": (2,5,7,5,5), "B": (6,5,6,5,6),
    "C": (7,4,4,4,7), "D": (6,5,5,5,6), "E": (7,4,6,4,7),
    "F": (7,4,6,4,4), "G": (7,4,5,5,7), "H": (5,5,7,5,5),
    "I": (7,2,2,2,7), "K": (5,6,4,6,5), "L": (4,4,4,4,7),
    "M": (5,7,7,5,5), "N": (7,5,5,5,5), "O": (7,5,5,5,7),
    "P": (7,5,7,4,4), "R": (6,5,6,5,5), "S": (7,4,7,1,7),
    "T": (7,2,2,2,2), "U": (5,5,5,5,7), "V": (5,5,5,5,2),
    "W": (5,5,7,7,5), "X": (5,5,2,5,5), "Y": (5,5,2,2,2),
    "!": (2,2,2,0,2), ":": (0,2,0,2,0), "-": (0,0,7,0,0),
    "+": (0,2,7,2,0), "/": (1,1,2,4,4), "'": (2,2,0,0,0),
}


def text(fb, value, x, y, color):
    cx = int(x)
    for ch in str(value).upper():
        if ch == " ":
            cx += 3
            continue
        rows = _GLYPHS.get(ch)
        if rows:
            for ry in range(5):
                bits = rows[ry]
                py = y + ry
                if bits & 4: fb.pixel(cx, py, color)
                if bits & 2: fb.pixel(cx + 1, py, color)
                if bits & 1: fb.pixel(cx + 2, py, color)
        cx += 4


def centered(fb, value, y, color):
    fbw = len(str(value)) * 4 - 1
    text(fb, value, max(0, (128 - fbw) // 2), y, color)


class Renderer:
    def __init__(self):
        self.sheet_data = None
        self.card_fb = None
        self.card_buf = None
        if framebuf is None:
            return
        # BMP is 234x130, RGB565, bottom-up. Convert its rows once to a top-down
        # RGB565 framebuffer; blit crops by offset and uses Solitaire's key color.
        with open("assets/cards.bmp", "rb") as src:
            header = src.read(138)
            offset = int.from_bytes(header[10:14], "little")
            width = int.from_bytes(header[18:22], "little")
            height = int.from_bytes(header[22:26], "little")
            stride = ((width * 2 + 3) // 4) * 4
            pixels = bytearray(width * height * 2)
            for y in range(height):
                src.seek(offset + (height - 1 - y) * stride)
                row = src.read(width * 2)
                start = y * width * 2
                pixels[start:start + width * 2] = row
        self.sheet_data = pixels
        self.sheet_width = width
        self.card_buf = bytearray(CARD_W * CARD_H * 2)
        self.card_fb = framebuf.FrameBuffer(self.card_buf, CARD_W, CARD_H, framebuf.RGB565)

    def _card(self, fb, card, x, y):
        if self.card_fb is None or card is None:
            return
        suit, value = card
        rank = 0 if value == 14 else value - 1  # ace, 2..king columns
        source_x = rank * CARD_W
        source_y = suit * CARD_H
        width_bytes = CARD_W * 2
        for row in range(CARD_H):
            src = ((source_y + row) * self.sheet_width + source_x) * 2
            dst = row * width_bytes
            for col in range(width_bytes):
                self.card_buf[dst + col] = self.sheet_data[src + col]
        fb.blit(self.card_fb, x, y, CARD_KEY)

    def _panel(self, fb, x, y, w, h, color):
        fb.fill_rect(x, y, w, h, color)
        fb.rect(x, y, w, h, GOLD)

    def _table(self, fb, game):
        fb.fill(TABLE)
        # Subtle felt stripes and fine gold framing.
        for y in range(0, 128, 8):
            fb.hline(0, y, 128, TABLE_DARK)
        fb.rect(2, 2, 124, 124, GOLD)
        fb.hline(5, 22, 118, GOLD)
        fb.hline(5, 84, 118, GOLD)
        text(fb, "HP %02d/20" % max(-99, game.health), 8, 8, WHITE)
        if game.health <= 5:
            fb.fill_rect(8, 17, max(1, min(56, game.health * 3)), 3, RED)
        else:
            fb.fill_rect(8, 17, max(1, min(56, game.health * 3)), 3, GREEN)
        text(fb, "WPN", 82, 8, GOLD)
        if game.weapon:
            self._card(fb, game.weapon[0], 102, 3)
            if game.weapon[1] is not None:
                text(fb, "<=%02d" % game.weapon[1], 78, 16, WHITE)
        else:
            fb.rect(102, 3, CARD_W, CARD_H, MUTED)
            text(fb, "--", 107, 13, MUTED)

    def _render_title(self, fb, game):
        centered(fb, "SCOUNDREL", 31, GOLD)
        centered(fb, "A 44 CARD DUNGEON", 43, WHITE)
        centered(fb, "20 HP  SURVIVE THE ROOM", 57, GREEN)
        centered(fb, "BLACK MONSTERS  RED LOOT", 68, MUTED)
        self._card(fb, (1, 12), 30, 82)
        self._card(fb, (2, 8), 55, 82)
        self._card(fb, (0, 5), 80, 82)
        centered(fb, "A:START", 114, GOLD)

    def _render_play(self, fb, game, selected, bare_handed, message):
        text(fb, "ROOM %02d" % game.rooms_entered, 8, 27, GOLD)
        if game.final_room:
            text(fb, "FINAL", 82, 27, RED)
        else:
            text(fb, "PICK 3", 82, 27, MUTED)
        for i in range(4):
            x = 16 + i * 26
            if i < len(game.room):
                self._card(fb, game.room[i], x, 36)
                if i == selected:
                    fb.rect(x - 2, 34, 22, 30, GOLD)
                    fb.rect(x - 1, 35, 20, 28, GOLD)
            else:
                self._panel(fb, x, 36, CARD_W, CARD_H, TABLE_DARK)
            text(fb, str(i + 1), x + 7, 65, WHITE)
        if selected < len(game.room):
            card = game.room[selected]
            kind = "MONSTER" if card[0] in (1, 3) else ("WEAPON" if card[0] == 2 else "POTION")
            text(fb, "%s %02d" % (kind, card[1]), 10, 74, WHITE)
            if card[0] in (1, 3):
                if game.weapon and game.weapon_can_fight(card):
                    choice = "FISTS" if bare_handed else "WEAPON"
                    text(fb, "UP:%s" % choice, 78, 74, RED if bare_handed else GREEN)
                else:
                    text(fb, "FISTS ONLY", 78, 74, RED)
        if message:
            centered(fb, message, 88, GOLD)
        else:
            centered(fb, "LEFT RIGHT SELECT", 88, WHITE)
        if game.can_flee:
            centered(fb, "A:PLAY   B:FLEE", 100, GREEN)
        else:
            centered(fb, "A:PLAY   B:LOCKED", 100, MUTED)
        centered(fb, "UP:FIGHT STYLE", 111, MUTED)
        centered(fb, "MENU:NEW GAME", 119, MUTED)

    def _render_end(self, fb, game):
        centered(fb, game.result, 39, RED if game.result == "DEFEAT" else GREEN)
        centered(fb, "SCORE %d" % game.score, 53, GOLD)
        centered(fb, "HEALTH %d" % game.health, 65, WHITE)
        if game.result == "ESCAPED":
            centered(fb, "DUNGEON CLEARED", 80, GREEN)
        else:
            centered(fb, "THE DUNGEON WINS", 80, MUTED)
        centered(fb, "A:NEW GAME", 104, GOLD)
        centered(fb, "B:TITLE", 116, WHITE)

    def render(self, game, selected=0, bare_handed=False, message=""):
        fb = engine_draw.back_fb()
        self._table(fb, game)
        if game.state == "title":
            self._render_title(fb, game)
        elif game.state == "gameover":
            self._render_end(fb, game)
        else:
            self._render_play(fb, game, selected, bare_handed, message)

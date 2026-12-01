# Authentic RGB565 pixel-art sprites & 3x5 arcade bitmap font for Dig-Dug on Thumby Color

try:
    import framebuf
except ImportError:
    framebuf = None

from constants import (
    KEY_COLOR,
    BLACK,
    WHITE,
    RED,
    DARK_RED,
    ORANGE,
    YELLOW,
    GOLD,
    GREEN,
    DARK_GREEN,
    LIME,
    CYAN,
    BLUE,
    SKIN,
    PURPLE,
    PINK,
    GREY,
    DARK_GREY,
    ROCK_TAN,
    ROCK_BROWN,
    ROCK_DARK,
)

PALETTE_MAP = {
    ".": KEY_COLOR,
    "K": BLACK,
    "W": WHITE,
    "R": RED,
    "d": DARK_RED,
    "O": ORANGE,
    "Y": YELLOW,
    "G": GREEN,
    "g": DARK_GREEN,
    "L": LIME,
    "C": CYAN,
    "B": BLUE,
    "S": SKIN,
    "P": PURPLE,
    "p": PINK,
    "M": GREY,
    "m": DARK_GREY,
    "T": ROCK_TAN,
    "N": ROCK_BROWN,
    "n": ROCK_DARK,
    "Z": GOLD,
}


class SpriteSurface:
    def __init__(self, width, height, pixels):
        self.w = width
        self.h = height
        self.pixels = pixels
        self.fb = None
        self._buf = None
        if framebuf is not None:
            buf = bytearray(width * height * 2)
            for idx, col in enumerate(pixels):
                buf[idx * 2] = col & 0xFF
                buf[idx * 2 + 1] = (col >> 8) & 0xFF
            self._buf = buf
            self.fb = framebuf.FrameBuffer(buf, width, height, framebuf.RGB565)

    def draw(self, dst_fb, x, y):
        ix = int(x)
        iy = int(y)
        if self.fb is not None and hasattr(dst_fb, "blit"):
            dst_fb.blit(self.fb, ix, iy, KEY_COLOR)
        else:
            w = self.w
            pxs = self.pixels
            for ry in range(self.h):
                py = iy + ry
                if 0 <= py < 128:
                    row_off = ry * w
                    for rx in range(w):
                        c = pxs[row_off + rx]
                        if c != KEY_COLOR:
                            px = ix + rx
                            if 0 <= px < 128:
                                dst_fb.pixel(px, py, c)


def _from_rows(rows):
    h = len(rows)
    w = len(rows[0])
    px = []
    for r in rows:
        for ch in r:
            px.append(PALETTE_MAP.get(ch, KEY_COLOR))
    return SpriteSurface(w, h, px)


def _flip_rows_x(rows):
    return ["".join(reversed(r)) for r in rows]


# --- Dig Dug (10x10) ---
_DD_WALK_R0 = (
    "..WWWWWW..",
    ".WWBBBBWW.",
    ".WWWWWWWW.",
    "..WWSSSK..",
    "..BBBBBB..",
    ".WWBBBBWW.",
    "..BBBBBB..",
    "..WW..WW..",
    ".RR....RR.",
    "..........",
)

_DD_WALK_R1 = (
    "..WWWWWW..",
    ".WWBBBBWW.",
    ".WWWWWWWW.",
    "..WWSSSK..",
    "..BBBBBB..",
    "..WBBBBWW.",
    "..BBBBBB..",
    "...WWWW...",
    "..RR..RR..",
    "..........",
)

_DD_WALK_U0 = (
    "..WWWWWW..",
    ".WWBBBBWW.",
    ".WWWWWWWW.",
    "..BBBBBB..",
    ".WWBBBBWW.",
    "..BBBBBB..",
    "..WW..WW..",
    "..RR..WW..",
    "......RR..",
    "..........",
)

_DD_WALK_U1 = _flip_rows_x(_DD_WALK_U0)

_DD_WALK_D0 = (
    "..WWWWWW..",
    ".WWBBBBWW.",
    ".WSKSSKSW.",
    "..WSSSSW..",
    ".WWBBBBWW.",
    "..BBBBBB..",
    "..WW..WW..",
    "..RR..WW..",
    "......RR..",
    "..........",
)

_DD_WALK_D1 = _flip_rows_x(_DD_WALK_D0)

# Digging with drill/shovel in front!
_DD_DIG_R0 = (
    "..WWWWWW..",
    ".WWBBBBWW.",
    "..WWSSSK..",
    "..BBBBBB..",
    ".WWBBBBMMR",
    "..BBBBMMRR",
    "..WW..WW..",
    ".RR....RR.",
    "..........",
    "..........",
)

_DD_DIG_R1 = (
    "..WWWWWW..",
    ".WWBBBBWW.",
    "..WWSSSK..",
    "..BBBBBB..",
    "..WBBBMMRY",
    "..BBBBMMR.",
    "...WWWW...",
    "..RR..RR..",
    "..........",
    "..........",
)

_DD_DIG_D0 = (
    "..WWWWWW..",
    ".WWBBBBWW.",
    ".WSKSSKSW.",
    ".WWBBBBWW.",
    "..BBBBBB..",
    "..WWMMWW..",
    "..RRMMRR..",
    "....RR....",
    "....RY....",
    "..........",
)

_DD_DIG_D1 = _flip_rows_x(_DD_DIG_D0)

_DD_DIG_U0 = (
    "....RY....",
    "....RR....",
    "..WWMMWW..",
    ".WWBBBBWW.",
    ".WWWWWWWW.",
    "..BBBBBB..",
    ".WWBBBBWW.",
    "..WW..WW..",
    "..RR..RR..",
    "..........",
)

_DD_DIG_U1 = _flip_rows_x(_DD_DIG_U0)

# Pumping air pose (pushing red/white pump handle)
_DD_PUMP_R0 = (
    "..WWWWWW..",
    ".WWBBBBWW.",
    "..WWSSSK..",
    "..BBBBWRR.",
    ".WWBBBBm..",
    "..BBBBBm..",
    "..WW..WWm.",
    ".RR...RRm.",
    "..........",
    "..........",
)

_DD_PUMP_R1 = (
    "..........",
    "..WWWWWW..",
    ".WWBBBBWW.",
    "..WWSSSK..",
    ".WWBBBWRR.",
    "..BBBBBm..",
    "..WW..WWm.",
    ".RR...RRm.",
    "..........",
    "..........",
)

# Death / Roast / Squish frames
_DD_HIT_0 = (
    "..RRRRRR..",
    ".RRYYYYRR.",
    ".RKOSSOKR.",
    "..OOOOOO..",
    ".RROOOORR.",
    "..OOOOOO..",
    "..YY..YY..",
    ".RR....RR.",
    "..........",
    "..........",
)

_DD_HIT_1 = (
    "..........",
    "..WWWWWW..",
    ".WKWWWWKW.",
    "..BBBBBB..",
    ".WWBBBBWW.",
    ".RRBBBBWW.",
    "..WWWWWW..",
    "..........",
    "..........",
    "..........",
)

_DD_HIT_2 = (
    "..........",
    "..........",
    "..........",
    ".WWBBBBWW.",
    "RWWWWWWWWR",
    ".BBBBBBBB.",
    "..WW..WW..",
    "..........",
    "..........",
    "..........",
)

_DD_SQUISH = (
    "..........",
    ".RRWWWWWRR",
    "WWBBBBBBWW",
    ".WWSSSSWW.",
    "..........",
)

# --- Pooka (10x10 normal, 10x8 ghost, 10x10 / 12x12 / 14x14 inflate) ---
_POOKA_R0 = (
    "..RRRRRR..",
    ".RRRRRRRR.",
    ".RYYYYYYR.",
    "RYWKKYWWKR",
    "RYYYYYYYYR",
    ".RRRRRRRR.",
    ".RRRRRRRR.",
    "..RR..RR..",
    "..YY..YY..",
    "..........",
)

_POOKA_R1 = (
    "..........",
    "..RRRRRR..",
    ".RRRRRRRR.",
    ".RYYYYYYR.",
    "RYWKKYWWKR",
    "RYYYYYYYYR",
    ".RRRRRRRR.",
    "..RRRRRR..",
    ".YY....YY.",
    "..........",
)

_POOKA_GHOST_0 = (
    ".YYYYYYYY.",
    "YWWKKWWKKY",
    "YWWKKWWKKY",
    ".YYYYYYYY.",
    "..RR..RR..",
    "..........",
)

_POOKA_GHOST_1 = (
    ".WWWWWWWW.",
    "WYYKKYYKKW",
    ".YYYYYYYY.",
    "...RRRR...",
    "..........",
    "..........",
)

_POOKA_INF1 = (
    ".RRRRRRRR.",
    "RRRRRRRRRR",
    "RRYYYYYYRR",
    "RYWKKYWWKR",
    "RRYYYYYYRR",
    "RRRRRRRRRR",
    "RRRWRWRRRR",
    "RRRRRRRRRR",
    ".RR....RR.",
    ".YY....YY.",
)

_POOKA_INF2 = (
    "..RRRRRRRR..",
    ".RRRRRRRRRR.",
    "RRRYYYYYYRRR",
    "RRYWWKRYWWKR",
    "RRRYYYYYYRRR",
    "RRRRRRRRRRRR",
    "RRRRWWRWWRRR",
    "RRRRRRRRRRRR",
    "RRRRRRRRRRRR",
    ".RRRRRRRRRR.",
    "..YY....YY..",
    "............",
)

_POOKA_INF3 = (
    "...RRRRRRRR...",
    ".RRRRRRRRRRRR.",
    ".RRRYYYYYYRRR.",
    "RRRYWWKRYWWKRR",
    "RRRRYYYYYYRRRR",
    "RRRRROOOORRRRR",
    "RRRRWWRRWWRRRR",
    "RRRRROOOORRRRR",
    "RRRRRRRRRRRRRR",
    ".RRRRRRRRRRRR.",
    ".RRRRRRRRRRRR.",
    "..RRR....RRR..",
    "..YY......YY..",
    "..............",
)

_POOKA_POP = (
    ".R..Y....Y..R.",
    "..RR.WWWW.RR..",
    "...RWWYYWWR...",
    ".YYWWKRRKWWYY.",
    "..RWWYYYYWWR..",
    "...RWWRRWWR...",
    "..RR.WWWW.RR..",
    ".R..Y....Y..R.",
    "..............",
    "..............",
)

_POOKA_SQUISH = (
    ".RYYYYYYR.",
    "RRRRRRRRRR",
    "YYRRRRRRYY",
    "..........",
)

# --- Fygar (10x10 green winged dragon + fire warning + 3-tile fire stream) ---
_FYGAR_R0 = (
    ".O.O......",
    ".GGGGGG...",
    "GGWWWWGGG.",
    "GWWGGGGWKG",
    "GWWGGGGGGG",
    ".GGGGGGORR",
    ".GGGGGGGG.",
    "..GG..GG..",
    "..OO..OO..",
    "..........",
)

_FYGAR_R1 = (
    "..O.O.....",
    ".GGGGGG...",
    "GGGGGGGG..",
    "GGGGGGGWKG",
    "GWWWWGGGGG",
    "GWWGGGGORR",
    ".GGGGGGGG.",
    "...GGGG...",
    "..OO..OO..",
    "..........",
)

_FYGAR_WARN_R = (
    ".Y.Y..W...",
    ".OOOOOO...",
    "OOWWWWOOO.",
    "OWWOOOOWKO",
    "OWWOOOOOYR",
    ".OOOOOORRY",
    ".OOOOOOOO.",
    "..YY..YY..",
    "..RR..RR..",
    "..........",
)

_FYGAR_GHOST_0 = (
    ".GGGGGGGG.",
    "GWWKKWWKKG",
    ".GGGGGGGG.",
    "..OO..OO..",
    "..........",
    "..........",
)

_FYGAR_GHOST_1 = (
    ".LLLLLLLL.",
    "LWWKKWWKKL",
    "..GGGGGG..",
    "...OOOO...",
    "..........",
    "..........",
)

_FYGAR_INF1 = (
    ".O.O..O...",
    "GGGGGGGGGG",
    "GGWWWWGGGG",
    "GWWGGGGWKG",
    "GGGGGGGGGG",
    "GGGLGLGGGG",
    "GGGGGGGGGG",
    "GGGGGGGGGG",
    ".OO....OO.",
    "..........",
)

_FYGAR_INF2 = (
    "..O..O..O...",
    ".GGGGGGGGGG.",
    "GGGWWWWGGGGG",
    "GGWWGGGGWKGG",
    "GGGGGGGGGGGG",
    "GGGLLGGLLGGG",
    "GGGGGGGGGGGG",
    "GGGLLLLLLGGG",
    ".GGGGGGGGGG.",
    "..GGGGGGGG..",
    "..OO....OO..",
    "............",
)

_FYGAR_INF3 = (
    "...O..O..O....",
    ".GGGGGGGGGGGG.",
    ".GGGWWWWGGGGG.",
    "GGGWWGGGGWKGGG",
    "GGGGGGGGGGGGGG",
    "GGGGLLLLLLGGGG",
    "GGGLWWGGWWLGGG",
    "GGGGLLLLLLGGGG",
    "GGGGGGGGGGGGGG",
    ".GGGGGGGGGGGG.",
    "..GGGGGGGGGG..",
    "..OO......OO..",
    "..............",
    "..............",
)

_FYGAR_POP = (
    ".G..Y....O..G.",
    "..GG.WWWW.GG..",
    "...GWWLLWWG...",
    ".OOWWKGGKWWOO.",
    "..GWWLLLLWWG..",
    "...GWWGGWWG...",
    "..GG.WWWW.GG..",
    ".O..Y....G..O.",
    "..............",
    "..............",
)

_FYGAR_SQUISH = (
    "O.WWWW..O.",
    "GGGGGGGGGG",
    "OOGGGGGGOO",
    "..........",
)

# Fire breath segments (8x8 each: base, mid, tip facing RIGHT)
_FIRE_BASE_R = (
    "....RR..",
    "..RROORR",
    "RROOYYOO",
    "OOYYWWYY",
    "OOYYWWYY",
    "RROOYYOO",
    "..RROORR",
    "....RR..",
)

_FIRE_MID_R = (
    ".R..RR..",
    "ROOOOOOR",
    "OOYYYYOO",
    "YYWWWWYY",
    "YYWWWWYY",
    "OOYYYYOO",
    "ROOOOOOR",
    ".R..RR..",
)

_FIRE_TIP_R = (
    "..RR....",
    ".ROORR..",
    "OOYYYYR.",
    "YYWWWWRR",
    "YYWWWWRR",
    "OOYYYYR.",
    ".ROORR..",
    "..RR....",
)

# --- Rocks (10x10) ---
_ROCK_IDLE = (
    "..NNNNNN..",
    ".NNTTTTNN.",
    "NTTNNNNTTN",
    "NTNNNNNNTN",
    "NNNNnNNNNN",
    "NNNnnNNNNT",
    "NNnNNNNNNN",
    ".NNNNnnNN.",
    "..nnnnnn..",
    "..........",
)

_ROCK_CRACK = (
    "..NN..NN..",
    ".NTT..TTN.",
    "NTNN..NNTN",
    "NNN....NNN",
    "NN..nn..NN",
    "N..nnnn..N",
    ".NNn..nNN.",
    "..nn..nn..",
    "..........",
    "..........",
)

_ROCK_RUBBLE = (
    "..........",
    "..........",
    ".NN....TT.",
    "NTTN..NNNN",
    ".nn..NNnn.",
    "....nn....",
    "..........",
    "..........",
)

# --- 11 Bonus Vegetables (10x10) ---
_VEGGIE_ROWS = {
    "carrot": (
        "......GG..",
        ".....GGGG.",
        "....OOOG..",
        "...OOOOO..",
        "..OOOOO...",
        "..OOOO....",
        ".OOOO.....",
        ".OOO......",
        "OO........",
        "..........",
    ),
    "rutabaga": (
        "...GGGG...",
        "..G.GG.G..",
        "...WWWW...",
        "..WPPPPW..",
        ".WWWWWWWW.",
        ".WWWWWWWW.",
        "..WWWWWW..",
        "...WWWW...",
        "....WW....",
        "..........",
    ),
    "mushroom": (
        "..RRRRRR..",
        ".RRWRRWRR.",
        "RRRRWWWRRR",
        "RWRRRRRRWR",
        "RRRRRRRRRR",
        "...WWWW...",
        "...WSSW...",
        "...WWWW...",
        "....WW....",
        "..........",
    ),
    "cucumber": (
        ".......GG.",
        "......GGG.",
        ".....GGGG.",
        "....GGLG..",
        "...GGGG...",
        "..GGLG....",
        ".GGGG.....",
        ".GGG......",
        "..........",
        "..........",
    ),
    "eggplant": (
        "....GGG...",
        "...GGGG...",
        "...PPPP...",
        "..PPPPPP..",
        ".PPWPPPPP.",
        ".PPPPPPPP.",
        ".PPPPPPPP.",
        "..PPPPPP..",
        "...PPPP...",
        "..........",
    ),
    "pepper": (
        "....GG....",
        "...GGGG...",
        "..GGGGGG..",
        ".GGWGGGGG.",
        ".GGGGGGGG.",
        ".GGGGGGGG.",
        "..GGGGGG..",
        "..GG..GG..",
        "..........",
        "..........",
    ),
    "tomato": (
        "...GGGG...",
        "..GGRRGG..",
        ".RRRRRRRR.",
        ".RRWRRRRR.",
        "RRRRRRRRRR",
        "RRRRRRRRRR",
        ".RRRRRRRR.",
        "..RRRRRR..",
        "..........",
        "..........",
    ),
    "garlic": (
        "....GG....",
        "....WW....",
        "...WWWW...",
        "..WWWWWW..",
        ".WWmWWmWW.",
        ".WWmWWmWW.",
        ".WWWWWWWW.",
        "..WWWWWW..",
        "..........",
        "..........",
    ),
    "watermelon": (
        "..........",
        "....RR....",
        "...RRRR...",
        "..RRKRRR..",
        ".RRRRKRRR.",
        "RRRRRRRRRR",
        "LLLLLLLLLL",
        ".GGGGGGGG.",
        "..........",
        "..........",
    ),
    "galaxian": (
        "....YY....",
        "...YYYY...",
        "..RRYYRR..",
        ".RRRYYRRR.",
        "BBBRYYRBBB",
        "BBYYYYYYBB",
        "B.RR..RR.B",
        "..R....R..",
        "..........",
        "..........",
    ),
    "pineapple": (
        "..G.GG.G..",
        "...GGGG...",
        "..ZZZZZZ..",
        ".ZZOZZOZZ.",
        ".OZZOZZOZ.",
        ".ZZOZZOZZ.",
        ".OZZOZZOZ.",
        "..ZZZZZZ..",
        "...ZZZZ...",
        "..........",
    ),
}

# --- HUD & Sky Icons ---
_LIFE_ICON = (
    ".WWWW.",
    "WBBBBW",
    "WWWWWW",
    "WSSSKW",
    ".BBBB.",
    ".W..W.",
)

_FLOWER_SMALL = (
    ".RRR.",
    "RWYWR",
    ".RRR.",
    "..G..",
    ".GGG.",
    "..G..",
    "..G..",
)

_FLOWER_BIG = (
    ".RRRRR.",
    "RRYYYRR",
    "RYWWWYr".replace("r", "R"),
    "RRYYYRR",
    ".RRRRR.",
    "...G...",
    ".GGGGG.",
    "..GGG..",
    "...G...",
)


class SpriteBank:
    def __init__(self):
        # Dig Dug walk [dir][frame]
        r0 = _from_rows(_DD_WALK_R0)
        r1 = _from_rows(_DD_WALK_R1)
        l0 = _from_rows(_flip_rows_x(_DD_WALK_R0))
        l1 = _from_rows(_flip_rows_x(_DD_WALK_R1))
        d0 = _from_rows(_DD_WALK_D0)
        d1 = _from_rows(_DD_WALK_D1)
        u0 = _from_rows(_DD_WALK_U0)
        u1 = _from_rows(_DD_WALK_U1)
        self.dd_walk = ((r0, r1), (d0, d1), (l0, l1), (u0, u1))

        # Dig Dug digging [dir][frame]
        dr0 = _from_rows(_DD_DIG_R0)
        dr1 = _from_rows(_DD_DIG_R1)
        dl0 = _from_rows(_flip_rows_x(_DD_DIG_R0))
        dl1 = _from_rows(_flip_rows_x(_DD_DIG_R1))
        dd0 = _from_rows(_DD_DIG_D0)
        dd1 = _from_rows(_DD_DIG_D1)
        du0 = _from_rows(_DD_DIG_U0)
        du1 = _from_rows(_DD_DIG_U1)
        self.dd_dig = ((dr0, dr1), (dd0, dd1), (dl0, dl1), (du0, du1))

        # Dig Dug pumping [dir][frame]
        pr0 = _from_rows(_DD_PUMP_R0)
        pr1 = _from_rows(_DD_PUMP_R1)
        pl0 = _from_rows(_flip_rows_x(_DD_PUMP_R0))
        pl1 = _from_rows(_flip_rows_x(_DD_PUMP_R1))
        self.dd_pump = ((pr0, pr1), (d0, d1), (pl0, pl1), (u0, u1))

        self.dd_hit = (
            _from_rows(_DD_HIT_0),
            _from_rows(_DD_HIT_1),
            _from_rows(_DD_HIT_2),
        )
        self.dd_squish = _from_rows(_DD_SQUISH)

        # Pooka
        self.pooka_walk_r = (_from_rows(_POOKA_R0), _from_rows(_POOKA_R1))
        self.pooka_walk_l = (
            _from_rows(_flip_rows_x(_POOKA_R0)),
            _from_rows(_flip_rows_x(_POOKA_R1)),
        )
        self.pooka_ghost = (_from_rows(_POOKA_GHOST_0), _from_rows(_POOKA_GHOST_1))
        self.pooka_inf = (
            _from_rows(_POOKA_INF1),
            _from_rows(_POOKA_INF2),
            _from_rows(_POOKA_INF3),
            _from_rows(_POOKA_POP),
        )
        self.pooka_squish = _from_rows(_POOKA_SQUISH)

        # Fygar
        self.fygar_walk_r = (_from_rows(_FYGAR_R0), _from_rows(_FYGAR_R1))
        self.fygar_walk_l = (
            _from_rows(_flip_rows_x(_FYGAR_R0)),
            _from_rows(_flip_rows_x(_FYGAR_R1)),
        )
        self.fygar_warn_r = _from_rows(_FYGAR_WARN_R)
        self.fygar_warn_l = _from_rows(_flip_rows_x(_FYGAR_WARN_R))
        self.fygar_ghost = (_from_rows(_FYGAR_GHOST_0), _from_rows(_FYGAR_GHOST_1))
        self.fygar_inf = (
            _from_rows(_FYGAR_INF1),
            _from_rows(_FYGAR_INF2),
            _from_rows(_FYGAR_INF3),
            _from_rows(_FYGAR_POP),
        )
        self.fygar_squish = _from_rows(_FYGAR_SQUISH)

        # Fire segments
        self.fire_r = (
            _from_rows(_FIRE_BASE_R),
            _from_rows(_FIRE_MID_R),
            _from_rows(_FIRE_TIP_R),
        )
        self.fire_l = (
            _from_rows(_flip_rows_x(_FIRE_BASE_R)),
            _from_rows(_flip_rows_x(_FIRE_MID_R)),
            _from_rows(_flip_rows_x(_FIRE_TIP_R)),
        )

        # Rocks
        self.rock_idle = _from_rows(_ROCK_IDLE)
        self.rock_crack = _from_rows(_ROCK_CRACK)
        self.rock_rubble = _from_rows(_ROCK_RUBBLE)

        # Vegetables
        self.veggies = {}
        for k, rows in _VEGGIE_ROWS.items():
            self.veggies[k] = _from_rows(rows)

        # HUD & Flowers
        self.life_icon = _from_rows(_LIFE_ICON)
        self.flower_small = _from_rows(_FLOWER_SMALL)
        self.flower_big = _from_rows(_FLOWER_BIG)


# Crisp 3x5 arcade pixel font for compact HUD numbers & floating score popups
MINI_GLYPHS = {
    "0": (0b111, 0b101, 0b101, 0b101, 0b111),
    "1": (0b010, 0b110, 0b010, 0b010, 0b111),
    "2": (0b111, 0b001, 0b111, 0b100, 0b111),
    "3": (0b111, 0b001, 0b111, 0b001, 0b111),
    "4": (0b101, 0b101, 0b111, 0b001, 0b001),
    "5": (0b111, 0b100, 0b111, 0b001, 0b111),
    "6": (0b111, 0b100, 0b111, 0b101, 0b111),
    "7": (0b111, 0b001, 0b010, 0b010, 0b010),
    "8": (0b111, 0b101, 0b111, 0b101, 0b111),
    "9": (0b111, 0b101, 0b111, 0b001, 0b111),
    "A": (0b010, 0b101, 0b111, 0b101, 0b101),
    "B": (0b110, 0b101, 0b110, 0b101, 0b110),
    "C": (0b111, 0b100, 0b100, 0b100, 0b111),
    "D": (0b110, 0b101, 0b101, 0b101, 0b110),
    "E": (0b111, 0b100, 0b110, 0b100, 0b111),
    "F": (0b111, 0b100, 0b110, 0b100, 0b100),
    "G": (0b111, 0b100, 0b101, 0b101, 0b111),
    "H": (0b101, 0b101, 0b111, 0b101, 0b101),
    "I": (0b111, 0b010, 0b010, 0b010, 0b111),
    "K": (0b101, 0b110, 0b100, 0b110, 0b101),
    "L": (0b100, 0b100, 0b100, 0b100, 0b111),
    "M": (0b101, 0b111, 0b111, 0b101, 0b101),
    "N": (0b111, 0b101, 0b101, 0b101, 0b101),
    "O": (0b111, 0b101, 0b101, 0b101, 0b111),
    "P": (0b111, 0b101, 0b111, 0b100, 0b100),
    "R": (0b110, 0b101, 0b110, 0b101, 0b101),
    "S": (0b111, 0b100, 0b111, 0b001, 0b111),
    "T": (0b111, 0b010, 0b010, 0b010, 0b010),
    "U": (0b101, 0b101, 0b101, 0b101, 0b111),
    "V": (0b101, 0b101, 0b101, 0b101, 0b010),
    "W": (0b101, 0b101, 0b111, 0b111, 0b101),
    "X": (0b101, 0b101, 0b010, 0b101, 0b101),
    "Y": (0b101, 0b101, 0b010, 0b010, 0b010),
    "!": (0b010, 0b010, 0b010, 0b000, 0b010),
    ":": (0b000, 0b010, 0b000, 0b010, 0b000),
    "-": (0b000, 0b000, 0b111, 0b000, 0b000),
    "+": (0b000, 0b010, 0b111, 0b010, 0b000),
    "/": (0b001, 0b001, 0b010, 0b100, 0b100),
}


def draw_mini_text(fb, text, x, y, color, shadow_color=None):
    cx = int(x)
    cy = int(y)
    for ch in text:
        if ch == " ":
            cx += 3
            continue
        rows = MINI_GLYPHS.get(ch)
        if rows is not None:
            if shadow_color is not None:
                for ry, bits in enumerate(rows):
                    py = cy + ry + 1
                    if 0 <= py < 128:
                        if bits & 4:
                            fb.pixel(cx + 1, py, shadow_color)
                        if bits & 2:
                            fb.pixel(cx + 2, py, shadow_color)
                        if bits & 1:
                            fb.pixel(cx + 3, py, shadow_color)
            for ry, bits in enumerate(rows):
                py = cy + ry
                if 0 <= py < 128:
                    if bits & 4 and 0 <= cx < 128:
                        fb.pixel(cx, py, color)
                    if bits & 2 and 0 <= cx + 1 < 128:
                        fb.pixel(cx + 1, py, color)
                    if bits & 1 and 0 <= cx + 2 < 128:
                        fb.pixel(cx + 2, py, color)
        cx += 4


def mini_text_width(text):
    if not text:
        return 0
    w = 0
    for ch in text:
        w += 3 if ch == " " else 4
    return max(0, w - 1)

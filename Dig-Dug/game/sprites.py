# Compact RGB565 pixel-art sprites & 3x5 arcade bitmap font for Dig-Dug on Thumby Color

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
    def __init__(self, rows, flip_x=False):
        h = len(rows)
        w = len(rows[0])
        self.w = w
        self.h = h
        buf = bytearray(w * h * 2)
        pmap = PALETTE_MAP
        kcol = KEY_COLOR
        idx = 0
        if flip_x:
            for r in rows:
                for rx in range(w - 1, -1, -1):
                    col = pmap.get(r[rx], kcol)
                    buf[idx] = col & 0xFF
                    buf[idx + 1] = (col >> 8) & 0xFF
                    idx += 2
        else:
            for r in rows:
                for ch in r:
                    col = pmap.get(ch, kcol)
                    buf[idx] = col & 0xFF
                    buf[idx + 1] = (col >> 8) & 0xFF
                    idx += 2
        self._buf = buf
        if framebuf is not None:
            self.fb = framebuf.FrameBuffer(buf, w, h, framebuf.RGB565)
        else:
            self.fb = None

    def draw(self, dst_fb, x, y):
        ix = int(x)
        iy = int(y)
        if self.fb is not None and hasattr(dst_fb, "blit"):
            dst_fb.blit(self.fb, ix, iy, KEY_COLOR)
        else:
            w = self.w
            buf = self._buf
            kcol = KEY_COLOR
            for ry in range(self.h):
                py = iy + ry
                if 0 <= py < 128:
                    row_off = ry * w * 2
                    for rx in range(w):
                        bi = row_off + rx * 2
                        c = buf[bi] | (buf[bi + 1] << 8)
                        if c != kcol:
                            px = ix + rx
                            if 0 <= px < 128:
                                dst_fb.pixel(px, py, c)


def _S(rows, flip_x=False):
    return SpriteSurface(rows, flip_x)


def _populate_bank(bank):
    dd_r0 = (
        "..WWWWWW..", ".WWBBBBWW.", ".WWWWWWWW.", "..WWSSSK..", "..BBBBBB..",
        ".WWBBBBWW.", "..BBBBBB..", "..WW..WW..", ".RR....RR.", "..........",
    )
    dd_r1 = (
        "..WWWWWW..", ".WWBBBBWW.", ".WWWWWWWW.", "..WWSSSK..", "..BBBBBB..",
        "..WBBBBWW.", "..BBBBBB..", "...WWWW...", "..RR..RR..", "..........",
    )
    dd_u0 = (
        "..WWWWWW..", ".WWBBBBWW.", ".WWWWWWWW.", "..BBBBBB..", ".WWBBBBWW.",
        "..BBBBBB..", "..WW..WW..", "..RR..WW..", "......RR..", "..........",
    )
    dd_d0 = (
        "..WWWWWW..", ".WWBBBBWW.", ".WSKSSKSW.", "..WSSSSW..", ".WWBBBBWW.",
        "..BBBBBB..", "..WW..WW..", "..RR..WW..", "......RR..", "..........",
    )
    r0, r1 = _S(dd_r0), _S(dd_r1)
    l0, l1 = _S(dd_r0, True), _S(dd_r1, True)
    d0, d1 = _S(dd_d0), _S(dd_d0, True)
    u0, u1 = _S(dd_u0), _S(dd_u0, True)
    bank.dd_walk = ((r0, r1), (d0, d1), (l0, l1), (u0, u1))

    dig_r0 = (
        "..WWWWWW..", ".WWBBBBWW.", "..WWSSSK..", "..BBBBBB..", ".WWBBBBMMR",
        "..BBBBMMRR", "..WW..WW..", ".RR....RR.", "..........", "..........",
    )
    dig_r1 = (
        "..WWWWWW..", ".WWBBBBWW.", "..WWSSSK..", "..BBBBBB..", "..WBBBMMRY",
        "..BBBBMMR.", "...WWWW...", "..RR..RR..", "..........", "..........",
    )
    dig_d0 = (
        "..WWWWWW..", ".WWBBBBWW.", ".WSKSSKSW.", ".WWBBBBWW.", "..BBBBBB..",
        "..WWMMWW..", "..RRMMRR..", "....RR....", "....RY....", "..........",
    )
    dig_u0 = (
        "....RY....", "....RR....", "..WWMMWW..", ".WWBBBBWW.", ".WWWWWWWW.",
        "..BBBBBB..", ".WWBBBBWW.", "..WW..WW..", "..RR..RR..", "..........",
    )
    bank.dd_dig = (
        (_S(dig_r0), _S(dig_r1)),
        (_S(dig_d0), _S(dig_d0, True)),
        (_S(dig_r0, True), _S(dig_r1, True)),
        (_S(dig_u0), _S(dig_u0, True)),
    )

    pmp_r0 = (
        "..WWWWWW..", ".WWBBBBWW.", "..WWSSSK..", "..BBBBWRR.", ".WWBBBBm..",
        "..BBBBBm..", "..WW..WWm.", ".RR...RRm.", "..........", "..........",
    )
    pmp_r1 = (
        "..........", "..WWWWWW..", ".WWBBBBWW.", "..WWSSSK..", ".WWBBBWRR.",
        "..BBBBBm..", "..WW..WWm.", ".RR...RRm.", "..........", "..........",
    )
    bank.dd_pump = (
        (_S(pmp_r0), _S(pmp_r1)),
        (d0, d1),
        (_S(pmp_r0, True), _S(pmp_r1, True)),
        (u0, u1),
    )

    bank.dd_hit = (
        _S((
            "..RRRRRR..", ".RRYYYYRR.", ".RKOSSOKR.", "..OOOOOO..", ".RROOOORR.",
            "..OOOOOO..", "..YY..YY..", ".RR....RR.", "..........", "..........",
        )),
        _S((
            "..........", "..WWWWWW..", ".WKWWWWKW.", "..BBBBBB..", ".WWBBBBWW.",
            ".RRBBBBWW.", "..WWWWWW..", "..........", "..........", "..........",
        )),
        _S((
            "..........", "..........", "..........", ".WWBBBBWW.", "RWWWWWWWWR",
            ".BBBBBBBB.", "..WW..WW..", "..........", "..........", "..........",
        )),
    )
    bank.dd_squish = _S((
        "..........", ".RRWWWWWRR", "WWBBBBBBWW", ".WWSSSSWW.", "..........",
    ))

    # Pooka
    pk0 = (
        "..RRRRRR..", ".RRRRRRRR.", ".RYYYYYYR.", "RYWKKYWWKR", "RYYYYYYYYR",
        ".RRRRRRRR.", ".RRRRRRRR.", "..RR..RR..", "..YY..YY..", "..........",
    )
    pk1 = (
        "..........", "..RRRRRR..", ".RRRRRRRR.", ".RYYYYYYR.", "RYWKKYWWKR",
        "RYYYYYYYYR", ".RRRRRRRR.", "..RRRRRR..", ".YY....YY.", "..........",
    )
    bank.pooka_walk_r = (_S(pk0), _S(pk1))
    bank.pooka_walk_l = (_S(pk0, True), _S(pk1, True))
    bank.pooka_ghost = (
        _S((".YYYYYYYY.", "YWWKKWWKKY", "YWWKKWWKKY", ".YYYYYYYY.", "..RR..RR..", "..........")),
        _S((".WWWWWWWW.", "WYYKKYYKKW", ".YYYYYYYY.", "...RRRR...", "..........", "..........")),
    )
    bank.pooka_inf = (
        _S((
            ".RRRRRRRR.", "RRRRRRRRRR", "RRYYYYYYRR", "RYWKKYWWKR", "RRYYYYYYRR",
            "RRRRRRRRRR", "RRRWRWRRRR", "RRRRRRRRRR", ".RR....RR.", ".YY....YY.",
        )),
        _S((
            "..RRRRRRRR..", ".RRRRRRRRRR.", "RRRYYYYYYRRR", "RRYWWKRYWWKR", "RRRYYYYYYRRR",
            "RRRRRRRRRRRR", "RRRRWWRWWRRR", "RRRRRRRRRRRR", "RRRRRRRRRRRR", ".RRRRRRRRRR.",
            "..YY....YY..", "............",
        )),
        _S((
            "...RRRRRRRR...", ".RRRRRRRRRRRR.", ".RRRYYYYYYRRR.", "RRRYWWKRYWWKRR",
            "RRRRYYYYYYRRRR", "RRRRROOOORRRRR", "RRRRWWRRWWRRRR", "RRRRROOOORRRRR",
            "RRRRRRRRRRRRRR", ".RRRRRRRRRRRR.", ".RRRRRRRRRRRR.", "..RRR....RRR..",
            "..YY......YY..", "..............",
        )),
        _S((
            ".R..Y....Y..R.", "..RR.WWWW.RR..", "...RWWYYWWR...", ".YYWWKRRKWWYY.",
            "..RWWYYYYWWR..", "...RWWRRWWR...", "..RR.WWWW.RR..", ".R..Y....Y..R.",
            "..............", "..............",
        )),
    )
    bank.pooka_squish = _S((".RYYYYYYR.", "RRRRRRRRRR", "YYRRRRRRYY", ".........."))

    # Fygar
    fy0 = (
        ".O.O......", ".GGGGGG...", "GGWWWWGGG.", "GWWGGGGWKG", "GWWGGGGGGG",
        ".GGGGGGORR", ".GGGGGGGG.", "..GG..GG..", "..OO..OO..", "..........",
    )
    fy1 = (
        "..O.O.....", ".GGGGGG...", "GGGGGGGG..", "GGGGGGGWKG", "GWWWWGGGGG",
        "GWWGGGGORR", ".GGGGGGGG.", "...GGGG...", "..OO..OO..", "..........",
    )
    fy_warn = (
        ".Y.Y..W...", ".OOOOOO...", "OOWWWWOOO.", "OWWOOOOWKO", "OWWOOOOOYR",
        ".OOOOOORRY", ".OOOOOOOO.", "..YY..YY..", "..RR..RR..", "..........",
    )
    bank.fygar_walk_r = (_S(fy0), _S(fy1))
    bank.fygar_walk_l = (_S(fy0, True), _S(fy1, True))
    bank.fygar_warn_r = _S(fy_warn)
    bank.fygar_warn_l = _S(fy_warn, True)
    bank.fygar_ghost = (
        _S((".GGGGGGGG.", "GWWKKWWKKG", ".GGGGGGGG.", "..OO..OO..", "..........", "..........")),
        _S((".LLLLLLLL.", "LWWKKWWKKL", "..GGGGGG..", "...OOOO...", "..........", "..........")),
    )
    bank.fygar_inf = (
        _S((
            ".O.O..O...", "GGGGGGGGGG", "GGWWWWGGGG", "GWWGGGGWKG", "GGGGGGGGGG",
            "GGGLGLGGGG", "GGGGGGGGGG", "GGGGGGGGGG", ".OO....OO.", "..........",
        )),
        _S((
            "..O..O..O...", ".GGGGGGGGGG.", "GGGWWWWGGGGG", "GGWWGGGGWKGG", "GGGGGGGGGGGG",
            "GGGLLGGLLGGG", "GGGGGGGGGGGG", "GGGLLLLLLGGG", ".GGGGGGGGGG.", "..GGGGGGGG..",
            "..OO....OO..", "............",
        )),
        _S((
            "...O..O..O....", ".GGGGGGGGGGGG.", ".GGGWWWWGGGGG.", "GGGWWGGGGWKGGG",
            "GGGGGGGGGGGGGG", "GGGGLLLLLLGGGG", "GGGLWWGGWWLGGG", "GGGGLLLLLLGGGG",
            "GGGGGGGGGGGGGG", ".GGGGGGGGGGGG.", "..GGGGGGGGGG..", "..OO......OO..",
            "..............", "..............",
        )),
        _S((
            ".G..Y....O..G.", "..GG.WWWW.GG..", "...GWWLLWWG...", ".OOWWKGGKWWOO.",
            "..GWWLLLLWWG..", "...GWWGGWWG...", "..GG.WWWW.GG..", ".O..Y....G..O.",
            "..............", "..............",
        )),
    )
    bank.fygar_squish = _S(("O.WWWW..O.", "GGGGGGGGGG", "OOGGGGGGOO", ".........."))

    # Fire breath segments (8x8)
    fb0 = ("....RR..", "..RROORR", "RROOYYOO", "OOYYWWYY", "OOYYWWYY", "RROOYYOO", "..RROORR", "....RR..")
    fb1 = (".R..RR..", "ROOOOOOR", "OOYYYYOO", "YYWWWWYY", "YYWWWWYY", "OOYYYYOO", "ROOOOOOR", ".R..RR..")
    fb2 = ("..RR....", ".ROORR..", "OOYYYYR.", "YYWWWWRR", "YYWWWWRR", "OOYYYYR.", ".ROORR..", "..RR....")
    bank.fire_r = (_S(fb0), _S(fb1), _S(fb2))
    bank.fire_l = (_S(fb0, True), _S(fb1, True), _S(fb2, True))

    # Rocks
    bank.rock_idle = _S((
        "..NNNNNN..", ".NNTTTTNN.", "NTTNNNNTTN", "NTNNNNNNTN", "NNNNnNNNNN",
        "NNNnnNNNNT", "NNnNNNNNNN", ".NNNNnnNN.", "..nnnnnn..", "..........",
    ))
    bank.rock_crack = _S((
        "..NN..NN..", ".NTT..TTN.", "NTNN..NNTN", "NNN....NNN", "NN..nn..NN",
        "N..nnnn..N", ".NNn..nNN.", "..nn..nn..", "..........", "..........",
    ))
    bank.rock_rubble = _S((
        "..........", "..........", ".NN....TT.", "NTTN..NNNN",
        ".nn..NNnn.", "....nn....", "..........", "..........",
    ))

    # 11 Bonus Vegetables
    bank.veggies = {
        "carrot": _S((
            "......GG..", ".....GGGG.", "....OOOG..", "...OOOOO..", "..OOOOO...",
            "..OOOO....", ".OOOO.....", ".OOO......", "OO........", "..........",
        )),
        "rutabaga": _S((
            "...GGGG...", "..G.GG.G..", "...WWWW...", "..WPPPPW..", ".WWWWWWWW.",
            ".WWWWWWWW.", "..WWWWWW..", "...WWWW...", "....WW....", "..........",
        )),
        "mushroom": _S((
            "..RRRRRR..", ".RRWRRWRR.", "RRRRWWWRRR", "RWRRRRRRWR", "RRRRRRRRRR",
            "...WWWW...", "...WSSW...", "...WWWW...", "....WW....", "..........",
        )),
        "cucumber": _S((
            ".......GG.", "......GGG.", ".....GGGG.", "....GGLG..", "...GGGG...",
            "..GGLG....", ".GGGG.....", ".GGG......", "..........", "..........",
        )),
        "eggplant": _S((
            "....GGG...", "...GGGG...", "...PPPP...", "..PPPPPP..", ".PPWPPPPP.",
            ".PPPPPPPP.", ".PPPPPPPP.", "..PPPPPP..", "...PPPP...", "..........",
        )),
        "pepper": _S((
            "....GG....", "...GGGG...", "..GGGGGG..", ".GGWGGGGG.", ".GGGGGGGG.",
            ".GGGGGGGG.", "..GGGGGG..", "..GG..GG..", "..........", "..........",
        )),
        "tomato": _S((
            "...GGGG...", "..GGRRGG..", ".RRRRRRRR.", ".RRWRRRRR.", "RRRRRRRRRR",
            "RRRRRRRRRR", ".RRRRRRRR.", "..RRRRRR..", "..........", "..........",
        )),
        "garlic": _S((
            "....GG....", "....WW....", "...WWWW...", "..WWWWWW..", ".WWmWWmWW.",
            ".WWmWWmWW.", ".WWWWWWWW.", "..WWWWWW..", "..........", "..........",
        )),
        "watermelon": _S((
            "..........", "....RR....", "...RRRR...", "..RRKRRR..", ".RRRRKRRR.",
            "RRRRRRRRRR", "LLLLLLLLLL", ".GGGGGGGG.", "..........", "..........",
        )),
        "galaxian": _S((
            "....YY....", "...YYYY...", "..RRYYRR..", ".RRRYYRRR.", "BBBRYYRBBB",
            "BBYYYYYYBB", "B.RR..RR.B", "..R....R..", "..........", "..........",
        )),
        "pineapple": _S((
            "..G.GG.G..", "...GGGG...", "..ZZZZZZ..", ".ZZOZZOZZ.", ".OZZOZZOZ.",
            ".ZZOZZOZZ.", ".OZZOZZOZ.", "..ZZZZZZ..", "...ZZZZ...", "..........",
        )),
    }

    bank.life_icon = _S((".WWWW.", "WBBBBW", "WWWWWW", "WSSSKW", ".BBBB.", ".W..W."))
    bank.flower_small = _S((".RRR.", "RWYWR", ".RRR.", "..G..", ".GGG.", "..G..", "..G.."))
    bank.flower_big = _S((
        ".RRRRR.", "RRYYYRR", "RYWWWYR", "RRYYYRR", ".RRRRR.", "...G...", ".GGGGG.", "..GGG..", "...G...",
    ))


class SpriteBank:
    _shared = None

    def __new__(cls):
        if cls._shared is None:
            inst = super().__new__(cls)
            _populate_bank(inst)
            cls._shared = inst
        return cls._shared

    def __init__(self):
        pass


MINI_GLYPHS = {
    "0": (7, 5, 5, 5, 7),
    "1": (2, 6, 2, 2, 7),
    "2": (7, 1, 7, 4, 7),
    "3": (7, 1, 7, 1, 7),
    "4": (5, 5, 7, 1, 1),
    "5": (7, 4, 7, 1, 7),
    "6": (7, 4, 7, 5, 7),
    "7": (7, 1, 2, 2, 2),
    "8": (7, 5, 7, 5, 7),
    "9": (7, 5, 7, 1, 7),
    "A": (2, 5, 7, 5, 5),
    "B": (6, 5, 6, 5, 6),
    "C": (7, 4, 4, 4, 7),
    "D": (6, 5, 5, 5, 6),
    "E": (7, 4, 6, 4, 7),
    "F": (7, 4, 6, 4, 4),
    "G": (7, 4, 5, 5, 7),
    "H": (5, 5, 7, 5, 5),
    "I": (7, 2, 2, 2, 7),
    "K": (5, 6, 4, 6, 5),
    "L": (4, 4, 4, 4, 7),
    "M": (5, 7, 7, 5, 5),
    "N": (7, 5, 5, 5, 5),
    "O": (7, 5, 5, 5, 7),
    "P": (7, 5, 7, 4, 4),
    "R": (6, 5, 6, 5, 5),
    "S": (7, 4, 7, 1, 7),
    "T": (7, 2, 2, 2, 2),
    "U": (5, 5, 5, 5, 7),
    "V": (5, 5, 5, 5, 2),
    "W": (5, 5, 7, 7, 5),
    "X": (5, 5, 2, 5, 5),
    "Y": (5, 5, 2, 2, 2),
    "!": (2, 2, 2, 0, 2),
    ":": (0, 2, 0, 2, 0),
    "-": (0, 0, 7, 0, 0),
    "+": (0, 2, 7, 2, 0),
    "/": (1, 1, 2, 4, 4),
}


def draw_mini_text(fb, text, x, y, color, shadow_color=None):
    cx = int(x)
    cy = int(y)
    glyphs = MINI_GLYPHS
    for ch in text:
        if ch == " ":
            cx += 3
            continue
        rows = glyphs.get(ch)
        if rows is not None:
            if shadow_color is not None:
                for ry in range(5):
                    py = cy + ry + 1
                    if 0 <= py < 128:
                        bits = rows[ry]
                        if bits & 4:
                            fb.pixel(cx + 1, py, shadow_color)
                        if bits & 2:
                            fb.pixel(cx + 2, py, shadow_color)
                        if bits & 1:
                            fb.pixel(cx + 3, py, shadow_color)
            for ry in range(5):
                py = cy + ry
                if 0 <= py < 128:
                    bits = rows[ry]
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

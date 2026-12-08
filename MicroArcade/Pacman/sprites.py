# Compact RGB565 pixel-art sprites & 3x5 arcade bitmap font for PAC-MAN
# Supports both FULL view (7x7 sprites on 4x4 maze) and ZOOM view (13x13 1:1 arcade sprites).

try:
    import framebuf
except ImportError:
    framebuf = None

from constants import (
    SCREEN_W,
    SCREEN_H,
    KEY_COLOR,
    BLACK,
    WHITE,
    PAC_YELLOW,
    PAC_GOLD,
    PAC_ORANGE,
    GHOST_COLORS,
    FRIGHT_BLUE,
    FRIGHT_FACE,
    FRIGHT_RED,
    EYE_PUPIL,
    RED,
    DARK_RED,
    GREEN,
    DARK_GREEN,
    BROWN,
    SKY_BLUE,
    GOLD,
    PURPLE,
    INKY_CYAN,
    PINKY_PINK,
    CLYDE_ORANGE,
    DIR_UP,
    DIR_LEFT,
    DIR_DOWN,
    DIR_RIGHT,
    DIR_DX,
    DIR_DY,
)

# Verified 15-bit (3x5) arcade bitmap font: bit 14 is top-left (0,0), bit 0 is bottom-right (2,4)
_FONT_3X5 = {
    " ": 0x0000, "0": 0x7B6F, "1": 0x2C97, "2": 0x73E7, "3": 0x72CF, "4": 0x5BC9,
    "5": 0x79CF, "6": 0x79EF, "7": 0x7252, "8": 0x7BEF, "9": 0x7BCF, "A": 0x2BED,
    "B": 0x6BAE, "C": 0x3923, "D": 0x6B6E, "E": 0x79A7, "F": 0x79A4, "G": 0x396B,
    "H": 0x5BED, "I": 0x7497, "J": 0x126A, "K": 0x5BAD, "L": 0x4927, "M": 0x5FED,
    "N": 0x7B6D, "O": 0x2B6A, "P": 0x6BA4, "Q": 0x2B59, "R": 0x6BAD, "S": 0x388E,
    "T": 0x7492, "U": 0x5B6F, "V": 0x5B6A, "W": 0x5BFD, "X": 0x5AAD, "Y": 0x5A92,
    "Z": 0x72A7, ":": 0x0410, "-": 0x01C0, "!": 0x2482, ".": 0x0002, ",": 0x0014,
    "/": 0x12A4, '"': 0x5A00, "'": 0x2400, "+": 0x05D0, ">": 0x4454, "<": 0x1511,
    "%": 0x52A5, "?": 0x6282, "(": 0x2922, ")": 0x224A,
}


def mini_text_width(text):
    n = len(text)
    if n <= 0:
        return 0
    return n * 4 - 1


# Map ASCII code (ord) -> 15-bit (3x5) glyph mask so draw_mini_text allocates ZERO 1-char strings!
_FONT_ORD = {}
for _k, _v in _FONT_3X5.items():
    _FONT_ORD[ord(_k)] = _v


def draw_mini_text(fb, text, x, y, color):
    ix = int(x)
    iy = int(y)
    fmap = _FONT_ORD
    for i in range(len(text)):
        bits = fmap.get(ord(text[i]))
        if bits:
            for row in range(5):
                py = iy + row
                if 0 <= py < SCREEN_H:
                    rb = (bits >> ((4 - row) * 3)) & 7
                    if rb & 4 and 0 <= ix < SCREEN_W:
                        fb.pixel(ix, py, color)
                    if rb & 2 and 0 <= ix + 1 < SCREEN_W:
                        fb.pixel(ix + 1, py, color)
                    if rb & 1 and 0 <= ix + 2 < SCREEN_W:
                        fb.pixel(ix + 2, py, color)
        ix += 4


def draw_centered_text(fb, text, y, color, shadow=None):
    w = mini_text_width(text)
    x = (SCREEN_W - w) // 2
    if shadow is not None:
        draw_mini_text(fb, text, x + 1, y + 1, shadow)
    draw_mini_text(fb, text, x, y, color)


# Bold 33x6 PAC-MAN arcade marquee logo (scaled 3x -> 99x18 inside 116px marquee!)
LOGO_ROWS = (
    "PPP...AA...CCC....M...M..AA..N..N",
    "P..P.A..A.C.......MM.MM.A..A.NN.N",
    "PPP..AAAA.C....--.M.M.M.AAAA.N.NN",
    "P....A..A.C.......M...M.A..A.N..N",
    "P....A..A.C.......M...M.A..A.N..N",
    "P....A..A..CCC....M...M.A..A.N..N",
)


class SpriteSurface:
    """Compact RGB565 surface using native C framebuf.blit (zero temp string rotation)."""

    def __init__(self, rows, color_map, rot=DIR_RIGHT):
        h = len(rows)
        w = len(rows[0])
        self.w = w
        self.h = h
        buf = bytearray(w * h * 2)
        kcol = KEY_COLOR
        idx = 0
        for y in range(h):
            for x in range(w):
                if rot == DIR_RIGHT:
                    ch = rows[y][x]
                elif rot == DIR_LEFT:
                    ch = rows[y][w - 1 - x]
                elif rot == DIR_DOWN:
                    ch = rows[w - 1 - x][y]
                else:
                    ch = rows[x][h - 1 - y]
                col = color_map.get(ch, kcol)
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
            return
        w = self.w
        buf = self._buf
        kcol = KEY_COLOR
        pix = dst_fb.pixel
        for ry in range(self.h):
            py = iy + ry
            if 0 <= py < SCREEN_H:
                row_off = ry * w * 2
                for rx in range(w):
                    px = ix + rx
                    if 0 <= px < SCREEN_W:
                        off = row_off + rx * 2
                        c = buf[off] | (buf[off + 1] << 8)
                        if c != kcol:
                            pix(px, py, c)

    def draw_scaled_2x(self, dst_fb, x, y):
        """Render 2x chunky retro sprite (reuses 7x7 fruit art as 14x14 in ZOOM view!)."""
        ix = int(x)
        iy = int(y)
        w = self.w
        buf = self._buf
        kcol = KEY_COLOR
        fr = dst_fb.fill_rect
        for ry in range(self.h):
            py = iy + ry * 2
            if py < -1 or py >= SCREEN_H:
                continue
            row_off = ry * w * 2
            for rx in range(w):
                off = row_off + rx * 2
                c = buf[off] | (buf[off + 1] << 8)
                if c != kcol:
                    px = ix + rx * 2
                    if -1 <= px < SCREEN_W:
                        fr(px, py, 2, 2, c)


# --- 7x7 FULL-VIEW PIXEL ART ---
_PAC7_CLOSED = (
    "..YYY..",
    ".YYYYY.",
    "YYYYYYY",
    "YYYYYYY",
    "YYYYYYY",
    ".YYYYY.",
    "..YYY..",
)
_PAC7_HALF_R = (
    "..YYY..",
    ".YYYYY.",
    "YYYYY..",
    "YYY....",
    "YYYYY..",
    ".YYYYY.",
    "..YYY..",
)
_PAC7_WIDE_R = (
    "..YYY..",
    ".YYYY..",
    "YYY....",
    "YY.....",
    "YYY....",
    ".YYYY..",
    "..YYY..",
)

_PAC7_DEATH = (
    ("..Y.Y..", ".YY.YY.", "YYYYYYY", "YYYYYYY", "YYYYYYY", ".YYYYY.", "..YYY.."),
    (".......", ".Y...Y.", "YYY.YYY", "YYYYYYY", "YYYYYYY", ".YYYYY.", "..YYY.."),
    (".......", ".......", "YY...YY", "YYYYYYY", "YYYYYYY", ".YYYYY.", "..YYY.."),
    (".......", ".......", ".......", "YYY.YYY", "YYYYYYY", ".YYYYY.", "..YYY.."),
    (".......", ".......", ".......", ".......", ".YYYYY.", "..YYY..", "...Y..."),
    (".......", ".......", ".......", ".......", ".......", "..YYY..", "...Y..."),
    ("..Y.Y..", ".......", "Y.....Y", "...Y...", "Y.....Y", ".......", "..Y.Y.."),
)

_LIFE5_L = (
    ".YYY.",
    "..YYY",
    "...YY",
    "..YYY",
    ".YYY.",
)

_GHOST7_BODY = (
    (
        "..BBB..",
        ".BBBBB.",
        "BBBBBBB",
        "BBBBBBB",
        "BBBBBBB",
        "BBBBBBB",
        "B.B.B.B",
    ),
    (
        "..BBB..",
        ".BBBBB.",
        "BBBBBBB",
        "BBBBBBB",
        "BBBBBBB",
        "BBBBBBB",
        ".BB.BB.",
    ),
)

_FRIGHT7_BODY = (
    (
        "..BBB..",
        ".BBBBB.",
        "BFBBBFB",
        "BBBBBBB",
        "BFBFBFB",
        "BBFBFBB",
        "B.B.B.B",
    ),
    (
        "..BBB..",
        ".BBBBB.",
        "BFBBBFB",
        "BBBBBBB",
        "BBFBFBB",
        "BFBFBFB",
        ".BB.BB.",
    ),
)

# All 8 iconic 1980 Namco bonus symbols (7x7 crisp pixel art!)
_FRUIT7_ART = {
    "cherry": (
        "....GG.",
        "...G.G.",
        "..G..G.",
        ".WR..WR",
        "RRR.RRR",
        "RRR.RRR",
        ".R...R.",
    ),
    "strawberry": (
        "..GGG..",
        ".GWGWG.",
        "RRWRRRR",
        "RRRRWRR",
        "RWRRRRR",
        ".RRRWR.",
        "..RRR..",
    ),
    "peach": (
        "...GG..",
        "..B.GG.",
        ".OOOOO.",
        "OWOOOOO",
        "OOOOOOO",
        ".OOOOO.",
        "..OOO..",
    ),
    "apple": (
        "...BG..",
        ".RR.RR.",
        "RWRRRRR",
        "RRRRRRR",
        "RRRRRRR",
        ".RRRRR.",
        "..R.R..",
    ),
    "grapes": (
        "...GW..",
        ".GGGGGG",
        "gGgGgGg",
        "GgGgGgG",
        ".gGgGg.",
        "..GgG..",
        "...G...",
    ),
    "galaxian": (
        "...R...",
        "Y.RRR.Y",
        "YYRWRYY",
        "YYYYYYY",
        ".CCYCC.",
        "..CYC..",
        "...Y...",
    ),
    "bell": (
        "...Y...",
        "..YYY..",
        ".YWYYY.",
        ".YYYYY.",
        "YYYYYYY",
        "CCWWCCC",
        "..CCC..",
    ),
    "key": (
        "..CCC..",
        ".C...C.",
        ".CCCCC.",
        "...W...",
        "...WW..",
        "...W...",
        "...WW..",
    ),
}

# --- 13x13 ZOOM-VIEW (EXACT 1:1 ARCADE PROPORTIONS) ---
_PAC13_CLOSED = (
    "....YYYYY....",
    "..YYYYYYYYY..",
    ".YYYYYYYYYYY.",
    ".YYYYYYYYYYY.",
    "YYYYYYYYYYYYY",
    "YYYYYYYYYYYYY",
    "YYYYYYYYYYYYY",
    "YYYYYYYYYYYYY",
    "YYYYYYYYYYYYY",
    ".YYYYYYYYYYY.",
    ".YYYYYYYYYYY.",
    "..YYYYYYYYY..",
    "....YYYYY....",
)
_PAC13_HALF_R = (
    "....YYYYY....",
    "..YYYYYYYYY..",
    ".YYYYYYYYYYY.",
    ".YYYYYYYYYY..",
    "YYYYYYYYY....",
    "YYYYYYY......",
    "YYYYY........",
    "YYYYYYY......",
    "YYYYYYYYY....",
    ".YYYYYYYYYY..",
    ".YYYYYYYYYYY.",
    "..YYYYYYYYY..",
    "....YYYYY....",
)
_PAC13_WIDE_R = (
    "....YYYYY....",
    "..YYYYYYYY...",
    ".YYYYYYYY....",
    ".YYYYYYY.....",
    "YYYYYY.......",
    "YYYYY........",
    "YYYY.........",
    "YYYYY........",
    "YYYYYY.......",
    ".YYYYYYY.....",
    ".YYYYYYYY....",
    "..YYYYYYYY...",
    "....YYYYY....",
)

_GHOST13_BODY = (
    (
        "....BBBBB....",
        "..BBBBBBBBB..",
        ".BBBBBBBBBBB.",
        ".BBBBBBBBBBB.",
        "BBBBBBBBBBBBB",
        "BBBBBBBBBBBBB",
        "BBBBBBBBBBBBB",
        "BBBBBBBBBBBBB",
        "BBBBBBBBBBBBB",
        "BBBBBBBBBBBBB",
        "BBBBBBBBBBBBB",
        "BB.BBB.BBB.BB",
        "B...B...B...B",
    ),
    (
        "....BBBBB....",
        "..BBBBBBBBB..",
        ".BBBBBBBBBBB.",
        ".BBBBBBBBBBB.",
        "BBBBBBBBBBBBB",
        "BBBBBBBBBBBBB",
        "BBBBBBBBBBBBB",
        "BBBBBBBBBBBBB",
        "BBBBBBBBBBBBB",
        "BBBBBBBBBBBBB",
        "BBBBBBBBBBBBB",
        "BBB.BBBBB.BBB",
        ".BB..BBB..BB.",
    ),
)

_FRIGHT13_BODY = (
    (
        "....BBBBB....",
        "..BBBBBBBBB..",
        ".BBBBBBBBBBB.",
        ".BBBBBBBBBBB.",
        "BBBFFBBBFFBBB",
        "BBBFFBBBFFBBB",
        "BBBBBBBBBBBBB",
        "BBBBBBBBBBBBB",
        "BBFBBFFBBFBBB",
        "BFBFBBBBFBFBB",
        "BBBBBBBBBBBBB",
        "BB.BBB.BBB.BB",
        "B...B...B...B",
    ),
    (
        "....BBBBB....",
        "..BBBBBBBBB..",
        ".BBBBBBBBBBB.",
        ".BBBBBBBBBBB.",
        "BBBFFBBBFFBBB",
        "BBBFFBBBFFBBB",
        "BBBBBBBBBBBBB",
        "BBBBBBBBBBBBB",
        "BFBFBBBBFBFBB",
        "BBFBBFFBBFBBB",
        "BBBBBBBBBBBBB",
        "BBB.BBBBB.BBB",
        ".BB..BBB..BB.",
    ),
)

_FRUIT_CMAP = {
    "R": RED,
    "d": DARK_RED,
    "G": GREEN,
    "g": DARK_GREEN,
    "W": WHITE,
    "O": CLYDE_ORANGE,
    "B": BROWN,
    "Y": PAC_YELLOW,
    "C": SKY_BLUE,
    "P": PURPLE,
    "K": BLACK,
    "p": PINKY_PINK,
    "Z": GOLD,
}


class SpriteBank:
    """Prebuilt compact RGB565 sprites (~10.5 KB total in RAM)."""

    def __init__(self):
        ymap = {"Y": PAC_YELLOW}

        # FULL view (7x7)
        self.pac7_closed = SpriteSurface(_PAC7_CLOSED, ymap)
        self.pac7_half = tuple(SpriteSurface(_PAC7_HALF_R, ymap, d) for d in range(4))
        self.pac7_wide = tuple(SpriteSurface(_PAC7_WIDE_R, ymap, d) for d in range(4))
        self.pac7_death = tuple(
            SpriteSurface(frame, ymap) for frame in _PAC7_DEATH
        )
        self.life5 = SpriteSurface(_LIFE5_L, ymap)

        self.ghost7 = tuple(
            (
                SpriteSurface(_GHOST7_BODY[0], {"B": col}),
                SpriteSurface(_GHOST7_BODY[1], {"B": col}),
            )
            for col in GHOST_COLORS
        )
        self.fright7_blue = (
            SpriteSurface(_FRIGHT7_BODY[0], {"B": FRIGHT_BLUE, "F": FRIGHT_FACE}),
            SpriteSurface(_FRIGHT7_BODY[1], {"B": FRIGHT_BLUE, "F": FRIGHT_FACE}),
        )
        self.fright7_white = (
            SpriteSurface(_FRIGHT7_BODY[0], {"B": WHITE, "F": FRIGHT_RED}),
            SpriteSurface(_FRIGHT7_BODY[1], {"B": WHITE, "F": FRIGHT_RED}),
        )

        self.fruits7 = {}
        for name, art in _FRUIT7_ART.items():
            self.fruits7[name] = SpriteSurface(art, _FRUIT_CMAP)

        # ZOOM view (13x13 exact 1:1 arcade scale)
        self.pac13_closed = SpriteSurface(_PAC13_CLOSED, ymap)
        self.pac13_half = tuple(SpriteSurface(_PAC13_HALF_R, ymap, d) for d in range(4))
        self.pac13_wide = tuple(SpriteSurface(_PAC13_WIDE_R, ymap, d) for d in range(4))
        self.ghost13 = tuple(
            (
                SpriteSurface(_GHOST13_BODY[0], {"B": col}),
                SpriteSurface(_GHOST13_BODY[1], {"B": col}),
            )
            for col in GHOST_COLORS
        )
        self.fright13_blue = (
            SpriteSurface(_FRIGHT13_BODY[0], {"B": FRIGHT_BLUE, "F": FRIGHT_FACE}),
            SpriteSurface(_FRIGHT13_BODY[1], {"B": FRIGHT_BLUE, "F": FRIGHT_FACE}),
        )
        self.fright13_white = (
            SpriteSurface(_FRIGHT13_BODY[0], {"B": WHITE, "F": FRIGHT_RED}),
            SpriteSurface(_FRIGHT13_BODY[1], {"B": WHITE, "F": FRIGHT_RED}),
        )

    def draw_pacman_7(self, fb, cx, cy, direction, mouth_phase):
        x0 = cx - 3
        y0 = cy - 3
        p = mouth_phase
        if p < 0.22:
            self.pac7_closed.draw(fb, x0, y0)
        elif p < 0.50 or p >= 0.78:
            self.pac7_half[direction].draw(fb, x0, y0)
        else:
            self.pac7_wide[direction].draw(fb, x0, y0)

    def draw_pacman_13(self, fb, cx, cy, direction, mouth_phase):
        x0 = cx - 6
        y0 = cy - 6
        p = mouth_phase
        if p < 0.22:
            self.pac13_closed.draw(fb, x0, y0)
        elif p < 0.50 or p >= 0.78:
            self.pac13_half[direction].draw(fb, x0, y0)
        else:
            self.pac13_wide[direction].draw(fb, x0, y0)

    def draw_ghost_eyes_7(self, fb, cx, cy, direction):
        ox = DIR_DX[direction]
        oy = DIR_DY[direction]
        ex = cx - 2 + (1 if ox > 0 else (-1 if ox < 0 else 0))
        ey = cy - 1 + (1 if oy > 0 else (-1 if oy < 0 else 0))
        # Left & right white 2x2 eyes
        fb.fill_rect(ex, ey, 2, 2, WHITE)
        fb.fill_rect(ex + 3, ey, 2, 2, WHITE)
        # Directional blue pupils
        px = 1 if ox > 0 else 0
        py = 1 if oy > 0 else 0
        fb.pixel(ex + px, ey + py, EYE_PUPIL)
        fb.pixel(ex + 3 + px, ey + py, EYE_PUPIL)

    def draw_ghost_eyes_13(self, fb, cx, cy, direction):
        ox = DIR_DX[direction]
        oy = DIR_DY[direction]
        ex = cx - 4 + ox
        ey = cy - 3 + oy
        # Crisp arcade 3x4 white ovals (left & right)
        fb.fill_rect(ex, ey + 1, 3, 2, WHITE)
        fb.hline(ex + 1, ey, 1, WHITE)
        fb.hline(ex + 1, ey + 3, 1, WHITE)
        fb.fill_rect(ex + 5, ey + 1, 3, 2, WHITE)
        fb.hline(ex + 6, ey, 1, WHITE)
        fb.hline(ex + 6, ey + 3, 1, WHITE)
        # 2x2 directional pupils
        px = 1 if ox >= 0 else 0
        py = 2 if oy > 0 else (0 if oy < 0 else 1)
        fb.fill_rect(ex + px, ey + py, 2, 2, EYE_PUPIL)
        fb.fill_rect(ex + 5 + px, ey + py, 2, 2, EYE_PUPIL)

    def draw_ghost_7(self, fb, cx, cy, gid, direction, anim_t, frightened, flash_white, eyes_only):
        if eyes_only:
            self.draw_ghost_eyes_7(fb, cx, cy, direction)
            return
        frame = int(anim_t * 10.0) & 1
        x0 = cx - 3
        y0 = cy - 3
        if frightened:
            surf = self.fright7_white[frame] if flash_white else self.fright7_blue[frame]
            surf.draw(fb, x0, y0)
        else:
            self.ghost7[gid][frame].draw(fb, x0, y0)
            self.draw_ghost_eyes_7(fb, cx, cy, direction)

    def draw_ghost_13(self, fb, cx, cy, gid, direction, anim_t, frightened, flash_white, eyes_only):
        if eyes_only:
            self.draw_ghost_eyes_13(fb, cx, cy, direction)
            return
        frame = int(anim_t * 10.0) & 1
        x0 = cx - 6
        y0 = cy - 6
        if frightened:
            surf = self.fright13_white[frame] if flash_white else self.fright13_blue[frame]
            surf.draw(fb, x0, y0)
        else:
            self.ghost13[gid][frame].draw(fb, x0, y0)
            self.draw_ghost_eyes_13(fb, cx, cy, direction)

    def draw_logo(self, fb, y_top, scale=3):
        """Render bold shaded golden PAC-MAN arcade marquee logo centered."""
        rows = LOGO_ROWS
        lw = len(rows[0]) * scale
        x0 = (SCREEN_W - lw) // 2
        fr = fb.fill_rect
        for ry, row in enumerate(rows):
            py = y_top + ry * scale
            if ry <= 1:
                col = PAC_YELLOW
            elif ry <= 4:
                col = PAC_GOLD
            else:
                col = PAC_ORANGE
            for rx, ch in enumerate(row):
                if ch == ".":
                    continue
                px = x0 + rx * scale
                c = RED if ch == "-" else col
                # Dark red arcade drop shadow
                fr(px + 1, py + 1, scale, scale, DARK_RED)
                fr(px, py, scale, scale, c)

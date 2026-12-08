"""SpriteBound pre-generated asset builder for Thumby Color.

Generates EVERY runtime asset the game loads as a 16-bit RGB565 BMP:

  assets/  backgrounds (128x128, vertical-tileable), platform tiles,
           character / enemy / gem / prop sprites, 5x7 bitmap font atlases
  sfx/     8-bit PCM mono WAV sound effects
  icon.bmp 38x38 launcher icon (standard bottom-up BMP for the OS launcher)

Run from the repository root:

    python3 SpriteBound/tools/generate_assets.py [output_game_dir]

Output is fully deterministic: the same bytes every run, so the BMPs checked
into `MicroArcade/SpriteBound/` are exactly what this tool produces.
"""
import math
import os
import struct
import sys
import wave

# ---------------------------------------------------------------------------
# Shared color helpers
# ---------------------------------------------------------------------------

def rgb565(r, g, b):
    return ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | ((b & 0xFF) >> 3)


def rgb(r, g, b):
    return rgb565(r, g, b)


KEY = 0xF81F  # pure magenta = transparent pixel, never used by the art


def lerp(a, b, t):
    return int(a + (b - a) * t + 0.5)


def mix(c1, c2, t):
    return (lerp(c1[0], c2[0], t), lerp(c1[1], c2[1], t), lerp(c1[2], c2[2], t))


# ---------------------------------------------------------------------------
# BMP writing (16bpp RGB565, BITMAPV2INFOHEADER + BI_BITFIELDS)
# ---------------------------------------------------------------------------

def write_bmp(path, width, height, pixels_top_to_bottom, bottom_up=False):
    """Write a 16-bit RGB565 BMP.

    pixels_top_to_bottom: flat list of rgb565 ints, row 0 = top row.
    bottom_up=True writes a standard positive-height BMP (used for the icon,
    which the Thumby Color OS launcher reads itself).  Game assets are written
    top-down (negative biHeight) so the on-device loader can stream rows
    directly without reversing them.
    """
    row_unpadded = width * 2
    row_padded = (row_unpadded + 3) & ~3
    pad = b"\x00" * (row_padded - row_unpadded)
    image_size = row_padded * height
    info_size = 52  # BITMAPV2INFOHEADER: 40 + 12 bytes of channel masks
    off_bits = 14 + info_size
    file_size = off_bits + image_size

    bfh = struct.pack("<2sIHHI", b"BM", file_size, 0, 0, off_bits)
    bmih = struct.pack(
        "<IiiHHIIiiIIIII",
        info_size,
        width,
        height if bottom_up else -height,  # negative = top-down rows
        1,
        16,
        3,  # BI_BITFIELDS
        image_size,
        2835,
        2835,
        0,
        0,
        0xF800,
        0x07E0,
        0x001F,
    )
    with open(path, "wb") as f:
        f.write(bfh)
        f.write(bmih)
        if bottom_up:
            for y in range(height - 1, -1, -1):
                base = y * width
                for x in range(width):
                    f.write(struct.pack("<H", pixels_top_to_bottom[base + x]))
                if pad:
                    f.write(pad)
        else:
            for y in range(height):
                base = y * width
                for x in range(width):
                    f.write(struct.pack("<H", pixels_top_to_bottom[base + x]))
                if pad:
                    f.write(pad)


def art_pixels(rows, palette):
    """Convert ASCII-art rows to a flat rgb565 pixel list. '.' = transparent."""
    h = len(rows)
    w = len(rows[0])
    for r_i, row in enumerate(rows):
        if len(row) != w:
            raise ValueError("art row %d width %d != %d: %r" % (r_i, len(row), w, row))
    px = []
    for row in rows:
        for ch in row:
            if ch == ".":
                px.append(KEY)
            else:
                px.append(palette[ch])
    return px, w, h


# ---------------------------------------------------------------------------
# Sprite palette (letters used by the ASCII art)
# ---------------------------------------------------------------------------

PAL = {
    "W": rgb(255, 255, 255),   # white
    "w": rgb(208, 216, 236),   # soft white shade
    "K": rgb(26, 24, 44),      # ink (eyes / outlines)
    "m": rgb(196, 84, 110),    # mouth rose
    "P": rgb(255, 106, 150),   # pink (scarf / wings)
    "p": rgb(255, 172, 198),   # light pink
    "Y": rgb(255, 208, 64),    # gold
    "y": rgb(206, 152, 34),    # dark gold
    "C": rgb(96, 226, 255),    # cyan
    "c": rgb(44, 138, 196),    # deep cyan
    "G": rgb(120, 232, 128),   # green
    "g": rgb(56, 150, 76),     # dark green
    "B": rgb(148, 108, 255),   # purple
    "b": rgb(96, 56, 168),     # deep purple
    "R": rgb(255, 84, 84),     # red eyes
    "M": rgb(178, 188, 208),   # silver
    "M2": rgb(178, 188, 208),  # (unused alias, keeps palette tidy)
    "S": rgb(112, 122, 146),   # steel shade
    "T": rgb(236, 146, 88),    # sandstone
    "t": rgb(255, 202, 128),   # sandstone light lip
    "d": rgb(172, 84, 58),     # sandstone seam
    "D": rgb(120, 50, 46),     # sandstone shadow
    "E": rgb(150, 244, 196),   # garden mint lip
    "e": rgb(64, 148, 148),    # garden stone
    "q": rgb(36, 98, 112),     # garden shadow
    "I": rgb(224, 240, 255),   # ice lip
    "i": rgb(112, 132, 172),   # summit slate
    "j": rgb(72, 88, 128),     # summit shadow
    "f": rgb(168, 188, 226),   # ice sparkle
    "L": rgb(196, 250, 120),   # lime moss
    "k": rgb(24, 62, 92),      # crack line
    "<": rgb(146, 104, 24),    # chevron dark gold
    ">": rgb(146, 104, 24),    # chevron dark gold
}
PAL["M2"] = PAL["M"]

# ---------------------------------------------------------------------------
# 5x7 bitmap font
# ---------------------------------------------------------------------------

FONT_ORDER = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!.,:-'?/+>"

FONT_5X7 = {
    "A": (".XXX.", "X...X", "X...X", "XXXXX", "X...X", "X...X", "X...X"),
    "B": ("XXXX.", "X...X", "X...X", "XXXX.", "X...X", "X...X", "XXXX."),
    "C": (".XXX.", "X...X", "X....", "X....", "X....", "X...X", ".XXX."),
    "D": ("XXXX.", "X...X", "X...X", "X...X", "X...X", "X...X", "XXXX."),
    "E": ("XXXXX", "X....", "X....", "XXXX.", "X....", "X....", "XXXXX"),
    "F": ("XXXXX", "X....", "X....", "XXXX.", "X....", "X....", "X...."),
    "G": (".XXX.", "X...X", "X....", "X.XXX", "X...X", "X...X", ".XXX."),
    "H": ("X...X", "X...X", "X...X", "XXXXX", "X...X", "X...X", "X...X"),
    "I": ("XXXXX", "..X..", "..X..", "..X..", "..X..", "..X..", "XXXXX"),
    "J": ("..XXX", "...X.", "...X.", "...X.", "...X.", "X..X.", ".XX.."),
    "K": ("X...X", "X..X.", "X.X..", "XX...", "X.X..", "X..X.", "X...X"),
    "L": ("X....", "X....", "X....", "X....", "X....", "X....", "XXXXX"),
    "M": ("X...X", "XX.XX", "X.X.X", "X.X.X", "X...X", "X...X", "X...X"),
    "N": ("X...X", "XX..X", "X.X.X", "X..XX", "X...X", "X...X", "X...X"),
    "O": (".XXX.", "X...X", "X...X", "X...X", "X...X", "X...X", ".XXX."),
    "P": ("XXXX.", "X...X", "X...X", "XXXX.", "X....", "X....", "X...."),
    "Q": (".XXX.", "X...X", "X...X", "X...X", "X.X.X", "X..X.", ".XX.X"),
    "R": ("XXXX.", "X...X", "X...X", "XXXX.", "X.X..", "X..X.", "X...X"),
    "S": (".XXXX", "X....", "X....", ".XXX.", "....X", "....X", "XXXX."),
    "T": ("XXXXX", "..X..", "..X..", "..X..", "..X..", "..X..", "..X.."),
    "U": ("X...X", "X...X", "X...X", "X...X", "X...X", "X...X", ".XXX."),
    "V": ("X...X", "X...X", "X...X", "X...X", "X...X", ".X.X.", "..X.."),
    "W": ("X...X", "X...X", "X...X", "X.X.X", "X.X.X", "XX.XX", "X...X"),
    "X": ("X...X", ".X.X.", "..X..", "..X..", "..X..", ".X.X.", "X...X"),
    "Y": ("X...X", "X...X", ".X.X.", "..X..", "..X..", "..X..", "..X.."),
    "Z": ("XXXXX", "....X", "...X.", "..X..", ".X...", "X....", "XXXXX"),
    "0": (".XXX.", "X...X", "X..XX", "X.X.X", "XX..X", "X...X", ".XXX."),
    "1": ("..X..", ".XX..", "X.X..", "..X..", "..X..", "..X..", "XXXXX"),
    "2": (".XXX.", "X...X", "....X", "...X.", "..X..", ".X...", "XXXXX"),
    "3": (".XXX.", "X...X", "....X", "..XX.", "....X", "X...X", ".XXX."),
    "4": ("...X.", "..XX.", ".X.X.", "X..X.", "XXXXX", "..X..", "..X.."),
    "5": ("XXXXX", "X....", "X....", "XXXX.", "....X", "....X", "XXXX."),
    "6": (".XXX.", "X....", "X....", "XXXX.", "X...X", "X...X", ".XXX."),
    "7": ("XXXXX", "....X", "...X.", "..X..", ".X...", ".X...", ".X..."),
    "8": (".XXX.", "X...X", "X...X", ".XXX.", "X...X", "X...X", ".XXX."),
    "9": (".XXX.", "X...X", "X...X", ".XXXX", "....X", "....X", ".XXX."),
    "!": ("..X..", "..X..", "..X..", "..X..", "..X..", ".....", "..X.."),
    ".": (".....", ".....", ".....", ".....", ".....", "..XX.", "..XX."),
    ",": (".....", ".....", ".....", ".....", ".....", "..XX.", "..X.."),
    ":": (".....", "..X..", "..X..", ".....", "..X..", "..X..", "....."),
    "-": (".....", ".....", ".....", ".XXX.", ".....", ".....", "....."),
    "'": ("..X..", "..X..", ".....", ".....", ".....", ".....", "....."),
    "?": (".XXX.", "X...X", "....X", "...X.", "..X..", ".....", "..X.."),
    "/": ("....X", "....X", "...X.", "..X..", ".X...", "X....", "X...."),
    "+": (".....", "..X..", "..X..", "XXXXX", "..X..", "..X..", "....."),
    ">": ("X....", ".X...", "..X..", "...X.", "..X..", ".X...", "X...."),
}

FONT_COLORS = {
    "white": (255, 255, 255),
    "gold": (255, 208, 64),
    "cyan": (96, 226, 255),
    "pink": (255, 106, 150),
    "silver": (178, 188, 208),
    "ink": (16, 16, 34),
}


def write_font_atlases(out_dir):
    glyph_count = len(FONT_ORDER)
    cell_w = 6  # 5 art pixels + 1 spacing column
    atlas_w = glyph_count * cell_w
    atlas_h = 7
    for name, (r, g, b) in FONT_COLORS.items():
        px = [KEY] * (atlas_w * atlas_h)
        for i, ch in enumerate(FONT_ORDER):
            rows = FONT_5X7[ch]
            for ry in range(atlas_h):
                for rx in range(5):
                    if rows[ry][rx] == "X":
                        px[ry * atlas_w + i * cell_w + rx] = rgb565(r, g, b)
        write_bmp(os.path.join(out_dir, "font_%s.bmp" % name), atlas_w, atlas_h, px)


# ---------------------------------------------------------------------------
# Characters and props (ASCII art)
# ---------------------------------------------------------------------------

def pip_rows(mode):
    """Pip the star-sprite, 12x14.  mode: idle/run1/run2/jump/fall/hurt."""
    top = (
        ".....WW.....",
        "....WWWW....",
        "....WWWW....",
        ".PWWWWWWWWWP",
    )
    if mode == "hurt":
        face = (
            "..WKKWWKKW..",
            "..WWWWWWWW..",
            "..WWWKKWWW..",
            "..WWKKKKWW..",
        )
        body = (
            "..WWWWWWWW..",
            "..WWWWWWWW..",
        )
        legs = (
            "..WWW..WWW..",
            ".WW......WW.",
            ".W........W.",
            "............",
        )
        return top + face + body + legs
    if mode == "jump":
        face = (
            "..WWKWWKWW..",
            "..WWKWWKWW..",
            "..WWWWWWWW..",
            "...WmWWmW...",
        )
        body = (
            "..WWWWWWWW..",
            "..WWWWWWWW..",
        )
        legs = (  # tucked
            "..WWW..WWW..",
            "...WW..WW...",
            "....W..W....",
            "............",
        )
        return top + face + body + legs
    if mode == "fall":
        face = (
            "..WWKWWKWW..",
            "..WWWWWWWW..",
            "..WWKWWKWW..",
            "...WWKKWW...",
        )
        body = (
            "..WWWWWWWW..",
            "..WWWWWWWW..",
        )
        legs = (  # spread, scarf flutters up
            ".WWW....WWW.",
            "WW........WW",
            "............",
            "............",
        )
        return (
            "P..........P",
            "PP........PP",
            ".P........P.",
            ".WWWWWWWWWW.",
        ) + face + body + legs
    face = (
        "..WWKWWKWW..",
        "..WWKWWKWW..",
        "..WWWmmWWW..",
        "..WWWWWWWW..",
    )
    body = (
        "..WWWWWWWW..",
        "..WWWWWWWW..",
    )
    if mode == "run1":
        legs = (
            "..WWW.WWW...",
            ".WWW...WW...",
            ".WW.....W...",
            "WW..........",
        )
    elif mode == "run2":
        legs = (
            "...WWW.WWW..",
            "...WW...WWW.",
            "..W.....WW..",
            "..........WW",
        )
    else:  # idle
        legs = (
            "..WWW..WWW..",
            ".WWW....WWW.",
            ".WW......WW.",
            "WW........WW",
        )
    return top + face + body + legs


def gem_rows(frame):
    """Spinning gem, 8x8, 4 frames."""
    if frame == 0:
        rows = (
            "..cCCc..",
            ".cWCCCc.",
            "cWCCCCCc",
            "cCCCCCCc",
            "cCCCCCcc",
            ".cCCCCc.",
            "..cCCc..",
            "...cc...",
        )
    elif frame == 1:
        rows = (
            "...cc...",
            "..cCCc..",
            "..WCCc..",
            "..CCCc..",
            "..CCCc..",
            "..cCCc..",
            "...cc...",
            "........",
        )
    elif frame == 2:
        rows = (
            "....C...",
            "...WC...",
            "...WC...",
            "...CC...",
            "...CC...",
            "...cC...",
            "...cc...",
            "....c...",
        )
    else:
        rows = (
            "...cc...",
            "..cCCc..",
            "..cCCW..",
            "..cCCC..",
            "..cCCC..",
            "..cCCc..",
            "...cc...",
            "........",
        )
    return rows


def slime_rows(frame):
    """Patrolling slime, 12x9."""
    if frame == 0:
        rows = (
            "....GGGG....",
            "..GGGGGGGG..",
            ".GGGGGGGGGG.",
            ".GWKGGGGKWG.",
            "GGWWGGGGWWGG",
            "GGGGGGGGGGGG",
            "GGGGKKKKGGGG",
            ".gGGGGGGGGg.",
            "..gggggggg..",
        )
    else:  # squashed bounce frame
        rows = (
            "............",
            "............",
            "....GGGG....",
            "..GGGGGGGG..",
            ".GWKGGGGKWG.",
            "GGWWGGGGWWGG",
            "GGGGKKKKGGGG",
            "gGGGGGGGGGGg",
            ".gggggggggg.",
        )
    return rows


def bat_rows(frame):
    """Sine-hovering bat, 14x10. frame 0 wings up, 1 wings down."""
    if frame == 0:
        rows = (
            ".b..........b.",
            ".bb........bb.",
            ".bbb..bb..bbb.",
            "..bbbbbbbbbb..",
            "...bbRbbRbb...",
            "...bbbbbbbb...",
            "....bWbbWb....",
            "....bbbbbb....",
            ".....bbbb.....",
            "......bb......",
        )
    else:
        rows = (
            "..............",
            "......bb......",
            "...bbbbbbbb...",
            ".bbbbbbbbbbbb.",
            ".bbbbRbbRbbbb.",
            "..bbbbbbbbbb..",
            "..bbbWbbWbb...",
            "...bbbbbbbb...",
            ".bb..bbbb..bb.",
            ".b....bb....b.",
        )
    return rows


def tile_sunset_rows():
    """16x8 sun-baked sandstone with gold grass tufts."""
    return (
        "tttYtttttttttYtt",
        "tttttttttttttttt",
        "TTTTTTTdTTTTTTTT",
        "TTTTTTTdTTTTTTTT",
        "TTTdTTTTTTTdTTTT",
        "TTTdTTTTTTTdTTTT",
        "dddddddddddddddd",
        "DDDDDDDDDDDDDDDD",
    )


def tile_garden_rows():
    """16x8 mossy crystal stone."""
    return (
        "EEEEEEEEEEEEEEEE",
        "eeeeeeeLeeeLeeee",
        "eeeeeeeeeeeeeeee",
        "eeLeeeeeeeeLeeee",
        "eeeeeeeeqeeeeeee",
        "eqeeeeeeeeeeeqee",
        "qqqqqqqqqqqqqqqq",
        "qqqqqqqqqqqqqqqq",
    )


def tile_summit_rows():
    """16x8 frozen slate with ice sparkle."""
    return (
        "IIIIIIIIIIIIIIII",
        "iiiiiiifiiiiiiii",
        "iiiiiiiiiiiiiiii",
        "iifiiiiiiiiifiii",
        "iiiiiiijiiiiiiii",
        "iijiiiiiiiiijiij",
        "jjjjjjjjjjjjjjjj",
        "jjjjjjjjjjjjjjjj",
    )


def tile_vanish_rows():
    """16x8 crumbling crystal platform."""
    return (
        "CCCCCCCCCCCCCCCC",
        "CWWCCCCkCCCWCCCC",
        "CCCCCkCkCCCCCCCC",
        "cCCCkCkCCCCCkCCC",
        "cCCkCkCCCcCkCkCC",
        ".ccCkCCCcCCkCCc.",
        ".kccccccccckccck",
        ".kk....kk...kk..",
    )


def tile_moving_rows():
    """16x8 golden glide-plate with chevrons and rivets."""
    return (
        "................",
        ".YYYYYYYYYYYYYY.",
        ".YWyYYYYYYYYyWY.",
        ".YY<YYYYYYYY>YY.",
        ".YWyYYYYYYYYyWY.",
        ".yyyyyyyyyyyyyy.",
        "..yy........yy..",
        "................",
    )


def spring_rows():
    """16x10 springboard: gold plate, pink pad, silver coil."""
    return (
        "................",
        "..YYYYYYYYYYYY..",
        "..yPPPPPPPPPPy..",
        "...M........M...",
        "...mM......Mm...",
        "....mM....Mm....",
        "....m.m..m.m....",
        "....m..mm..m....",
        "...mM......Mm...",
        "..SSSSSSSSSSSS..",
    )


def goal_flag_rows():
    """14x22 summit flag: silver pole, gold star ball, pink pennant."""
    return (
        ".....YWWY.....",
        ".....YYYY.....",
        ".....yMMy.....",
        ".PPPPPM.M.....",
        ".PPPPPPMM.....",
        ".PPWPPPMm.....",
        ".PPPPPPMm.....",
        ".PPPPPPMm.....",
        "..PPPPPMm.....",
        "...PPPPMm.....",
        "......Mm......",
        "......Mm......",
        "......Mm......",
        "......Mm......",
        "......Mm......",
        "......Mm......",
        "......Mm......",
        "......Mm......",
        "......Mm......",
        "......Mm......",
        "....YYYYYY....",
        "....yyyyyy....",
    )


def mirrored_rows(rows):
    return [row[::-1] for row in rows]


def scaled_rows(rows, factor):
    out = []
    for row in rows:
        scaled = "".join(ch * factor for ch in row)
        for _ in range(factor):
            out.append(scaled)
    return out


def render_text_rows(text, scale=1, spacing=1):
    """Render a string with the 5x7 font into ASCII-art rows ('X'/'ink')."""
    glyph_w = 5 * scale
    advance = glyph_w + spacing  # trailing gap in final pixels
    w = advance * len(text) - spacing
    rows = ["." * w for _ in range(7 * scale)]
    x = 0
    for ch in text:
        glyph = FONT_5X7.get(ch)
        if glyph is None:
            x += advance
            continue
        for gy in range(7):
            for gx in range(5):
                if glyph[gy][gx] == "X":
                    for sy in range(scale):
                        row = list(rows[gy * scale + sy])
                        for sx in range(scale):
                            row[x + gx * scale + sx] = "X"
                        rows[gy * scale + sy] = "".join(row)
        x += advance
    return rows


def logo_rows():
    """SPRITEBOUND title logo, 128x22, drawn from the font at 2x with a drop shadow."""
    text_rows = render_text_rows("SPRITEBOUND", scale=2, spacing=1)
    w = 128
    h = 22
    y0 = 3
    x0 = (w - len(text_rows[0])) // 2
    grid = [["." for _ in range(w)] for _ in range(h)]
    # Drop shadow offset (+1, +1) in deep purple.
    for ry, row in enumerate(text_rows):
        for rx, ch in enumerate(row):
            if ch == "X" and y0 + ry + 1 < h and x0 + rx + 1 < w:
                grid[y0 + ry + 1][x0 + rx + 1] = "b"
    for ry, row in enumerate(text_rows):
        for rx, ch in enumerate(row):
            if ch == "X":
                grid[y0 + ry][x0 + rx] = "Y"
    # Pink underline bar with white sparkle pixels.
    for x in range(x0 - 2, x0 + len(text_rows[0]) + 2):
        if 0 <= x < w:
            grid[h - 3][x] = "P"
            grid[h - 2][x] = "m"
    for sx in (x0 + 6, x0 + 52, x0 + 104):
        if 0 <= sx < w:
            grid[h - 3][sx] = "W"
            grid[1][min(w - 1, sx)] = "W"
    return ["".join(row) for row in grid]


def write_sprites(out_dir):
    def put(name, rows):
        px, w, h = art_pixels(rows, PAL)
        write_bmp(os.path.join(out_dir, name), w, h, px)

    for mode in ("idle", "run1", "run2", "jump", "fall", "hurt"):
        put("pip_%s.bmp" % mode, pip_rows(mode))
        put("pip_%s_L.bmp" % mode, mirrored_rows(pip_rows(mode)))
    for i in range(4):
        put("gem_%d.bmp" % (i + 1), gem_rows(i))
    for i in range(2):
        put("slime_%d.bmp" % (i + 1), slime_rows(i))
        put("slime_%d_L.bmp" % (i + 1), mirrored_rows(slime_rows(i)))
        put("bat_%d.bmp" % (i + 1), bat_rows(i))
    put("tile_sunset.bmp", tile_sunset_rows())
    put("tile_garden.bmp", tile_garden_rows())
    put("tile_summit.bmp", tile_summit_rows())
    put("tile_vanish.bmp", tile_vanish_rows())
    put("tile_moving.bmp", tile_moving_rows())
    put("spring.bmp", spring_rows())
    put("goal_flag.bmp", goal_flag_rows())
    put("logo.bmp", logo_rows())
    put("title_pip.bmp", scaled_rows(pip_rows("idle"), 3))


# ---------------------------------------------------------------------------
# 128x128 vertically-tileable backgrounds
# ---------------------------------------------------------------------------

def bg_sunset_pixels():
    w = h = 128
    horizon = 92
    px = [0] * (w * h)
    for y in range(h):
        # Distance to horizon with wrap => gradient has no seam anywhere.
        d = abs(y - horizon)
        if d > 64:
            d = 128 - d
        t = d / 64.0
        col = mix((255, 150, 66), (54, 22, 78), t)
        base = y * w
        for x in range(w):
            px[base + x] = rgb565(*col)
    # Sun with glow rings, sitting just above the horizon.
    for ring_r, ring_col in ((19, (255, 190, 96)), (16, (255, 208, 110))):
        for y in range(h):
            for x in range(w):
                if (x - 64) ** 2 + (y - 88) ** 2 <= ring_r ** 2:
                    px[y * w + x] = rgb565(*ring_col)
    for y in range(h):
        for x in range(w):
            if (x - 64) ** 2 + (y - 88) ** 2 <= 12 ** 2:
                px[y * w + x] = rgb565(255, 236, 160)
    # Dusk clouds (away from the wrap seam rows so they never cut in half).
    for cx, cy, cw, col in (
        (18, 38, 26, (255, 130, 96)), (70, 30, 34, (255, 116, 90)),
        (96, 52, 22, (232, 110, 96)), (44, 58, 18, (214, 100, 92)),
    ):
        for dx in range(cw):
            for dy in range(4):
                y = cy + dy
                x = (cx + dx) % w
                if 0 <= y < h and dy in (1, 2) or (8 <= dx < cw - 8 and dy in (0, 3)):
                    px[y * w + x] = rgb565(*col)
    # Two layers of mountain silhouettes rising from the horizon.
    for x in range(w):
        ridge1 = horizon - 14 - int(10 * abs(math.sin(x * 0.055 + 1.2)))
        ridge2 = horizon - 6 - int(6 * abs(math.sin(x * 0.09 + 3.0)))
        for y in range(ridge1, horizon):
            px[y * w + x] = rgb565(70, 30, 84)
        for y in range(ridge2, horizon):
            px[y * w + x] = rgb565(46, 20, 66)
        for y in range(horizon, h):
            px[y * w + x] = rgb565(46, 20, 66)
    return px


def bg_garden_pixels():
    w = h = 128
    horizon = 100
    px = [0] * (w * h)
    for y in range(h):
        d = abs(y - horizon)
        if d > 64:
            d = 128 - d
        t = d / 64.0
        col = mix((84, 232, 178), (10, 40, 66), t)
        base = y * w
        for x in range(w):
            px[base + x] = rgb565(*col)
    # Aurora bands.
    for y in range(h):
        for x in range(w):
            band = y - (18 + int(9 * math.sin(x * 0.09 + 2.0)))
            band2 = y - (34 + int(7 * math.sin(x * 0.07)))
            if 0 <= band < 5:
                px[y * w + x] = rgb(150, 255, 210) if band < 3 else rgb(90, 220, 170)
            elif 0 <= band2 < 4:
                px[y * w + x] = rgb(70, 190, 210)
    # Crystal spires growing up from the mid ground.
    for apex_x, apex_y, half_w, col, col_hi in (
        (16, 72, 9, (28, 84, 110), (44, 118, 140)),
        (52, 84, 7, (24, 76, 104), (40, 110, 134)),
        (88, 70, 10, (28, 84, 110), (44, 118, 140)),
        (114, 86, 8, (24, 76, 104), (40, 110, 134)),
    ):
        for y in range(apex_y, horizon):
            spread = int((y - apex_y) / max(1, (horizon - apex_y)) * half_w)
            for x in range(apex_x - spread, apex_x + spread + 1):
                if 0 <= x < w:
                    px[y * w + x] = rgb565(*(col_hi if x <= apex_x else col))
    for x in range(w):
        for y in range(horizon, h):
            px[y * w + x] = rgb565(18, 62, 84)
    # Fireflies (fixed positions, never on the seam row y=36).
    for fx, fy in ((10, 48), (24, 62), (38, 44), (58, 70), (72, 52), (90, 66),
                   (104, 48), (118, 58), (20, 92), (66, 96), (98, 94), (44, 106)):
        for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):
            px[(fy + dy) * w + (fx + dx)] = rgb565(230, 255, 150)
        px[fy * w + fx - 1] = rgb565(160, 220, 110)
        px[(fy - 1) * w + fx] = rgb565(160, 220, 110)
    return px


def bg_summit_pixels():
    w = h = 128
    horizon = 74
    px = [0] * (w * h)
    for y in range(h):
        d = abs(y - horizon)
        if d > 64:
            d = 128 - d
        t = d / 64.0
        col = mix((30, 44, 92), (6, 8, 26), t)
        base = y * w
        for x in range(w):
            px[base + x] = rgb565(*col)
    # Stars (fixed, avoiding seam row y=10 and the peak silhouette).
    star_cols = ((220, 230, 255), (150, 170, 220), (255, 220, 140))
    stars = (
        (8, 16, 0), (20, 40, 1), (33, 22, 2), (47, 50, 0), (58, 30, 1),
        (70, 14, 2), (83, 44, 0), (94, 24, 1), (107, 52, 2), (119, 34, 0),
        (14, 58, 1), (40, 64, 2), (66, 60, 0), (90, 62, 1), (113, 66, 2),
        (26, 4, 2), (100, 8, 0), (52, 10, 1),
    )
    for sx, sy, ci in stars:
        col = rgb565(*star_cols[ci])
        px[sy * w + sx] = col
        if ci == 2:  # bright stars get a sparkle cross
            px[sy * w + sx - 1] = col
            px[sy * w + sx + 1] = col
            px[(sy - 1) * w + sx] = col
            px[(sy + 1) * w + sx] = col
    # Aurora curtains.
    for y in range(h):
        for x in range(w):
            band = y - (20 + int(10 * math.sin(x * 0.06 + 0.6)))
            if 0 <= band < 6:
                px[y * w + x] = rgb565(64, 210, 180) if band < 4 else rgb565(110, 160, 220)
    # Snowy summit ridge with moonlit caps.
    for x in range(w):
        ridge = horizon + 4 + int(14 * abs(math.sin(x * 0.045 + 0.4)))
        for y in range(ridge, h):
            px[y * w + x] = rgb565(16, 20, 44)
        cap = ridge
        if (x * 7) % 23 < 9:
            px[cap * w + x] = rgb565(200, 214, 245)
            px[(cap + 1) * w + x] = rgb565(150, 164, 205)
    return px


def write_backgrounds(out_dir):
    write_bmp(os.path.join(out_dir, "bg_sunset.bmp"), 128, 128, bg_sunset_pixels())
    write_bmp(os.path.join(out_dir, "bg_garden.bmp"), 128, 128, bg_garden_pixels())
    write_bmp(os.path.join(out_dir, "bg_summit.bmp"), 128, 128, bg_summit_pixels())


# ---------------------------------------------------------------------------
# 38x38 launcher icon (standard bottom-up BMP read by the OS)
# ---------------------------------------------------------------------------

def icon_pixels():
    w = h = 38
    px = [0] * (w * h)
    for y in range(h):
        for x in range(w):
            px[y * w + x] = rgb565(*mix((58, 26, 108), (14, 12, 40), y / (h - 1)))
    border = rgb(255, 208, 64)
    inner = rgb(206, 152, 34)
    for x in range(w):
        px[x] = border
        px[(h - 1) * w + x] = border
        px[w + x] = inner
        px[(h - 2) * w + x] = inner
    for y in range(h):
        px[y * w] = border
        px[y * w + w - 1] = border
        px[y * w + 1] = inner
        px[y * w + w - 2] = inner
    # Pip, scaled 2x, centred.
    rows = pip_rows("idle")
    for ry, row in enumerate(rows):
        for rx, ch in enumerate(row):
            if ch == ".":
                continue
            col = PAL[ch]
            for dy in range(2):
                for dx in range(2):
                    px[(5 + ry * 2 + dy) * w + (7 + rx * 2 + dx)] = col
    # Sparkle gems at the corners.
    for gx, gy in ((4, 26), (26, 26)):
        rows_g = gem_rows(0)
        for ry, row in enumerate(rows_g):
            for rx, ch in enumerate(row):
                if ch != ".":
                    px[(gy + ry) * w + gx + rx] = PAL[ch]
    return px


# ---------------------------------------------------------------------------
# SFX synthesis (8-bit unsigned PCM mono WAV)
# ---------------------------------------------------------------------------

RATE = 22050


def write_wav_u8(path, samples):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(1)
        w.setframerate(RATE)
        frames = bytearray(len(samples))
        for i, s in enumerate(samples):
            frames[i] = max(0, min(255, int(128 + s * 127)))
        w.writeframes(bytes(frames))


def add_tone(buf, t0, dur, f0, f1=None, vol=0.5, shape="sine", vib=0.0, decay=True):
    n = len(buf)
    i0 = int(t0 * RATE)
    i1 = min(n, int((t0 + dur) * RATE))
    f1 = f0 if f1 is None else f1
    phase = 0.0
    for i in range(i0, i1):
        t = (i - i0) / RATE
        f = f0 + (f1 - f0) * (t / dur)
        if vib:
            f += vib * math.sin(2 * math.pi * 28 * t)
        phase += 2 * math.pi * f / RATE
        if shape == "sine":
            v = math.sin(phase)
        elif shape == "square":
            v = 1.0 if math.sin(phase) >= 0 else -1.0
        elif shape == "tri":
            v = 2 / math.pi * math.asin(math.sin(phase))
        else:  # saw
            v = ((phase / math.pi) % 2.0) - 1.0
        env = min(1.0, t / 0.008)
        if decay:
            env *= max(0.0, 1.0 - t / dur) ** 0.85
        buf[i] += v * vol * env


def add_noise(buf, t0, dur, vol=0.4, seed=12345, lp=0.35):
    n = len(buf)
    i0 = int(t0 * RATE)
    i1 = min(n, int((t0 + dur) * RATE))
    state = seed
    prev = 0.0
    for i in range(i0, i1):
        t = (i - i0) / RATE
        state = (1103515245 * state + 12345) & 0x7FFFFFFF
        v = (state / 0x3FFFFFFF - 1.0)
        prev = prev * (1.0 - lp) + v * lp
        env = max(0.0, 1.0 - t / dur)
        buf[i] += prev * vol * env


def synth_sfx():
    def base(dur):
        return [0.0] * int(dur * RATE)

    sfx = {}

    b = base(0.14)
    add_tone(b, 0.0, 0.13, 300, 720, 0.5, "square")
    sfx["jump"] = b

    b = base(0.34)
    add_tone(b, 0.0, 0.3, 140, 880, 0.45, "sine", vib=70)
    add_tone(b, 0.0, 0.3, 140, 440, 0.22, "square")
    sfx["spring"] = b

    b = base(0.2)
    add_tone(b, 0.0, 0.09, 1318, 1318, 0.42, "sine")
    add_tone(b, 0.08, 0.12, 1975, 1975, 0.4, "sine")
    sfx["gem"] = b

    b = base(0.16)
    add_noise(b, 0.0, 0.09, 0.5, seed=7, lp=0.18)
    add_tone(b, 0.0, 0.12, 220, 70, 0.5, "square")
    sfx["stomp"] = b

    b = base(0.28)
    add_noise(b, 0.0, 0.26, 0.42, seed=99, lp=0.5)
    add_tone(b, 0.0, 0.2, 400, 120, 0.2, "tri")
    sfx["crumble"] = b

    b = base(0.22)
    add_tone(b, 0.0, 0.2, 420, 130, 0.5, "square")
    add_noise(b, 0.0, 0.12, 0.25, seed=5, lp=0.3)
    sfx["hurt"] = b

    b = base(0.45)
    add_tone(b, 0.0, 0.42, 840, 180, 0.42, "sine")
    sfx["fall"] = b

    b = base(0.7)
    for i, f in enumerate((523, 659, 784, 1047)):
        add_tone(b, i * 0.11, 0.22, f, f, 0.4, "square")
    sfx["clear"] = b

    b = base(1.2)
    for i, f in enumerate((523, 659, 784, 1047, 1319, 1568)):
        add_tone(b, i * 0.13, 0.34, f, f, 0.38, "square")
    add_tone(b, 0.78, 0.4, 2093, 2093, 0.3, "sine")
    sfx["win"] = b

    b = base(0.07)
    add_tone(b, 0.0, 0.06, 640, 640, 0.4, "square")
    sfx["menu_move"] = b

    b = base(0.12)
    add_tone(b, 0.0, 0.11, 520, 940, 0.42, "square")
    sfx["menu_ok"] = b

    return sfx


def write_sfx(out_dir):
    for name, samples in synth_sfx().items():
        write_wav_u8(os.path.join(out_dir, name + ".wav"), samples)


# ---------------------------------------------------------------------------
# Build everything
# ---------------------------------------------------------------------------

def build_all(game_dir):
    assets_dir = os.path.join(game_dir, "assets")
    sfx_dir = os.path.join(game_dir, "sfx")
    os.makedirs(assets_dir, exist_ok=True)
    os.makedirs(sfx_dir, exist_ok=True)

    write_sprites(assets_dir)
    write_backgrounds(assets_dir)
    write_font_atlases(assets_dir)
    write_sfx(sfx_dir)
    write_bmp(os.path.join(game_dir, "icon.bmp"), 38, 38, icon_pixels(), bottom_up=True)

    # Sanity: every ASCII art row must have been the width it claimed.
    count = 0
    for root, _dirs, files in os.walk(assets_dir):
        for f in files:
            if f.endswith(".bmp"):
                count += 1
    return count


def main():
    default_dir = os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
        "MicroArcade", "SpriteBound")
    game_dir = sys.argv[1] if len(sys.argv) > 1 else default_dir
    n = build_all(game_dir)
    print("Generated %d BMP assets + %d SFX + icon.bmp in %s" % (n, len(synth_sfx()), game_dir))


if __name__ == "__main__":
    main()

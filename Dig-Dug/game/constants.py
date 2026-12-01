# Constants, RGB565 palettes, grid geometry, and authentic 1982 Namco scoring tables


def rgb565(r, g, b):
    return ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | ((b & 0xFF) >> 3)


# Display & Playfield Geometry (128x128 RGB565)
SCREEN_W = 128
SCREEN_H = 128

HUD_H = 7            # y = 0..6   (1UP & HI score bar)
SKY_Y = 7            # y = 7..15  (Sky strip, lives on left, flowers on right, surface walk)
SKY_H = 9
SURFACE_Y = 12       # y center of surface row (row = -1); exact 8px above row 0 center (20)!

DIRT_Y = 16          # y = 16..127 (112px = 14 rows * 8px, 4 strata of 28px each)
DIRT_H = 112
STRATA_H = 28        # 4 strata * 28px = 112px

CELL = 8
COLS = 16            # 16 * 8 = 128px
ROWS = 14            # 14 * 8 = 112px

SUB_W = 64           # 2x2px sub-tile resolution across 128x112 underground
SUB_H = 56

# Directions
DIR_RIGHT = 0
DIR_DOWN = 1
DIR_LEFT = 2
DIR_UP = 3

DIR_DX = (1, 0, -1, 0)
DIR_DY = (0, 1, 0, -1)
OPPOSITE_DIR = (DIR_LEFT, DIR_UP, DIR_RIGHT, DIR_DOWN)

# Pure magenta sprite transparency key (never used in visible art)
KEY_COLOR = rgb565(255, 0, 255)  # 0xF81F

# Core Arcade Colors
BLACK = rgb565(0, 0, 0)
WHITE = rgb565(255, 255, 255)
RED = rgb565(245, 36, 28)
DARK_RED = rgb565(168, 16, 16)
ORANGE = rgb565(255, 140, 24)
YELLOW = rgb565(255, 228, 36)
GOLD = rgb565(255, 198, 32)
GREEN = rgb565(36, 212, 52)
DARK_GREEN = rgb565(16, 128, 32)
LIME = rgb565(148, 245, 56)
CYAN = rgb565(40, 228, 255)
BLUE = rgb565(28, 124, 255)
ROYAL_BLUE = rgb565(0, 68, 215)
SKIN = rgb565(255, 202, 152)
PURPLE = rgb565(172, 68, 228)
PINK = rgb565(255, 124, 188)
GREY = rgb565(148, 152, 164)
DARK_GREY = rgb565(68, 72, 84)
ROCK_TAN = rgb565(214, 158, 92)
ROCK_BROWN = rgb565(146, 86, 36)
ROCK_DARK = rgb565(82, 42, 16)

# 4 Authentic Namco Dirt Strata Schemes (cycles every 4 rounds in ARCADE mode)
STRATA_SCHEMES = (
    {
        "name": "CLASSIC",
        "sky": rgb565(0, 68, 215),
        "grass": rgb565(248, 212, 64),
        "layers": (
            rgb565(240, 196, 40),   # Top: Golden Yellow
            rgb565(232, 132, 28),   # Upper-Mid: Warm Tan-Orange
            rgb565(190, 78, 20),    # Lower-Mid: Terracotta
            rgb565(138, 36, 16),    # Bottom: Deep Red-Brown
        ),
        "specks": (
            rgb565(255, 232, 120),
            rgb565(252, 174, 72),
            rgb565(142, 48, 12),
            rgb565(92, 20, 8),
        ),
    },
    {
        "name": "DESERT",
        "sky": rgb565(0, 108, 212),
        "grass": rgb565(255, 228, 116),
        "layers": (
            rgb565(238, 210, 112),
            rgb565(218, 148, 64),
            rgb565(174, 96, 44),
            rgb565(116, 54, 28),
        ),
        "specks": (
            rgb565(255, 242, 176),
            rgb565(246, 188, 108),
            rgb565(128, 64, 24),
            rgb565(76, 32, 16),
        ),
    },
    {
        "name": "CRIMSON",
        "sky": rgb565(24, 44, 184),
        "grass": rgb565(255, 196, 56),
        "layers": (
            rgb565(246, 176, 36),
            rgb565(224, 96, 32),
            rgb565(178, 44, 36),
            rgb565(118, 20, 36),
        ),
        "specks": (
            rgb565(255, 220, 104),
            rgb565(252, 144, 72),
            rgb565(132, 24, 24),
            rgb565(76, 10, 22),
        ),
    },
    {
        "name": "MIDNIGHT",
        "sky": rgb565(12, 24, 112),
        "grass": rgb565(196, 212, 72),
        "layers": (
            rgb565(188, 168, 52),
            rgb565(164, 108, 48),
            rgb565(124, 64, 68),
            rgb565(78, 34, 58),
        ),
        "specks": (
            rgb565(228, 212, 108),
            rgb565(204, 148, 84),
            rgb565(92, 42, 48),
            rgb565(48, 18, 36),
        ),
    },
)

PALETTE_MODE_NAMES = ("ARCADE", "CLASSIC", "DESERT", "CRIMSON", "MIDNIGHT")


def get_strata_scheme(round_num, palette_mode=0):
    if palette_mode == 0:
        idx = ((max(1, round_num) - 1) // 4) % len(STRATA_SCHEMES)
        return STRATA_SCHEMES[idx]
    return STRATA_SCHEMES[(palette_mode - 1) % len(STRATA_SCHEMES)]


# Authentic 1982 Namco Arcade Scoring
DIG_CELL_SCORE = 10
PUMP_SCORES = (200, 300, 400, 500)  # Doubled for horizontal Fygar kill!
ROCK_CRUSH_SCORES = (0, 1000, 2500, 4000, 6000, 8000, 10000, 12000, 15000)

FIRST_EXTEND_SCORE = 10000
EVERY_EXTEND_SCORE = 40000

# Bonus Vegetables by 1-based Round Number: (kind_id, display_name, points)
VEGETABLE_PROGRESSION = (
    ("carrot", "CARROT", 400),        # Round 1
    ("rutabaga", "RUTABAGA", 600),    # Round 2
    ("mushroom", "MUSHROOM", 800),    # Round 3
    ("cucumber", "CUCUMBER", 1000),   # Round 4
    ("cucumber", "CUCUMBER", 1000),   # Round 5
    ("eggplant", "EGGPLANT", 2000),   # Round 6
    ("eggplant", "EGGPLANT", 2000),   # Round 7
    ("pepper", "PEPPER", 3000),       # Round 8
    ("pepper", "PEPPER", 3000),       # Round 9
    ("tomato", "TOMATO", 4000),       # Round 10
    ("tomato", "TOMATO", 4000),       # Round 11
    ("garlic", "GARLIC", 5000),       # Round 12
    ("garlic", "GARLIC", 5000),       # Round 13
    ("watermelon", "MELON", 6000),    # Round 14
    ("watermelon", "MELON", 6000),    # Round 15
    ("galaxian", "GALAXIAN", 7000),   # Round 16
    ("galaxian", "GALAXIAN", 7000),   # Round 17
    ("pineapple", "PINEAPPL", 8000),  # Round 18+
)


def get_round_vegetable(round_num):
    idx = min(len(VEGETABLE_PROGRESSION) - 1, max(0, int(round_num) - 1))
    return VEGETABLE_PROGRESSION[idx]

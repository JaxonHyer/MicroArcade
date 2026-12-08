# Authentic 1980 Namco PAC-MAN Arcade Constants & Thumby Color Display Config
# Reference: Jamey Pittman, "The Pac-Man Dossier" (Table A.1 & gameplay chapters)

SCREEN_W = 128
SCREEN_H = 128

# Full-maze 4x4 layout: 28x31 tiles -> 112x120 px (outer row 0/30 cropped 2px)
HUD_H = 6
MAZE_COLS = 28
MAZE_ROWS = 31
TOTAL_DOTS = 240
TOTAL_ENERGIZERS = 4
TOTAL_PELLETS = TOTAL_DOTS + TOTAL_ENERGIZERS  # 244

FULL_TILE = 4
FULL_OX = 8
FULL_OY = 6   # top of cached 112x120 maze surface
FULL_W = MAZE_COLS * FULL_TILE       # 112
FULL_H = (MAZE_ROWS - 1) * FULL_TILE # 120 (row 0 bottom 2px + 29*4 + row 30 top 2px)
# Screen position of fractional tile coordinate (tx, ty) in FULL view:
#   sx = FULL_OX + tx * 4.0
#   sy = (FULL_OY - 2) + ty * 4.0

# Zoomed 1:1 arcade viewport: 8x8 px tiles (exact original 1980 arcade scale!)
ZOOM_TILE = 8
VIEW_FULL = 0
VIEW_ZOOM = 1
VIEW_NAMES = ("FULL", "ZOOM")

# Ghost tie-break priority order in original arcade ROM: UP > LEFT > DOWN > RIGHT
DIR_NONE = -1
DIR_UP = 0
DIR_LEFT = 1
DIR_DOWN = 2
DIR_RIGHT = 3

DIR_DX = (0, -1, 0, 1)
DIR_DY = (-1, 0, 1, 0)
DIR_OPP = (DIR_DOWN, DIR_RIGHT, DIR_UP, DIR_LEFT)
DIR_CW = (DIR_UP, DIR_RIGHT, DIR_DOWN, DIR_LEFT)

# Ghost identifiers (and house release priority after Blinky)
GHOST_BLINKY = 0
GHOST_PINKY = 1
GHOST_INKY = 2
GHOST_CLYDE = 3

GHOST_NAMES = ("BLINKY", "PINKY", "INKY", "CLYDE")
GHOST_NICKNAMES = ("SHADOW", "SPEEDY", "BASHFUL", "POKEY")

# Global ghost wave modes
MODE_SCATTER = 0
MODE_CHASE = 1

# Individual ghost lifecycle states
GS_HOUSE_WAIT = 0    # Bobbing vertically inside the ghost pen
GS_HOUSE_EXIT = 1    # Sliding to center & moving up out the pink door
GS_MAZE = 2          # Active in the maze (scatter, chase, or frightened)
GS_EYES_MAZE = 3     # Eaten eyes racing back to door entrance (14.0, 11.5)
GS_EYES_ENTER = 4    # Eaten eyes descending into pen to home slot

# Original 1980 arcade base 100% speed = 75.75757625 px/sec at 8 px/tile
ARCADE_BASE_PX_PER_SEC = 75.75757625
BASE_TILES_PER_SEC = ARCADE_BASE_PX_PER_SEC / 8.0  # 9.46969703125 tiles/sec

# Non-table arcade speed factors (fractions of 100% base speed)
EYES_SPEED_FACTOR = 1.60         # ~2 px/frame on 8px arcade tile
HOUSE_BOB_SPEED_FACTOR = 0.40    # 40% bobbing inside pen
HOUSE_EXIT_SPEED_FACTOR = 0.45   # exiting pen up through pink door
HOUSE_ENTER_SPEED_FACTOR = 1.35  # eyes descending into pen slot

# Arcade eating freeze pauses (exact frame stalls at 60 Hz — NOT double-counted!)
# 1 frame per regular dot lowers 80% -> ~71%, 90% -> ~79%, 100% -> ~87%.
DOT_FREEZE_FRAMES = 1
ENERGIZER_FREEZE_FRAMES = 3
FRAME_SEC = 1.0 / 60.0

# Scoring (1980 Namco standard DIP settings)
DOT_POINTS = 10
ENERGIZER_POINTS = 50
GHOST_COMBO_POINTS = (200, 400, 800, 1600)
EXTRA_LIFE_SCORE = 10000

# Bonus fruit spawn thresholds (dots + energizers consumed in round)
FRUIT_DOT_1 = 70
FRUIT_DOT_2 = 170
FRUIT_MIN_LIFE = 9.0
FRUIT_MAX_LIFE = 10.0
FRUIT_SCORE_DISPLAY = 2.0

# Key tile positions (0-indexed within 28x31 maze; matches Dossier rows - 3)
PAC_START_X = 14.0
PAC_START_Y = 23.5
FRUIT_X = 14.0
FRUIT_Y = 17.5

DOOR_EXIT_X = 14.0
DOOR_EXIT_Y = 11.5
DOOR_TARGET_TILE = (13, 11)
HOUSE_MID_Y = 14.5
HOUSE_BOB_MIN_Y = 14.0
HOUSE_BOB_MAX_Y = 15.0

# Per-ghost home slots inside pen (Blinky revives at center slot)
GHOST_HOME_X = (14.0, 14.0, 12.0, 16.0)
GHOST_START_X = (14.0, 14.0, 12.0, 16.0)
GHOST_START_Y = (11.5, 14.5, 14.5, 14.5)
GHOST_START_DIR = (DIR_LEFT, DIR_DOWN, DIR_UP, DIR_UP)

# Fixed Scatter target tiles (outside maze corners, matching Dossier)
SCATTER_TARGETS = (
    (25, -3),  # Blinky: upper-right
    (2, -3),   # Pinky: upper-left
    (27, 31),  # Inky: lower-right
    (0, 31),   # Clyde: lower-left
)

# 4 "Red Zone" no-up-turn tiles during Scatter & Chase (ignored during Frightened & Eyes)
RED_ZONE_TILES = (
    (12, 11),
    (15, 11),
    (12, 23),
    (15, 23),
)

# Warp tunnel row & slowdown columns (ghosts only; Pac-Man is immune)
TUNNEL_ROW = 14
TUNNEL_LEFT_MAX_COL = 5
TUNNEL_RIGHT_MIN_COL = 22
WRAP_MIN_X = -0.5
WRAP_MAX_X = 28.5
WRAP_SPAN = WRAP_MAX_X - WRAP_MIN_X  # 29.0

# Global dot counter limits after losing a life (Dossier "Home Sweet Home")
GLOBAL_PINKY_DOTS = 7
GLOBAL_INKY_DOTS = 17
GLOBAL_CLYDE_RESET_DOTS = 32

# Personal dot limits for Pinky/Inky/Clyde on fresh round start
def get_personal_dot_limits(level):
    if level <= 1:
        return (0, 0, 30, 60)
    if level == 2:
        return (0, 0, 0, 50)
    return (0, 0, 0, 0)


# Inactivity timer forcing highest-priority ghost out when Pac-Man stops eating dots
def get_dot_idle_limit(level):
    return 4.0 if level <= 4 else 3.0


# Scatter / Chase wave schedules (duration_s, mode); duration < 0 means indefinite
WAVE_SCHED_L1 = (
    (7.0, MODE_SCATTER),
    (20.0, MODE_CHASE),
    (7.0, MODE_SCATTER),
    (20.0, MODE_CHASE),
    (5.0, MODE_SCATTER),
    (20.0, MODE_CHASE),
    (5.0, MODE_SCATTER),
    (-1.0, MODE_CHASE),
)
WAVE_SCHED_L2_4 = (
    (7.0, MODE_SCATTER),
    (20.0, MODE_CHASE),
    (7.0, MODE_SCATTER),
    (20.0, MODE_CHASE),
    (5.0, MODE_SCATTER),
    (1033.0, MODE_CHASE),
    (FRAME_SEC, MODE_SCATTER),
    (-1.0, MODE_CHASE),
)
WAVE_SCHED_L5_PLUS = (
    (5.0, MODE_SCATTER),
    (20.0, MODE_CHASE),
    (5.0, MODE_SCATTER),
    (20.0, MODE_CHASE),
    (5.0, MODE_SCATTER),
    (1037.0, MODE_CHASE),
    (FRAME_SEC, MODE_SCATTER),
    (-1.0, MODE_CHASE),
)


def get_wave_schedule(level):
    if level <= 1:
        return WAVE_SCHED_L1
    if level <= 4:
        return WAVE_SCHED_L2_4
    return WAVE_SCHED_L5_PLUS


# Coffee-break intermission acts after completing levels 2, 5, 9, 13, 17
INTERMISSION_AFTER_LEVEL = {
    2: 1,
    5: 2,
    9: 3,
    13: 3,
    17: 3,
}

# Field indices for LEVEL_SPECS (Table A.1 of The Pac-Man Dossier)
LS_FRUIT = 0
LS_FRUIT_PTS = 1
LS_PAC_NORM = 2
LS_PAC_FRIGHT = 3
LS_GHOST_NORM = 4
LS_GHOST_TUNNEL = 5
LS_ELROY1_DOTS = 6
LS_ELROY1_SPD = 7
LS_ELROY2_DOTS = 8
LS_ELROY2_SPD = 9
LS_GHOST_FRIGHT = 10
LS_FRIGHT_SEC = 11
LS_FRIGHT_FLASHES = 12

# Exact Table A.1 — Levels 1..21 (level >= 21 uses index 20)
LEVEL_SPECS = (
    #  fruit        pts    pac   pacF  gh    tun   e1D  e1S   e2D  e2S   ghF   fSec fl
    ("cherry",      100,  0.80, 0.90, 0.75, 0.40,  20, 0.80,  10, 0.85, 0.50,  6,   5),  # L1
    ("strawberry",  300,  0.90, 0.95, 0.85, 0.45,  30, 0.90,  15, 0.95, 0.55,  5,   5),  # L2
    ("peach",       500,  0.90, 0.95, 0.85, 0.45,  40, 0.90,  20, 0.95, 0.55,  4,   5),  # L3
    ("peach",       500,  0.90, 0.95, 0.85, 0.45,  40, 0.90,  20, 0.95, 0.55,  3,   5),  # L4
    ("apple",       700,  1.00, 1.00, 0.95, 0.50,  40, 1.00,  20, 1.05, 0.60,  2,   5),  # L5
    ("apple",       700,  1.00, 1.00, 0.95, 0.50,  50, 1.00,  25, 1.05, 0.60,  5,   5),  # L6
    ("grapes",     1000,  1.00, 1.00, 0.95, 0.50,  50, 1.00,  25, 1.05, 0.60,  2,   5),  # L7
    ("grapes",     1000,  1.00, 1.00, 0.95, 0.50,  50, 1.00,  25, 1.05, 0.60,  2,   5),  # L8
    ("galaxian",   2000,  1.00, 1.00, 0.95, 0.50,  60, 1.00,  30, 1.05, 0.60,  1,   3),  # L9
    ("galaxian",   2000,  1.00, 1.00, 0.95, 0.50,  60, 1.00,  30, 1.05, 0.60,  5,   5),  # L10
    ("bell",       3000,  1.00, 1.00, 0.95, 0.50,  60, 1.00,  30, 1.05, 0.60,  2,   5),  # L11
    ("bell",       3000,  1.00, 1.00, 0.95, 0.50,  80, 1.00,  40, 1.05, 0.60,  1,   3),  # L12
    ("key",        5000,  1.00, 1.00, 0.95, 0.50,  80, 1.00,  40, 1.05, 0.60,  1,   3),  # L13
    ("key",        5000,  1.00, 1.00, 0.95, 0.50,  80, 1.00,  40, 1.05, 0.60,  3,   5),  # L14
    ("key",        5000,  1.00, 1.00, 0.95, 0.50, 100, 1.00,  50, 1.05, 0.60,  1,   3),  # L15
    ("key",        5000,  1.00, 1.00, 0.95, 0.50, 100, 1.00,  50, 1.05, 0.60,  1,   3),  # L16
    ("key",        5000,  1.00, 1.00, 0.95, 0.50, 100, 1.00,  50, 1.05, 0.60,  0,   0),  # L17
    ("key",        5000,  1.00, 1.00, 0.95, 0.50, 100, 1.00,  50, 1.05, 0.60,  1,   3),  # L18
    ("key",        5000,  1.00, 1.00, 0.95, 0.50, 120, 1.00,  60, 1.05, 0.60,  0,   0),  # L19
    ("key",        5000,  1.00, 1.00, 0.95, 0.50, 120, 1.00,  60, 1.05, 0.60,  0,   0),  # L20
    ("key",        5000,  0.90, 0.90, 0.95, 0.50, 120, 1.00,  60, 1.05, 0.60,  0,   0),  # L21+
)


def get_level_spec(level):
    idx = level - 1
    if idx < 0:
        idx = 0
    elif idx >= len(LEVEL_SPECS):
        idx = len(LEVEL_SPECS) - 1
    return LEVEL_SPECS[idx]


# Arcade phase timings (seconds)
INTRO_TOTAL_SEC = 3.65       # Startup fanfare before first life moves
INTRO_SPAWN_SEC = 1.65       # Actors appear partway through startup fanfare
READY_SEC = 1.65             # Subsequent lives / new rounds READY! pause
EAT_FREEZE_SEC = 0.80        # Pause displaying 200/400/800/1600 popup
DEATH_FREEZE_SEC = 0.70      # Freeze upon ghost contact before peel animation
DEATH_ANIM_SEC = 1.35        # 11-frame peeling Pac-Man burst
LEVEL_CLEAR_FREEZE = 0.85    # Freeze after last dot eaten
LEVEL_CLEAR_FLASH = 1.60     # 4 crisp blue/white maze flashes
INTERMISSION_DURATIONS = (0.0, 5.2, 5.0, 5.0)
FRIGHT_HALF_FLASH_MAX = 14.0 / 60.0  # Classic 14-frame white/blue half-cycle

# RGB565 helper (little-endian layout matching Tiny Game Engine back_fb)
def rgb565(r, g, b):
    return ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | ((b & 0xFF) >> 3)


# Transparent blit key color (exact magenta 0xF81F — unused in any visible sprite)
KEY_COLOR = rgb565(255, 0, 255)

# Core 1980 Namco arcade colors
BLACK = rgb565(0, 0, 0)
WHITE = rgb565(255, 255, 255)
OFF_WHITE = rgb565(222, 222, 232)
GREY = rgb565(132, 136, 152)
DARK_GREY = rgb565(48, 52, 68)

PAC_YELLOW = rgb565(255, 255, 0)
PAC_GOLD = rgb565(255, 200, 0)
PAC_ORANGE = rgb565(255, 132, 0)

BLINKY_RED = rgb565(255, 16, 16)
PINKY_PINK = rgb565(255, 184, 240)
INKY_CYAN = rgb565(0, 248, 255)
CLYDE_ORANGE = rgb565(255, 184, 72)

GHOST_COLORS = (BLINKY_RED, PINKY_PINK, INKY_CYAN, CLYDE_ORANGE)

FRIGHT_BLUE = rgb565(33, 44, 255)
FRIGHT_FACE = rgb565(255, 184, 151)
FRIGHT_RED = rgb565(255, 24, 24)
EYE_PUPIL = rgb565(24, 52, 255)

DOT_PEACH = rgb565(255, 184, 151)
DOOR_PINK = rgb565(255, 184, 222)

# Fruit & UI accents
RED = rgb565(248, 28, 36)
DARK_RED = rgb565(172, 16, 24)
GREEN = rgb565(36, 224, 68)
DARK_GREEN = rgb565(16, 132, 40)
BROWN = rgb565(196, 128, 44)
SKY_BLUE = rgb565(64, 192, 255)
GOLD = rgb565(255, 212, 40)
SCORE_CYAN = rgb565(48, 248, 255)
SCORE_PINK = rgb565(255, 176, 224)
PURPLE = rgb565(164, 72, 255)

# Five live-switchable (LB/RB) maze themes
THEMES = (
    {
        "name": "ARCADE",
        "bg": BLACK,
        "wall": rgb565(33, 33, 232),
        "wall_hi": rgb565(80, 112, 255),
        "wall_in": rgb565(10, 12, 82),
        "door": DOOR_PINK,
        "dot": DOT_PEACH,
        "flash": WHITE,
        "flash_in": rgb565(136, 164, 255),
        "hud_accent": RED,
    },
    {
        "name": "MS.PAC",
        "bg": BLACK,
        "wall": rgb565(255, 148, 160),
        "wall_hi": rgb565(255, 200, 208),
        "wall_in": rgb565(120, 20, 32),
        "door": WHITE,
        "dot": rgb565(255, 232, 200),
        "flash": WHITE,
        "flash_in": rgb565(255, 180, 196),
        "hud_accent": rgb565(255, 112, 148),
    },
    {
        "name": "NEON",
        "bg": rgb565(0, 2, 14),
        "wall": rgb565(0, 224, 248),
        "wall_hi": rgb565(128, 252, 255),
        "wall_in": rgb565(8, 36, 86),
        "door": rgb565(255, 108, 212),
        "dot": rgb565(255, 236, 140),
        "flash": WHITE,
        "flash_in": rgb565(120, 240, 255),
        "hud_accent": INKY_CYAN,
    },
    {
        "name": "AMBER",
        "bg": BLACK,
        "wall": rgb565(240, 152, 24),
        "wall_hi": rgb565(255, 208, 96),
        "wall_in": rgb565(76, 38, 8),
        "door": rgb565(255, 236, 184),
        "dot": rgb565(255, 224, 156),
        "flash": WHITE,
        "flash_in": rgb565(255, 212, 128),
        "hud_accent": GOLD,
    },
    {
        "name": "EMERALD",
        "bg": BLACK,
        "wall": rgb565(28, 208, 88),
        "wall_hi": rgb565(112, 252, 152),
        "wall_in": rgb565(10, 64, 28),
        "door": rgb565(255, 184, 222),
        "dot": rgb565(232, 255, 192),
        "flash": WHITE,
        "flash_in": rgb565(140, 255, 176),
        "hud_accent": GREEN,
    },
)

SPEED_MODES = (
    ("ARCADE", 1.00),
    ("TURBO", 1.22),
)

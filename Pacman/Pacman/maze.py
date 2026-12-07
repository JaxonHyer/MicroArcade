# Authentic 28x31 1980 Namco PAC-MAN Arcade Maze & Pellet State
# Exact 240 regular dots ('.') + 4 power pellets / energizers ('o') = 244 total.

from constants import (
    MAZE_COLS,
    MAZE_ROWS,
    RED_ZONE_TILES,
    TUNNEL_ROW,
    TUNNEL_LEFT_MAX_COL,
    TUNNEL_RIGHT_MIN_COL,
    WRAP_MIN_X,
    WRAP_MAX_X,
    WRAP_SPAN,
)

# Legend:
#   '#' = solid maze wall
#   '=' = ghost house pink door (passable only by exiting/returning ghosts)
#   '.' = corridor with regular pac-dot (10 pts)
#   'o' = corridor with power pellet / energizer (50 pts)
#   ' ' = open empty corridor
#   'h' = ghost house interior floor
#   'v' = outer unreachable void beside the warp tunnel wings
RAW_MAZE = (
    "############################",  # 0
    "#............##............#",  # 1
    "#.####.#####.##.#####.####.#",  # 2
    "#o####.#####.##.#####.####o#",  # 3
    "#.####.#####.##.#####.####.#",  # 4
    "#..........................#",  # 5
    "#.####.##.########.##.####.#",  # 6
    "#.####.##.########.##.####.#",  # 7
    "#......##....##....##......#",  # 8
    "######.##### ## #####.######",  # 9
    "vvvvv#.##### ## #####.#vvvvv",  # 10
    "vvvvv#.##          ##.#vvvvv",  # 11
    "vvvvv#.## ###==### ##.#vvvvv",  # 12
    "######.## #hhhhhh# ##.######",  # 13
    "      .   #hhhhhh#   .      ",  # 14 (warp tunnel!)
    "######.## #hhhhhh# ##.######",  # 15
    "vvvvv#.## ######## ##.#vvvvv",  # 16
    "vvvvv#.##          ##.#vvvvv",  # 17 (fruit spawn at 14.0, 17.5)
    "vvvvv#.## ######## ##.#vvvvv",  # 18
    "######.## ######## ##.######",  # 19
    "#............##............#",  # 20
    "#.####.#####.##.#####.####.#",  # 21
    "#.####.#####.##.#####.####.#",  # 22
    "#o..##.......  .......##..o#",  # 23 (Pac-Man start at 14.0, 23.5)
    "###.##.##.########.##.##.###",  # 24
    "###.##.##.########.##.##.###",  # 25
    "#......##....##....##......#",  # 26
    "#.##########.##.##########.#",  # 27
    "#.##########.##.##########.#",  # 28
    "#..........................#",  # 29
    "############################",  # 30
)

# Static tile kind codes (packed in compact 868-byte bytearray)
TILE_EMPTY = 0
TILE_WALL = 1
TILE_DOOR = 2
TILE_HOUSE = 3
TILE_VOID = 4

# Dynamic pellet state codes (packed in compact 868-byte bytearray)
PELLET_NONE = 0
PELLET_DOT = 1
PELLET_ENERGIZER = 2

_CHAR_TO_TILE = {
    "#": TILE_WALL,
    "=": TILE_DOOR,
    "h": TILE_HOUSE,
    "v": TILE_VOID,
    ".": TILE_EMPTY,
    "o": TILE_EMPTY,
    " ": TILE_EMPTY,
}

# Prebuild immutable static grid & initial pellet template once at import
_STATIC_TILES = bytearray(MAZE_COLS * MAZE_ROWS)
_INIT_PELLETS = bytearray(MAZE_COLS * MAZE_ROWS)
_ENERGIZER_LIST = []
_INIT_COUNT = 0

for _r in range(MAZE_ROWS):
    _row = RAW_MAZE[_r]
    _base = _r * MAZE_COLS
    for _c in range(MAZE_COLS):
        _ch = _row[_c]
        _STATIC_TILES[_base + _c] = _CHAR_TO_TILE[_ch]
        if _ch == ".":
            _INIT_PELLETS[_base + _c] = PELLET_DOT
            _INIT_COUNT += 1
        elif _ch == "o":
            _INIT_PELLETS[_base + _c] = PELLET_ENERGIZER
            _ENERGIZER_LIST.append((_c, _r))
            _INIT_COUNT += 1

ENERGIZER_COORDS = tuple(_ENERGIZER_LIST)
STATIC_TILES = bytes(_STATIC_TILES)
INIT_PELLET_COUNT = _INIT_COUNT

# Fast lookup table for the 4 arcade no-up-turn red zone tiles
_RED_ZONE_MASK = bytearray(MAZE_COLS * MAZE_ROWS)
for _rc, _rr in RED_ZONE_TILES:
    _RED_ZONE_MASK[_rr * MAZE_COLS + _rc] = 1


def is_red_zone(col, row):
    if 0 <= col < MAZE_COLS and 0 <= row < MAZE_ROWS:
        return _RED_ZONE_MASK[row * MAZE_COLS + col] != 0
    return False


def is_tunnel_tile(col, row):
    if row != TUNNEL_ROW:
        return False
    return col <= TUNNEL_LEFT_MAX_COL or col >= TUNNEL_RIGHT_MIN_COL


def tile_at(col, row):
    """Return static tile code at (col, row); row 14 wraps open off the edges."""
    if row < 0 or row >= MAZE_ROWS:
        return TILE_VOID
    if col < 0 or col >= MAZE_COLS:
        if row == TUNNEL_ROW:
            return TILE_EMPTY
        return TILE_VOID
    return STATIC_TILES[row * MAZE_COLS + col]


def is_wall_or_door(col, row):
    t = tile_at(col, row)
    return t == TILE_WALL or t == TILE_DOOR


def is_solid_wall(col, row):
    return tile_at(col, row) == TILE_WALL


def is_walkable_maze(col, row, allow_door=False):
    """Whether an actor in the main maze may enter (col, row)."""
    if row < 0 or row >= MAZE_ROWS:
        return False
    if col < 0 or col >= MAZE_COLS:
        return row == TUNNEL_ROW
    t = STATIC_TILES[row * MAZE_COLS + col]
    if t == TILE_EMPTY:
        return True
    if allow_door and (t == TILE_DOOR or t == TILE_HOUSE):
        return True
    return False


def wrap_x(x):
    if x < WRAP_MIN_X:
        return x + WRAP_SPAN
    if x >= WRAP_MAX_X:
        return x - WRAP_SPAN
    return x


class Maze:
    """Mutable per-round pellet state paired with the static 28x31 arcade layout."""

    def __init__(self):
        self.tiles = STATIC_TILES
        self.pellets = bytearray(MAZE_COLS * MAZE_ROWS)
        self.remaining = 0
        self.eaten = 0
        self.reset_pellets()

    def reset_pellets(self):
        p = self.pellets
        src = _INIT_PELLETS
        for i in range(MAZE_COLS * MAZE_ROWS):
            p[i] = src[i]
        self.remaining = INIT_PELLET_COUNT
        self.eaten = 0

    def pellet_at(self, col, row):
        if 0 <= col < MAZE_COLS and 0 <= row < MAZE_ROWS:
            return self.pellets[row * MAZE_COLS + col]
        return PELLET_NONE

    def eat_pellet(self, col, row):
        if 0 <= col < MAZE_COLS and 0 <= row < MAZE_ROWS:
            idx = row * MAZE_COLS + col
            kind = self.pellets[idx]
            if kind != PELLET_NONE:
                self.pellets[idx] = PELLET_NONE
                self.remaining -= 1
                self.eaten += 1
                return kind
        return PELLET_NONE

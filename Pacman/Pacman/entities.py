# Pac-Man, Ghost (Blinky/Pinky/Inky/Clyde), Bonus Fruit, and Floating Score Popup
# Logic written from scratch following Jamey Pittman's "The Pac-Man Dossier".

from constants import (
    MAZE_COLS,
    DIR_NONE,
    DIR_UP,
    DIR_LEFT,
    DIR_DOWN,
    DIR_RIGHT,
    DIR_DX,
    DIR_DY,
    DIR_OPP,
    DIR_CW,
    GHOST_BLINKY,
    GHOST_PINKY,
    GHOST_INKY,
    GHOST_CLYDE,
    MODE_SCATTER,
    GS_HOUSE_WAIT,
    GS_HOUSE_EXIT,
    GS_MAZE,
    GS_EYES_MAZE,
    GS_EYES_ENTER,
    PAC_START_X,
    PAC_START_Y,
    DOOR_EXIT_X,
    DOOR_EXIT_Y,
    DOOR_TARGET_TILE,
    HOUSE_MID_Y,
    HOUSE_BOB_MIN_Y,
    HOUSE_BOB_MAX_Y,
    GHOST_HOME_X,
    GHOST_START_X,
    GHOST_START_Y,
    GHOST_START_DIR,
    SCATTER_TARGETS,
    TUNNEL_ROW,
    WRAP_MIN_X,
    WRAP_MAX_X,
    WRAP_SPAN,
    SCORE_CYAN,
)
from maze import is_walkable_maze, is_red_zone, is_tunnel_tile, wrap_x

MAX_SUBSTEP = 0.125     # <= 1/8 tile (1 px on classic 8px grid)
CORNER_WINDOW = 0.375   # 3/8 tile pre/post-turn cornering window (3 px on 8px grid)
INPUT_BUFFER_SEC = 0.38 # Buffered D-Pad turn retention after quick tap


def floor_tile(v):
    iv = int(v)
    return iv - 1 if v < iv else iv


def wrapped_dx(ax, bx):
    dx = ax - bx
    half = WRAP_SPAN * 0.5
    if dx > half:
        dx -= WRAP_SPAN
    elif dx < -half:
        dx += WRAP_SPAN
    return dx


class PacMan:
    """Player actor with arcade cornering, instant reversal, and dot-eating stall."""

    def __init__(self):
        self.x = PAC_START_X
        self.y = PAC_START_Y
        self.dir = DIR_LEFT
        self.desired_dir = DIR_NONE
        self.buffer_t = 0.0
        self.moving = False
        self.mouth_phase = 0.0
        self.eat_freeze_t = 0.0

    def reset(self):
        self.x = PAC_START_X
        self.y = PAC_START_Y
        self.dir = DIR_LEFT
        self.desired_dir = DIR_NONE
        self.buffer_t = 0.0
        self.moving = False
        self.mouth_phase = 0.25  # Slightly open iconic ready pose
        self.eat_freeze_t = 0.0

    def queue_dir(self, d):
        if d != DIR_NONE:
            self.desired_dir = d
            self.buffer_t = INPUT_BUFFER_SEC

    def tile(self):
        c = floor_tile(self.x)
        r = floor_tile(self.y)
        if c < 0:
            c = 0
        elif c >= MAZE_COLS:
            c = MAZE_COLS - 1
        return c, r

    def step(self, dist, dt):
        """Advance Pac-Man by `dist` tiles (sub-stepped for crisp cornering)."""
        if self.buffer_t > 0.0:
            self.buffer_t -= dt
            if self.buffer_t <= 0.0:
                self.buffer_t = 0.0
                self.desired_dir = DIR_NONE

        if self.eat_freeze_t > 0.0:
            self.eat_freeze_t -= dt
            if self.eat_freeze_t < 0.0:
                self.eat_freeze_t = 0.0
            return False

        moved_any = False
        rem = dist
        while rem > 1e-6:
            s = rem if rem <= MAX_SUBSTEP else MAX_SUBSTEP
            rem -= s
            if self._substep(s):
                moved_any = True
        self.moving = moved_any
        if moved_any:
            self.mouth_phase = (self.mouth_phase + dist * 2.15) % 1.0
        return moved_any

    def _substep(self, s):
        dd = self.desired_dir
        # Instant 180-degree reversal anywhere in a corridor
        if dd != DIR_NONE and dd == DIR_OPP[self.dir]:
            self.dir = dd
            self.desired_dir = DIR_NONE
            self.buffer_t = 0.0

        col = floor_tile(self.x)
        row = floor_tile(self.y)
        cx = col + 0.5
        cy = row + 0.5

        dd = self.desired_dir
        turned = False
        # Pre-turn / post-turn perpendicular cornering with 45-degree diagonal cut
        if dd != DIR_NONE and dd != self.dir and dd != DIR_OPP[self.dir]:
            if 0 <= col < MAZE_COLS:
                if dd == DIR_UP or dd == DIR_DOWN:
                    if abs(self.x - cx) <= CORNER_WINDOW and is_walkable_maze(col, row + DIR_DY[dd]):
                        self.dir = dd
                        self.desired_dir = DIR_NONE
                        self.buffer_t = 0.0
                        turned = True
                else:
                    if abs(self.y - cy) <= CORNER_WINDOW and is_walkable_maze(col + DIR_DX[dd], row):
                        self.dir = dd
                        self.desired_dir = DIR_NONE
                        self.buffer_t = 0.0
                        turned = True

        dx = DIR_DX[self.dir]
        dy = DIR_DY[self.dir]
        prev_x = self.x
        prev_y = self.y

        if dx != 0:
            # Move horizontally and pull smoothly toward vertical lane center (diagonal corner cut)
            nx = self.x + dx * s
            ahead_ok = is_walkable_maze(col + dx, row)
            if not ahead_ok:
                if dx > 0 and nx > cx:
                    nx = cx
                elif dx < 0 and nx < cx:
                    nx = cx
            self.x = wrap_x(nx)
            if self.y < cy:
                ny = self.y + s
                self.y = cy if ny > cy else ny
            elif self.y > cy:
                ny = self.y - s
                self.y = cy if ny < cy else ny
        else:
            # Move vertically and pull smoothly toward horizontal lane center (diagonal corner cut)
            ny = self.y + dy * s
            ahead_ok = is_walkable_maze(col, row + dy)
            if not ahead_ok:
                if dy > 0 and ny > cy:
                    ny = cy
                elif dy < 0 and ny < cy:
                    ny = cy
            self.y = ny
            if self.x < cx:
                nx = self.x + s
                self.x = cx if nx > cx else nx
            elif self.x > cx:
                nx = self.x - s
                self.x = cx if nx < cx else cx

        return turned or abs(self.x - prev_x) > 1e-6 or abs(self.y - prev_y) > 1e-6


class Ghost:
    """Arcade ghost actor implementing Blinky, Pinky, Inky, or Clyde."""

    def __init__(self, gid):
        self.gid = gid
        self.x = GHOST_START_X[gid]
        self.y = GHOST_START_Y[gid]
        self.dir = GHOST_START_DIR[gid]
        self.state = GS_MAZE if gid == GHOST_BLINKY else GS_HOUSE_WAIT
        self.frightened = False
        self.pending_reverse = False
        self.last_turn_col = -99
        self.last_turn_row = -99
        self.anim_t = 0.0
        self.personal_dots = 0
        self.target_col = SCATTER_TARGETS[gid][0]
        self.target_row = SCATTER_TARGETS[gid][1]
        self.eyes_just_revived = False

    def reset_for_round(self, reset_dot_counter=True):
        gid = self.gid
        self.x = GHOST_START_X[gid]
        self.y = GHOST_START_Y[gid]
        self.dir = GHOST_START_DIR[gid]
        self.state = GS_MAZE if gid == GHOST_BLINKY else GS_HOUSE_WAIT
        self.frightened = False
        self.pending_reverse = False
        self.last_turn_col = -99
        self.last_turn_row = -99
        self.anim_t = gid * 0.17
        self.target_col = SCATTER_TARGETS[gid][0]
        self.target_row = SCATTER_TARGETS[gid][1]
        self.eyes_just_revived = False
        if reset_dot_counter:
            self.personal_dots = 0

    def in_tunnel(self):
        if self.state != GS_MAZE:
            return False
        return is_tunnel_tile(floor_tile(self.x), floor_tile(self.y))

    def request_reverse(self):
        if self.state == GS_MAZE or self.state == GS_HOUSE_WAIT or self.state == GS_HOUSE_EXIT:
            self.pending_reverse = True

    def compute_target(self, global_mode, pac, blinky, elroy_stage, up_bug=True):
        """Return authentic 1980 arcade (target_col, target_row) for this ghost."""
        if self.state == GS_EYES_MAZE:
            return DOOR_TARGET_TILE

        gid = self.gid
        pc, pr = pac.tile()

        # Scatter mode: fixed outside corner — EXCEPT Blinky in Cruise Elroy keeps chasing!
        if global_mode == MODE_SCATTER:
            if gid == GHOST_BLINKY and elroy_stage > 0:
                return pc, pr
            return SCATTER_TARGETS[gid]

        # Chase mode: distinct personality per ghost
        if gid == GHOST_BLINKY:
            return pc, pr

        pd = pac.dir
        if gid == GHOST_PINKY:
            if pd == DIR_UP and up_bug:
                # Famous 1980 Z80 register overflow bug: 4 up AND 4 left!
                return pc - 4, pr - 4
            return pc + DIR_DX[pd] * 4, pr + DIR_DY[pd] * 4

        if gid == GHOST_INKY:
            if pd == DIR_UP and up_bug:
                piv_c = pc - 2
                piv_r = pr - 2
            else:
                piv_c = pc + DIR_DX[pd] * 2
                piv_r = pr + DIR_DY[pd] * 2
            bc = floor_tile(blinky.x)
            br = floor_tile(blinky.y)
            return piv_c * 2 - bc, piv_r * 2 - br

        # Clyde (Orange / "Pokey"): chase when >= 8 tiles away, else retreat to bottom-left corner
        gc = floor_tile(self.x)
        gr = floor_tile(self.y)
        dc = gc - pc
        dr = gr - pr
        if dc * dc + dr * dr >= 64:
            return pc, pr
        return SCATTER_TARGETS[GHOST_CLYDE]

    def step(self, dist, dt, target_col, target_row, rng_func):
        self.anim_t += dt
        self.target_col = target_col
        self.target_row = target_row
        self.eyes_just_revived = False

        rem = dist
        while rem > 1e-6:
            s = rem if rem <= MAX_SUBSTEP else MAX_SUBSTEP
            rem -= s
            st = self.state
            if st == GS_HOUSE_WAIT:
                self._substep_house_wait(s)
            elif st == GS_HOUSE_EXIT:
                self._substep_house_exit(s)
            elif st == GS_EYES_ENTER:
                self._substep_eyes_enter(s)
            else:
                self._substep_maze(s, target_col, target_row, rng_func)

    def _substep_house_wait(self, s):
        if self.dir == DIR_UP:
            self.y -= s
            if self.y <= HOUSE_BOB_MIN_Y:
                self.y = HOUSE_BOB_MIN_Y
                self.dir = DIR_DOWN
        else:
            self.y += s
            if self.y >= HOUSE_BOB_MAX_Y:
                self.y = HOUSE_BOB_MAX_Y
                self.dir = DIR_UP

    def _substep_house_exit(self, s):
        # Level vertically to pen midline before sliding horizontally to door column
        dx = DOOR_EXIT_X - self.x
        if abs(dx) > 0.005:
            dy_mid = HOUSE_MID_Y - self.y
            if abs(dy_mid) > 0.005:
                step_y = s if abs(dy_mid) >= s else abs(dy_mid)
                self.y += step_y if dy_mid > 0 else -step_y
                self.dir = DIR_DOWN if dy_mid > 0 else DIR_UP
                return
            self.y = HOUSE_MID_Y
            if abs(dx) <= s:
                self.x = DOOR_EXIT_X
                self.dir = DIR_UP
            elif dx > 0:
                self.x += s
                self.dir = DIR_RIGHT
            else:
                self.x -= s
                self.dir = DIR_LEFT
            return

        self.x = DOOR_EXIT_X
        self.dir = DIR_UP
        self.y -= s
        if self.y <= DOOR_EXIT_Y:
            self.y = DOOR_EXIT_Y
            self.state = GS_MAZE
            self.last_turn_col = -99
            self.last_turn_row = -99
            if self.pending_reverse:
                self.dir = DIR_RIGHT
                self.pending_reverse = False
            else:
                self.dir = DIR_LEFT

    def _substep_eyes_enter(self, s):
        if self.y < HOUSE_MID_Y - 0.005:
            self.x = DOOR_EXIT_X
            self.dir = DIR_DOWN
            self.y += s
            if self.y >= HOUSE_MID_Y:
                self.y = HOUSE_MID_Y
            return

        self.y = HOUSE_MID_Y
        hx = GHOST_HOME_X[self.gid]
        dx = hx - self.x
        if abs(dx) <= s:
            self.x = hx
            self.frightened = False
            self.pending_reverse = False
            self.eyes_just_revived = True
            if self.gid == GHOST_BLINKY:
                self.state = GS_HOUSE_EXIT
                self.dir = DIR_UP
            else:
                self.state = GS_HOUSE_WAIT
                self.dir = DIR_UP
        elif dx > 0:
            self.x += s
            self.dir = DIR_RIGHT
        else:
            self.x -= s
            self.dir = DIR_LEFT

    def _choose_direction(self, col, row, target_col, target_row, rng_func):
        cur = self.dir
        opp = DIR_OPP[cur]

        # Mode switch / energizer forced reversal at tile center
        if self.pending_reverse:
            self.pending_reverse = False
            if is_walkable_maze(col + DIR_DX[opp], row + DIR_DY[opp]):
                return opp

        forbid_up = (
            self.state == GS_MAZE
            and not self.frightened
            and is_red_zone(col, row)
        )

        # Frightened mode: pseudo-random starting direction, clockwise fallback
        if self.state == GS_MAZE and self.frightened:
            start_i = rng_func() & 3
            for k in range(4):
                d = DIR_CW[(start_i + k) & 3]
                if d == opp:
                    continue
                if is_walkable_maze(col + DIR_DX[d], row + DIR_DY[d]):
                    return d
            return opp

        # Targeted navigation (Scatter, Chase, or returning Eyes)
        # Strictly checks UP (0), LEFT (1), DOWN (2), RIGHT (3) — strict '<' preserves arcade tie-break!
        best_d = DIR_NONE
        best_dist2 = 1 << 24
        for d in (DIR_UP, DIR_LEFT, DIR_DOWN, DIR_RIGHT):
            if d == opp:
                continue
            if d == DIR_UP and forbid_up:
                continue
            nc = col + DIR_DX[d]
            nr = row + DIR_DY[d]
            if not is_walkable_maze(nc, nr):
                continue
            dc = nc - target_col
            dr = nr - target_row
            d2 = dc * dc + dr * dr
            if d2 < best_dist2:
                best_dist2 = d2
                best_d = d

        if best_d == DIR_NONE:
            return opp
        return best_d

    def _substep_maze(self, s, target_col, target_row, rng_func):
        prev_x = self.x
        prev_y = self.y
        dx = DIR_DX[self.dir]
        dy = DIR_DY[self.dir]

        col = floor_tile(prev_x)
        row = floor_tile(prev_y)
        cx = col + 0.5
        cy = row + 0.5

        nx = prev_x + dx * s
        ny = prev_y + dy * s

        # Eaten eyes intercept ghost house door entrance (14.0, 11.5)
        if self.state == GS_EYES_MAZE and row == 11 and abs(prev_y - DOOR_EXIT_Y) <= 0.15:
            if (prev_x <= DOOR_EXIT_X <= nx) or (nx <= DOOR_EXIT_X <= prev_x) or abs(prev_x - DOOR_EXIT_X) <= 0.02:
                self.x = DOOR_EXIT_X
                self.y = DOOR_EXIT_Y
                self.state = GS_EYES_ENTER
                self.dir = DIR_DOWN
                self.last_turn_col = -99
                self.last_turn_row = -99
                return

        # Decide turn when arriving at or crossing an unvisited tile center inside the maze
        if 0 <= col < MAZE_COLS and (col != self.last_turn_col or row != self.last_turn_row):
            crossed = False
            leftover = 0.0
            if dx > 0 and prev_x <= cx <= nx:
                crossed = True
                leftover = nx - cx
            elif dx < 0 and nx <= cx <= prev_x:
                crossed = True
                leftover = cx - nx
            elif dy > 0 and prev_y <= cy <= ny:
                crossed = True
                leftover = ny - cy
            elif dy < 0 and ny <= cy <= prev_y:
                crossed = True
                leftover = cy - ny

            if crossed:
                self.x = cx
                self.y = cy
                self.last_turn_col = col
                self.last_turn_row = row
                new_d = self._choose_direction(col, row, target_col, target_row, rng_func)
                self.dir = new_d
                self.x += DIR_DX[new_d] * leftover
                self.y += DIR_DY[new_d] * leftover
                if self.x < WRAP_MIN_X or self.x >= WRAP_MAX_X:
                    self.x = wrap_x(self.x)
                    self.last_turn_col = -99
                return

        # Keep locked onto corridor centerline
        if dx != 0:
            self.x = nx
            self.y = cy
        else:
            self.x = cx
            self.y = ny

        # Safety clamp against dead-end wall if a ghost ever spawns facing one
        if 0 <= col < MAZE_COLS and not is_walkable_maze(col + dx, row + dy):
            if dx > 0 and self.x > cx:
                self.x = cx
                self.last_turn_col = -99
            elif dx < 0 and self.x < cx:
                self.x = cx
                self.last_turn_col = -99
            elif dy > 0 and self.y > cy:
                self.y = cy
                self.last_turn_col = -99
            elif dy < 0 and self.y < cy:
                self.y = cy
                self.last_turn_col = -99

        if self.x < WRAP_MIN_X or self.x >= WRAP_MAX_X:
            if row == TUNNEL_ROW:
                self.x = wrap_x(self.x)
                self.last_turn_col = -99


class ScorePopup:
    """Floating arcade score text ('200', '400', '800', '1600', fruit values)."""

    def __init__(self, text, x, y, color=SCORE_CYAN, ttl=0.85):
        self.text = text
        self.x = x
        self.y = y
        self.color = color
        self.ttl = ttl

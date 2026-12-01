# Complete 1982 Namco-faithful Dig-Dug Simulation Engine for Thumby Color (128x128)

import math
import random

from constants import (
    SCREEN_W,
    SCREEN_H,
    SURFACE_Y,
    DIRT_Y,
    DIRT_H,
    STRATA_H,
    CELL,
    COLS,
    ROWS,
    SUB_W,
    SUB_H,
    DIR_RIGHT,
    DIR_DOWN,
    DIR_LEFT,
    DIR_UP,
    DIR_DX,
    DIR_DY,
    OPPOSITE_DIR,
    DIG_CELL_SCORE,
    PUMP_SCORES,
    ROCK_CRUSH_SCORES,
    FIRST_EXTEND_SCORE,
    EVERY_EXTEND_SCORE,
    GOLD,
    RED,
    GREEN,
    CYAN,
    ORANGE,
    YELLOW,
    WHITE,
    get_round_vegetable,
)
from levels import get_round_layout, get_round_params


def col_to_x(col):
    return col * CELL + 4


def row_to_y(row):
    # row = -1 -> SURFACE_Y (12); row = 0..13 -> 20..124 (exact 8px grid!)
    return 20 + row * CELL


def nearest_col(x):
    c = int((x - 4.0) / 8.0 + 0.5)
    if c < 0:
        return 0
    if c >= COLS:
        return COLS - 1
    return c


def nearest_row(y):
    r = int((y - 20.0) / 8.0 + 0.5)
    if r < -1:
        return -1
    if r >= ROWS:
        return ROWS - 1
    return r


class DigDugPlayer:
    def __init__(self):
        self.reset(64.0, float(row_to_y(6)))

    def reset(self, x, y):
        self.x = float(x)
        self.y = float(y)
        self.dir = DIR_RIGHT
        self.is_moving = False
        self.is_digging = False
        self.anim_t = 0.0
        self.alive = True
        self.crushed = False
        self.death_t = 0.0
        # Harpoon & pump state
        self.harpoon_active = False
        self.harpoon_len = 0.0
        self.harpoon_dir = DIR_RIGHT
        self.harpoon_retracting = False
        self.latched_enemy = None
        self.pump_anim_t = 0.0
        self.pump_cd = 0.0
        self.hold_pump_t = 0.0
        self.throw_freeze_t = 0.0


class Enemy:
    def __init__(self, idx, kind, col, row, direction, params):
        self.idx = idx
        self.kind = kind  # "pooka" or "fygar"
        self.x = float(col_to_x(col))
        self.y = float(row_to_y(row))
        self.dir = direction
        self.facing_lr = DIR_LEFT if direction == DIR_LEFT else DIR_RIGHT
        self.state = "walk"  # "walk", "ghost", "fire_warn", "firing", "popping", "crushed_by_rock", "dead"
        self.state_t = 0.0
        self.inflate = 0     # 0..4 (4 = POP)
        self.deflate_t = 0.0
        self.pump_horizontal = False
        self.anim_t = idx * 0.17
        self.ghost_timer = params["ghost_interval"] * (0.65 + 0.22 * (idx % 3))
        self.ghost_elapsed = 0.0
        self.fire_timer = params["fire_interval"] * (0.6 + 0.25 * (idx % 3))
        self.fire_reach_px = 0.0
        self.escaping = False
        self.last_turn_cell = (-99, -99)


class Rock:
    def __init__(self, col, row):
        self.col = col
        self.row = row
        self.x = float(col_to_x(col))
        self.y = float(row_to_y(row))
        self.state = "idle"  # "idle", "wobble", "falling", "cracked", "done"
        self.timer = 0.0
        self.hold_grace = 0.22
        self.start_fall_y = self.y
        self.wobble_tick = 0
        self.crushed_enemies = []


class ScorePopup:
    def __init__(self, x, y, text, color=WHITE, duration=0.95):
        self.x = float(x)
        self.y = float(y)
        self.text = str(text)
        self.color = color
        self.life = duration
        self.max_life = duration


class Particle:
    def __init__(self, x, y, vx, vy, color, life=0.35, size=2):
        self.x = float(x)
        self.y = float(y)
        self.vx = float(vx)
        self.vy = float(vy)
        self.color = color
        self.life = float(life)
        self.max_life = float(life)
        self.size = int(size)


class BonusVegetable:
    def __init__(self, kind, name, points, x, y):
        self.kind = kind
        self.name = name
        self.points = int(points)
        self.x = float(x)
        self.y = float(y)
        self.ttl = 9.0
        self.age = 0.0


class DigDugGame:
    MAX_HARPOON_LEN = 20.0

    def __init__(self, store, ah):
        self.store = store
        self.ah = ah

        # Menu & global state
        self.state = "title"        # "title", "options", "playing", "paused", "gameover"
        self.phase = "play"         # within playing/demo: "intro", "ready", "play", "dying", "round_clear"
        self.phase_t = 0.0
        self.demo_mode = True

        self.title_idx = 0
        self.opt_idx = 0
        self.pause_idx = 0
        self.selected_start_round = 1

        # Persistent settings mirrored on game
        self.high_score = int(store.get("high_score"))
        self.best_round = int(store.get("best_round"))
        self.start_lives = int(store.get("start_lives"))
        self.difficulty = int(store.get("difficulty"))
        self.palette_mode = int(store.get("palette_mode"))

        # Active match stats
        self.score = 0
        self.next_extend_score = FIRST_EXTEND_SCORE
        self.lives = 3
        self.round_num = 1
        self.round_elapsed = 0.0
        self.hurry_up = False
        self.hurry_banner_t = 0.0
        self.escape_triggered = False
        self.lone_survivor_t = 0.0

        # Terrain & entities
        self.sub_dirt = bytearray(SUB_W * SUB_H)
        self.dug_cells = bytearray(COLS * ROWS)
        self.terrain_DirtyFull = True
        self.carve_events = []  # list of (cx, cy) tunnel punches consumed by Renderer

        self.params = get_round_params(1, self.difficulty)
        self.player = DigDugPlayer()
        self.enemies = []
        self.rocks = []
        self.rocks_dropped = 0
        self.veggie = None
        self.veggie_spawned = False
        self.popups = []
        self.particles = []

        self.shake_t = 0.0
        self.shake_mag = 0.0
        self.elapsed = 0.0
        self._ai_dir = DIR_RIGHT
        self._ai_rethink_t = 0.0

        self.start_attract_demo()

    # ------------------------------------------------------------------
    # Match & Round Setup
    # ------------------------------------------------------------------
    def start_attract_demo(self):
        self.demo_mode = True
        self.state = "title"
        self.score = 0
        self.round_num = 1
        self.lives = 3
        self._setup_round(1, play_intro=False, silent=True)
        self.phase = "play"
        self.ah.stop_walk()

    def start_new_game(self, start_round=1):
        self.demo_mode = False
        self.state = "playing"
        self.score = 0
        self.next_extend_score = FIRST_EXTEND_SCORE
        self.lives = int(self.start_lives)
        self.round_num = max(1, int(start_round))
        self._setup_round(self.round_num, play_intro=(self.round_num == 1), silent=False)

    def _setup_round(self, round_num, play_intro=False, silent=False):
        self.round_num = max(1, int(round_num))
        self.params = get_round_params(self.round_num, self.difficulty)
        self.round_elapsed = 0.0
        self.hurry_up = False
        self.hurry_banner_t = 0.0
        self.escape_triggered = False
        self.lone_survivor_t = 0.0
        self.rocks_dropped = 0
        self.veggie = None
        self.veggie_spawned = False
        self.popups = []
        self.particles = []

        # Fill underground solid
        for i in range(SUB_W * SUB_H):
            self.sub_dirt[i] = 1
        for i in range(COLS * ROWS):
            self.dug_cells[i] = 0
        self.carve_events = []
        self.terrain_DirtyFull = True

        layout = get_round_layout(self.round_num)

        # Carve enemy chambers
        for c1, r1, c2, r2 in layout["tunnels"]:
            self._carve_segment(col_to_x(c1), row_to_y(r1), col_to_x(c2), row_to_y(r2), award=False)

        # Spawn rocks & enemies
        self.rocks = [Rock(rc, rr) for (rc, rr) in layout["rocks"]]
        self.enemies = [
            Enemy(idx, kind, ec, er, edir, self.params)
            for idx, (kind, ec, er, edir) in enumerate(layout["enemies"])
        ]

        if play_intro and not self.demo_mode:
            # Round 1 iconic walk-in & dig-down intro!
            self.player.reset(108.0, float(SURFACE_Y))
            self.player.dir = DIR_LEFT
            self.phase = "intro"
            self.phase_t = 0.0
            if not silent:
                self.ah.play("round_start")
        else:
            # Pre-carve center vertical shaft + horizontal pocket
            self._carve_center_shaft()
            self.player.reset(64.0, float(row_to_y(6)))
            self.player.dir = DIR_RIGHT
            self.phase = "ready"
            self.phase_t = 1.05
            if not silent:
                self.ah.play("round_start")
        self.ah.reset_walk_phrase()

    def _respawn_after_death(self):
        # Keep carved tunnels & remaining enemies/rocks just like original Dig Dug!
        self._carve_center_shaft()
        self.player.reset(64.0, float(row_to_y(6)))
        self.player.dir = DIR_RIGHT
        self.escape_triggered = False
        self.lone_survivor_t = 0.0
        for e in self.enemies:
            if e.state not in ("dead", "popping", "crushed_by_rock"):
                # Reset survivors to their spawn positions if too close to player spawn
                layout = get_round_layout(self.round_num)
                if e.idx < len(layout["enemies"]):
                    _, ec, er, edir = layout["enemies"][e.idx]
                    e.x = float(col_to_x(ec))
                    e.y = float(row_to_y(er))
                    e.dir = edir
                e.state = "walk"
                e.inflate = 0
                e.deflate_t = 0.0
                e.fire_reach_px = 0.0
                e.escaping = False
                e.ghost_timer = self.params["ghost_interval"]
        self.phase = "ready"
        self.phase_t = 0.95
        self.ah.reset_walk_phrase()
        if not self.demo_mode:
            self.ah.play("round_start")

    def _carve_center_shaft(self):
        cx = col_to_x(7)  # x = 60
        self._carve_segment(cx, SURFACE_Y, cx, row_to_y(6), award=False)
        self._carve_segment(cx, row_to_y(6), col_to_x(8), row_to_y(6), award=False)

    # ------------------------------------------------------------------
    # Sub-Tile Dirt Carving & Queries
    # ------------------------------------------------------------------
    def _carve_segment(self, x1, y1, x2, y2, award=False):
        dx = x2 - x1
        dy = y2 - y1
        steps = int(max(abs(dx), abs(dy)) / 2.0) + 1
        for i in range(steps + 1):
            t = i / max(1, steps)
            self.carve_at(x1 + dx * t, y1 + dy * t, award=award)

    def carve_at(self, cx, cy, award=True):
        """Carve an 8x8 tunnel block (4x4 sub-tiles) centered at (cx, cy)."""
        self.carve_events.append((int(cx + 0.5), int(cy + 0.5)))
        if cy < DIRT_Y - 3:
            return 0

        sx_center = int(cx) >> 1
        sy_center = int(cy - DIRT_Y) >> 1
        cut = 0
        for sy in range(sy_center - 2, sy_center + 2):
            if 0 <= sy < SUB_H:
                row_base = sy * SUB_W
                for sx in range(sx_center - 2, sx_center + 2):
                    if 0 <= sx < SUB_W:
                        idx = row_base + sx
                        if self.sub_dirt[idx]:
                            self.sub_dirt[idx] = 0
                            cut += 1

        # Check 8x8 cell completion for +10 dig score
        col = nearest_col(cx)
        row = nearest_row(cy)
        if 0 <= row < ROWS:
            cidx = row * COLS + col
            if not self.dug_cells[cidx]:
                open_cnt = 0
                bx = col * 4
                by = row * 4
                for sy in range(by, by + 4):
                    rbase = sy * SUB_W
                    for sx in range(bx, bx + 4):
                        if not self.sub_dirt[rbase + sx]:
                            open_cnt += 1
                if open_cnt >= 10:
                    self.dug_cells[cidx] = 1
                    if award and not self.demo_mode:
                        self.add_score(DIG_CELL_SCORE)
        return cut

    def is_sub_solid_px(self, px, py):
        if py < DIRT_Y:
            return False
        if px < 0 or px >= SCREEN_W or py >= SCREEN_H:
            return True
        sx = int(px) >> 1
        sy = int(py - DIRT_Y) >> 1
        if 0 <= sx < SUB_W and 0 <= sy < SUB_H:
            return self.sub_dirt[sy * SUB_W + sx] != 0
        return True

    def is_tunnel_open_at(self, cx, cy):
        """Return True if the 4x4 sub-tile core centered at (cx, cy) is dug open."""
        if cy <= SURFACE_Y + 2:
            return True
        sx_c = int(cx) >> 1
        sy_c = int(cy - DIRT_Y) >> 1
        solid = 0
        for sy in range(sy_c - 1, sy_c + 1):
            if sy < 0 or sy >= SUB_H:
                return False
            rbase = sy * SUB_W
            for sx in range(sx_c - 1, sx_c + 1):
                if sx < 0 or sx >= SUB_W:
                    return False
                if self.sub_dirt[rbase + sx]:
                    solid += 1
        return solid == 0

    def add_score(self, pts):
        if self.demo_mode or pts <= 0:
            return
        self.score += int(pts)
        if self.score > self.high_score:
            self.high_score = self.score
            self.store.set("high_score", self.high_score, persist=False)
        # Extra life awards at 10,000 then every 40,000
        if self.score >= self.next_extend_score:
            self.lives = min(9, self.lives + 1)
            if self.next_extend_score == FIRST_EXTEND_SCORE:
                self.next_extend_score = EVERY_EXTEND_SCORE
            else:
                self.next_extend_score += EVERY_EXTEND_SCORE
            self.popups.append(ScorePopup(self.player.x, self.player.y - 8, "1UP", GOLD, 1.2))
            self.ah.play("extra_life")
            self.ah.pulse_led(GOLD, 260)

    def _spawn_particles(self, x, y, color, count=8, speed=38.0):
        for i in range(count):
            ang = (i / max(1, count)) * 6.28318 + random.uniform(-0.3, 0.3)
            spd = speed * random.uniform(0.45, 1.15)
            self.particles.append(
                Particle(x, y, math.cos(ang) * spd, math.sin(ang) * spd, color, 0.34, 2)
            )

    def _blocking_rock_at(self, x, y, radius=6.8):
        for r in self.rocks:
            if r.state in ("idle", "wobble"):
                if abs(x - r.x) < radius and abs(y - r.y) < radius:
                    return r
        return None

    # ------------------------------------------------------------------
    # Main Simulation Step
    # ------------------------------------------------------------------
    def step_simulation(self, dt, inp):
        self.elapsed += dt
        if self.shake_t > 0.0:
            self.shake_t = max(0.0, self.shake_t - dt)
        if self.hurry_banner_t > 0.0:
            self.hurry_banner_t = max(0.0, self.hurry_banner_t - dt)

        # Update visual particles & floating score popups
        self._update_effects(dt)

        # In attract demo, synthesize AI inputs
        if self.demo_mode:
            inp = self._compute_demo_ai_inputs(dt)

        if self.phase == "intro":
            self._step_intro(dt, inp)
            return

        if self.phase == "ready":
            self.phase_t -= dt
            if self.phase_t <= 0.0:
                self.phase = "play"
            return

        if self.phase == "dying":
            self.ah.stop_walk()
            self.player.death_t += dt
            # Let active falling rocks finish landing
            self._update_rocks(dt)
            if self.player.death_t >= 1.15:
                if self.demo_mode:
                    self._setup_round((self.round_num % 4) + 1, play_intro=False, silent=True)
                    self.phase = "play"
                else:
                    self.lives -= 1
                    if self.lives <= 0:
                        self.store.record_score(self.score, self.round_num)
                        self.high_score = int(self.store.get("high_score"))
                        self.best_round = int(self.store.get("best_round"))
                        self.state = "gameover"
                    else:
                        self._respawn_after_death()
            return

        if self.phase == "round_clear":
            self.ah.stop_walk()
            self.phase_t -= dt
            if self.phase_t <= 0.0:
                next_r = self.round_num + 1
                if not self.demo_mode:
                    self.store.record_score(self.score, next_r)
                    self.best_round = int(self.store.get("best_round"))
                self._setup_round(next_r, play_intro=False, silent=self.demo_mode)
                if self.demo_mode:
                    self.phase = "play"
            return

        # --- Active "play" Phase ---
        self.round_elapsed += dt
        if not self.hurry_up and self.round_elapsed >= self.params["hurry_time"]:
            self.hurry_up = True
            self.hurry_banner_t = 1.8
            if not self.demo_mode:
                self.ah.play("hurry")
                self.ah.pulse_led(RED, 240)

        self._update_player(dt, inp)
        self._update_harpoon_and_pump(dt, inp)
        self._update_rocks(dt)
        self._update_enemies(dt)
        self._update_vegetable(dt)

        # Sync iconic Dig Dug walking music to active player movement!
        if not self.demo_mode and self.state == "playing":
            fast_music = self.hurry_up or self.escape_triggered
            walking_now = (
                self.player.alive
                and self.player.is_moving
                and not self.player.harpoon_active
                and self.player.latched_enemy is None
            )
            self.ah.update_walk_music(dt, walking_now, fast_music)
        else:
            self.ah.stop_walk()

        # Check Round Clear (wait until any falling/cracking rocks finish awarding points!)
        any_rock_busy = False
        for r in self.rocks:
            if r.state in ("falling", "cracked"):
                any_rock_busy = True
                break

        alive_enemies = [e for e in self.enemies if e.state != "dead"]
        if len(alive_enemies) == 1 and len(self.enemies) > 1 and not self.escape_triggered:
            self.lone_survivor_t += dt
            if self.lone_survivor_t >= 10.5:
                self.escape_triggered = True
                alive_enemies[0].escaping = True
                if not self.demo_mode:
                    self.ah.play("hurry")

        if len(alive_enemies) == 0 and not any_rock_busy and self.player.alive:
            self.phase = "round_clear"
            self.phase_t = 1.30
            if not self.demo_mode:
                self.ah.play("round_clear")
                self.ah.pulse_led(GREEN, 300)

    def _step_intro(self, dt, inp):
        # Allow skipping intro with A or B
        if inp.get("a_just") or inp.get("b_just"):
            self._carve_center_shaft()
            self.player.reset(64.0, float(row_to_y(6)))
            self.player.dir = DIR_RIGHT
            self.phase = "play"
            return

        dd = self.player
        dd.is_moving = True
        dd.anim_t += dt * 10.0
        target_x = float(col_to_x(7))  # 60
        target_y = float(row_to_y(6))  # 68

        if dd.y <= SURFACE_Y + 0.5 and dd.x > target_x:
            dd.dir = DIR_LEFT
            dd.is_digging = False
            dd.x = max(target_x, dd.x - 52.0 * dt)
        elif dd.y < target_y:
            dd.x = target_x
            dd.dir = DIR_DOWN
            dd.is_digging = True
            dd.y = min(target_y, dd.y + 52.0 * dt)
            self.carve_at(dd.x, dd.y, award=False)
        elif dd.x < 64.0:
            dd.y = target_y
            dd.dir = DIR_RIGHT
            dd.is_digging = True
            dd.x = min(64.0, dd.x + 48.0 * dt)
            self.carve_at(dd.x, dd.y, award=False)
        else:
            self._carve_center_shaft()
            dd.is_moving = False
            dd.is_digging = False
            self.phase = "ready"
            self.phase_t = 0.55

        if not self.demo_mode:
            self.ah.update_walk_music(dt, dd.is_moving, False)

    # ------------------------------------------------------------------
    # Player Rail Movement, Auto-Cornering & Digging
    # ------------------------------------------------------------------
    def _desired_dir_from_input(self, inp):
        # Prefer perpendicular/new axis if pressed, matching classic 4-way arcade joystick feel
        u = bool(inp.get("up"))
        d = bool(inp.get("down"))
        l = bool(inp.get("left"))
        r = bool(inp.get("right"))
        if not (u or d or l or r):
            return None
        cur = self.player.dir
        if cur in (DIR_LEFT, DIR_RIGHT):
            if u and not d:
                return DIR_UP
            if d and not u:
                return DIR_DOWN
            if l and not r:
                return DIR_LEFT
            if r and not l:
                return DIR_RIGHT
        else:
            if l and not r:
                return DIR_LEFT
            if r and not l:
                return DIR_RIGHT
            if u and not d:
                return DIR_UP
            if d and not u:
                return DIR_DOWN
        return None

    def _update_player(self, dt, inp):
        dd = self.player
        if not dd.alive:
            dd.is_moving = False
            return

        if dd.pump_cd > 0.0:
            dd.pump_cd = max(0.0, dd.pump_cd - dt)
        if dd.pump_anim_t > 0.0:
            dd.pump_anim_t = max(0.0, dd.pump_anim_t - dt)
        if dd.throw_freeze_t > 0.0:
            dd.throw_freeze_t = max(0.0, dd.throw_freeze_t - dt)

        want_dir = self._desired_dir_from_input(inp)

        # Pressing any movement direction or B while latched immediately detaches the pump hose!
        if dd.latched_enemy is not None:
            if want_dir is not None or inp.get("b_just"):
                dd.latched_enemy = None
                dd.harpoon_active = False
                dd.harpoon_len = 0.0
            else:
                dd.is_moving = False
                dd.is_digging = False
                return

        # Freeze movement briefly while harpoon is extending in flight
        if dd.harpoon_active or dd.throw_freeze_t > 0.0:
            dd.is_moving = False
            dd.is_digging = False
            return

        if want_dir is None:
            dd.is_moving = False
            dd.is_digging = False
            return

        # Probe whether front edge is cutting fresh dirt to choose dig vs walk speed
        probe_x = dd.x + DIR_DX[want_dir] * 5.0
        probe_y = dd.y + DIR_DY[want_dir] * 5.0
        cutting_ahead = self.is_sub_solid_px(probe_x, probe_y)
        speed = self.params["dd_dig_speed"] if cutting_ahead else self.params["dd_walk_speed"]
        rem = speed * dt

        moved_any = False
        cut_any = 0

        # Auto-cornering onto the 8x8 rail grid
        for _ in range(2):
            if rem <= 0.001:
                break
            want_horiz = want_dir in (DIR_LEFT, DIR_RIGHT)
            if want_horiz:
                target_y = float(row_to_y(nearest_row(dd.y)))
                dy_align = target_y - dd.y
                if abs(dy_align) > 0.05:
                    # Smoothly glide along vertical rail to row intersection before turning
                    step_dir = DIR_DOWN if dy_align > 0 else DIR_UP
                    step = min(rem, abs(dy_align))
                    ny = dd.y + (step if dy_align > 0 else -step)
                    if self._can_dd_occupy(dd.x, ny):
                        dd.y = ny
                        dd.dir = step_dir
                        rem -= step
                        moved_any = True
                        cut_any += self.carve_at(dd.x, dd.y, award=True)
                    else:
                        break
                else:
                    dd.y = target_y
                    dd.dir = want_dir
                    nx = dd.x + DIR_DX[want_dir] * rem
                    nx = max(4.0, min(float(SCREEN_W - 4), nx))
                    if self._can_dd_occupy(nx, dd.y):
                        if abs(nx - dd.x) > 0.001:
                            dd.x = nx
                            moved_any = True
                            cut_any += self.carve_at(dd.x, dd.y, award=True)
                    rem = 0.0
            else:
                # Want UP or DOWN
                # Cannot walk UP above SURFACE_Y
                if want_dir == DIR_UP and dd.y <= SURFACE_Y + 0.05:
                    dd.y = float(SURFACE_Y)
                    dd.dir = DIR_UP
                    break
                target_x = float(col_to_x(nearest_col(dd.x)))
                dx_align = target_x - dd.x
                if abs(dx_align) > 0.05:
                    step_dir = DIR_RIGHT if dx_align > 0 else DIR_LEFT
                    step = min(rem, abs(dx_align))
                    nx = dd.x + (step if dx_align > 0 else -step)
                    if self._can_dd_occupy(nx, dd.y):
                        dd.x = nx
                        dd.dir = step_dir
                        rem -= step
                        moved_any = True
                        cut_any += self.carve_at(dd.x, dd.y, award=True)
                    else:
                        break
                else:
                    dd.x = target_x
                    dd.dir = want_dir
                    ny = dd.y + DIR_DY[want_dir] * rem
                    ny = max(float(SURFACE_Y), min(float(row_to_y(ROWS - 1)), ny))
                    if self._can_dd_occupy(dd.x, ny):
                        if abs(ny - dd.y) > 0.001:
                            dd.y = ny
                            moved_any = True
                            cut_any += self.carve_at(dd.x, dd.y, award=True)
                    rem = 0.0

        dd.is_moving = moved_any
        dd.is_digging = moved_any and (cut_any > 0 or cutting_ahead) and (dd.y > SURFACE_Y + 2)
        if moved_any:
            dd.anim_t += dt * (9.0 if dd.is_digging else 12.0)

    def _can_dd_occupy(self, nx, ny):
        return self._blocking_rock_at(nx, ny, radius=6.8) is None

    # ------------------------------------------------------------------
    # Harpoon & Air Pump Mechanics
    # ------------------------------------------------------------------
    def _update_harpoon_and_pump(self, dt, inp):
        dd = self.player
        if not dd.alive:
            return

        # Active latched pumping
        if dd.latched_enemy is not None:
            target = dd.latched_enemy
            if target.state in ("dead", "popping", "crushed_by_rock"):
                dd.latched_enemy = None
                dd.harpoon_active = False
                dd.harpoon_len = 0.0
                return

            do_pump = False
            if inp.get("a_just") and dd.pump_cd <= 0.0:
                do_pump = True
                dd.hold_pump_t = 0.25
            elif inp.get("a"):
                dd.hold_pump_t -= dt
                if dd.hold_pump_t <= 0.0:
                    do_pump = True
                    dd.hold_pump_t = 0.25
            else:
                dd.hold_pump_t = 0.08

            if do_pump:
                dd.pump_cd = 0.085
                dd.pump_anim_t = 0.14
                self._inflate_enemy(target)
            return

        # Start new harpoon throw on A press
        if inp.get("a_just") and not dd.harpoon_active and dd.pump_cd <= 0.0:
            # Cannot fire straight UP from the sky surface into empty sky
            if not (dd.dir == DIR_UP and dd.y <= SURFACE_Y + 1):
                dd.harpoon_active = True
                dd.harpoon_retracting = False
                dd.harpoon_len = 3.0
                dd.harpoon_dir = dd.dir
                dd.throw_freeze_t = 0.08
                if not self.demo_mode:
                    self.ah.play("harpoon")

        if not dd.harpoon_active:
            return

        if not dd.harpoon_retracting:
            dd.harpoon_len += 130.0 * dt
            hx = dd.x + DIR_DX[dd.harpoon_dir] * dd.harpoon_len
            hy = dd.y + DIR_DY[dd.harpoon_dir] * dd.harpoon_len

            # Check screen bounds or rock block
            if (
                hx < 2 or hx >= SCREEN_W - 2 or hy < SURFACE_Y - 3 or hy >= SCREEN_H - 2
                or self._blocking_rock_at(hx, hy, radius=5.5) is not None
            ):
                dd.harpoon_retracting = True
            else:
                # Count consecutive solid sub-tiles along ray (allows piercing thin <=4px dirt sliver!)
                solid_run = 0
                steps = int(dd.harpoon_len / 2.0)
                for s in range(2, steps + 1):
                    sx = dd.x + DIR_DX[dd.harpoon_dir] * (s * 2.0)
                    sy = dd.y + DIR_DY[dd.harpoon_dir] * (s * 2.0)
                    if self.is_sub_solid_px(sx, sy):
                        solid_run += 1
                        if solid_run >= 3:
                            break
                    else:
                        solid_run = 0
                if solid_run >= 3:
                    dd.harpoon_retracting = True

            # Check enemy hit along tip!
            if not dd.harpoon_retracting:
                hit_enemy = self._find_enemy_hit_by_harpoon(hx, hy)
                if hit_enemy is not None:
                    dd.harpoon_active = False
                    dd.latched_enemy = hit_enemy
                    dd.pump_cd = 0.11
                    dd.hold_pump_t = 0.26
                    dd.pump_anim_t = 0.14
                    hit_enemy.pump_horizontal = dd.harpoon_dir in (DIR_LEFT, DIR_RIGHT)
                    if hit_enemy.state in ("ghost", "fire_warn", "firing"):
                        hit_enemy.state = "walk"
                        hit_enemy.fire_reach_px = 0.0
                    self._inflate_enemy(hit_enemy)
                    return

            if dd.harpoon_len >= self.MAX_HARPOON_LEN:
                dd.harpoon_retracting = True
        else:
            dd.harpoon_len -= 190.0 * dt
            if dd.harpoon_len <= 0.0:
                dd.harpoon_len = 0.0
                dd.harpoon_active = False

    def _find_enemy_hit_by_harpoon(self, hx, hy):
        best = None
        best_d2 = 9999.0
        for e in self.enemies:
            if e.state in ("dead", "popping", "crushed_by_rock"):
                continue
            rad = 6.0 + e.inflate * 0.9
            dx = hx - e.x
            dy = hy - e.y
            if abs(dx) <= rad and abs(dy) <= rad:
                d2 = dx * dx + dy * dy
                if d2 < best_d2:
                    best_d2 = d2
                    best = e
        return best

    def _inflate_enemy(self, enemy):
        enemy.inflate = min(4, enemy.inflate + 1)
        enemy.deflate_t = self.params["deflate_stage_time"]
        enemy.fire_reach_px = 0.0
        if enemy.state in ("ghost", "fire_warn", "firing"):
            enemy.state = "walk"

        if enemy.inflate < 4:
            if not self.demo_mode:
                self.ah.play("pump" + str(enemy.inflate))
                self.ah.rumble(0.22 + 0.08 * enemy.inflate, 30)
        else:
            # Stage 4 = POP!!
            enemy.state = "popping"
            enemy.state_t = 0.26
            self.player.latched_enemy = None
            self.player.harpoon_active = False
            self.player.harpoon_len = 0.0

            # Stratum depth 0..3 determines base points (200, 300, 400, 500)
            stratum = int((enemy.y - DIRT_Y) // STRATA_H)
            if stratum < 0:
                stratum = 0
            elif stratum > 3:
                stratum = 3
            pts = PUMP_SCORES[stratum]
            if enemy.kind == "fygar" and enemy.pump_horizontal:
                pts *= 2  # Authentic Namco double points for horizontal Fygar kill!

            self.add_score(pts)
            pcol = GOLD if pts >= 600 else WHITE
            self.popups.append(ScorePopup(enemy.x, enemy.y - 4, str(pts), pcol, 0.95))
            self._spawn_particles(
                enemy.x, enemy.y, RED if enemy.kind == "pooka" else GREEN, count=10, speed=46.0
            )
            self.shake_t = 0.10
            self.shake_mag = 1.0
            if not self.demo_mode:
                self.ah.play("pop")
                self.ah.rumble(0.65, 75)
                self.ah.pulse_led(CYAN if pts >= 600 else ORANGE, 140)

    # ------------------------------------------------------------------
    # Rock Undermining, Wobble, Fall & Multi-Crush Bonus
    # ------------------------------------------------------------------
    def _update_rocks(self, dt):
        dd = self.player
        for rock in self.rocks:
            if rock.state == "done":
                continue

            if rock.state == "idle":
                # Check if tunnel space directly below rock (y + 8) is dug out
                below_y = rock.y + 8.0
                if below_y < SCREEN_H and self.is_tunnel_open_at(rock.x, below_y):
                    # Brief grace if Dig Dug is actively pressing UP directly beneath the boulder
                    dd_pushing_up = (
                        dd.alive
                        and abs(dd.x - rock.x) < 6.0
                        and 0.0 < (dd.y - rock.y) <= 9.0
                        and dd.dir == DIR_UP
                        and dd.is_moving
                    )
                    if dd_pushing_up and rock.hold_grace > 0.0:
                        rock.hold_grace -= dt
                    else:
                        rock.state = "wobble"
                        rock.timer = 0.84
                        rock.wobble_tick = 0
                        if not self.demo_mode:
                            self.ah.play("rock_wobble")

            elif rock.state == "wobble":
                rock.timer -= dt
                tick_n = int((0.84 - rock.timer) * 7.0)
                if tick_n > rock.wobble_tick:
                    rock.wobble_tick = tick_n
                    if not self.demo_mode and tick_n % 2 == 0:
                        self.ah.play("rock_wobble")
                    # Dust crumbs falling beneath wobbling boulder
                    self.particles.append(
                        Particle(rock.x + random.uniform(-3, 3), rock.y + 4, 0, 26, ORANGE, 0.22, 1)
                    )
                if rock.timer <= 0.0:
                    rock.state = "falling"
                    rock.start_fall_y = rock.y
                    rock.crushed_enemies = []
                    # Release any harpoon latched onto enemies about to be hit
                    self.carve_at(rock.x, rock.y, award=False)

            elif rock.state == "falling":
                step_y = 88.0 * dt
                rock.y += step_y
                self.carve_at(rock.x, rock.y, award=False)

                # Pin & crush any overlapping enemies!
                for e in self.enemies:
                    if e.state not in ("dead", "popping", "crushed_by_rock"):
                        if abs(e.x - rock.x) <= 6.8 and abs(e.y - rock.y) <= 6.5:
                            e.state = "crushed_by_rock"
                            e.inflate = 0
                            e.fire_reach_px = 0.0
                            if self.player.latched_enemy is e:
                                self.player.latched_enemy = None
                                self.player.harpoon_active = False
                            rock.crushed_enemies.append(e)

                for e in rock.crushed_enemies:
                    e.x = rock.x
                    e.y = min(float(SCREEN_H - 3), rock.y + 4.0)

                # Check crushing Dig Dug!
                if dd.alive and abs(dd.x - rock.x) <= 5.2 and abs(dd.y - rock.y) <= 5.5:
                    dd.crushed = True
                    self._kill_player()

                if dd.crushed and not dd.alive and abs(dd.x - rock.x) <= 6.0:
                    dd.y = min(float(SCREEN_H - 4), rock.y + 3.0)

                # Landing check: once fallen >= 7.5px, stop when hitting solid undug dirt floor or screen bottom
                fallen_dist = rock.y - rock.start_fall_y
                hit_bottom = rock.y >= float(row_to_y(ROWS - 1))
                hit_solid_floor = (
                    fallen_dist >= 7.5
                    and not hit_bottom
                    and self.is_sub_solid_px(rock.x - 1, rock.y + 5.0)
                    and self.is_sub_solid_px(rock.x + 1, rock.y + 5.0)
                )

                if hit_bottom or hit_solid_floor:
                    if hit_bottom:
                        rock.y = float(row_to_y(ROWS - 1))
                    rock.state = "cracked"
                    rock.timer = 0.36
                    self.shake_t = 0.18
                    self.shake_mag = 2.0
                    self._spawn_particles(rock.x, rock.y, ORANGE, count=8, speed=42.0)

                    kills = len(rock.crushed_enemies)
                    if kills > 0:
                        bonus = ROCK_CRUSH_SCORES[min(len(ROCK_CRUSH_SCORES) - 1, kills)]
                        self.add_score(bonus)
                        self.popups.append(ScorePopup(rock.x, rock.y - 6, str(bonus), GOLD, 1.15))

                    self.rocks_dropped += 1
                    if self.rocks_dropped >= 2 and not self.veggie_spawned:
                        self.veggie_spawned = True
                        vkind, vname, vpts = get_round_vegetable(self.round_num)
                        self.veggie = BonusVegetable(vkind, vname, vpts, 64.0, float(row_to_y(6)))

                    if not self.demo_mode:
                        self.ah.play("rock_crush")
                        self.ah.rumble(0.75, 95)
                        if kills > 0:
                            self.ah.pulse_led(GOLD, 220)

            elif rock.state == "cracked":
                rock.timer -= dt
                if rock.timer <= 0.0:
                    for e in rock.crushed_enemies:
                        e.state = "dead"
                    rock.state = "done"

    # ------------------------------------------------------------------
    # Enemy AI: Tunnel Pursuit, Ghosting, Fygar Fire & Last-Enemy Escape
    # ------------------------------------------------------------------
    def _update_enemies(self, dt):
        dd = self.player
        speed_mult = 1.24 if self.hurry_up else 1.0

        for e in self.enemies:
            if e.state in ("dead", "crushed_by_rock"):
                continue

            if e.state == "popping":
                e.state_t -= dt
                if e.state_t <= 0.0:
                    e.state = "dead"
                continue

            e.anim_t += dt * (10.0 if self.hurry_up else 7.5)

            # Handle gradual deflation when partially pumped (Stages 1..3)
            if e.inflate > 0:
                if dd.latched_enemy is not e:
                    e.deflate_t -= dt
                    if e.deflate_t <= 0.0:
                        e.inflate -= 1
                        if e.inflate > 0:
                            e.deflate_t = self.params["deflate_stage_time"]
                        else:
                            e.state = "walk"
                continue

            # --- Fygar Wing-Flap Warning & 3-Tile Horizontal Fire Breath ---
            if e.state == "fire_warn":
                e.state_t -= dt
                if e.state_t <= 0.0:
                    e.state = "firing"
                    e.state_t = 0.50
                    e.fire_reach_px = 6.0
                    if not self.demo_mode:
                        self.ah.play("fire")
                        self.ah.rumble(0.30, 55)
                self._check_enemy_touch_player(e)
                continue

            if e.state == "firing":
                e.state_t -= dt
                # Extend fire stream from 8px -> 16px -> 24px (3 grid cells!), clamped by thick dirt/rocks
                progress = 1.0 - max(0.0, e.state_t / 0.50)
                desired_len = 8.0 if progress < 0.30 else (16.0 if progress < 0.62 else 24.0)
                e.fire_reach_px = self._compute_fire_reach(e, desired_len)
                self._check_fire_hit_player(e)
                self._check_enemy_touch_player(e)
                if e.state_t <= 0.0:
                    e.fire_reach_px = 0.0
                    e.state = "walk"
                    e.fire_timer = self.params["fire_interval"]
                continue

            # --- Ghosting Mode (Phasing straight through solid dirt) ---
            if e.state == "ghost":
                e.ghost_elapsed += dt
                if e.escaping:
                    tx = 4.0 if e.y <= SURFACE_Y + 3.0 else float(col_to_x(7))
                    ty = float(SURFACE_Y)
                else:
                    tx = dd.x
                    ty = dd.y

                dx = tx - e.x
                dy = ty - e.y
                dist = math.sqrt(dx * dx + dy * dy)
                gspd = self.params["ghost_speed"] * speed_mult
                if dist > 0.5:
                    vx = (dx / dist) * gspd
                    vy = (dy / dist) * gspd
                    e.x += vx * dt
                    e.y += vy * dt
                    if abs(vx) > 0.5:
                        e.facing_lr = DIR_RIGHT if vx > 0 else DIR_LEFT

                # Materialize back into an open tunnel cell center once past minimum ghost duration
                if e.ghost_elapsed >= 0.65:
                    cc = nearest_col(e.x)
                    cr = nearest_row(e.y)
                    if cr >= (0 if not e.escaping else -1):
                        cx = float(col_to_x(cc))
                        cy = float(row_to_y(cr))
                        if (
                            abs(e.x - cx) <= 2.4
                            and abs(e.y - cy) <= 2.4
                            and self.is_tunnel_open_at(cx, cy)
                            and self._blocking_rock_at(cx, cy, 7.0) is None
                        ):
                            e.x = cx
                            e.y = cy
                            e.state = "walk"
                            e.ghost_timer = self.params["ghost_interval"]
                            e.last_turn_cell = (-99, -99)

                self._check_enemy_touch_player(e)
                continue

            # --- Standard Tunnel Walk Mode ---
            # Escape surface sprint off top-left exit!
            if e.escaping and abs(e.y - SURFACE_Y) <= 1.5:
                e.y = float(SURFACE_Y)
                e.dir = DIR_LEFT
                e.facing_lr = DIR_LEFT
                e.x -= self.params["enemy_speed"] * 1.28 * dt
                self._check_enemy_touch_player(e)
                if e.x < -5.0:
                    e.state = "dead"
                continue

            # Countdown ghost timer
            e.ghost_timer -= dt
            if e.ghost_timer <= 0.0:
                e.state = "ghost"
                e.ghost_elapsed = 0.0
                continue

            # Fygar fire breath trigger
            if e.kind == "fygar" and not e.escaping and e.dir in (DIR_LEFT, DIR_RIGHT):
                aligned = abs(e.y - dd.y) <= 10.0 and (
                    (e.dir == DIR_RIGHT and 0 < dd.x - e.x <= 38.0)
                    or (e.dir == DIR_LEFT and 0 < e.x - dd.x <= 38.0)
                )
                e.fire_timer -= dt * (2.2 if aligned else 1.0)
                if e.fire_timer <= 0.0 and self._compute_fire_reach(e, 8.0) >= 6.0:
                    e.state = "fire_warn"
                    e.state_t = 0.38
                    continue

            # Move along dug tunnels & steer at grid cell centers
            espd = self.params["enemy_speed"] * speed_mult
            if e.escaping:
                espd *= 1.15
            self._step_enemy_tunnel_walk(e, espd * dt)
            self._check_enemy_touch_player(e)

    def _can_enemy_go(self, cx, cy, d, allow_surface=False):
        nx = cx + DIR_DX[d] * 8.0
        ny = cy + DIR_DY[d] * 8.0
        min_y = SURFACE_Y if allow_surface else row_to_y(0)
        if nx < 4.0 or nx > SCREEN_W - 4.0 or ny < min_y or ny > row_to_y(ROWS - 1):
            return False
        if self._blocking_rock_at(nx, ny, radius=6.8) is not None:
            return False
        # Both midpoint (4px ahead) and target cell center (8px ahead) must be dug open!
        mx = cx + DIR_DX[d] * 4.0
        my = cy + DIR_DY[d] * 4.0
        return self.is_tunnel_open_at(mx, my) and self.is_tunnel_open_at(nx, ny)

    def _step_enemy_tunnel_walk(self, e, dist_px):
        allow_surface = e.escaping or (self.player.y <= SURFACE_Y + 2.0)
        cc = nearest_col(e.x)
        cr = nearest_row(e.y)
        cx = float(col_to_x(cc))
        cy = float(row_to_y(cr))

        dist_to_center = abs(e.x - cx) + abs(e.y - cy)
        if dist_to_center <= 1.2 and (cc, cr) != e.last_turn_cell:
            e.x = cx
            e.y = cy
            e.last_turn_cell = (cc, cr)

            # Gather open directions
            open_dirs = []
            for d in (DIR_RIGHT, DIR_DOWN, DIR_LEFT, DIR_UP):
                if self._can_enemy_go(cx, cy, d, allow_surface):
                    open_dirs.append(d)

            if len(open_dirs) == 0:
                # Completely boxed in -> ghost out!
                e.state = "ghost"
                e.ghost_elapsed = 0.0
                return
            elif len(open_dirs) == 1:
                e.dir = open_dirs[0]
            else:
                opp = OPPOSITE_DIR[e.dir]
                choices = [d for d in open_dirs if d != opp]
                if not choices:
                    choices = open_dirs

                if e.escaping:
                    tx = 4.0
                    ty = float(SURFACE_Y)
                else:
                    # Slight flank offset per enemy index so multiple Pookas pincer cleanly
                    flank = ((e.idx % 3) - 1) * 8.0
                    tx = self.player.x + flank
                    ty = self.player.y

                best_d = choices[0]
                best_score = 1e9
                for d in choices:
                    nx = cx + DIR_DX[d] * 8.0
                    ny = cy + DIR_DY[d] * 8.0
                    sc = (nx - tx) * (nx - tx) + (ny - ty) * (ny - ty)
                    if sc < best_score:
                        best_score = sc
                        best_d = d
                e.dir = best_d

        # Advance in e.dir, checking ahead if approaching a dead-end wall mid-cell
        nx = e.x + DIR_DX[e.dir] * dist_px
        ny = e.y + DIR_DY[e.dir] * dist_px
        lead_x = nx + DIR_DX[e.dir] * 3.5
        lead_y = ny + DIR_DY[e.dir] * 3.5
        min_y = SURFACE_Y if allow_surface else row_to_y(0)

        blocked = (
            nx < 4.0
            or nx > SCREEN_W - 4.0
            or ny < min_y
            or ny > row_to_y(ROWS - 1)
            or self.is_sub_solid_px(lead_x, lead_y)
            or self._blocking_rock_at(nx, ny, radius=6.8) is not None
        )

        if blocked:
            e.x = cx
            e.y = cy
            e.last_turn_cell = (-99, -99)
            e.dir = OPPOSITE_DIR[e.dir]
        else:
            e.x = nx
            e.y = ny
            if abs(e.x - cx) + abs(e.y - cy) > 2.5:
                e.last_turn_cell = (-99, -99)

        if e.dir == DIR_LEFT:
            e.facing_lr = DIR_LEFT
        elif e.dir == DIR_RIGHT:
            e.facing_lr = DIR_RIGHT

    def _compute_fire_reach(self, fygar, max_len):
        sgn = 1.0 if fygar.facing_lr == DIR_RIGHT else -1.0
        reach = 0.0
        solid_run = 0
        for step in range(2, int(max_len) + 1, 2):
            fx = fygar.x + sgn * (4.0 + step)
            fy = fygar.y
            if fx < 2.0 or fx >= SCREEN_W - 2.0:
                break
            if self._blocking_rock_at(fx, fy, radius=5.5) is not None:
                break
            if self.is_sub_solid_px(fx, fy):
                solid_run += 1
                if solid_run >= 2:
                    break
            else:
                solid_run = 0
            reach = float(step)
        return reach

    def _check_fire_hit_player(self, fygar):
        dd = self.player
        if not dd.alive or fygar.fire_reach_px <= 2.0:
            return
        if abs(dd.y - fygar.y) > 5.2:
            return
        if fygar.facing_lr == DIR_RIGHT:
            x0 = fygar.x + 3.0
            x1 = fygar.x + 4.0 + fygar.fire_reach_px
        else:
            x0 = fygar.x - 4.0 - fygar.fire_reach_px
            x1 = fygar.x - 3.0
        if x0 <= dd.x <= x1:
            self._kill_player()

    def _check_enemy_touch_player(self, enemy):
        dd = self.player
        if not dd.alive or enemy.inflate > 0:
            return
        if abs(enemy.x - dd.x) <= 5.4 and abs(enemy.y - dd.y) <= 5.4:
            self._kill_player()

    def _kill_player(self):
        dd = self.player
        if not dd.alive:
            return
        dd.alive = False
        dd.is_moving = False
        dd.is_digging = False
        dd.harpoon_active = False
        dd.latched_enemy = None
        dd.death_t = 0.0
        self.phase = "dying"
        self.shake_t = 0.22
        self.shake_mag = 2.0
        if not self.demo_mode:
            self.ah.play("death")
            self.ah.rumble(0.80, 180)
            self.ah.pulse_led(RED, 320)

    # ------------------------------------------------------------------
    # Bonus Vegetable & Visual Effects
    # ------------------------------------------------------------------
    def _update_vegetable(self, dt):
        if self.veggie is None:
            return
        self.veggie.age += dt
        self.veggie.ttl -= dt
        if self.veggie.ttl <= 0.0:
            self.veggie = None
            return
        dd = self.player
        if (
            self.veggie.age >= 0.20
            and dd.alive
            and abs(dd.x - self.veggie.x) <= 6.8
            and abs(dd.y - self.veggie.y) <= 6.8
        ):
            pts = self.veggie.points
            self.add_score(pts)
            self.popups.append(ScorePopup(self.veggie.x, self.veggie.y - 5, str(pts), GOLD, 1.15))
            self._spawn_particles(self.veggie.x, self.veggie.y, YELLOW, count=10, speed=44.0)
            self.veggie = None
            if not self.demo_mode:
                self.ah.play("bonus")
                self.ah.rumble(0.40, 60)
                self.ah.pulse_led(GREEN, 200)

    def _update_effects(self, dt):
        kept_popups = []
        for p in self.popups:
            p.life -= dt
            p.y -= 7.0 * dt
            if p.life > 0.0:
                kept_popups.append(p)
        self.popups = kept_popups

        kept_pts = []
        for pt in self.particles:
            pt.life -= dt
            if pt.life > 0.0:
                pt.x += pt.vx * dt
                pt.y += pt.vy * dt
                pt.vy += 65.0 * dt
                kept_pts.append(pt)
        self.particles = kept_pts

    # ------------------------------------------------------------------
    # Live Attract-Mode AI Player (Background Title Demo)
    # ------------------------------------------------------------------
    def _compute_demo_ai_inputs(self, dt):
        inp = {
            "up": False, "down": False, "left": False, "right": False,
            "a": False, "a_just": False, "b_just": False,
        }
        dd = self.player
        if not dd.alive:
            return inp

        # Keep pumping if latched!
        if dd.latched_enemy is not None:
            # Detach if another uninflated enemy is right on top of us!
            for e in self.enemies:
                if e is not dd.latched_enemy and e.state in ("walk", "ghost") and e.inflate == 0:
                    if abs(e.x - dd.x) <= 10.0 and abs(e.y - dd.y) <= 10.0:
                        inp["b_just"] = True
                        return inp
            inp["a"] = True
            inp["a_just"] = (int(self.elapsed * 12.0) % 2 == 0)
            return inp

        # Pick nearest target (bonus veggie first, else closest enemy)
        target_x, target_y = 64.0, 68.0
        best_d2 = 1e9
        nearest_enemy = None
        for e in self.enemies:
            if e.state not in ("dead", "popping", "crushed_by_rock"):
                d2 = (e.x - dd.x) ** 2 + (e.y - dd.y) ** 2
                if d2 < best_d2:
                    best_d2 = d2
                    nearest_enemy = e
                    target_x, target_y = e.x, e.y

        if self.veggie is not None:
            target_x, target_y = self.veggie.x, self.veggie.y

        # Shoot harpoon if aligned and close to an enemy!
        if nearest_enemy is not None and not dd.harpoon_active:
            dx = nearest_enemy.x - dd.x
            dy = nearest_enemy.y - dd.y
            if abs(dy) <= 4.5 and abs(dx) <= 16.5:
                want_d = DIR_RIGHT if dx >= 0 else DIR_LEFT
                if dd.dir == want_d:
                    inp["a_just"] = True
                    return inp
                self._ai_dir = want_d
            elif abs(dx) <= 4.5 and abs(dy) <= 16.5:
                want_d = DIR_DOWN if dy >= 0 else DIR_UP
                if dd.dir == want_d:
                    inp["a_just"] = True
                    return inp
                self._ai_dir = want_d

        # Rethink movement direction periodically
        self._ai_rethink_t -= dt
        if self._ai_rethink_t <= 0.0:
            self._ai_rethink_t = 0.22
            dx = target_x - dd.x
            dy = target_y - dd.y
            if abs(dx) > abs(dy):
                self._ai_dir = DIR_RIGHT if dx > 0 else DIR_LEFT
            else:
                self._ai_dir = DIR_DOWN if dy > 0 else DIR_UP

            # Dodge falling/wobbling rocks directly above!
            for r in self.rocks:
                if r.state in ("wobble", "falling") and abs(dd.x - r.x) < 9.0 and dd.y >= r.y:
                    self._ai_dir = DIR_LEFT if dd.x > 64.0 else DIR_RIGHT

        if self._ai_dir == DIR_UP:
            inp["up"] = True
        elif self._ai_dir == DIR_DOWN:
            inp["down"] = True
        elif self._ai_dir == DIR_LEFT:
            inp["left"] = True
        else:
            inp["right"] = True
        return inp

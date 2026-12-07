# 1982 Namco-faithful Dig-Dug Simulation Engine for Thumby Color (128x128)

import math
import random

from constants import (
    SCREEN_W,
    SCREEN_H,
    SURFACE_Y,
    DIRT_Y,
    STRATA_H,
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
from entities import (
    col_to_x,
    row_to_y,
    nearest_col,
    nearest_row,
    DigDugPlayer,
    Enemy,
    Rock,
    ScorePopup,
    Particle,
    BonusVegetable,
    update_rocks_step,
    update_vegetable_step,
    update_enemies_step,
    compute_demo_ai_inputs,
)


class DigDugGame:
    MAX_HARPOON_LEN = 20.0

    def __init__(self, store, ah):
        self.store = store
        self.ah = ah

        self.state = "title"
        self.phase = "play"
        self.phase_t = 0.0
        self.demo_mode = True

        self.title_idx = 0
        self.opt_idx = 0
        self.pause_idx = 0
        self.selected_start_round = 1

        self.high_score = int(store.get("high_score"))
        self.best_round = int(store.get("best_round"))
        self.start_lives = int(store.get("start_lives"))
        self.difficulty = int(store.get("difficulty"))
        self.palette_mode = int(store.get("palette_mode"))

        self.score = 0
        self.next_extend_score = FIRST_EXTEND_SCORE
        self.lives = 3
        self.round_num = 1
        self.round_elapsed = 0.0
        self.hurry_up = False
        self.hurry_banner_t = 0.0
        self.escape_triggered = False
        self.lone_survivor_t = 0.0

        self.sub_dirt = bytearray(SUB_W * SUB_H)
        self.dug_cells = bytearray(COLS * ROWS)
        self.terrain_DirtyFull = True
        self.carve_events = []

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

        for i in range(SUB_W * SUB_H):
            self.sub_dirt[i] = 1
        for i in range(COLS * ROWS):
            self.dug_cells[i] = 0
        self.carve_events = []
        self.terrain_DirtyFull = True

        layout = get_round_layout(self.round_num)
        for c1, r1, c2, r2 in layout["tunnels"]:
            self._carve_segment(col_to_x(c1), row_to_y(r1), col_to_x(c2), row_to_y(r2), award=False)

        self.rocks = [Rock(rc, rr) for (rc, rr) in layout["rocks"]]
        self.enemies = [
            Enemy(idx, kind, ec, er, edir, self.params)
            for idx, (kind, ec, er, edir) in enumerate(layout["enemies"])
        ]

        if play_intro and not self.demo_mode:
            self.player.reset(108.0, float(SURFACE_Y))
            self.player.dir = DIR_LEFT
            self.phase = "intro"
            self.phase_t = 0.0
            if not silent:
                self.ah.play("round_start")
        else:
            self._carve_center_shaft()
            self.player.reset(64.0, float(row_to_y(6)))
            self.player.dir = DIR_RIGHT
            self.phase = "ready"
            self.phase_t = 1.05
            if not silent:
                self.ah.play("round_start")
        self.ah.reset_walk_phrase()

    def _respawn_after_death(self):
        self._carve_center_shaft()
        self.player.reset(64.0, float(row_to_y(6)))
        self.player.dir = DIR_RIGHT
        self.escape_triggered = False
        self.lone_survivor_t = 0.0
        layout = get_round_layout(self.round_num)
        for e in self.enemies:
            if e.state not in ("dead", "popping", "crushed_by_rock"):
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
        cx = col_to_x(7)
        self._carve_segment(cx, SURFACE_Y, cx, row_to_y(6), award=False)
        self._carve_segment(cx, row_to_y(6), col_to_x(8), row_to_y(6), award=False)

    def _carve_segment(self, x1, y1, x2, y2, award=False):
        dx = x2 - x1
        dy = y2 - y1
        steps = int(max(abs(dx), abs(dy)) / 2.0) + 1
        for i in range(steps + 1):
            t = i / max(1, steps)
            self.carve_at(x1 + dx * t, y1 + dy * t, award=award)

    def carve_at(self, cx, cy, award=True):
        if not self.terrain_DirtyFull:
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

    def step_simulation(self, dt, inp):
        self.elapsed += dt
        if self.shake_t > 0.0:
            self.shake_t = max(0.0, self.shake_t - dt)
        if self.hurry_banner_t > 0.0:
            self.hurry_banner_t = max(0.0, self.hurry_banner_t - dt)

        self._update_effects(dt)

        if self.demo_mode:
            inp = compute_demo_ai_inputs(self, dt)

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
        update_enemies_step(self, dt)
        self._update_vegetable(dt)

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

        any_rock_busy = False
        for r in self.rocks:
            if r.state in ("falling", "cracked"):
                any_rock_busy = True
                break

        alive_cnt = 0
        lone_enemy = None
        for e in self.enemies:
            if e.state != "dead":
                alive_cnt += 1
                lone_enemy = e
        if alive_cnt == 1 and len(self.enemies) > 1 and not self.escape_triggered:
            self.lone_survivor_t += dt
            if self.lone_survivor_t >= 10.5:
                self.escape_triggered = True
                lone_enemy.escaping = True
                if not self.demo_mode:
                    self.ah.play("hurry")

        if alive_cnt == 0 and not any_rock_busy and self.player.alive:
            self.phase = "round_clear"
            self.phase_t = 1.30
            if not self.demo_mode:
                self.ah.play("round_clear")
                self.ah.pulse_led(GREEN, 300)

    def _step_intro(self, dt, inp):
        if inp.get("a_just") or inp.get("b_just"):
            self._carve_center_shaft()
            self.player.reset(64.0, float(row_to_y(6)))
            self.player.dir = DIR_RIGHT
            self.phase = "play"
            return

        dd = self.player
        dd.is_moving = True
        dd.anim_t += dt * 10.0
        target_x = float(col_to_x(7))
        target_y = float(row_to_y(6))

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

    def _desired_dir_from_input(self, inp):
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

        if dd.latched_enemy is not None:
            if want_dir is not None or inp.get("b_just"):
                dd.latched_enemy = None
                dd.harpoon_active = False
                dd.harpoon_len = 0.0
            else:
                dd.is_moving = False
                dd.is_digging = False
                return

        if dd.harpoon_active or dd.throw_freeze_t > 0.0:
            dd.is_moving = False
            dd.is_digging = False
            return

        if want_dir is None:
            dd.is_moving = False
            dd.is_digging = False
            return

        probe_x = dd.x + DIR_DX[want_dir] * 5.0
        probe_y = dd.y + DIR_DY[want_dir] * 5.0
        cutting_ahead = self.is_sub_solid_px(probe_x, probe_y)
        speed = self.params["dd_dig_speed"] if cutting_ahead else self.params["dd_walk_speed"]
        rem = speed * dt

        moved_any = False
        cut_any = 0

        for _ in range(2):
            if rem <= 0.001:
                break
            want_horiz = want_dir in (DIR_LEFT, DIR_RIGHT)
            if want_horiz:
                target_y = float(row_to_y(nearest_row(dd.y)))
                dy_align = target_y - dd.y
                if abs(dy_align) > 0.05:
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
                    nx = max(4.0, min(float(SCREEN_W - 4), dd.x + DIR_DX[want_dir] * rem))
                    if self._can_dd_occupy(nx, dd.y):
                        if abs(nx - dd.x) > 0.001:
                            dd.x = nx
                            moved_any = True
                            cut_any += self.carve_at(dd.x, dd.y, award=True)
                    rem = 0.0
            else:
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
                    ny = max(float(SURFACE_Y), min(float(row_to_y(ROWS - 1)), dd.y + DIR_DY[want_dir] * rem))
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

    def _update_harpoon_and_pump(self, dt, inp):
        dd = self.player
        if not dd.alive:
            return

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

        if inp.get("a_just") and not dd.harpoon_active and dd.pump_cd <= 0.0:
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

            if (
                hx < 2 or hx >= SCREEN_W - 2 or hy < SURFACE_Y - 3 or hy >= SCREEN_H - 2
                or self._blocking_rock_at(hx, hy, radius=5.5) is not None
            ):
                dd.harpoon_retracting = True
            else:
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
            enemy.state = "popping"
            enemy.state_t = 0.26
            self.player.latched_enemy = None
            self.player.harpoon_active = False
            self.player.harpoon_len = 0.0

            stratum = int((enemy.y - DIRT_Y) // STRATA_H)
            if stratum < 0:
                stratum = 0
            elif stratum > 3:
                stratum = 3
            pts = PUMP_SCORES[stratum]
            if enemy.kind == "fygar" and enemy.pump_horizontal:
                pts *= 2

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

    def _update_rocks(self, dt):
        update_rocks_step(self, dt)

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

    def _update_vegetable(self, dt):
        update_vegetable_step(self, dt)

    def _update_effects(self, dt):
        if self.popups:
            i = len(self.popups) - 1
            while i >= 0:
                p = self.popups[i]
                p.life -= dt
                p.y -= 7.0 * dt
                if p.life <= 0.0:
                    self.popups.pop(i)
                i -= 1

        if self.particles:
            i = len(self.particles) - 1
            while i >= 0:
                pt = self.particles[i]
                pt.life -= dt
                if pt.life <= 0.0:
                    self.particles.pop(i)
                else:
                    pt.x += pt.vx * dt
                    pt.y += pt.vy * dt
                    pt.vy += 65.0 * dt
                i -= 1

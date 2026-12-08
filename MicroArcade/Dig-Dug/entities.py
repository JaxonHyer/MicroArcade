# Entities, grid helpers, enemy AI & attract-mode AI for Dig-Dug on Thumby Color

import math
import random

from constants import (
    SCREEN_W,
    SCREEN_H,
    SURFACE_Y,
    CELL,
    COLS,
    ROWS,
    DIR_RIGHT,
    DIR_DOWN,
    DIR_LEFT,
    DIR_UP,
    DIR_DX,
    DIR_DY,
    OPPOSITE_DIR,
    ROCK_CRUSH_SCORES,
    GOLD,
    GREEN,
    ORANGE,
    YELLOW,
    WHITE,
    get_round_vegetable,
)


def col_to_x(col):
    return col * CELL + 4


def row_to_y(row):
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
        self.kind = kind
        self.x = float(col_to_x(col))
        self.y = float(row_to_y(row))
        self.dir = direction
        self.facing_lr = DIR_LEFT if direction == DIR_LEFT else DIR_RIGHT
        self.state = "walk"
        self.state_t = 0.0
        self.inflate = 0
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
        self.state = "idle"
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


def update_rocks_step(game, dt):
    dd = game.player
    for rock in game.rocks:
        if rock.state == "done":
            continue

        if rock.state == "idle":
            below_y = rock.y + 8.0
            if below_y < SCREEN_H and game.is_tunnel_open_at(rock.x, below_y):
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
                    if not game.demo_mode:
                        game.ah.play("rock_wobble")

        elif rock.state == "wobble":
            rock.timer -= dt
            tick_n = int((0.84 - rock.timer) * 7.0)
            if tick_n > rock.wobble_tick:
                rock.wobble_tick = tick_n
                if not game.demo_mode and tick_n % 2 == 0:
                    game.ah.play("rock_wobble")
                game.particles.append(
                    Particle(rock.x + random.uniform(-3, 3), rock.y + 4, 0, 26, ORANGE, 0.22, 1)
                )
            if rock.timer <= 0.0:
                rock.state = "falling"
                rock.start_fall_y = rock.y
                rock.crushed_enemies = []
                game.carve_at(rock.x, rock.y, award=False)

        elif rock.state == "falling":
            rock.y += 88.0 * dt
            game.carve_at(rock.x, rock.y, award=False)

            for e in game.enemies:
                if e.state not in ("dead", "popping", "crushed_by_rock"):
                    if abs(e.x - rock.x) <= 6.8 and abs(e.y - rock.y) <= 6.5:
                        e.state = "crushed_by_rock"
                        e.inflate = 0
                        e.fire_reach_px = 0.0
                        if game.player.latched_enemy is e:
                            game.player.latched_enemy = None
                            game.player.harpoon_active = False
                        rock.crushed_enemies.append(e)

            for e in rock.crushed_enemies:
                e.x = rock.x
                e.y = min(float(SCREEN_H - 3), rock.y + 4.0)

            if dd.alive and abs(dd.x - rock.x) <= 5.2 and abs(dd.y - rock.y) <= 5.5:
                dd.crushed = True
                game._kill_player()

            if dd.crushed and not dd.alive and abs(dd.x - rock.x) <= 6.0:
                dd.y = min(float(SCREEN_H - 4), rock.y + 3.0)

            fallen_dist = rock.y - rock.start_fall_y
            hit_bottom = rock.y >= float(row_to_y(ROWS - 1))
            hit_solid_floor = (
                fallen_dist >= 7.5
                and not hit_bottom
                and game.is_sub_solid_px(rock.x - 1, rock.y + 5.0)
                and game.is_sub_solid_px(rock.x + 1, rock.y + 5.0)
            )

            if hit_bottom or hit_solid_floor:
                if hit_bottom:
                    rock.y = float(row_to_y(ROWS - 1))
                rock.state = "cracked"
                rock.timer = 0.36
                game.shake_t = 0.18
                game.shake_mag = 2.0
                game._spawn_particles(rock.x, rock.y, ORANGE, count=8, speed=42.0)

                kills = len(rock.crushed_enemies)
                if kills > 0:
                    bonus = ROCK_CRUSH_SCORES[min(len(ROCK_CRUSH_SCORES) - 1, kills)]
                    game.add_score(bonus)
                    game.popups.append(ScorePopup(rock.x, rock.y - 6, str(bonus), GOLD, 1.15))

                game.rocks_dropped += 1
                if game.rocks_dropped >= 2 and not game.veggie_spawned:
                    game.veggie_spawned = True
                    vkind, vname, vpts = get_round_vegetable(game.round_num)
                    game.veggie = BonusVegetable(vkind, vname, vpts, 64.0, float(row_to_y(6)))

                if not game.demo_mode:
                    game.ah.play("rock_crush")
                    game.ah.rumble(0.75, 95)
                    if kills > 0:
                        game.ah.pulse_led(GOLD, 220)

        elif rock.state == "cracked":
            rock.timer -= dt
            if rock.timer <= 0.0:
                for e in rock.crushed_enemies:
                    e.state = "dead"
                rock.state = "done"


def update_vegetable_step(game, dt):
    if game.veggie is None:
        return
    game.veggie.age += dt
    game.veggie.ttl -= dt
    if game.veggie.ttl <= 0.0:
        game.veggie = None
        return
    dd = game.player
    if (
        game.veggie.age >= 0.20
        and dd.alive
        and abs(dd.x - game.veggie.x) <= 6.8
        and abs(dd.y - game.veggie.y) <= 6.8
    ):
        pts = game.veggie.points
        game.add_score(pts)
        game.popups.append(ScorePopup(game.veggie.x, game.veggie.y - 5, str(pts), GOLD, 1.15))
        game._spawn_particles(game.veggie.x, game.veggie.y, YELLOW, count=10, speed=44.0)
        game.veggie = None
        if not game.demo_mode:
            game.ah.play("bonus")
            game.ah.rumble(0.40, 60)
            game.ah.pulse_led(GREEN, 200)


def update_enemies_step(game, dt):
    dd = game.player
    speed_mult = 1.24 if game.hurry_up else 1.0

    for e in game.enemies:
        if e.state in ("dead", "crushed_by_rock"):
            continue

        if e.state == "popping":
            e.state_t -= dt
            if e.state_t <= 0.0:
                e.state = "dead"
            continue

        e.anim_t += dt * (10.0 if game.hurry_up else 7.5)

        if e.inflate > 0:
            if dd.latched_enemy is not e:
                e.deflate_t -= dt
                if e.deflate_t <= 0.0:
                    e.inflate -= 1
                    if e.inflate > 0:
                        e.deflate_t = game.params["deflate_stage_time"]
                    else:
                        e.state = "walk"
            continue

        if e.state == "fire_warn":
            e.state_t -= dt
            if e.state_t <= 0.0:
                e.state = "firing"
                e.state_t = 0.50
                e.fire_reach_px = 6.0
                if not game.demo_mode:
                    game.ah.play("fire")
                    game.ah.rumble(0.30, 55)
            game._check_enemy_touch_player(e)
            continue

        if e.state == "firing":
            e.state_t -= dt
            progress = 1.0 - max(0.0, e.state_t / 0.50)
            desired_len = 8.0 if progress < 0.30 else (16.0 if progress < 0.62 else 24.0)
            e.fire_reach_px = game._compute_fire_reach(e, desired_len)
            game._check_fire_hit_player(e)
            game._check_enemy_touch_player(e)
            if e.state_t <= 0.0:
                e.fire_reach_px = 0.0
                e.state = "walk"
                e.fire_timer = game.params["fire_interval"]
            continue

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
            gspd = game.params["ghost_speed"] * speed_mult
            if dist > 0.5:
                vx = (dx / dist) * gspd
                vy = (dy / dist) * gspd
                e.x += vx * dt
                e.y += vy * dt
                if abs(vx) > 0.5:
                    e.facing_lr = DIR_RIGHT if vx > 0 else DIR_LEFT

            if e.ghost_elapsed >= 0.65:
                cc = nearest_col(e.x)
                cr = nearest_row(e.y)
                if cr >= (0 if not e.escaping else -1):
                    cx = float(col_to_x(cc))
                    cy = float(row_to_y(cr))
                    if (
                        abs(e.x - cx) <= 2.4
                        and abs(e.y - cy) <= 2.4
                        and game.is_tunnel_open_at(cx, cy)
                        and game._blocking_rock_at(cx, cy, 7.0) is None
                    ):
                        e.x = cx
                        e.y = cy
                        e.state = "walk"
                        e.ghost_timer = game.params["ghost_interval"]
                        e.last_turn_cell = (-99, -99)

            game._check_enemy_touch_player(e)
            continue

        if e.escaping and abs(e.y - SURFACE_Y) <= 1.5:
            e.y = float(SURFACE_Y)
            e.dir = DIR_LEFT
            e.facing_lr = DIR_LEFT
            e.x -= game.params["enemy_speed"] * 1.28 * dt
            game._check_enemy_touch_player(e)
            if e.x < -5.0:
                e.state = "dead"
            continue

        e.ghost_timer -= dt
        if e.ghost_timer <= 0.0:
            e.state = "ghost"
            e.ghost_elapsed = 0.0
            continue

        if e.kind == "fygar" and not e.escaping and e.dir in (DIR_LEFT, DIR_RIGHT):
            aligned = abs(e.y - dd.y) <= 10.0 and (
                (e.dir == DIR_RIGHT and 0 < dd.x - e.x <= 38.0)
                or (e.dir == DIR_LEFT and 0 < e.x - dd.x <= 38.0)
            )
            e.fire_timer -= dt * (2.2 if aligned else 1.0)
            if e.fire_timer <= 0.0 and game._compute_fire_reach(e, 8.0) >= 6.0:
                e.state = "fire_warn"
                e.state_t = 0.38
                continue

        espd = game.params["enemy_speed"] * speed_mult
        if e.escaping:
            espd *= 1.15
        step_enemy_tunnel_walk(game, e, espd * dt)
        game._check_enemy_touch_player(e)


def can_enemy_go(game, cx, cy, d, allow_surface=False):
    nx = cx + DIR_DX[d] * 8.0
    ny = cy + DIR_DY[d] * 8.0
    min_y = SURFACE_Y if allow_surface else row_to_y(0)
    if nx < 4.0 or nx > SCREEN_W - 4.0 or ny < min_y or ny > row_to_y(ROWS - 1):
        return False
    if game._blocking_rock_at(nx, ny, radius=6.8) is not None:
        return False
    mx = cx + DIR_DX[d] * 4.0
    my = cy + DIR_DY[d] * 4.0
    return game.is_tunnel_open_at(mx, my) and game.is_tunnel_open_at(nx, ny)


def step_enemy_tunnel_walk(game, e, dist_px):
    allow_surface = e.escaping or (game.player.y <= SURFACE_Y + 2.0)
    cc = nearest_col(e.x)
    cr = nearest_row(e.y)
    cx = float(col_to_x(cc))
    cy = float(row_to_y(cr))

    dist_to_center = abs(e.x - cx) + abs(e.y - cy)
    if dist_to_center <= 1.2 and (cc, cr) != e.last_turn_cell:
        e.x = cx
        e.y = cy
        e.last_turn_cell = (cc, cr)

        open_dirs = []
        for d in (DIR_RIGHT, DIR_DOWN, DIR_LEFT, DIR_UP):
            if can_enemy_go(game, cx, cy, d, allow_surface):
                open_dirs.append(d)

        if len(open_dirs) == 0:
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
                flank = ((e.idx % 3) - 1) * 8.0
                tx = game.player.x + flank
                ty = game.player.y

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
        or game.is_sub_solid_px(lead_x, lead_y)
        or game._blocking_rock_at(nx, ny, radius=6.8) is not None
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


_AI_INP = {
    "up": False, "down": False, "left": False, "right": False,
    "a": False, "a_just": False, "b_just": False,
}


def compute_demo_ai_inputs(game, dt):
    inp = _AI_INP
    inp["up"] = False
    inp["down"] = False
    inp["left"] = False
    inp["right"] = False
    inp["a"] = False
    inp["a_just"] = False
    inp["b_just"] = False
    dd = game.player
    if not dd.alive:
        return inp

    if dd.latched_enemy is not None:
        for e in game.enemies:
            if e is not dd.latched_enemy and e.state in ("walk", "ghost") and e.inflate == 0:
                if abs(e.x - dd.x) <= 10.0 and abs(e.y - dd.y) <= 10.0:
                    inp["b_just"] = True
                    return inp
        inp["a"] = True
        inp["a_just"] = (int(game.elapsed * 12.0) % 2 == 0)
        return inp

    target_x, target_y = 64.0, 68.0
    best_d2 = 1e9
    nearest_enemy = None
    for e in game.enemies:
        if e.state not in ("dead", "popping", "crushed_by_rock"):
            d2 = (e.x - dd.x) ** 2 + (e.y - dd.y) ** 2
            if d2 < best_d2:
                best_d2 = d2
                nearest_enemy = e
                target_x, target_y = e.x, e.y

    if game.veggie is not None:
        target_x, target_y = game.veggie.x, game.veggie.y

    if nearest_enemy is not None and not dd.harpoon_active:
        dx = nearest_enemy.x - dd.x
        dy = nearest_enemy.y - dd.y
        if abs(dy) <= 4.5 and abs(dx) <= 16.5:
            want_d = DIR_RIGHT if dx >= 0 else DIR_LEFT
            if dd.dir == want_d:
                inp["a_just"] = True
                return inp
            game._ai_dir = want_d
        elif abs(dx) <= 4.5 and abs(dy) <= 16.5:
            want_d = DIR_DOWN if dy >= 0 else DIR_UP
            if dd.dir == want_d:
                inp["a_just"] = True
                return inp
            game._ai_dir = want_d

    game._ai_rethink_t -= dt
    if game._ai_rethink_t <= 0.0:
        game._ai_rethink_t = 0.22
        dx = target_x - dd.x
        dy = target_y - dd.y
        if abs(dx) > abs(dy):
            game._ai_dir = DIR_RIGHT if dx > 0 else DIR_LEFT
        else:
            game._ai_dir = DIR_DOWN if dy > 0 else DIR_UP

        for r in game.rocks:
            if r.state in ("wobble", "falling") and abs(dd.x - r.x) < 9.0 and dd.y >= r.y:
                game._ai_dir = DIR_LEFT if dd.x > 64.0 else DIR_RIGHT

    if game._ai_dir == DIR_UP:
        inp["up"] = True
    elif game._ai_dir == DIR_DOWN:
        inp["down"] = True
    elif game._ai_dir == DIR_LEFT:
        inp["left"] = True
    else:
        inp["right"] = True
    return inp

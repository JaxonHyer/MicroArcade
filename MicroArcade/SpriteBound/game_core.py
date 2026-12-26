# SpriteBound core simulation (headless-testable, device-agnostic).
#
# The Renderer feeds on the plain-data state this class mutates; nothing here
# imports engine modules, so the whole game simulates identically in tests.

import math

from levels import STAGES, build_platforms

W = 128
H = 128

GRAVITY = 280.0
MAX_FALL = 260.0
JUMP_VY = -135.0        # ~32 px rise
SPRING_VY = -195.0      # ~68 px rise
MAX_RUN = 95.0
GROUND_ACCEL = 520.0
AIR_ACCEL = 380.0
FRICTION = 8.0          # exponential vx decay when no input
COYOTE_TIME = 0.09
JUMP_BUFFER = 0.12

# SpriteBound runs 1.25x faster than real-time: the tick interval is scaled
# down so each engine tick advances 1.25x the game-time. Applied at the call
# site in main.py (step() defaults to 1.0 so the pure simulation stays
# frame-accurate for tests). The tick rate is 30 FPS (see main.py); effective
# speed equals SPEED_SCALE regardless of FPS as long as dt is not clamped, so
# the dt cap below is raised to 1/25 to leave headroom above a 30 FPS frame
# (1/30) and keep the 1.25x speed exact under frame jitter.
SPEED_SCALE = 1.25

# Integer SIN/COS LUT (256 steps, scaled by 256). Built once at import via
# math (one-time cost); per-frame code reads the integer LUT so no libm float
# is allocated on the hot path. math.sin/cos/radians in per-frame code would
# each allocate a float (and call into libm), which on the real RP2350 stalls
# the game via GC pressure -- the emulator is fast enough to hide it, the
# device is not.
_SIN_AI = 40.7436654315256  # 256 / (2*pi): radians -> LUT index
_SIN = [0] * 256
_COS = [0] * 256
for _i in range(256):
    _a = _i * 0.02454369260617026  # 2*pi / 256
    _SIN[_i] = int(math.sin(_a) * 256)
    _COS[_i] = int(math.cos(_a) * 256)
del _i, _a


def _sin(t):
    """math.sin(t) via the LUT -- no per-frame libm float allocation."""
    return _SIN[int(t * _SIN_AI) & 255] / 256.0


def _cos(t):
    """math.cos(t) via the LUT -- no per-frame libm float allocation."""
    return _COS[int(t * _SIN_AI) & 255] / 256.0

PIP_W = 12
PIP_H = 14

# RGB565 colors used by particles / LED pulses
C_GOLD = 0xFFE0
C_WHITE = 0xFFFF
C_CYAN = 0x671F
C_PINK = 0xFB52
C_GREEN = 0x4350
C_PURPLE = 0x4B7F
C_SILVER = 0xB5FA
C_RED = 0xFAAA
C_ICE = 0x55FC

# Platform kinds
NORMAL, VANISH, MOVER, SPRING, GOAL = "n", "v", "m", "s", "g"

SLIME_SPEED = 26.0
BAT_WOBBLE_X = 14.0
BAT_WOBBLE_Y = 10.0


def clamp(v, lo, hi):
    if v < lo:
        return lo
    if v > hi:
        return hi
    return v


class SpriteBoundGame:
    """Full game state machine: title -> play -> clear -> ... -> victory."""

    def __init__(self, store=None, audio=None):
        self.store = store
        self.audio = audio
        self.state = "title"
        self.title_stage = 0
        if store is not None:
            self.title_stage = clamp(store.get("last_stage"), 0, 22)
        self.title_t = 0.0
        self.best_score = store.get("best_score") if store is not None else 0
        self.best_falls = store.get("best_falls") if store is not None else -1

        self.stage = 0
        self.score = 0
        self.falls = 0
        self.gems_run = 0
        self.gems_possible_run = self._total_gems()

        self.time = 0.0          # global clock for sprite animation
        self.stage_time = 0.0
        self.banner = ""
        self.banner_t = 0.0
        self.banner_color = "white"
        self.flash_t = 0.0
        self.shake = 0.0
        self.die_t = 0.0
        self.clear_t = 0.0
        self.victory_saved = False
        self.new_best = False
        self.pause_idx = 0
        self.pause_options = ("RESUME", "SOUND: ON", "QUIT")

        self.platforms = []
        self.gems = []
        self.slimes = []
        self.bats = []
        self.particles = []
        self.stage_name = STAGES[0]["name"]
        self.stage_bg = STAGES[0]["bg"]
        self.stage_tiles = STAGES[0]["tiles"]
        self.flag = (0.0, 0.0)
        self.spawn = (58.0, 96.0)
        self.checkpoint = (58.0, 96.0, 0.0)
        self.player = self._new_player()
        self.camera = 0.0
        self.gems_got = 0
        self.gems_total = 0
        self.perfect_given = False

    # ------------------------------------------------------------------
    # Setup helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _total_gems():
        total = 0
        for stage in STAGES:
            total += len(stage["gems"])
        return total

    @staticmethod
    def _new_player():
        return {
            "x": 58.0, "y": 96.0, "vx": 0.0, "vy": 0.0,
            "w": PIP_W, "h": PIP_H, "face": 1,
            "ground": False, "riding": None,
            "coyote": 0.0, "buffer": 0.0,
            "invuln": 0.0, "anim_t": 0.0, "stretch": 0.0,
        }

    def _load_stage(self, index):
        stage = STAGES[index]
        self.stage = index
        self.stage_name = stage["name"]
        self.stage_bg = stage["bg"]
        self.stage_tiles = stage["tiles"]
        self.platforms = build_platforms(index)
        self.flag = (float(stage["flag"][0]), float(stage["flag"][1]))
        self.spawn = (float(stage["spawn"][0]), float(stage["spawn"][1]))
        self.gems = [{"x": float(g[0]), "y": float(g[1]), "taken": False}
                     for g in stage["gems"]]
        self.gems_total = len(self.gems)
        self.gems_got = 0
        self.perfect_given = False
        self._reset_enemies(stage)
        self.particles = []
        self.stage_time = 0.0
        px, py = self.spawn
        self.player = self._new_player()
        self.player["x"] = px
        self.player["y"] = py
        self.camera = py - 62.0
        self.checkpoint = (px, py, self.camera)

    def _reset_enemies(self, stage=None):
        if stage is None:
            stage = STAGES[self.stage]
        self.slimes = []
        for sx, sy, x0, x1 in stage["slimes"]:
            self.slimes.append({
                "x": float(sx), "y": float(sy),
                "x0": float(x0), "x1": float(x1),
                "dir": 1.0, "dead": False, "dead_t": 0.0,
            })
        self.bats = []
        for i, (bx, by) in enumerate(stage["bats"]):
            self.bats.append({
                "ax": float(bx), "ay": float(by),
                "x": float(bx), "y": float(by),
                "t": 1.7 * i, "dead": False, "dead_t": 0.0,
            })

    def start_run(self, stage):
        self.stage = clamp(stage, 0, 22)
        self.score = 0
        self.falls = 0
        self.gems_run = 0
        self.gems_possible_run = self._total_gems()
        self.victory_saved = False
        self.new_best = False
        self._load_stage(self.stage)
        self.state = "playing"
        self.flash_banner(STAGES[self.stage]["hint"], 2.2, "gold")

    def respawn(self):
        px, py, cam = self.checkpoint
        p = self._new_player()
        p["x"] = px
        p["y"] = py
        p["invuln"] = 1.2
        self.player = p
        self.camera = cam
        # Restore crumbling platforms and enemies for a fair retry.
        for plat in self.platforms:
            if plat["vanish"] < 0.0:
                plat["vanish"] = 0.0
                plat["respawn"] = 0.0
        self._reset_enemies()
        self.particles = []
        self.state = "playing"
        self.flash_banner("TRY AGAIN!", 1.2, "cyan")

    def flash_banner(self, text, seconds, color="white"):
        self.banner = text
        self.banner_t = seconds
        self.banner_color = color

    def next_stage(self):
        self.gems_run += self.gems_got
        if self.stage < 2:
            self._load_stage(self.stage + 1)
            self.state = "playing"
            self.flash_banner(STAGES[self.stage]["hint"], 2.2, "gold")
        else:
            self.state = "victory"
            if self.audio is not None:
                self.audio.play("win")
            if self.store is not None and not self.victory_saved:
                self.new_best = self.store.record_run(self.score, self.falls)
                self.victory_saved = True
                self.best_score = self.store.get("best_score")
                self.best_falls = self.store.get("best_falls")

    # ------------------------------------------------------------------
    # Particles
    # ------------------------------------------------------------------

    def spawn_particles(self, x, y, count, colors, speed=60.0, up=0.0,
                        life=0.5, grav=140.0, size=1):
        for i in range(count):
            if len(self.particles) >= 44:
                self.particles.pop(0)
            ang = ((i * 137.5 + self.time * 91.0) % 360) * 0.017453292519943295
            vx = speed * _cos(ang)
            vy = speed * _sin(ang) - up
            self.particles.append({
                "x": x, "y": y, "vx": vx, "vy": vy,
                "life": life * (0.6 + 0.4 * ((i * 7) % 5) / 4.0),
                "color": colors[i % len(colors)],
                "grav": grav, "size": size,
            })

    def _update_particles(self, dt):
        # Filter in place: compact surviving particles to the front of the
        # list and truncate, instead of building a fresh `keep` list every
        # frame (the WASM build's broken gc.collect() means the old list would
        # leak until heap exhaustion).
        j = 0
        for i in range(len(self.particles)):
            pt = self.particles[i]
            pt["life"] -= dt
            if pt["life"] <= 0:
                continue
            pt["x"] += pt["vx"] * dt
            pt["y"] += pt["vy"] * dt
            pt["vy"] += pt["grav"] * dt
            self.particles[j] = pt
            j += 1
        if j < len(self.particles):
            del self.particles[j:]

    # ------------------------------------------------------------------
    # Main step
    # ------------------------------------------------------------------

    def step(self, dt, inp, speed=1.0):
        # Cap raw dt against stalls, then apply the speed scale so the
        # simulation advances `speed`x game-time per tick. The cap is 1/25:
        # above a 30 FPS frame (1/30) so steady-state frames are never clamped
        # (preserving the exact 1.25x speed), while still bounding a stalled
        # frame's game-time advance.
        dt = min(dt, 1.0 / 25.0) * speed
        self.time += dt
        if self.shake > 0:
            self.shake = max(0.0, self.shake - dt)
        if self.flash_t > 0:
            self.flash_t = max(0.0, self.flash_t - dt)
        if self.banner_t > 0:
            self.banner_t = max(0.0, self.banner_t - dt)
        if self.audio is not None:
            self.audio.update(dt * 1000.0)

        state = self.state
        if state == "title":
            self._step_title(dt, inp)
        elif state == "playing":
            self._step_playing(dt, inp)
        elif state == "dying":
            self._step_dying(dt)
        elif state == "clear":
            self._step_clear(dt, inp)
        elif state == "victory":
            self._update_particles(dt)
            if inp.get("a_just") or inp.get("b_just") or inp.get("menu_just"):
                self.state = "title"
        elif state == "paused":
            self._step_paused(dt, inp)

    # -- title ----------------------------------------------------------

    def _step_title(self, dt, inp):
        self.title_t += dt
        if inp.get("lb_just"):
            self.title_stage = (self.title_stage - 1) % 23
            if self.audio is not None:
                self.audio.play("menu_move")
        if inp.get("rb_just"):
            self.title_stage = (self.title_stage + 1) % 23
            if self.audio is not None:
                self.audio.play("menu_move")
        if inp.get("a_just"):
            if self.audio is not None:
                self.audio.play("menu_ok")
            if self.store is not None:
                self.store.set("last_stage", self.title_stage)
            self.start_run(self.title_stage)

    # -- paused ---------------------------------------------------------

    def _step_paused(self, dt, inp):
        if inp.get("menu_just") or inp.get("b_just"):
            if self.audio is not None:
                self.audio.play("menu_ok")
            self.state = "playing"
            return
        if inp.get("up_nav"):
            self.pause_idx = (self.pause_idx - 1) % 23
            if self.audio is not None:
                self.audio.play("menu_move")
        elif inp.get("down_nav"):
            self.pause_idx = (self.pause_idx + 1) % 23
            if self.audio is not None:
                self.audio.play("menu_move")
        if inp.get("a_just"):
            if self.pause_idx == 0:
                if self.audio is not None:
                    self.audio.play("menu_ok")
                self.state = "playing"
            elif self.pause_idx == 1:
                if self.audio is not None:
                    self.audio.sound_on = not self.audio.sound_on
                    self.audio.play("menu_ok")
                if self.store is not None:
                    self.store.set("sound_on", 1 if self.audio.sound_on else 0)
                self.pause_options = (
                    "RESUME",
                    "SOUND: " + ("ON" if self.audio.sound_on else "OFF"),
                    "QUIT",
                )
            else:
                if self.store is not None:
                    self.store.set("last_stage", self.stage)
                self.state = "title"

    # -- playing ---------------------------------------------------------

    def _step_playing(self, dt, inp):
        p = self.player
        self.stage_time += dt

        if inp.get("menu_just"):
            if self.audio is not None:
                self.audio.play("menu_ok")
            self.pause_idx = 0
            self.state = "paused"
            return

        self._update_platforms(dt)

        # Carry the player on a moving platform they stood on last frame.
        if p["riding"] is not None:
            p["x"] += p["riding"]["dx"]

        self._player_motion(dt, inp)
        self._update_enemies(dt)
        self._collide_enemies()
        self._collide_gems()
        self._check_flag()
        self._update_particles(dt)

        # Fell off the bottom of the camera window.
        if p["y"] - self.camera > 146:
            self._start_dying()
            return

        # Camera rises smoothly, never descends.
        target = p["y"] - 60.0
        if target < self.camera:
            self.camera += (target - self.camera) * min(1.0, dt * 6.0)

        if p["invuln"] > 0:
            p["invuln"] = max(0.0, p["invuln"] - dt)
        p["anim_t"] += dt
        if p["stretch"] > 0:
            p["stretch"] = max(0.0, p["stretch"] - dt)

    def _update_platforms(self, dt):
        for plat in self.platforms:
            kind = plat["kind"]
            if kind == MOVER:
                t = (self.stage_time / max(0.1, plat["period"])) * 6.2831853 \
                    + plat["phase"]
                new_x = plat["base_x"] + plat["range"] * _sin(t)
                plat["dx"] = new_x - plat["x"]
                plat["x"] = new_x
            elif kind == VANISH:
                if plat["vanish"] > 0.0:
                    plat["vanish"] += dt
                    if plat["vanish"] > 0.55:
                        plat["vanish"] = -1.0
                        plat["respawn"] = 2.6
                        self.spawn_particles(
                            plat["x"] + plat["w"] / 2.0, plat["y"] + 3.0, 8,
                            (C_ICE, C_CYAN, C_SILVER), 46.0, 30.0, 0.55, 150.0)
                        if self.audio is not None:
                            self.audio.play("crumble")
                elif plat["vanish"] < 0.0:
                    plat["respawn"] -= dt
                    if plat["respawn"] <= 0.0:
                        plat["vanish"] = 0.0
            elif kind == SPRING:
                if plat["squash"] > 0:
                    plat["squash"] = max(0.0, plat["squash"] - dt)

    def _player_motion(self, dt, inp):
        p = self.player

        move = 0
        if inp.get("left"):
            move -= 1
        if inp.get("right"):
            move += 1
        if move != 0:
            accel = GROUND_ACCEL if p["ground"] else AIR_ACCEL
            p["vx"] += move * accel * dt
            p["face"] = move
        else:
            rate = FRICTION if p["ground"] else FRICTION * 0.45
            p["vx"] -= p["vx"] * min(1.0, rate * dt)
        p["vx"] = clamp(p["vx"], -MAX_RUN, MAX_RUN)

        # Buffered jump + coyote time.
        if inp.get("a_just"):
            p["buffer"] = JUMP_BUFFER
        if p["buffer"] > 0:
            p["buffer"] -= dt
        if p["coyote"] > 0:
            p["coyote"] -= dt
        if p["buffer"] > 0 and p["coyote"] > 0:
            p["vy"] = JUMP_VY
            p["buffer"] = 0.0
            p["coyote"] = 0.0
            p["ground"] = False
            p["riding"] = None
            p["stretch"] = 0.18
            self.spawn_particles(p["x"] + 6, p["y"] + 12, 4,
                                 (C_WHITE, C_SILVER), 30.0, 10.0, 0.3, 60.0)
            if self.audio is not None:
                self.audio.play("jump")

        # Horizontal motion + wall clamp.
        p["x"] += p["vx"] * dt
        if p["x"] < 2:
            p["x"] = 2.0
            p["vx"] = 0.0
        elif p["x"] + PIP_W > 126:
            p["x"] = 126.0 - PIP_W
            p["vx"] = 0.0

        # Vertical motion.
        p["vy"] += GRAVITY * dt
        if p["vy"] > MAX_FALL:
            p["vy"] = MAX_FALL
        was_falling_fast = p["vy"] > 150
        p["y"] += p["vy"] * dt

        # Landing sweep (only while descending).
        landed = False
        if p["vy"] >= 0:
            old_bottom = p["y"] + PIP_H - p["vy"] * dt
            new_bottom = p["y"] + PIP_H
            for plat in self.platforms:
                if plat["vanish"] < 0.0:
                    continue
                top = plat["y"]
                if (p["x"] + PIP_W - 1 > plat["x"] and
                        p["x"] + 1 < plat["x"] + plat["w"]):
                    if old_bottom <= top + 3 and new_bottom >= top:
                        p["y"] = top - PIP_H
                        if plat["kind"] == SPRING:
                            p["vy"] = SPRING_VY
                            plat["squash"] = 0.3
                            p["coyote"] = 0.0
                            p["riding"] = None
                            p["ground"] = False
                            p["stretch"] = 0.3
                            self.spawn_particles(
                                p["x"] + 6, top, 6, (C_PINK, C_GOLD), 55.0,
                                40.0, 0.4, 110.0)
                            if self.audio is not None:
                                self.audio.play("spring")
                                self.audio.pulse_led(C_PINK, 180)
                            break
                        if was_falling_fast:
                            self.spawn_particles(
                                p["x"] + 6, top, 3, (C_WHITE, C_SILVER),
                                26.0, 12.0, 0.25, 80.0)
                        p["vy"] = 0.0
                        p["ground"] = True
                        p["coyote"] = COYOTE_TIME
                        if plat["kind"] == MOVER:
                            p["riding"] = plat
                        elif plat["kind"] == VANISH and plat["vanish"] == 0.0:
                            plat["vanish"] = 0.0001
                        landed = True
                        break
        if not landed:
            p["ground"] = False
            if p["vy"] > 40:
                p["riding"] = None

    def _update_enemies(self, dt):
        for s in self.slimes:
            if s["dead"]:
                s["dead_t"] -= dt
                continue
            s["x"] += s["dir"] * SLIME_SPEED * dt
            if s["x"] <= s["x0"]:
                s["x"] = s["x0"]
                s["dir"] = 1.0
            elif s["x"] >= s["x1"] - 12:
                s["x"] = s["x1"] - 12
                s["dir"] = -1.0
        for b in self.bats:
            if b["dead"]:
                b["dead_t"] -= dt
                continue
            b["t"] += dt
            b["y"] = b["ay"] + BAT_WOBBLE_Y * _sin(b["t"] * 2.2)
            b["x"] = clamp(b["ax"] + BAT_WOBBLE_X * _sin(b["t"] * 0.9),
                           2.0, 112.0)

    def _collide_enemies(self):
        p = self.player
        if p["invuln"] > 0:
            return
        px1 = p["x"] + 1
        px2 = p["x"] + PIP_W - 1
        py1 = p["y"] + 2
        py2 = p["y"] + PIP_H
        pip_bottom = py2

        for group, ew, ex_off, ey_off, colors in (
            (self.slimes, 12, 0, 1, (C_GREEN, C_CYAN)),
            (self.bats, 12, 1, 2, (C_PURPLE, C_SILVER)),
        ):
            for e in group:
                if e["dead"]:
                    continue
                ex1 = e["x"] + ex_off
                ex2 = ex1 + ew
                ey1 = e["y"] + ey_off
                ey2 = ey1 + 8
                if px2 <= ex1 or px1 >= ex2 or py2 <= ey1 or py1 >= ey2:
                    continue
                if p["vy"] > 30 and pip_bottom - ey1 < 9:
                    # Stomp!
                    e["dead"] = True
                    e["dead_t"] = 0.5
                    p["vy"] = -105.0
                    p["stretch"] = 0.2
                    self.score += 150
                    self.spawn_particles(e["x"] + 6, e["y"] + 2, 8, colors,
                                         62.0, 45.0, 0.5, 160.0)
                    if self.audio is not None:
                        self.audio.play("stomp")
                        self.audio.rumble(0.5, 120)
                    return
                # Hurt: knockback + brief invulnerability.
                p["invuln"] = 1.2
                center_e = (ex1 + ex2) / 2.0
                center_p = p["x"] + PIP_W / 2.0
                away = 1.0 if center_p >= center_e else -1.0
                p["vx"] = away * 95.0
                p["vy"] = -85.0
                p["ground"] = False
                p["riding"] = None
                self.score = max(0, self.score - 50)
                self.flash_t = 0.16
                self.shake = 0.16
                self.spawn_particles(p["x"] + 6, p["y"] + 6, 6,
                                     (C_RED, C_WHITE), 55.0, 30.0, 0.4, 130.0)
                if self.audio is not None:
                    self.audio.play("hurt")
                    self.audio.rumble(0.65, 200)
                return

    def _collide_gems(self):
        p = self.player
        for gem in self.gems:
            if gem["taken"]:
                continue
            gx = gem["x"]
            gy = gem["y"]
            if (p["x"] + PIP_W > gx - 3 and p["x"] < gx + 11 and
                    p["y"] + PIP_H > gy - 3 and p["y"] < gy + 11):
                gem["taken"] = True
                self.gems_got += 1
                self.score += 100
                self.spawn_particles(gx + 4, gy + 4, 7,
                                     (C_CYAN, C_WHITE, C_GOLD),
                                     48.0, 25.0, 0.45, 90.0)
                if self.audio is not None:
                    self.audio.play("gem")
                    self.audio.pulse_led(C_GOLD, 140)
                if self.gems_got == self.gems_total and not self.perfect_given:
                    self.perfect_given = True
                    self.score += 250
                    self.flash_banner("ALL GEMS! +250", 1.6, "cyan")

    def _check_flag(self):
        p = self.player
        fx, fy = self.flag
        if (p["x"] + PIP_W > fx and p["x"] < fx + 14 and
                p["y"] + PIP_H > fy - 24 and p["y"] < fy + 2):
            self.score += 200
            self.state = "clear"
            self.clear_t = 0.0
            self.spawn_particles(fx + 7, fy - 10, 16,
                                 (C_GOLD, C_CYAN, C_GREEN, C_PINK),
                                 70.0, 55.0, 0.9, 110.0, 2)
            if self.audio is not None:
                self.audio.play("clear")
                self.audio.pulse_led(C_GOLD, 500)

    def _start_dying(self):
        self.falls += 1
        self.state = "dying"
        self.die_t = 0.9
        self.player["vy"] = -60.0
        self.shake = 0.22
        self.flash_t = 0.2
        if self.audio is not None:
            self.audio.play("fall")
            self.audio.rumble(0.8, 260)

    def _step_dying(self, dt):
        p = self.player
        p["vy"] += GRAVITY * dt
        p["y"] += p["vy"] * dt
        self._update_particles(dt)
        self.die_t -= dt
        if self.die_t <= 0:
            self.respawn()

    def _step_clear(self, dt, inp):
        self.clear_t += dt
        self._update_particles(dt)
        if self.clear_t > 1.9:
            self.next_stage()
            return
        if self.clear_t > 0.6 and inp.get("a_just"):
            self.next_stage()

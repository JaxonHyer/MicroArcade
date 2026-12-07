# Hardware-independent Micro Moto physics and race state (Moto X3M style).
import math
from levels import get_level, LEVEL_COUNT, ground_at, slope_at, saw_y

W = 128
H = 128

GRAVITY = 340.0
THROTTLE = 210.0
BRAKE = 340.0
MAX_SPEED = 150.0
REVERSE_MAX = -34.0
AIR_LEAN = 5.6          # rad/s toward lean target while airborne
GROUND_LEAN = 0.34      # extra ground angle offset while leaning
FRICTION = 0.55         # velocity damping per second when coasting
WHEEL_R = 5.0
RIDE_H = 7.0            # center height above ground when planted
WB = 13.0               # wheelbase for slope sampling
CRASH_ANGLE = 1.15      # rad between bike and slope on landing
KILL_Y = 150.0
FLIP_BONUS = 1.0        # seconds off per completed flip
AUTO_RESTART_S = 0.85
AIR_DRAG = 0.25

PALETTE = 0  # 0 dusk, 1 day, 2 night -- cosmetic only


def _norm(a):
    while a > math.pi:
        a -= 2.0 * math.pi
    while a < -math.pi:
        a += 2.0 * math.pi
    return a


class MotoGame:
    def __init__(self, storage=None):
        self.storage = storage
        self.state = "title"
        self.title_idx = 0
        self.setting_idx = 0
        self.pause_idx = 0
        self.level_idx = 0
        self.quit = False
        self.clock = 0.0
        self.sound_on = True
        self.rumble_on = True
        self.unlocked = 0
        self.best = [0] * LEVEL_COUNT     # seconds, 0 = none
        self.stars = [0] * LEVEL_COUNT     # 0..3
        if storage:
            self.sound_on = bool(storage.get("sound_on"))
            self.rumble_on = bool(storage.get("rumble_on"))
            self.unlocked = max(0, min(LEVEL_COUNT - 1, int(storage.get("unlocked"))))
            for i in range(LEVEL_COUNT):
                self.best[i] = max(0, int(storage.get("best_%02d" % i)))
                self.stars[i] = max(0, min(3, int(storage.get("stars_%02d" % i))))
        self.level = None
        self.player = None
        self.camera = 0.0
        self.elapsed = 0.0
        self.final_time = 0.0
        self.final_stars = 0
        self.crash_t = 0.0
        self.crash_reason = ""
        self.air_t = 0.0
        self.air_rot = 0.0
        self.flip_count = 0
        self.particles = []
        self.popup = None       # [text, t]
        self._events = []
        self._load(0)

    # ------------------------------------------------------------------ utils
    def emit(self, name):
        self._events.append(name)

    def drain_events(self):
        out = self._events
        self._events = []
        return out

    def _load(self, index):
        self.level_idx = max(0, min(LEVEL_COUNT - 1, int(index)))
        self.level = get_level(self.level_idx)
        self._spawn()
        self.elapsed = 0.0
        self.final_time = 0.0
        self.final_stars = 0
        self.crash_t = 0.0
        self.crash_reason = ""
        self.air_t = 0.0
        self.air_rot = 0.0
        self.flip_count = 0
        self.particles = []
        self.popup = None

    def _spawn(self):
        sx = self.level["spawn_x"]
        gh = ground_at(self.level, sx)
        if gh is None:
            gh = 100.0
        self.player = {
            "x": float(sx),
            "y": float(gh) - RIDE_H,
            "vx": 0.0,
            "vy": 0.0,
            "angle": 0.0,
            "av": 0.0,
            "grounded": True,
            "spin": 0.0,
        }
        self.camera = 0.0

    def start_level(self, index):
        self._load(index)
        self.state = "playing"
        self.emit("launch")

    def _spawn_particles(self, x, y, color, n=12, power=60.0):
        for i in range(n):
            a = (i / float(n)) * 2.0 * math.pi + self.clock * 3.0
            spd = power * (0.5 + 0.5 * ((i * 37) % 10) / 10.0)
            self.particles.append([
                float(x), float(y),
                math.cos(a) * spd, math.sin(a) * spd - 20.0,
                0.55, color,
            ])

    def _set_popup(self, text):
        self.popup = [text, 1.4]

    # ------------------------------------------------------------------ step
    def step(self, dt, inp):
        self.clock += dt
        self._update_fx(dt)
        st = self.state
        if st == "title":
            self._step_title(dt, inp)
        elif st == "settings":
            self._step_settings(dt, inp)
        elif st == "level_select":
            self._step_level_select(dt, inp)
        elif st == "playing":
            self._step_playing(dt, inp)
        elif st == "paused":
            self._step_paused(dt, inp)
        elif st == "crashed":
            self._step_crashed(dt, inp)
        elif st == "complete":
            self._step_complete(dt, inp)

    def _update_fx(self, dt):
        if self.popup:
            self.popup[1] -= dt
            if self.popup[1] <= 0.0:
                self.popup = None
        if self.particles:
            alive = []
            for p in self.particles:
                p[0] += p[2] * dt
                p[1] += p[3] * dt
                p[3] += 240.0 * dt
                p[4] -= dt
                if p[4] > 0.0:
                    alive.append(p)
            self.particles = alive

    # ------------------------------------------------------------------ menus
    def _step_title(self, dt, inp):
        if inp.get("up_nav"):
            self.title_idx = (self.title_idx - 1) % 2
            self.emit("menu_move")
        elif inp.get("down_nav"):
            self.title_idx = (self.title_idx + 1) % 2
            self.emit("menu_move")
        if inp.get("a_just"):
            self.emit("menu_ok")
            if self.title_idx == 0:
                self.state = "level_select"
            else:
                self.setting_idx = 0
                self.state = "settings"
        elif inp.get("menu_just"):
            self.quit = True

    def _step_settings(self, dt, inp):
        if inp.get("up_nav"):
            self.setting_idx = (self.setting_idx - 1) % 3
            self.emit("menu_move")
        elif inp.get("down_nav"):
            self.setting_idx = (self.setting_idx + 1) % 3
            self.emit("menu_move")
        if inp.get("left_nav") or inp.get("right_nav") or inp.get("a_just"):
            if self.setting_idx == 0:
                self.sound_on = not self.sound_on
                if self.storage:
                    self.storage.set("sound_on", 1 if self.sound_on else 0)
                self.emit("menu_ok")
            elif self.setting_idx == 1:
                self.rumble_on = not self.rumble_on
                if self.storage:
                    self.storage.set("rumble_on", 1 if self.rumble_on else 0)
                self.emit("menu_ok")
            elif self.setting_idx == 2 and inp.get("a_just"):
                self.state = "title"
                self.emit("menu_ok")
        if inp.get("b_just") or inp.get("menu_just"):
            self.state = "title"
            self.emit("menu_ok")

    def _step_level_select(self, dt, inp):
        idx = self.level_idx
        if inp.get("left_nav"):
            idx -= 1
        elif inp.get("right_nav"):
            idx += 1
        elif inp.get("up_nav"):
            idx -= 5
        elif inp.get("down_nav"):
            idx += 5
        idx = max(0, min(LEVEL_COUNT - 1, idx))
        if idx != self.level_idx:
            self.level_idx = idx
            self.level = get_level(idx)
            self.emit("menu_move")
        if inp.get("a_just"):
            if self.level_idx <= self.unlocked:
                self.emit("menu_ok")
                self.start_level(self.level_idx)
            else:
                self.emit("deny")
                self._set_popup("LOCKED")
        if inp.get("b_just") or inp.get("menu_just"):
            self.state = "title"
            self.emit("menu_ok")

    def _step_paused(self, dt, inp):
        if inp.get("up_nav"):
            self.pause_idx = (self.pause_idx - 1) % 3
            self.emit("menu_move")
        elif inp.get("down_nav"):
            self.pause_idx = (self.pause_idx + 1) % 3
            self.emit("menu_move")
        if inp.get("menu_just"):
            self.state = "playing"
            self.emit("menu_ok")
            return
        if inp.get("a_just"):
            self.emit("menu_ok")
            if self.pause_idx == 0:
                self.state = "playing"
            elif self.pause_idx == 1:
                self.start_level(self.level_idx)
            else:
                self.state = "level_select"
                self.level = get_level(self.level_idx)
        elif inp.get("b_just"):
            self.state = "playing"
            self.emit("menu_ok")

    def _step_crashed(self, dt, inp):
        self.crash_t += dt
        if inp.get("a_just") or self.crash_t >= AUTO_RESTART_S:
            self.start_level(self.level_idx)
        elif inp.get("b_just") or inp.get("menu_just"):
            self.state = "level_select"
            self.level = get_level(self.level_idx)
            self.emit("menu_ok")

    def _step_complete(self, dt, inp):
        if inp.get("a_just"):
            self.emit("menu_ok")
            if self.level_idx + 1 < LEVEL_COUNT:
                self.start_level(self.level_idx + 1)
            else:
                self.state = "level_select"
                self.level = get_level(self.level_idx)
        elif inp.get("b_just") or inp.get("menu_just"):
            self.state = "level_select"
            self.level = get_level(self.level_idx)
            self.emit("menu_ok")

    # ------------------------------------------------------------------ race
    def _crash(self, reason):
        if self.state != "playing":
            return
        self.state = "crashed"
        self.crash_t = 0.0
        self.crash_reason = reason
        p = self.player
        p["vx"] = 0.0
        p["vy"] = 0.0
        p["av"] = 0.0
        col = 0xFD20 if reason != "fell" else 0xFBE0
        self._spawn_particles(p["x"], p["y"], col, 14, 70.0)
        self._set_popup("CRASHED")
        self.emit("crash")

    def _finish(self):
        self.state = "complete"
        p = self.player
        p["vx"] = 0.0
        t = max(0.0, self.elapsed)
        self.final_time = t
        par = self.level["par"]
        if t <= par[0]:
            stars = 3
        elif t <= par[1]:
            stars = 2
        else:
            stars = 1
        self.final_stars = stars
        i = self.level_idx
        cs = int(round(t * 100.0))
        if self.best[i] == 0 or cs < self.best[i]:
            self.best[i] = cs
            if self.storage:
                self.storage.set("best_%02d" % i, cs)
        if stars > self.stars[i]:
            self.stars[i] = stars
            if self.storage:
                self.storage.set("stars_%02d" % i, stars)
        if i + 1 > self.unlocked:
            self.unlocked = min(LEVEL_COUNT - 1, i + 1)
            if self.storage:
                self.storage.set("unlocked", self.unlocked)
        self._spawn_particles(p["x"], p["y"], 0xFFE0, 18, 80.0)
        self._set_popup("%d STAR%s" % (stars, "" if stars == 1 else "S"))
        self.emit("finish")

    def _hit_hazard(self, p):
        bx, by = p["x"], p["y"]
        for h in self.level["hazards"]:
            if h["t"] == "spike":
                hy = h.get("y")
                if hy is None:
                    continue
                if (abs(bx - h["x"]) <= h["w"] * 0.5 + 5.0
                        and by + RIDE_WHEEL >= hy - 7.0
                        and by - 4.0 <= hy):
                    return True
            elif h["t"] == "mine":
                hy = h.get("y")
                if hy is None:
                    continue
                dx = bx - h["x"]
                dy = by - (hy - 4.0)
                if dx * dx + dy * dy <= 9.0 * 9.0:
                    return True
            elif h["t"] == "saw":
                sy = saw_y(h, self.clock)
                dx = bx - h["x"]
                dy = by - sy
                if dx * dx + dy * dy <= 9.5 * 9.5:
                    return True
        return False

    def _step_playing(self, dt, inp):
        p = self.player
        lvl = self.level
        self.elapsed += dt

        throttle = bool(inp.get("up") or inp.get("a"))
        brake = bool(inp.get("down") or inp.get("b"))
        lean = -1.0 if inp.get("left") else (1.0 if inp.get("right") else 0.0)

        if p["grounded"]:
            self._ground_step(dt, p, throttle, brake, lean)
        else:
            self._air_step(dt, p, throttle, brake, lean)

        # Hazard contact (both modes).
        if self._hit_hazard(p):
            self._crash("hit")
            return

        # Fell off the world.
        if p["y"] > KILL_Y:
            self._crash("fell")
            return

        # Finish line.
        if p["x"] >= lvl["finish"]:
            self._finish()
            return

        # Camera follows, clamped to course bounds.
        target = p["x"] - 44.0
        max_cam = max(0.0, lvl["width"] - 128.0)
        self.camera += (max(0.0, min(max_cam, target)) - self.camera) * min(1.0, 8.0 * dt)

        if inp.get("menu_just"):
            self.pause_idx = 0
            self.state = "paused"
            self.emit("menu_ok")

    def _ground_step(self, dt, p, throttle, brake, lean):
        lvl = self.level
        x = p["x"]
        gh = ground_at(lvl, x)
        if gh is None:
            # rode into a pit
            p["grounded"] = False
            p["vy"] = max(p["vy"], 0.0)
            self.air_t = 0.0
            self.air_rot = 0.0
            return

        s = slope_at(lvl, x)
        if s is None:
            s = 0.0
        slope_a = math.atan(s)

        # Drive along the slope direction.
        dirx = math.cos(slope_a)
        if throttle:
            p["vx"] += THROTTLE * dirx * dt
        elif brake:
            if p["vx"] > 0.0:
                p["vx"] -= BRAKE * dt
            else:
                p["vx"] -= THROTTLE * 0.5 * dt
        else:
            p["vx"] -= p["vx"] * min(1.0, FRICTION * dt)

        p["vx"] = max(REVERSE_MAX, min(MAX_SPEED, p["vx"]))

        # Gravity pull along the slope (downhill speeds you up). Capped
        # influence so steep walls don't kill all momentum before a crest.
        p["vx"] += GRAVITY * 0.65 * math.sin(slope_a) * math.cos(slope_a) * dt

        p["x"] += p["vx"] * dt
        if p["x"] < 4.0:
            p["x"] = 4.0
            p["vx"] = max(0.0, p["vx"])

        gh2 = ground_at(lvl, p["x"])
        if gh2 is None:
            # Drove off an edge: carry the ramp's vertical momentum plus an
            # arcade pop so gaps stay clearable at speed.
            p["grounded"] = False
            p["vy"] = p["vx"] * math.sin(slope_a)
            if p["vx"] > 70.0:
                p["vy"] -= 30.0
            self.air_t = 0.0
            self.air_rot = 0.0
            return

        # Crest launch: the slope flips from uphill to downhill (convex kink),
        # so the bike should fly instead of hugging the terrain. Sample the
        # approach slope just behind the wheel so the peak itself doesn't
        # read as flat, and carry that ramp's upward momentum.
        s_behind = slope_at(lvl, p["x"] - 8.0)
        if s_behind is None:
            s_behind = s
        s2 = slope_at(lvl, p["x"])
        if s2 is None:
            s2 = s
        slope2 = math.atan(s2)
        if s_behind < -0.05 and s2 > 0.05 and (s2 - s_behind) > 0.35 and p["vx"] > 55.0:
            p["grounded"] = False
            # Ramp momentum plus a small arcade pop for reliable clears.
            p["vy"] = p["vx"] * math.sin(math.atan(s_behind)) - 18.0
            self.air_t = 0.0
            self.air_rot = 0.0
            return
        # Hard cliff: terrain fell away faster than a wheelie could follow.
        drop = (gh2 - RIDE_H) - p["y"]
        if drop > 6.0 and p["vx"] > 40.0:
            p["grounded"] = False
            p["vy"] = 0.0
            self.air_t = 0.0
            self.air_rot = 0.0
            return

        # Stick to the surface.
        p["y"] = gh2 - RIDE_H
        p["vy"] = 0.0
        target_a = slope2
        if lean < 0.0:
            target_a -= GROUND_LEAN
        elif lean > 0.0:
            target_a += GROUND_LEAN
        p["angle"] += _norm(target_a - p["angle"]) * min(1.0, 12.0 * dt)
        p["av"] = 0.0
        p["grounded"] = True
        p["spin"] += p["vx"] * dt / WHEEL_R

    def _air_step(self, dt, p, throttle, brake, lean):
        p["vy"] += GRAVITY * dt
        drag = 1.0 - AIR_DRAG * dt
        p["vx"] *= drag
        p["vy"] *= drag

        # Throttle/brake nudge rotation like Moto X3M gas/brake air control.
        av_tgt = lean * AIR_LEAN
        if throttle and lean == 0.0:
            av_tgt = -AIR_LEAN * 0.55
        elif brake and lean == 0.0:
            av_tgt = AIR_LEAN * 0.55
        p["av"] += (av_tgt - p["av"]) * min(1.0, 9.0 * dt)

        da = p["av"] * dt
        p["angle"] += da
        self.air_rot += da
        p["x"] += p["vx"] * dt
        p["y"] += p["vy"] * dt
        p["spin"] += p["vx"] * dt / WHEEL_R
        self.air_t += dt

        if p["x"] < 4.0:
            p["x"] = 4.0
            p["vx"] = max(0.0, p["vx"])

        gh = ground_at(self.level, p["x"])
        if gh is not None and p["vy"] >= 0.0 and p["y"] >= gh - RIDE_H:
            s = slope_at(self.level, p["x"])
            if s is None:
                s = 0.0
            slope_a = math.atan(s)
            rel = _norm(p["angle"] - slope_a)
            if abs(rel) > CRASH_ANGLE:
                self._crash("wiped out")
                return
            # Land clean.
            p["grounded"] = True
            p["y"] = gh - RIDE_H
            p["vy"] = 0.0
            p["av"] = 0.0
            p["angle"] = slope_a + rel * 0.4
            # Flip bonus: count full revolutions accumulated in the air.
            flips = int(abs(self.air_rot) / (2.0 * math.pi))
            if flips > 0 and self.air_t > 0.35:
                self.flip_count += flips
                bonus = FLIP_BONUS * flips
                self.elapsed = max(0.0, self.elapsed - bonus)
                self._set_popup("FLIP! -%.1fs" % bonus)
                self.emit("flip")
            elif self.air_t > 0.25:
                self.emit("land")
            self.air_t = 0.0
            self.air_rot = 0.0


# Wheel collision half-height used by hazard tests.
RIDE_WHEEL = WHEEL_R

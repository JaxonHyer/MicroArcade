# Complete 1980 Namco PAC-MAN Arcade Simulation Engine (written from scratch)
# Covers Table A.1 speeds/levels, scatter/chase waves, Cruise Elroy 1 & 2,
# personal + post-death global ghost house dot counters, idle release timer,
# 1-frame dot / 3-frame energizer stalls, bonus fruits, extra life at 10,000,
# coffee-break intermissions (Acts 1-3), and live AI attract demo + cast screen.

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
    GHOST_BLINKY,
    GHOST_PINKY,
    GHOST_INKY,
    GHOST_CLYDE,
    MODE_SCATTER,
    MODE_CHASE,
    GS_HOUSE_WAIT,
    GS_HOUSE_EXIT,
    GS_MAZE,
    GS_EYES_MAZE,
    GS_EYES_ENTER,
    BASE_TILES_PER_SEC,
    EYES_SPEED_FACTOR,
    HOUSE_BOB_SPEED_FACTOR,
    HOUSE_EXIT_SPEED_FACTOR,
    HOUSE_ENTER_SPEED_FACTOR,
    DOT_FREEZE_FRAMES,
    ENERGIZER_FREEZE_FRAMES,
    FRAME_SEC,
    DOT_POINTS,
    ENERGIZER_POINTS,
    GHOST_COMBO_POINTS,
    EXTRA_LIFE_SCORE,
    FRUIT_DOT_1,
    FRUIT_DOT_2,
    FRUIT_MIN_LIFE,
    FRUIT_MAX_LIFE,
    FRUIT_SCORE_DISPLAY,
    FRUIT_X,
    FRUIT_Y,
    GLOBAL_PINKY_DOTS,
    GLOBAL_INKY_DOTS,
    GLOBAL_CLYDE_RESET_DOTS,
    get_personal_dot_limits,
    get_dot_idle_limit,
    get_wave_schedule,
    get_level_spec,
    INTERMISSION_AFTER_LEVEL,
    LS_FRUIT,
    LS_FRUIT_PTS,
    LS_PAC_NORM,
    LS_PAC_FRIGHT,
    LS_GHOST_NORM,
    LS_GHOST_TUNNEL,
    LS_ELROY1_DOTS,
    LS_ELROY1_SPD,
    LS_ELROY2_DOTS,
    LS_ELROY2_SPD,
    LS_GHOST_FRIGHT,
    LS_FRIGHT_SEC,
    LS_FRIGHT_FLASHES,
    INTRO_TOTAL_SEC,
    INTRO_SPAWN_SEC,
    READY_SEC,
    EAT_FREEZE_SEC,
    DEATH_FREEZE_SEC,
    DEATH_ANIM_SEC,
    LEVEL_CLEAR_FREEZE,
    LEVEL_CLEAR_FLASH,
    INTERMISSION_DURATIONS,
    FRIGHT_HALF_FLASH_MAX,
    SPEED_MODES,
    THEMES,
    VIEW_FULL,
    PAC_YELLOW,
    INKY_CYAN,
    BLINKY_RED,
    GREEN,
    FRIGHT_BLUE,
    GOLD,
    SCORE_CYAN,
    SCORE_PINK,
)
from maze import Maze, PELLET_DOT, PELLET_ENERGIZER, is_walkable_maze
from entities import PacMan, Ghost, ScorePopup, floor_tile, wrapped_dx


class PacManGame:
    """Deterministic arcade simulation driving gameplay and title attract mode."""

    def __init__(self, store, ah):
        self.store = store
        self.ah = ah

        # Persistent user preferences
        self.high_score = int(store.get("high_score"))
        self.best_level = int(store.get("best_level"))
        self.view_mode = int(store.get("view_mode")) & 1
        self.theme_idx = int(store.get("theme_idx")) % len(THEMES)
        self.start_lives = 5 if int(store.get("start_lives")) == 5 else 3
        self.speed_mode = int(store.get("speed_mode")) % len(SPEED_MODES)
        self.up_bug = bool(store.get("up_bug"))

        # Top-level UI state: 'title', 'options', 'playing', 'paused', 'gameover'
        self.state = "title"
        # Sub-phase inside 'playing': 'intro', 'ready', 'play', 'eat_freeze',
        # 'dying', 'level_clear', 'intermission'
        self.phase = "play"
        self.phase_t = 0.0
        self.is_demo = True

        # Menu cursors
        self.title_idx = 0
        self.selected_start_level = 1
        self.opt_idx = 0
        self.pause_idx = 0

        # Attract alternation: live maze chase <-> classic character cast card
        self.attract_t = 0.0
        self.show_cast_card = False

        # Core gameplay objects
        self.maze = Maze()
        self.pac = PacMan()
        self.ghosts = (
            Ghost(GHOST_BLINKY),
            Ghost(GHOST_PINKY),
            Ghost(GHOST_INKY),
            Ghost(GHOST_CLYDE),
        )
        self.popups = []

        # Run state
        self.score = 0
        self.level = 1
        self.spec = get_level_spec(1)
        self.lives = self.start_lives
        self.extra_life_awarded = False
        self.is_first_life = True
        self.last_new_hi = False

        # Wave & fright state
        self.wave_sched = get_wave_schedule(1)
        self.wave_idx = 0
        self.wave_t = 0.0
        self.global_mode = MODE_SCATTER
        self.fright_timer = 0.0
        self.fright_duration = 0.0
        self.fright_flashes = 0
        self.ghost_combo = 0
        self.eaten_ghost_id = -1

        # House exit counters & Cruise Elroy state
        self.personal_limits = get_personal_dot_limits(1)
        self.use_global_counter = False
        self.global_dot_counter = 0
        self.dot_idle_t = 0.0
        self.dot_idle_limit = get_dot_idle_limit(1)
        self.elroy_suspended = False
        self.elroy_stage = 0

        # Bonus fruit state
        self.fruit_active = False
        self.fruit_key = "cherry"
        self.fruit_pts = 100
        self.fruit_timer = 0.0
        self.fruit_spawned_count = 0
        self.fruit_history = ("cherry",)

        # Intermission state (acts 1, 2, 3)
        self.intermission_act = 0
        self.intermission_t = 0.0

        # Global power-on tick counter & deterministic 16-bit XORShift PRNG (zero big-ints!)
        self.power_ticks = 0
        self._rng = 0x1980
        self.blink_t = 0.0
        self.shake_t = 0.0
        self.level_flash_white = False

        # Smooth camera for ZOOM view (tile coords of viewport center)
        self.cam_x = self.pac.x
        self.cam_y = self.pac.y

        # Boot straight into live AI attract demo
        self.start_attract_demo()

    # --- Deterministic 16-bit XORShift PRNG (Marsaglia 7,9,8; stays strictly in MicroPython small-int) ---
    def next_rand(self):
        x = self._rng & 0xFFFF
        x ^= (x << 7) & 0xFFFF
        x ^= (x >> 9)
        x ^= (x << 8) & 0xFFFF
        self._rng = x if x != 0 else 0xACE1
        return self._rng

    def seed_rng_for_round(self):
        # Reset frightened PRNG deterministically per round (like arcade ROM index reset)
        s = (0x1980 ^ ((self.level * 2053 + 13849) & 0xFFFF)) & 0xFFFF
        self._rng = s if s != 0 else 0xACE1

    # --- Score & 1UP ---
    def add_score(self, pts):
        if self.is_demo or pts <= 0:
            return
        self.score += int(pts)
        if self.score > self.high_score:
            self.high_score = self.score
            self.last_new_hi = True
        if not self.extra_life_awarded and self.score >= EXTRA_LIFE_SCORE:
            self.extra_life_awarded = True
            self.lives += 1
            self.ah.play("extra_life")
            self.ah.rumble(0.55, 160)
            self.ah.pulse_led(GREEN, 450)

    def spawn_popup(self, text, x, y, color=SCORE_CYAN, ttl=0.85):
        if len(self.popups) >= 6:
            self.popups.pop(0)
        self.popups.append(ScorePopup(text, x, y, color, ttl))

    # --- Lifecycle transitions ---
    def start_attract_demo(self):
        self.ah.stop_all_audio()
        self.ah.stop_rumble()
        self.ah.restore_led()
        self.state = "title"
        self.is_demo = True
        self.attract_t = 0.0
        self.show_cast_card = False
        self.level = 1
        self.score = 0
        self.lives = self.start_lives
        self._setup_level(1, first_life=False, play_intro=False)
        self.phase = "play"
        self.phase_t = 0.0

    def start_new_game(self, start_level=1):
        self.ah.stop_all_audio()
        self.ah.reset_waka()
        self.state = "playing"
        self.is_demo = False
        self.show_cast_card = False
        self.score = 0
        self.lives = self.start_lives
        self.extra_life_awarded = False
        self.last_new_hi = False
        lvl = max(1, int(start_level))
        self.level = lvl
        self.store.record_score(self.score, self.level)
        self.best_level = self.store.get("best_level")
        self._setup_level(lvl, first_life=True, play_intro=True)

    def _setup_level(self, level, first_life=False, play_intro=False):
        self.level = level
        self.spec = get_level_spec(level)
        self.maze.reset_pellets()
        self.popups = []
        self.fruit_active = False
        self.fruit_key = self.spec[LS_FRUIT]
        self.fruit_pts = self.spec[LS_FRUIT_PTS]
        self.fruit_timer = 0.0
        self.fruit_spawned_count = 0
        start_lv = 1 if level <= 7 else level - 6
        self.fruit_history = tuple(get_level_spec(lv)[LS_FRUIT] for lv in range(start_lv, level + 1))
        self.personal_limits = get_personal_dot_limits(level)
        self.use_global_counter = False
        self.global_dot_counter = 0
        self.dot_idle_limit = get_dot_idle_limit(level)
        self.elroy_suspended = False
        self.elroy_stage = 0
        self.level_flash_white = False
        self.seed_rng_for_round()
        self._reset_actors(reset_dot_counters=True)
        self.is_first_life = first_life
        if play_intro and not self.is_demo:
            self.phase = "intro"
            self.phase_t = 0.0
            self.ah.play("intro")
        else:
            self.phase = "ready"
            self.phase_t = READY_SEC

    def _reset_actors(self, reset_dot_counters):
        self.pac.reset()
        for g in self.ghosts:
            g.reset_for_round(reset_dot_counter=reset_dot_counters)
        self.wave_sched = get_wave_schedule(self.level)
        self.wave_idx = 0
        self.wave_t = self.wave_sched[0][0]
        self.global_mode = self.wave_sched[0][1]
        self.fright_timer = 0.0
        self.fright_duration = 0.0
        self.fright_flashes = 0
        self.ghost_combo = 0
        self.eaten_ghost_id = -1
        self.dot_idle_t = 0.0
        self.fruit_active = False
        self.fruit_timer = 0.0
        self.cam_x = self.pac.x
        self.cam_y = self.pac.y
        self._update_elroy_stage()
        self._check_house_release()

    def skip_intro_or_intermission(self):
        if self.state != "playing":
            return False
        if self.phase == "intro":
            self.ah.stop_channel(3)
            self.phase = "ready"
            self.phase_t = 0.30
            return True
        if self.phase == "intermission":
            self.ah.stop_channel(3)
            self._advance_to_next_level()
            return True
        return False

    def _advance_to_next_level(self):
        nxt = self.level + 1
        self.store.record_score(self.score, nxt)
        self.best_level = self.store.get("best_level")
        self._setup_level(nxt, first_life=False, play_intro=False)

    # --- Speed & Elroy helpers ---
    def speed_scale(self):
        return SPEED_MODES[self.speed_mode][1]

    def _update_elroy_stage(self):
        if self.elroy_suspended:
            self.elroy_stage = 0
            return
        rem = self.maze.remaining
        if rem <= self.spec[LS_ELROY2_DOTS]:
            self.elroy_stage = 2
        elif rem <= self.spec[LS_ELROY1_DOTS]:
            self.elroy_stage = 1
        else:
            self.elroy_stage = 0

    def get_pacman_speed_tiles(self):
        frac = self.spec[LS_PAC_FRIGHT] if self.fright_timer > 0.0 else self.spec[LS_PAC_NORM]
        return BASE_TILES_PER_SEC * frac * self.speed_scale()

    def get_ghost_speed_tiles(self, g):
        st = g.state
        scale = self.speed_scale()
        if st == GS_HOUSE_WAIT:
            return BASE_TILES_PER_SEC * HOUSE_BOB_SPEED_FACTOR * scale
        if st == GS_HOUSE_EXIT:
            return BASE_TILES_PER_SEC * HOUSE_EXIT_SPEED_FACTOR * scale
        if st == GS_EYES_ENTER:
            return BASE_TILES_PER_SEC * HOUSE_ENTER_SPEED_FACTOR * scale
        if st == GS_EYES_MAZE:
            return BASE_TILES_PER_SEC * EYES_SPEED_FACTOR * scale

        # Active in maze: tunnel slowdown takes priority over frightened/normal in arcade ROM
        if g.in_tunnel():
            frac = self.spec[LS_GHOST_TUNNEL]
        elif g.frightened:
            frac = self.spec[LS_GHOST_FRIGHT]
        elif g.gid == GHOST_BLINKY and self.elroy_stage == 2:
            frac = self.spec[LS_ELROY2_SPD]
        elif g.gid == GHOST_BLINKY and self.elroy_stage == 1:
            frac = self.spec[LS_ELROY1_SPD]
        else:
            frac = self.spec[LS_GHOST_NORM]
        return BASE_TILES_PER_SEC * frac * scale

    def is_fright_flashing_white(self):
        """True during the white half-cycles of the end-of-fright warning flashes."""
        ft = self.fright_timer
        fl = self.fright_flashes
        if ft <= 0.0 or fl <= 0:
            return False
        half = FRIGHT_HALF_FLASH_MAX
        max_half = self.fright_duration / (2.0 * fl) if self.fright_duration > 0.0 else half
        if max_half < half:
            half = max_half
        window = 2.0 * fl * half
        if ft > window:
            return False
        # Odd count of half-cycles remaining -> white flash (ends cleanly on blue/white beat)
        step = int((window - ft) / half)
        return (step & 1) == 0

    # --- Ghost House Exit Controller (exact Pac-Man Dossier rules) ---
    def _preferred_waiting_ghost(self):
        for gid in (GHOST_PINKY, GHOST_INKY, GHOST_CLYDE):
            g = self.ghosts[gid]
            if g.state == GS_HOUSE_WAIT:
                return g
        return None

    def _release_ghost(self, g):
        g.state = GS_HOUSE_EXIT
        if g.gid == GHOST_CLYDE and self.elroy_suspended:
            self.elroy_suspended = False
            self._update_elroy_stage()

    def _check_house_release(self):
        if self.use_global_counter:
            cnt = self.global_dot_counter
            pinky = self.ghosts[GHOST_PINKY]
            inky = self.ghosts[GHOST_INKY]
            clyde = self.ghosts[GHOST_CLYDE]
            if pinky.state == GS_HOUSE_WAIT and cnt >= GLOBAL_PINKY_DOTS:
                self._release_ghost(pinky)
            if inky.state == GS_HOUSE_WAIT and cnt >= GLOBAL_INKY_DOTS:
                self._release_ghost(inky)
            if cnt == GLOBAL_CLYDE_RESET_DOTS and clyde.state == GS_HOUSE_WAIT:
                self.use_global_counter = False
                self.global_dot_counter = 0
            else:
                return

        # Personal dot counter priority loop: Pinky -> Inky -> Clyde
        while True:
            pref = self._preferred_waiting_ghost()
            if pref is None:
                break
            if pref.personal_dots >= self.personal_limits[pref.gid]:
                self._release_ghost(pref)
            else:
                break

    def _on_dot_consumed_house(self):
        self.dot_idle_t = 0.0
        if self.use_global_counter:
            self.global_dot_counter += 1
        else:
            pref = self._preferred_waiting_ghost()
            if pref is not None:
                pref.personal_dots += 1
        self._check_house_release()

    # --- Bonus fruit history (up to 7 symbols right side, exact arcade display) ---
    def get_fruit_history(self):
        """Return cached tuple of up to 7 fruit keys ending with current level."""
        return self.fruit_history

    # --- Energizer activation ---
    def _trigger_energizer(self):
        fsec = float(self.spec[LS_FRIGHT_SEC])
        flashes = int(self.spec[LS_FRIGHT_FLASHES])
        self.ghost_combo = 0

        # Always reverse ghosts on energizer (even on 0-second levels 17, 19+!)
        for g in self.ghosts:
            if g.state == GS_MAZE:
                g.request_reverse()

        if fsec > 0.0:
            self.fright_timer = fsec
            self.fright_duration = fsec
            self.fright_flashes = flashes
            for g in self.ghosts:
                if g.state in (GS_MAZE, GS_HOUSE_WAIT, GS_HOUSE_EXIT):
                    g.frightened = True
            if not self.is_demo:
                self.ah.play("pellet")
                self.ah.rumble(0.40, 80)
                self.ah.pulse_led(FRIGHT_BLUE, 350)
        else:
            if not self.is_demo:
                self.ah.play("pellet")
                self.ah.rumble(0.20, 40)

    # --- Live AI steering for Title Screen Attract Demo ---
    def _steer_demo_ai(self):
        pac = self.pac
        pc, pr = pac.tile()
        cx = pc + 0.5
        cy = pr + 0.5
        if abs(pac.x - cx) > 0.22 or abs(pac.y - cy) > 0.22:
            return
        opp = DIR_OPP[pac.dir]
        best_d = pac.dir
        best_score = -1e9
        for d in (DIR_UP, DIR_LEFT, DIR_DOWN, DIR_RIGHT):
            nc = pc + DIR_DX[d]
            nr = pr + DIR_DY[d]
            if not is_walkable_maze(nc, nr):
                continue
            sc = 0.0
            if d == opp:
                sc -= 60.0
            # Look ahead along corridor for dots & energizers
            pel = self.maze.pellet_at(nc % MAZE_COLS, nr)
            if pel == PELLET_ENERGIZER:
                sc += 42.0
            elif pel == PELLET_DOT:
                sc += 18.0
            for g in self.ghosts:
                if g.state != GS_MAZE:
                    continue
                gx = wrapped_dx(nc + 0.5, g.x)
                gy = (nr + 0.5) - g.y
                d2 = gx * gx + gy * gy
                if g.frightened:
                    if d2 < 49.0:
                        sc += 85.0 / (d2 + 1.5)
                else:
                    if d2 < 16.0:
                        sc -= 240.0 / (d2 + 0.6)
                    elif d2 < 49.0:
                        sc -= 35.0 / (d2 + 1.0)
            if self.fruit_active:
                fx = wrapped_dx(nc + 0.5, FRUIT_X)
                fy = (nr + 0.5) - FRUIT_Y
                sc += 28.0 / (fx * fx + fy * fy + 4.0)
            # Mild jitter keeps demo lively
            sc += (self.next_rand() & 7) * 0.5
            if sc > best_score:
                best_score = sc
                best_d = d
        pac.queue_dir(best_d)

    # --- Update smooth ZOOM camera ---
    def _update_camera(self, dt):
        # Gentle 1.5-tile lookahead in facing direction so player sees turns early
        tx = self.pac.x + DIR_DX[self.pac.dir] * 1.4
        ty = self.pac.y + DIR_DY[self.pac.dir] * 1.4
        # Snap on tunnel wrap instead of flying across the whole maze
        if abs(tx - self.cam_x) > 12.0:
            self.cam_x = tx
        else:
            alpha = min(1.0, dt * 10.0)
            self.cam_x += (tx - self.cam_x) * alpha
        alpha_y = min(1.0, dt * 10.0)
        self.cam_y += (ty - self.cam_y) * alpha_y

    # --- Ambient siren selection ---
    def _pick_ambient_sfx(self):
        if self.is_demo or self.state != "playing" or self.phase != "play":
            return None
        for g in self.ghosts:
            if g.state == GS_EYES_MAZE or g.state == GS_EYES_ENTER:
                return "eyes"
        if self.fright_timer > 0.0:
            return "fright"
        rem = self.maze.remaining
        if self.elroy_stage >= 1 or rem <= 25:
            return "siren4"
        if rem <= 65:
            return "siren3"
        if rem <= 130:
            return "siren2"
        return "siren1"

    # --- Main simulation step ---
    def step_simulation(self, dt, inp):
        if dt <= 0.0:
            return
        if dt > 0.05:
            dt = 0.05

        self.power_ticks += 1
        self.blink_t += dt
        if self.shake_t > 0.0:
            self.shake_t = max(0.0, self.shake_t - dt)

        # Update floating score popups
        if self.popups:
            alive = []
            for p in self.popups:
                p.ttl -= dt
                if p.ttl > 0.0:
                    alive.append(p)
            self.popups = alive

        # Title / Options attract alternation (10s live maze <-> 6s iconic cast card)
        if self.is_demo:
            self.attract_t += dt
            cycle = self.attract_t % 16.0
            self.show_cast_card = (self.state == "title" and cycle >= 10.0)
            if self.show_cast_card:
                return
            self._steer_demo_ai()
            self._step_active_play(dt, {})
            return

        # Playing state phases
        ph = self.phase
        if ph == "intro":
            self.ah.stop_ambient()
            self.phase_t += dt
            if self.phase_t >= INTRO_TOTAL_SEC:
                self.phase = "play"
                self.phase_t = 0.0
            return

        if ph == "ready":
            self.ah.stop_ambient()
            self.phase_t -= dt
            if self.phase_t <= 0.0:
                self.phase = "play"
                self.phase_t = 0.0
            return

        if ph == "eat_freeze":
            self.ah.stop_ambient()
            self.phase_t -= dt
            if self.phase_t <= 0.0:
                self.eaten_ghost_id = -1
                self.phase = "play"
                self.phase_t = 0.0
            return

        if ph == "dying":
            self.ah.stop_ambient()
            prev_t = self.phase_t
            self.phase_t += dt
            if prev_t < DEATH_FREEZE_SEC <= self.phase_t:
                self.ah.play("death")
                self.ah.rumble(0.72, 260)
                self.ah.pulse_led(BLINKY_RED, 500)
            if self.phase_t >= DEATH_FREEZE_SEC + DEATH_ANIM_SEC:
                self.lives -= 1
                if self.lives <= 0:
                    self.store.record_score(self.score, self.level)
                    self.high_score = self.store.get("high_score")
                    self.best_level = self.store.get("best_level")
                    self.state = "gameover"
                    self.phase = "gameover"
                    self.phase_t = 0.0
                else:
                    # Exact Pac-Man Dossier post-death rules:
                    # 1. Switch to global dot counter (7 / 17 / 32), preserving personal counters
                    # 2. Suspend Cruise Elroy until Clyde exits the ghost house
                    self.use_global_counter = True
                    self.global_dot_counter = 0
                    self.elroy_suspended = True
                    self._reset_actors(reset_dot_counters=False)
                    self.is_first_life = False
                    self.phase = "ready"
                    self.phase_t = READY_SEC
            return

        if ph == "level_clear":
            self.ah.stop_ambient()
            self.phase_t += dt
            if self.phase_t >= LEVEL_CLEAR_FREEZE:
                ft = self.phase_t - LEVEL_CLEAR_FREEZE
                # 4 crisp blue/white flashes (8 half-cycles over LEVEL_CLEAR_FLASH)
                slot = int((ft / LEVEL_CLEAR_FLASH) * 8.0)
                self.level_flash_white = (slot & 1) == 0
            else:
                self.level_flash_white = False
            if self.phase_t >= LEVEL_CLEAR_FREEZE + LEVEL_CLEAR_FLASH:
                self.level_flash_white = False
                act = INTERMISSION_AFTER_LEVEL.get(self.level, 0)
                if act > 0:
                    self.intermission_act = act
                    self.intermission_t = 0.0
                    self.phase = "intermission"
                    self.ah.play("intermission")
                else:
                    self._advance_to_next_level()
            return

        if ph == "intermission":
            self.ah.stop_ambient()
            self.intermission_t += dt
            dur = INTERMISSION_DURATIONS[self.intermission_act]
            if self.intermission_t >= dur:
                self._advance_to_next_level()
            return

        # Normal active gameplay
        self._step_active_play(dt, inp)

    def _read_dir_input(self, inp):
        if not inp:
            return DIR_NONE
        # Prefer freshly pressed direction when rolling thumb diagonally across D-Pad
        if inp.get("up_just"):
            return DIR_UP
        if inp.get("down_just"):
            return DIR_DOWN
        if inp.get("left_just"):
            return DIR_LEFT
        if inp.get("right_just"):
            return DIR_RIGHT
        if inp.get("up"):
            return DIR_UP
        if inp.get("down"):
            return DIR_DOWN
        if inp.get("left"):
            return DIR_LEFT
        if inp.get("right"):
            return DIR_RIGHT
        return DIR_NONE

    def _step_active_play(self, dt, inp):
        if not self.is_demo:
            req = self._read_dir_input(inp)
            if req != DIR_NONE:
                self.pac.queue_dir(req)

        # 1. Update frightened timer vs paused Scatter/Chase wave timer
        if self.fright_timer > 0.0:
            self.fright_timer -= dt
            if self.fright_timer <= 0.0:
                self.fright_timer = 0.0
                for g in self.ghosts:
                    g.frightened = False
        else:
            if self.wave_t > 0.0:
                self.wave_t -= dt
                if self.wave_t <= 0.0:
                    if self.wave_idx + 1 < len(self.wave_sched):
                        self.wave_idx += 1
                        dur, new_mode = self.wave_sched[self.wave_idx]
                        self.wave_t = dur
                        if new_mode != self.global_mode:
                            self.global_mode = new_mode
                            for g in self.ghosts:
                                g.request_reverse()

        # 2. Dot inactivity timer forcing next ghost out of house
        self.dot_idle_t += dt
        if self.dot_idle_t >= self.dot_idle_limit:
            self.dot_idle_t = 0.0
            pref = self._preferred_waiting_ghost()
            if pref is not None:
                self._release_ghost(pref)

        # 3. Bonus fruit countdown
        if self.fruit_active:
            self.fruit_timer -= dt
            if self.fruit_timer <= 0.0:
                self.fruit_active = False
                self.fruit_timer = 0.0

        # 4. Move Pac-Man
        pac_dist = self.get_pacman_speed_tiles() * dt
        self.pac.step(pac_dist, dt)

        # 5. Consume pellet in Pac-Man's current tile
        pc, pr = self.pac.tile()
        if 0 <= self.pac.x < MAZE_COLS:
            kind = self.maze.eat_pellet(pc, pr)
            if kind == PELLET_DOT:
                self.pac.eat_freeze_t = DOT_FREEZE_FRAMES * FRAME_SEC
                self.add_score(DOT_POINTS)
                if not self.is_demo:
                    self.ah.play_waka()
                self._on_pellet_eaten()
            elif kind == PELLET_ENERGIZER:
                self.pac.eat_freeze_t = ENERGIZER_FREEZE_FRAMES * FRAME_SEC
                self.add_score(ENERGIZER_POINTS)
                self._trigger_energizer()
                self._on_pellet_eaten()

        # Level clear check!
        if self.maze.remaining <= 0:
            if self.is_demo:
                self._setup_level(1, first_life=False, play_intro=False)
                self.phase = "play"
            else:
                self.fruit_active = False
                self.fright_timer = 0.0
                self.phase = "level_clear"
                self.phase_t = 0.0
                self.ah.stop_ambient()
                self.ah.play("clear")
                self.ah.rumble(0.45, 130)
                self.ah.pulse_led(GOLD, 420)
                self.store.record_score(self.score, self.level)
            return

        # 6. Bonus fruit collection check
        if self.fruit_active:
            fx = wrapped_dx(self.pac.x, FRUIT_X)
            fy = self.pac.y - FRUIT_Y
            if fx * fx + fy * fy <= 0.65 * 0.65:
                self.fruit_active = False
                self.fruit_timer = 0.0
                self.add_score(self.fruit_pts)
                self.spawn_popup(str(self.fruit_pts), FRUIT_X, FRUIT_Y, SCORE_PINK, FRUIT_SCORE_DISPLAY)
                if not self.is_demo:
                    self.ah.play("fruit")
                    self.ah.rumble(0.32, 70)
                    self.ah.pulse_led(PAC_YELLOW, 260)

        # 7. Move ghosts with exact Dossier targeting
        blinky = self.ghosts[GHOST_BLINKY]
        any_revived = False
        for g in self.ghosts:
            tc, tr = g.compute_target(self.global_mode, self.pac, blinky, self.elroy_stage, self.up_bug)
            g_dist = self.get_ghost_speed_tiles(g) * dt
            g.step(g_dist, dt, tc, tr, self.next_rand)
            if g.eyes_just_revived:
                any_revived = True
        if any_revived:
            self._check_house_release()

        # 8. Ghost collision check (generous when eating blue ghost, tight/fair when chased)
        px = self.pac.x
        py = self.pac.y
        for g in self.ghosts:
            if g.state != GS_MAZE and g.state != GS_HOUSE_EXIT:
                continue
            dx = wrapped_dx(px, g.x)
            dy = py - g.y
            d2 = dx * dx + dy * dy
            if g.frightened:
                if d2 <= 0.62 * 0.62:
                    idx = self.ghost_combo if self.ghost_combo < 4 else 3
                    pts = GHOST_COMBO_POINTS[idx]
                    self.ghost_combo += 1
                    self.add_score(pts)
                    g.frightened = False
                    g.pending_reverse = False
                    g.state = GS_EYES_MAZE
                    g.last_turn_col = -99
                    g.last_turn_row = -99
                    self.spawn_popup(str(pts), g.x, g.y, SCORE_CYAN, EAT_FREEZE_SEC + 0.10)
                    if not self.is_demo:
                        self.eaten_ghost_id = g.gid
                        self.phase = "eat_freeze"
                        self.phase_t = EAT_FREEZE_SEC
                        self.shake_t = 0.14
                        self.ah.stop_ambient()
                        self.ah.play("eat_ghost")
                        self.ah.rumble(0.55, 110)
                        self.ah.pulse_led(INKY_CYAN, 280)
                    break
            else:
                if d2 <= 0.50 * 0.50:
                    if self.is_demo:
                        # Reset attract demo seamlessly on demo collision
                        self._reset_actors(reset_dot_counters=False)
                    else:
                        self.phase = "dying"
                        self.phase_t = 0.0
                        self.shake_t = 0.22
                        self.ah.stop_ambient()
                    return

        # 9. Smooth camera & ambient siren audio
        self._update_camera(dt)
        self.ah.update_ambient(dt, self._pick_ambient_sfx())

    def _on_pellet_eaten(self):
        self._on_dot_consumed_house()
        self._update_elroy_stage()
        eaten = self.maze.eaten
        if (eaten == FRUIT_DOT_1 and self.fruit_spawned_count == 0) or (
            eaten == FRUIT_DOT_2 and self.fruit_spawned_count == 1
        ):
            self.fruit_spawned_count += 1
            self.fruit_active = True
            self.fruit_key = self.spec[LS_FRUIT]
            self.fruit_pts = self.spec[LS_FRUIT_PTS]
            # Unpredictable 9.0..10.0 s lifetime seeded by power-on tick counter (small-int safe)
            t_low = self.power_ticks & 0xFFFF
            frac = (((t_low * 251 + 73) ^ (t_low >> 3)) & 0xFF) / 255.0
            self.fruit_timer = FRUIT_MIN_LIFE + (FRUIT_MAX_LIFE - FRUIT_MIN_LIFE) * frac

    @property
    def actors_visible_in_intro(self):
        return self.phase != "intro" or self.phase_t >= INTRO_SPAWN_SEC

    @property
    def death_progress(self):
        """0.0 during initial freeze, 0.0..1.0 during peel-away animation."""
        if self.phase != "dying" or self.phase_t < DEATH_FREEZE_SEC:
            return 0.0
        p = (self.phase_t - DEATH_FREEZE_SEC) / DEATH_ANIM_SEC
        if p > 1.0:
            return 1.0
        return p

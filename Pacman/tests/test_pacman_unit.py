"""Comprehensive unit, arcade-spec, and firmware-compatibility tests for PAC-MAN."""

import ast
import os
import struct
import sys
import types
import unittest
import wave
from collections import deque

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
PACMAN_ROOT = os.path.dirname(TESTS_DIR)
REPO_ROOT = os.path.dirname(PACMAN_ROOT)
GAME_DIR = os.path.join(REPO_ROOT, "MicroArcade", "Pacman")
TOOLS_DIR = os.path.join(REPO_ROOT, "tools")

for p in (TOOLS_DIR, GAME_DIR):
    if p not in sys.path:
        sys.path.insert(0, p)

from thumby_color import HeadlessThumbyColor


class TestStaticAssetsAndSafety(unittest.TestCase):
    def test_manifest_ini_valid_for_launcher(self):
        manifest_path = os.path.join(GAME_DIR, "manifest.ini")
        self.assertTrue(os.path.isfile(manifest_path))
        with open(manifest_path, "r", encoding="utf-8") as f:
            lines = [ln.strip() for ln in f if ln.strip()]
        kv = {}
        for ln in lines:
            self.assertIn("=", ln)
            k, v = ln.split("=", 1)
            kv[k.strip()] = v.strip()
        self.assertEqual(kv.get("main"), "main.py")
        self.assertEqual(kv.get("icon"), "icon.bmp")
        self.assertTrue(len(kv.get("name", "")) > 0)
        self.assertTrue(os.path.isfile(os.path.join(GAME_DIR, kv["main"])))
        self.assertTrue(os.path.isfile(os.path.join(GAME_DIR, kv["icon"])))

    def test_icon_bmp_is_38x38_rgb565_bitfields(self):
        icon_path = os.path.join(GAME_DIR, "icon.bmp")
        with open(icon_path, "rb") as f:
            data = f.read()
        self.assertEqual(data[:2], b"BM")
        self.assertEqual(len(data), 2954)
        info_size, w, h, planes, bpp, comp = struct.unpack_from("<IiiHHI", data, 14)
        self.assertEqual(info_size, 52)
        self.assertEqual((w, h), (38, 38))
        self.assertEqual((planes, bpp, comp), (1, 16, 3))
        rm, gm, bm = struct.unpack_from("<III", data, 54)
        self.assertEqual((rm, gm, bm), (0xF800, 0x07E0, 0x001F))

    def test_wav_sfx_inventory_format_and_flash_budget(self):
        emu = HeadlessThumbyColor()
        emu.install(sys)
        import audio_haptics

        sfx_dir = os.path.join(GAME_DIR, "sfx")
        expected = set(audio_haptics._CHANNELS.keys())
        found = set()
        total_bytes = 0
        for fn in os.listdir(sfx_dir):
            if not fn.endswith(".wav"):
                continue
            name = fn[:-4]
            found.add(name)
            full = os.path.join(sfx_dir, fn)
            total_bytes += os.path.getsize(full)
            with wave.open(full, "rb") as wf:
                self.assertEqual(wf.getnchannels(), 1, fn)
                self.assertEqual(wf.getsampwidth(), 1, fn)
                self.assertEqual(wf.getframerate(), 22050, fn)
                self.assertGreater(wf.getnframes(), 100, fn)
        self.assertEqual(found, expected)
        # Keep well under RP2350's 2 MB Flash Scratch area
        self.assertLess(total_bytes, 400 * 1024)
        # All channels must be within Tiny Game Engine's 4 hardware channels (0..3)
        for name, ch in audio_haptics._CHANNELS.items():
            self.assertIn(ch, (0, 1, 2, 3), name)

    def test_micropython_safety_no_legacy_thumby_no_bigints_no_step_slices(self):
        py_files = sorted(fn for fn in os.listdir(GAME_DIR) if fn.endswith(".py"))
        self.assertGreaterEqual(len(py_files), 8)
        for fn in py_files:
            path = os.path.join(GAME_DIR, fn)
            with open(path, "r", encoding="utf-8") as f:
                src = f.read()
            tree = ast.parse(src, filename=fn)
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        self.assertNotEqual(alias.name, "thumby", fn)
                elif isinstance(node, ast.ImportFrom):
                    self.assertNotEqual(node.module, "thumby", fn)
                elif isinstance(node, ast.Slice) and node.step is not None:
                    self.fail(f"{fn}:{node.lineno} uses unsupported MicroPython slice step")
                elif isinstance(node, ast.Constant) and isinstance(node.value, int) and not isinstance(node.value, bool):
                    self.assertLessEqual(
                        abs(node.value),
                        0x3FFFFFFF,
                        f"{fn}:{node.lineno} int literal exceeds 31-bit MicroPython small-int",
                    )
                elif isinstance(node, ast.Attribute) and node.attr == "hypot":
                    self.fail(f"{fn}:{node.lineno} uses math.hypot (absent in MicroPython)")

    def test_engine_main_imported_first_in_main_py(self):
        with open(os.path.join(GAME_DIR, "main.py"), "r", encoding="utf-8") as f:
            tree = ast.parse(f.read(), filename="main.py")
        engine_imports = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    if a.name.startswith("engine"):
                        engine_imports.append((node.lineno, a.name))
            elif isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("engine"):
                engine_imports.append((node.lineno, node.module))
        engine_imports.sort()
        self.assertTrue(engine_imports)
        self.assertEqual(engine_imports[0][1], "engine_main")


class TestPacManArcadeMechanics(unittest.TestCase):
    def setUp(self):
        self.emu = HeadlessThumbyColor()
        self.emu.install(sys)

    def _make_game(self, level=1, sound=False, rumble=False):
        from storage import SaveStore
        from audio_haptics import AudioHaptics
        from pacman_engine import PacManGame

        g = PacManGame(SaveStore(), AudioHaptics(sound, rumble))
        g.start_new_game(level)
        g.phase = "play"
        g.phase_t = 0.0
        return g

    def test_authentic_maze_dimensions_symmetry_pellets_and_connectivity(self):
        from maze import RAW_MAZE, Maze, PELLET_DOT, PELLET_ENERGIZER, is_walkable_maze, is_red_zone
        from constants import MAZE_COLS, MAZE_ROWS, TOTAL_DOTS, TOTAL_ENERGIZERS, TOTAL_PELLETS, RED_ZONE_TILES

        self.assertEqual(len(RAW_MAZE), MAZE_ROWS)
        self.assertEqual(MAZE_ROWS, 31)
        self.assertEqual(MAZE_COLS, 28)
        for r, row in enumerate(RAW_MAZE):
            self.assertEqual(len(row), 28, f"row {r}")
            self.assertEqual(row, row[::-1], f"row {r} must be mirror symmetric")

        m = Maze()
        dots = sum(1 for v in m.pellets if v == PELLET_DOT)
        energizers = sum(1 for v in m.pellets if v == PELLET_ENERGIZER)
        self.assertEqual(dots, TOTAL_DOTS)
        self.assertEqual(dots, 240)
        self.assertEqual(energizers, TOTAL_ENERGIZERS)
        self.assertEqual(energizers, 4)
        self.assertEqual(m.remaining, TOTAL_PELLETS)

        # Red zones must all be walkable and have a walkable tile directly above
        self.assertEqual(len(RED_ZONE_TILES), 4)
        for c, r in RED_ZONE_TILES:
            self.assertTrue(is_red_zone(c, r))
            self.assertTrue(is_walkable_maze(c, r))
            self.assertTrue(is_walkable_maze(c, r - 1))

        # BFS connectivity from Pac-Man start reaches all 244 pellets
        q = deque([(13, 23)])
        seen = {(13, 23)}
        while q:
            cx, cy = q.popleft()
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx = (cx + dx) % 28
                ny = cy + dy
                if 0 <= ny < 31 and (nx, ny) not in seen and is_walkable_maze(cx + dx, ny):
                    seen.add((nx, ny))
                    q.append((nx, ny))
        for r in range(31):
            for c in range(28):
                if m.pellet_at(c, r) != 0:
                    self.assertIn((c, r), seen, f"Unreachable pellet at ({c},{r})")

    def test_dossier_table_a1_level_specs(self):
        import constants as C

        self.assertAlmostEqual(C.ARCADE_BASE_PX_PER_SEC, 75.75757625, places=6)
        self.assertAlmostEqual(C.BASE_TILES_PER_SEC, 75.75757625 / 8.0, places=6)
        self.assertEqual(len(C.LEVEL_SPECS), 21)

        # Level 1
        s1 = C.get_level_spec(1)
        self.assertEqual(s1[C.LS_FRUIT], "cherry")
        self.assertEqual(s1[C.LS_FRUIT_PTS], 100)
        self.assertEqual((s1[C.LS_PAC_NORM], s1[C.LS_PAC_FRIGHT]), (0.80, 0.90))
        self.assertEqual((s1[C.LS_GHOST_NORM], s1[C.LS_GHOST_FRIGHT], s1[C.LS_GHOST_TUNNEL]), (0.75, 0.50, 0.40))
        self.assertEqual((s1[C.LS_ELROY1_DOTS], s1[C.LS_ELROY1_SPD], s1[C.LS_ELROY2_DOTS], s1[C.LS_ELROY2_SPD]), (20, 0.80, 10, 0.85))
        self.assertEqual((s1[C.LS_FRIGHT_SEC], s1[C.LS_FRIGHT_FLASHES]), (6, 5))

        # Notable authentic ROM fright-time quirks
        self.assertEqual(C.get_level_spec(6)[C.LS_FRIGHT_SEC], 5)
        self.assertEqual(C.get_level_spec(9)[C.LS_FRIGHT_SEC], 1)
        self.assertEqual(C.get_level_spec(9)[C.LS_FRIGHT_FLASHES], 3)
        self.assertEqual(C.get_level_spec(10)[C.LS_FRIGHT_SEC], 5)
        self.assertEqual(C.get_level_spec(14)[C.LS_FRIGHT_SEC], 3)
        self.assertEqual(C.get_level_spec(17)[C.LS_FRIGHT_SEC], 0)
        self.assertEqual(C.get_level_spec(18)[C.LS_FRIGHT_SEC], 1)
        self.assertEqual(C.get_level_spec(19)[C.LS_FRIGHT_SEC], 0)

        # Level 21+ slowdown back to 90%
        s21 = C.get_level_spec(21)
        s50 = C.get_level_spec(50)
        self.assertEqual(s21, s50)
        self.assertEqual(s21[C.LS_FRUIT], "key")
        self.assertEqual(s21[C.LS_FRUIT_PTS], 5000)
        self.assertEqual(s21[C.LS_PAC_NORM], 0.90)
        self.assertEqual(s21[C.LS_GHOST_NORM], 0.95)

    def test_ghost_targeting_personalities_and_up_overflow_bug(self):
        import constants as C
        from entities import PacMan, Ghost

        pac = PacMan()
        pac.x, pac.y = 14.5, 17.5
        blinky = Ghost(C.GHOST_BLINKY)
        blinky.x, blinky.y = 12.5, 11.5
        pinky = Ghost(C.GHOST_PINKY)
        inky = Ghost(C.GHOST_INKY)
        clyde = Ghost(C.GHOST_CLYDE)

        # Facing RIGHT
        pac.dir = C.DIR_RIGHT
        self.assertEqual(blinky.compute_target(C.MODE_CHASE, pac, blinky, 0), (14, 17))
        self.assertEqual(pinky.compute_target(C.MODE_CHASE, pac, blinky, 0), (18, 17))
        # Inky pivot = (16, 17), Blinky = (12, 11) -> 2*piv - blinky = (20, 23)
        self.assertEqual(inky.compute_target(C.MODE_CHASE, pac, blinky, 0), (20, 23))

        # Facing UP with authentic 1980 Z80 overflow bug ON vs OFF
        pac.dir = C.DIR_UP
        self.assertEqual(pinky.compute_target(C.MODE_CHASE, pac, blinky, 0, up_bug=True), (10, 13))
        self.assertEqual(pinky.compute_target(C.MODE_CHASE, pac, blinky, 0, up_bug=False), (14, 13))
        # Inky pivot with bug = (12, 15), Blinky = (12, 11) -> (12, 19)
        self.assertEqual(inky.compute_target(C.MODE_CHASE, pac, blinky, 0, up_bug=True), (12, 19))
        # Without bug pivot = (14, 15) -> (16, 19)
        self.assertEqual(inky.compute_target(C.MODE_CHASE, pac, blinky, 0, up_bug=False), (16, 19))

        # Clyde 8-tile Euclidean threshold
        clyde.x, clyde.y = 14.5, 9.5  # exactly 8 tiles away (d2=64) -> CHASE!
        self.assertEqual(clyde.compute_target(C.MODE_CHASE, pac, blinky, 0), (14, 17))
        clyde.x, clyde.y = 14.5, 10.5  # 7 tiles away (d2=49 < 64) -> SCATTER corner!
        self.assertEqual(clyde.compute_target(C.MODE_CHASE, pac, blinky, 0), C.SCATTER_TARGETS[C.GHOST_CLYDE])

        # Blinky Scatter vs Cruise Elroy Scatter override
        self.assertEqual(blinky.compute_target(C.MODE_SCATTER, pac, blinky, 0), C.SCATTER_TARGETS[C.GHOST_BLINKY])
        self.assertEqual(blinky.compute_target(C.MODE_SCATTER, pac, blinky, 1), (14, 17))
        self.assertEqual(blinky.compute_target(C.MODE_SCATTER, pac, blinky, 2), (14, 17))

    def test_red_zone_forbids_up_in_chase_but_allows_in_eyes_and_fright(self):
        import constants as C
        from entities import Ghost

        g = Ghost(C.GHOST_BLINKY)
        g.state = C.GS_MAZE
        g.dir = C.DIR_LEFT
        g.frightened = False
        # At (12, 11) targeting directly straight above (12, 5): UP must be forbidden -> LEFT!
        d = g._choose_direction(12, 11, 12, 5, lambda: 0)
        self.assertNotEqual(d, C.DIR_UP)
        self.assertEqual(d, C.DIR_LEFT)

        # In EYES mode, red zone does NOT forbid UP!
        g.state = C.GS_EYES_MAZE
        d_eyes = g._choose_direction(12, 11, 12, 5, lambda: 0)
        self.assertEqual(d_eyes, C.DIR_UP)

        # In FRIGHTENED mode, PRNG starting at UP (index 0 in DIR_CW) picks UP!
        g.state = C.GS_MAZE
        g.frightened = True
        d_fr = g._choose_direction(12, 11, 12, 5, lambda: 0)
        self.assertEqual(d_fr, C.DIR_UP)

    def test_tie_break_order_up_left_down_right(self):
        import constants as C
        from entities import Ghost

        g = Ghost(C.GHOST_BLINKY)
        g.state = C.GS_MAZE
        # Tile (6, 5) is a 4-way intersection! Moving LEFT excludes RIGHT.
        # Target at (5, 4) -> UP (6,4) d2=1, LEFT (5,5) d2=1 -> tie MUST pick UP!
        g.dir = C.DIR_LEFT
        self.assertEqual(g._choose_direction(6, 5, 5, 4, lambda: 0), C.DIR_UP)
        # Target at (5, 6) -> LEFT (5,5) d2=1, DOWN (6,6) d2=1 -> tie MUST pick LEFT!
        self.assertEqual(g._choose_direction(6, 5, 5, 6, lambda: 0), C.DIR_LEFT)
        # Moving UP excludes DOWN. Target (7, 4) -> UP (6,4) d2=1, RIGHT (7,5) d2=1 -> tie MUST pick UP!
        g.dir = C.DIR_UP
        self.assertEqual(g._choose_direction(6, 5, 7, 4, lambda: 0), C.DIR_UP)
        # Moving RIGHT excludes LEFT. Target (7, 6) -> DOWN (6,6) d2=1, RIGHT (7,5) d2=1 -> tie MUST pick DOWN!
        g.dir = C.DIR_RIGHT
        self.assertEqual(g._choose_direction(6, 5, 7, 6, lambda: 0), C.DIR_DOWN)

    def test_pacman_cornering_reversal_warp_tunnel_and_dot_stall(self):
        import constants as C

        game = self._make_game(1)
        # 1) Pre-turn cornering: approach (12, 23) from right with UP queued early
        game.pac.x, game.pac.y = 12.78, 23.5
        game.pac.dir = C.DIR_LEFT
        game.pac.queue_dir(C.DIR_UP)
        game.pac.step(0.20, 1.0 / 60.0)
        self.assertEqual(game.pac.dir, C.DIR_UP)
        self.assertLess(game.pac.y, 23.5)  # Moved up while pulling x toward 12.5!
        self.assertLess(game.pac.x, 12.78)

        # 2) Instant 180-degree reversal
        game.pac.queue_dir(C.DIR_DOWN)
        game.pac.step(0.05, 1.0 / 60.0)
        self.assertEqual(game.pac.dir, C.DIR_DOWN)

        # 3) Eating regular dot triggers exact 1-frame stall; energizer triggers 3-frame stall
        game.pac.x, game.pac.y = 1.8, 3.5
        game.pac.dir = C.DIR_LEFT
        game.score = 0
        for _ in range(10):
            game.step_simulation(C.FRAME_SEC, {"left": True})
            if game.score >= 50:
                break
        self.assertGreaterEqual(game.score, 50)
        self.assertAlmostEqual(game.pac.eat_freeze_t, 3 * C.FRAME_SEC, places=5)

        # 4) Warp tunnel wrap left -> right for both Pac-Man and Blinky (with tunnel slowdown)
        game.pac.x, game.pac.y = 0.2, 14.5
        game.pac.dir = C.DIR_LEFT
        game.pac.eat_freeze_t = 0.0
        for _ in range(15):
            game.pac.step(0.12, C.FRAME_SEC)
        self.assertGreater(game.pac.x, 26.0)

        blinky = game.ghosts[C.GHOST_BLINKY]
        blinky.state = C.GS_MAZE
        blinky.frightened = False
        blinky.x, blinky.y = 2.5, 14.5
        self.assertTrue(blinky.in_tunnel())
        self.assertAlmostEqual(
            game.get_ghost_speed_tiles(blinky),
            C.BASE_TILES_PER_SEC * 0.40,
            places=5,
        )

    def test_energizer_combo_eyes_return_and_zero_fright_level(self):
        import constants as C

        game = self._make_game(1)
        game.score = 0
        game._trigger_energizer()
        self.assertAlmostEqual(game.fright_timer, 6.0, places=4)
        self.assertTrue(all(g.frightened for g in game.ghosts))

        # Scatter/chase timer pauses while frightened
        wt_before = game.wave_t
        game.step_simulation(C.FRAME_SEC, {})
        self.assertAlmostEqual(game.wave_t, wt_before, places=6)

        # Eat all 4 ghosts -> 200 + 400 + 800 + 1600 = 3000 pts!
        for i, expected in enumerate((200, 600, 1400, 3000)):
            g = game.ghosts[i]
            g.state = C.GS_MAZE
            g.frightened = True
            g.x = game.pac.x + 0.1
            g.y = game.pac.y
            game.phase = "play"
            game.step_simulation(C.FRAME_SEC, {})
            self.assertEqual(game.score, expected)
            self.assertEqual(g.state, C.GS_EYES_MAZE)
            self.assertEqual(game.phase, "eat_freeze")

        # Eaten eyes from tricky position (13.7, 11.5) facing LEFT MUST loop back & revive!
        blinky = game.ghosts[C.GHOST_BLINKY]
        blinky.state = C.GS_EYES_MAZE
        blinky.x, blinky.y = 13.7, 11.5
        blinky.dir = C.DIR_LEFT
        blinky.last_turn_col = -99
        revived = False
        for _ in range(360):
            blinky.step(C.BASE_TILES_PER_SEC * C.EYES_SPEED_FACTOR * C.FRAME_SEC, C.FRAME_SEC, 13, 11, game.next_rand)
            if blinky.eyes_just_revived:
                revived = True
                break
        self.assertTrue(revived, "Eaten eyes failed to return home and revive")
        self.assertFalse(blinky.frightened)
        self.assertEqual(blinky.state, C.GS_HOUSE_EXIT)

        # Level 17 (0s fright): reverses ghosts WITHOUT turning them blue!
        g17 = self._make_game(17)
        b17 = g17.ghosts[C.GHOST_BLINKY]
        b17.pending_reverse = False
        g17._trigger_energizer()
        self.assertEqual(g17.fright_timer, 0.0)
        self.assertFalse(b17.frightened)
        self.assertTrue(b17.pending_reverse)

    def test_house_dot_counters_global_counter_idle_timer_and_elroy_suspension(self):
        import constants as C

        # Level 1 personal counters: Pinky exits immediately (0), Inky at 30, Clyde at 60
        game = self._make_game(1)
        self.assertEqual(game.ghosts[C.GHOST_PINKY].state, C.GS_HOUSE_EXIT)
        self.assertEqual(game.ghosts[C.GHOST_INKY].state, C.GS_HOUSE_WAIT)
        self.assertEqual(game.ghosts[C.GHOST_CLYDE].state, C.GS_HOUSE_WAIT)

        for _ in range(29):
            game._on_dot_consumed_house()
        self.assertEqual(game.ghosts[C.GHOST_INKY].state, C.GS_HOUSE_WAIT)
        game._on_dot_consumed_house()
        self.assertEqual(game.ghosts[C.GHOST_INKY].state, C.GS_HOUSE_EXIT)

        for _ in range(59):
            game._on_dot_consumed_house()
        self.assertEqual(game.ghosts[C.GHOST_CLYDE].state, C.GS_HOUSE_WAIT)
        game._on_dot_consumed_house()
        self.assertEqual(game.ghosts[C.GHOST_CLYDE].state, C.GS_HOUSE_EXIT)

        # Simulate Cruise Elroy 1 (20 dots left) & Elroy 2 (10 dots left)
        game.maze.remaining = 20
        game._update_elroy_stage()
        self.assertEqual(game.elroy_stage, 1)
        game.maze.remaining = 10
        game._update_elroy_stage()
        self.assertEqual(game.elroy_stage, 2)

        # Trigger death -> switches to global dot counter (7/17/32) & suspends Elroy until Clyde exits!
        game.phase = "dying"
        game.phase_t = C.DEATH_FREEZE_SEC + C.DEATH_ANIM_SEC - 0.01
        game.step_simulation(0.02, {})
        self.assertTrue(game.use_global_counter)
        self.assertEqual(game.global_dot_counter, 0)
        self.assertTrue(game.elroy_suspended)
        self.assertEqual(game.elroy_stage, 0)
        self.assertEqual(game.ghosts[C.GHOST_PINKY].state, C.GS_HOUSE_WAIT)

        for _ in range(7):
            game._on_dot_consumed_house()
        self.assertEqual(game.ghosts[C.GHOST_PINKY].state, C.GS_HOUSE_EXIT)
        for _ in range(10):
            game._on_dot_consumed_house()
        self.assertEqual(game.ghosts[C.GHOST_INKY].state, C.GS_HOUSE_EXIT)
        self.assertTrue(game.elroy_suspended)
        for _ in range(15):  # reaches 32 with Clyde still inside -> resets global counter!
            game._on_dot_consumed_house()
        self.assertFalse(game.use_global_counter)
        self.assertEqual(game.global_dot_counter, 0)
        # Clyde already had 60 personal dots preserved -> releases & re-enables Elroy 2!
        self.assertEqual(game.ghosts[C.GHOST_CLYDE].state, C.GS_HOUSE_EXIT)
        self.assertFalse(game.elroy_suspended)
        self.assertEqual(game.elroy_stage, 2)

        # Inactivity idle timer (4.0s on L1, 3.0s on L5) forces waiting ghost out
        g_idle = self._make_game(1)
        g_idle.ghosts[C.GHOST_BLINKY].x = 1.5
        g_idle.ghosts[C.GHOST_BLINKY].y = 1.5
        g_idle.pac.eat_freeze_t = 10.0  # keep Pac-Man stationary eating zero dots
        self.assertEqual(g_idle.ghosts[C.GHOST_INKY].state, C.GS_HOUSE_WAIT)
        for _ in range(250):  # ~4.16 s
            g_idle.step_simulation(C.FRAME_SEC, {})
        self.assertEqual(g_idle.ghosts[C.GHOST_INKY].state, C.GS_HOUSE_EXIT)
        self.assertEqual(C.get_dot_idle_limit(5), 3.0)

    def test_fruit_spawn_70_170_extra_life_and_intermissions(self):
        import constants as C

        game = self._make_game(2)  # Level 2 -> Strawberry (300 pts), followed by Act 1 intermission!
        game.maze.eaten = 70
        game.maze.remaining = 244 - 70
        game._on_pellet_eaten()
        self.assertTrue(game.fruit_active)
        self.assertEqual(game.fruit_key, "strawberry")
        self.assertEqual(game.fruit_pts, 300)
        self.assertGreaterEqual(game.fruit_timer, 9.0)
        self.assertLessEqual(game.fruit_timer, 10.0)

        # Eat fruit
        game.pac.x, game.pac.y = C.FRUIT_X, C.FRUIT_Y
        game.pac.eat_freeze_t = 0.5
        game.step_simulation(C.FRAME_SEC, {})
        self.assertFalse(game.fruit_active)
        self.assertEqual(game.score, 300)

        # Second fruit at 170 dots
        game.maze.eaten = 170
        game.maze.remaining = 244 - 170
        game._on_pellet_eaten()
        self.assertTrue(game.fruit_active)

        # 7-symbol fruit history window at level 10
        g10 = self._make_game(10)
        self.assertEqual(len(g10.get_fruit_history()), 7)
        self.assertEqual(g10.get_fruit_history()[-1], "galaxian")

        # Extra life granted ONCE at 10,000 points
        lives0 = game.lives
        game.add_score(9700)
        self.assertEqual(game.lives, lives0 + 1)
        game.add_score(20000)
        self.assertEqual(game.lives, lives0 + 1)

        # Level 2 clear -> triggers Intermission Act 1!
        game.maze.remaining = 0
        game.step_simulation(C.FRAME_SEC, {})
        self.assertEqual(game.phase, "level_clear")
        game.phase_t = C.LEVEL_CLEAR_FREEZE + C.LEVEL_CLEAR_FLASH
        game.step_simulation(C.FRAME_SEC, {})
        self.assertEqual(game.phase, "intermission")
        self.assertEqual(game.intermission_act, 1)
        self.assertTrue(game.skip_intro_or_intermission())
        self.assertEqual(game.level, 3)

    def test_factory_oct2024_firmware_compatibility_and_all_render_modes(self):
        # Strip newer post-Oct-2024 API helpers (engine.dt, engine_draw.rect/text, release_all_buttons, RGB LED)
        delattr(sys.modules["engine"], "dt")
        for attr in ("rect", "text", "circle", "line"):
            if hasattr(sys.modules["engine_draw"], attr):
                delattr(sys.modules["engine_draw"], attr)
        delattr(sys.modules["engine_io"], "release_all_buttons")

        def _strict_indicator(v):
            if v is not None and not isinstance(v, bool):
                raise TypeError("factory firmware accepts bool/None only")

        sys.modules["engine_io"].indicator = _strict_indicator

        from storage import SaveStore
        from audio_haptics import AudioHaptics
        from pacman_engine import PacManGame
        from renderer import Renderer

        ah = AudioHaptics(True, True)
        ah.pulse_led(0xF800, 100)  # Must degrade gracefully without raising!
        game = PacManGame(SaveStore(), ah)
        renderer = Renderer()

        # Render Title, Cast Card, Options, Pause, Game Over, Intermissions 1-3, FULL & ZOOM
        renderer.render(game)
        game.show_cast_card = True
        renderer.render(game)
        game.state = "options"
        renderer.render(game)

        game.start_new_game(1)
        for vm in (0, 1):
            game.view_mode = vm
            game.phase = "intro"
            game.phase_t = 0.5
            renderer.render(game)
            game.phase = "play"
            game.fruit_active = True
            for i in range(25):
                game.step_simulation(1.0 / 60.0, {"left": i < 15, "up": i >= 15})
                renderer.render(game)
            game._trigger_energizer()
            renderer.render(game)
            game.phase = "dying"
            game.phase_t = 1.2
            renderer.render(game)

        for act in (1, 2, 3):
            game.phase = "intermission"
            game.intermission_act = act
            for t in (0.8, 2.5, 4.0):
                game.intermission_t = t
                renderer.render(game)

        game.state = "paused"
        renderer.render(game)
        game.state = "gameover"
        game.last_new_hi = True
        renderer.render(game)

        self.assertGreater(self.emu.fb.draw_calls, 500)


if __name__ == "__main__":
    unittest.main()

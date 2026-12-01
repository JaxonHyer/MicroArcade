"""Unit, physics, scoring, asset, and pure-Python mock tests for Dig-Dug."""

import ast
import os
import struct
import sys
import unittest
import wave

DIGDUG_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME_DIR = os.path.join(DIGDUG_ROOT, "game")
REPO_ROOT = os.path.dirname(DIGDUG_ROOT)

for p in (GAME_DIR, REPO_ROOT):
    if p not in sys.path:
        sys.path.insert(0, p)

from tools.thumby_color import HeadlessThumbyColor


class TestDigDugUnitAndSimulation(unittest.TestCase):
    def setUp(self):
        self.emu = HeadlessThumbyColor()
        self.emu.install(sys)
        for mod in (
            "main",
            "constants",
            "storage",
            "audio_haptics",
            "sprites",
            "levels",
            "digdug_engine",
            "renderer",
        ):
            sys.modules.pop(mod, None)

    def test_no_legacy_thumby_imports(self):
        """Ensure only Thumby Color APIs are used and never legacy monochrome thumby."""
        forbidden = {"thumby", "thumbyGraphics", "thumbyAudio", "thumbyButton", "thumbySaves"}
        py_files = [f for f in os.listdir(GAME_DIR) if f.endswith(".py")]
        self.assertGreaterEqual(len(py_files), 6)
        for fname in py_files:
            with open(os.path.join(GAME_DIR, fname), "r", encoding="utf-8") as f:
                tree = ast.parse(f.read(), filename=fname)
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        self.assertNotIn(alias.name.split(".")[0], forbidden, fname)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    self.assertNotIn(node.module.split(".")[0], forbidden, fname)

    def test_manifest_icon_and_wav_assets(self):
        manifest_path = os.path.join(GAME_DIR, "manifest.ini")
        self.assertTrue(os.path.isfile(manifest_path))
        with open(manifest_path, "r", encoding="utf-8") as f:
            manifest = f.read()
        self.assertIn("name = Dig-Dug", manifest)
        self.assertIn("main = main.py", manifest)
        self.assertIn("icon = icon.bmp", manifest)

        icon_path = os.path.join(GAME_DIR, "icon.bmp")
        self.assertTrue(os.path.isfile(icon_path))
        with open(icon_path, "rb") as f:
            data = f.read()
        self.assertEqual(data[:2], b"BM")
        bf_size, _, _, off = struct.unpack_from("<IHHI", data, 2)
        self.assertEqual(bf_size, len(data))
        self.assertEqual(off, 66)
        bi_size, w, h, planes, bpp, comp, img_sz, _, _, _, _, rmask, gmask, bmask = struct.unpack_from(
            "<IiiHHIIiiIIIII", data, 14
        )
        self.assertEqual((bi_size, w, h, planes, bpp, comp), (52, 38, 38, 1, 16, 3))
        self.assertEqual(img_sz, 38 * 38 * 2)
        self.assertEqual((rmask, gmask, bmask), (0xF800, 0x07E0, 0x001F))

        sfx_dir = os.path.join(GAME_DIR, "sfx")
        wav_files = sorted(f for f in os.listdir(sfx_dir) if f.endswith(".wav"))
        self.assertGreaterEqual(len(wav_files), 20)
        for wf_name in wav_files:
            with wave.open(os.path.join(sfx_dir, wf_name), "rb") as wf:
                self.assertEqual(wf.getnchannels(), 1, wf_name)
                self.assertEqual(wf.getsampwidth(), 1, wf_name)
                self.assertEqual(wf.getframerate(), 22050, wf_name)
                self.assertGreater(wf.getnframes(), 100, wf_name)

    def test_all_round_layouts_have_stable_rocks_and_open_spawns(self):
        from storage import SaveStore
        from audio_haptics import AudioHaptics
        from digdug_engine import DigDugGame

        store = SaveStore()
        ah = AudioHaptics(False, False)
        game = DigDugGame(store, ah)

        for rnum in range(1, 17):
            game._setup_round(rnum, play_intro=False, silent=True)
            self.assertGreaterEqual(len(game.enemies), 3)
            self.assertGreaterEqual(len(game.rocks), 3)
            for e in game.enemies:
                self.assertTrue(
                    game.is_tunnel_open_at(e.x, e.y),
                    f"Enemy in round {rnum} spawned in solid dirt at ({e.x}, {e.y})",
                )
            for r in game.rocks:
                self.assertFalse(
                    game.is_tunnel_open_at(r.x, r.y + 8.0),
                    f"Rock in round {rnum} spawned pre-undermined at ({r.col}, {r.row})",
                )

    def test_digging_speed_vs_tunnel_speed_and_auto_cornering(self):
        from storage import SaveStore
        from audio_haptics import AudioHaptics
        from digdug_engine import DigDugGame, row_to_y, col_to_x

        game = DigDugGame(SaveStore(), AudioHaptics(False, False))
        game.start_new_game(2)  # Round 2 starts in 'ready' with pre-carved shaft
        game.phase = "play"
        game.enemies = [game.enemies[-1]]
        game.enemies[0].x = float(col_to_x(13))
        game.enemies[0].y = float(row_to_y(12))
        game.enemies[0].ghost_timer = 99.0

        # Move UP inside already-dug vertical shaft (x = 60, y = 68 -> up)
        game.player.x = float(col_to_x(7))
        game.player.y = float(row_to_y(6))
        y_start = game.player.y
        for _ in range(6):
            game.step_simulation(1.0 / 60.0, {"up": True})
        walk_dist = y_start - game.player.y

        # Now dig LEFT into solid dirt from (60, 52) and verify slower dig speed + +10 cell score
        game.player.x = float(col_to_x(7))
        game.player.y = float(row_to_y(4))
        x_start = game.player.x
        score_before = game.score
        for _ in range(6):
            game.step_simulation(1.0 / 60.0, {"left": True})
        dig_dist = x_start - game.player.x
        self.assertGreater(walk_dist, dig_dist)

        # Keep digging left across full cell to earn +10 digging points
        for _ in range(20):
            game.step_simulation(1.0 / 60.0, {"left": True})
        self.assertGreater(game.score, score_before)

        # Mid-cell auto-cornering: stop off-grid horizontally, press DOWN, ensure smooth snap to col_to_x
        game.player.x = float(col_to_x(5)) + 2.2
        game.player.y = float(row_to_y(4))
        for _ in range(15):
            game.step_simulation(1.0 / 60.0, {"down": True})
        self.assertAlmostEqual(game.player.x, float(col_to_x(5)), places=2)
        self.assertGreater(game.player.y, float(row_to_y(4)) + 1.5)

    def test_harpoon_pump_pop_deflation_and_fygar_horizontal_double_points(self):
        from constants import DIR_RIGHT, DIR_DOWN
        from storage import SaveStore
        from audio_haptics import AudioHaptics
        from digdug_engine import DigDugGame, Enemy, row_to_y

        game = DigDugGame(SaveStore(), AudioHaptics(False, False))
        game.start_new_game(2)
        game.phase = "play"
        game.rocks = []

        # Place Fygar in bottom stratum (row 12 -> stratum 3 -> 500 base, 1000 horizontal!)
        y_bot = float(row_to_y(12))
        game._carve_segment(40, y_bot, 90, y_bot, award=False)
        game.player.reset(52.0, y_bot)
        game.player.dir = DIR_RIGHT
        fygar = Enemy(0, "fygar", 8, 12, DIR_RIGHT, game.params)
        fygar.x = 64.0
        fygar.y = y_bot
        game.enemies = [fygar]
        game.score = 0

        # Throw harpoon with A -> latches at inflate=1
        game.step_simulation(1.0 / 60.0, {"a_just": True, "a": True})
        for _ in range(8):
            if game.player.latched_enemy is not None:
                break
            game.step_simulation(1.0 / 60.0, {"a": True})
        self.assertIs(game.player.latched_enemy, fygar)
        self.assertEqual(fygar.inflate, 1)

        # Pump twice more to Stage 3, then detach with LEFT and verify harmless walk-through & deflation!
        for _ in range(2):
            for _ in range(8):
                game.step_simulation(1.0 / 60.0, {})
            game.step_simulation(1.0 / 60.0, {"a_just": True, "a": True})
        self.assertEqual(fygar.inflate, 3)

        # Detach by pressing RIGHT and walk right through inflated Fygar harmlessly!
        game.step_simulation(1.0 / 60.0, {"right": True})
        self.assertIsNone(game.player.latched_enemy)
        game.player.x = fygar.x
        game.step_simulation(1.0 / 60.0, {})
        self.assertTrue(game.player.alive, "Inflated enemy must be harmless to pass through!")

        # Wait for 1 stage of deflation (3 -> 2)
        for _ in range(int(game.params["deflate_stage_time"] * 60) + 5):
            game.step_simulation(1.0 / 60.0, {})
        self.assertEqual(fygar.inflate, 2)

        # Re-latch horizontally and pump to Stage 4 POP -> must award 1000 pts (double of 500)!
        game.player.x = 52.0
        game.player.dir = DIR_RIGHT
        game.step_simulation(1.0 / 60.0, {"a_just": True, "a": True})
        for _ in range(30):
            if fygar.state in ("popping", "dead"):
                break
            game.step_simulation(1.0 / 60.0, {"a_just": True, "a": True})
        self.assertIn(fygar.state, ("popping", "dead"))
        self.assertEqual(game.score, 1000)

        # Compare vertical Fygar kill in same stratum -> 500 pts
        game._carve_segment(64, y_bot - 24, 64, y_bot, award=False)
        fygar_v = Enemy(1, "fygar", 8, 12, DIR_RIGHT, game.params)
        fygar_v.x = 64.0
        fygar_v.y = y_bot
        game.enemies = [fygar_v]
        game.player.reset(64.0, y_bot - 12.0)
        game.player.dir = DIR_DOWN
        game.score = 0
        for _ in range(50):
            if fygar_v.state in ("popping", "dead"):
                break
            game.step_simulation(1.0 / 60.0, {"a_just": True, "a": True})
        self.assertEqual(game.score, 500)

    def test_rock_multi_crush_and_second_rock_spawns_vegetable(self):
        from storage import SaveStore
        from audio_haptics import AudioHaptics
        from digdug_engine import DigDugGame, Rock, Enemy, col_to_x, row_to_y

        game = DigDugGame(SaveStore(), AudioHaptics(False, False))
        game.start_new_game(3)  # Round 3 vegetable = Mushroom (800 pts)
        game.phase = "play"
        game.score = 0

        # Carve vertical shaft at col 4, rows 3..9 and place Rock at (4, 2) + 2 Pookas in shaft!
        sx = float(col_to_x(4))
        game._carve_segment(sx, row_to_y(3), sx, row_to_y(9), award=False)
        r1 = Rock(4, 2)
        r2 = Rock(10, 2)
        game._carve_segment(col_to_x(10), row_to_y(3), col_to_x(10), row_to_y(5), award=False)
        game.rocks = [r1, r2]

        e1 = Enemy(0, "pooka", 4, 5, 1, game.params)
        e2 = Enemy(1, "pooka", 4, 7, 3, game.params)
        e3 = Enemy(2, "pooka", 1, 12, 0, game.params)  # keep round alive
        game._carve_segment(col_to_x(1), row_to_y(12), col_to_x(3), row_to_y(12), award=False)
        game.enemies = [e1, e2, e3]
        game.player.reset(float(col_to_x(7)), float(row_to_y(1)))

        # Step until both undermined rocks wobble, fall, crush e1+e2 (2500 pts), and spawn Mushroom!
        for _ in range(180):
            # Keep e1 & e2 inside shaft col 4 while rock falls
            if e1.state == "walk":
                e1.x, e1.y = sx, float(row_to_y(5))
            if e2.state == "walk":
                e2.x, e2.y = sx, float(row_to_y(7))
            game.step_simulation(1.0 / 60.0, {})
            if r1.state == "done" and r2.state == "done":
                break

        self.assertEqual(game.rocks_dropped, 2)
        self.assertEqual(game.score, 2500)
        self.assertIsNotNone(game.veggie)
        self.assertEqual(game.veggie.kind, "mushroom")
        self.assertEqual(game.veggie.points, 800)

        # Collect the Mushroom at center pocket (after brief 0.20s appear grace) -> +800 pts!
        game.player.x = game.veggie.x
        game.player.y = game.veggie.y
        for _ in range(15):
            game.step_simulation(1.0 / 60.0, {})
            if game.veggie is None:
                break
        self.assertIsNone(game.veggie)
        self.assertEqual(game.score, 3300)

    def test_step_synced_walking_music_and_extra_life(self):
        from storage import SaveStore
        from audio_haptics import AudioHaptics
        from digdug_engine import DigDugGame

        ah = AudioHaptics(True, True)
        game = DigDugGame(SaveStore(), ah)
        game.start_new_game(2)
        game.phase = "play"
        ah.update(500.0)  # clear initial round-start jingle lock

        # Walk for several frames -> _walk_idx advances
        for _ in range(20):
            ah.update(1000.0 / 60.0)
            game.step_simulation(1.0 / 60.0, {"up": True})
        idx_after_walk = ah._walk_idx
        self.assertGreater(idx_after_walk, 0)
        self.assertTrue(ah._was_walking)

        # Stop moving -> walking channel stops immediately & preserves note index!
        for _ in range(15):
            game.step_simulation(1.0 / 60.0, {})
        self.assertFalse(ah._was_walking)
        self.assertEqual(ah._walk_idx, idx_after_walk)

        # Award 10,000 pts -> grants 1UP extra life!
        lives_before = game.lives
        game.add_score(10000)
        self.assertEqual(game.lives, lives_before + 1)

    def test_pure_python_headless_mock_renders_300_frames(self):
        from storage import SaveStore
        from audio_haptics import AudioHaptics
        from digdug_engine import DigDugGame
        from renderer import Renderer

        game = DigDugGame(SaveStore(), AudioHaptics(True, True))
        renderer = Renderer()
        game.start_new_game(1)
        for i in range(300):
            inp = {
                "right": 90 < i < 160,
                "down": 160 <= i < 220,
                "a_just": i in (20, 225, 240),
                "a": 225 <= i <= 250,
            }
            game.step_simulation(1.0 / 60.0, inp)
            renderer.render(game)
        self.assertGreater(self.emu.fb.draw_calls, 300)


if __name__ == "__main__":
    unittest.main()

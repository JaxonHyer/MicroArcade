"""Headless Thumby Color tests for Micro Moto (Moto X3M-style pixel racer)."""
import math
import os
import struct
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(ROOT)
GAME = os.path.join(REPO, "MicroArcade", "Micro-Moto")
for path in (GAME, REPO):
    if path not in sys.path:
        sys.path.insert(0, path)

from tools.thumby_color import HeadlessThumbyColor


class TestMicroMoto(unittest.TestCase):
    def setUp(self):
        self.emu = HeadlessThumbyColor()
        self.emu.install(sys)
        for mod in ("main", "moto_engine", "levels", "renderer", "storage",
                    "audio_haptics"):
            sys.modules.pop(mod, None)

    # ------------------------------------------------------------------ files
    def test_manifest_icon_and_readme_layout(self):
        with open(os.path.join(GAME, "manifest.ini")) as f:
            text = f.read()
        self.assertIn("name = Micro Moto", text)
        icon = os.path.join(GAME, "icon.bmp")
        self.assertTrue(os.path.isfile(icon))
        with open(icon, "rb") as f:
            data = f.read()
        self.assertEqual(data[:2], b"BM")
        bf_size, _, _, off = struct.unpack_from("<IHHI", data, 2)
        self.assertEqual(bf_size, len(data))
        self.assertEqual(off, 66)
        bi_size, width, height, planes, bpp, comp = struct.unpack_from(
            "<IiiHHH", data, 14)
        self.assertEqual((bi_size, width, height, planes, bpp, comp),
                         (52, 38, 38, 1, 16, 3))
        # Game runtime lives in the MicroArcade/Micro-Moto folder.
        for fname in ("main.py", "moto_engine.py", "levels.py", "renderer.py",
                      "storage.py", "audio_haptics.py"):
            self.assertTrue(os.path.isfile(os.path.join(GAME, fname)), fname)
        with open(os.path.join(ROOT, "README.md")) as f:
            readme = f.read()
        self.assertIn("Moto X3M", readme)

    def test_sfx_assets_exist(self):
        sfx = os.path.join(GAME, "sfx")
        for name in ("menu_move", "menu_ok", "deny", "launch", "land",
                     "flip", "crash", "finish"):
            path = os.path.join(sfx, name + ".wav")
            self.assertTrue(os.path.isfile(path), path)
            with open(path, "rb") as f:
                self.assertEqual(f.read(4), b"RIFF")

    # ---------------------------------------------------------------- levels
    def test_catalog_has_twenty_deterministic_courses(self):
        from levels import get_level, LEVEL_COUNT, ground_at
        self.assertEqual(LEVEL_COUNT, 20)
        names = set()
        for i in range(LEVEL_COUNT):
            lvl = get_level(i)
            again = get_level(i)
            self.assertEqual(lvl["points"], again["points"])
            self.assertGreater(lvl["finish"], 500)
            self.assertGreater(len(lvl["points"]), 10)
            self.assertLess(lvl["finish"], lvl["width"])
            self.assertGreater(lvl["par"][1], lvl["par"][0])
            self.assertIsNotNone(ground_at(lvl, lvl["spawn_x"]))
            # Spawn strip is hazard-free.
            for h in lvl["hazards"]:
                self.assertGreater(h["x"], 40, lvl["name"])
                self.assertLess(h["x"], lvl["finish"], lvl["name"])
                if h["t"] in ("spike", "mine"):
                    self.assertIsNotNone(h.get("y"), "%s hazard y" % lvl["name"])
                else:
                    self.assertLess(h["y0"], h["y1"])
            names.add(lvl["name"])
        self.assertEqual(len(names), LEVEL_COUNT)

    # ----------------------------------------------------------------- menus
    def test_title_level_select_settings_and_pause(self):
        from moto_engine import MotoGame
        game = MotoGame()
        self.assertEqual(game.state, "title")
        game.step(1 / 60, {"down_nav": True})
        self.assertEqual(game.title_idx, 1)
        game.step(1 / 60, {"a_just": True})
        self.assertEqual(game.state, "settings")
        game.step(1 / 60, {"a_just": True})
        self.assertFalse(game.sound_on)
        game.step(1 / 60, {"b_just": True})
        self.assertEqual(game.state, "title")
        game.step(1 / 60, {"up_nav": True})
        game.step(1 / 60, {"a_just": True})
        self.assertEqual(game.state, "level_select")
        game.step(1 / 60, {"a_just": True})
        self.assertEqual(game.state, "playing")
        game.step(1 / 60, {"menu_just": True})
        self.assertEqual(game.state, "paused")
        game.step(1 / 60, {"menu_just": True})
        self.assertEqual(game.state, "playing")

    def test_locked_level_rejects_start(self):
        from moto_engine import MotoGame
        game = MotoGame()
        game.state = "level_select"
        game.level_idx = 5  # locked (unlocked == 0)
        game.step(1 / 60, {"a_just": True})
        self.assertEqual(game.state, "level_select")
        self.assertIn("deny", game.drain_events())

    def test_quit_flag_on_menu_from_title(self):
        from moto_engine import MotoGame
        game = MotoGame()
        game.step(1 / 60, {"menu_just": True})
        self.assertTrue(game.quit)

    # --------------------------------------------------------------- physics
    def test_accelerate_brake_and_lean(self):
        from moto_engine import MotoGame
        game = MotoGame()
        game.start_level(0)
        p = game.player
        self.assertTrue(p["grounded"])
        game.step(1 / 60, {"up": True})
        self.assertGreater(p["vx"], 0)
        vx = p["vx"]
        game.step(1 / 60, {"down": True})
        self.assertLess(p["vx"], vx)
        # Airborne lean rotates the bike.
        p["grounded"] = False
        p["y"] = 40.0
        p["av"] = 0.0
        a0 = p["angle"]
        game.step(1 / 60, {"right": True})
        self.assertGreater(p["angle"], a0)
        self.assertGreater(p["av"], 0.0)

    def test_ride_along_flat_ground_keeps_speed_bounded(self):
        from moto_engine import MotoGame
        from levels import ground_at
        game = MotoGame()
        game.start_level(0)
        for _ in range(240):
            game.step(1 / 60, {"up": True})
            if game.state != "playing":
                break
        p = game.player
        self.assertLessEqual(p["vx"], 150.0 + 1e-6)
        gh = ground_at(game.level, p["x"])
        if gh is not None and game.state == "playing":
            self.assertAlmostEqual(p["y"], gh - 7.0, delta=3.0)

    def test_pit_fall_crashes_and_auto_restarts(self):
        from moto_engine import MotoGame
        game = MotoGame()
        game.start_level(0)
        # First pit of level 1 sits at x in [525, 575).
        game.player["x"] = 540.0
        game.player["grounded"] = False
        game.player["vy"] = 0.0
        for _ in range(180):
            game.step(1 / 60, {})
            if game.state == "crashed":
                break
        self.assertEqual(game.state, "crashed")
        self.assertEqual(game.crash_reason, "fell")
        # Auto-restart after the crash delay resets the run.
        game.crash_t = 0.9
        game.step(1 / 60, {})
        self.assertEqual(game.state, "playing")
        self.assertEqual(game.elapsed, 0.0)
        self.assertLess(game.player["x"], 40.0)

    def test_bad_landing_crashes(self):
        from moto_engine import MotoGame
        game = MotoGame()
        game.start_level(0)
        p = game.player
        p["grounded"] = False
        p["y"] = 30.0
        p["vy"] = 120.0
        p["angle"] = 2.4  # nearly upside down
        for _ in range(60):
            game.step(1 / 60, {})
            if game.state != "playing":
                break
        self.assertEqual(game.state, "crashed")
        self.assertEqual(game.crash_reason, "wiped out")

    def test_lean_rotates_in_air_and_accumulates_air_rot(self):
        from moto_engine import MotoGame
        game = MotoGame()
        game.start_level(0)
        p = game.player
        p["grounded"] = False
        p["y"] = 30.0
        p["vy"] = 0.0
        p["angle"] = 0.0
        p["av"] = 0.0
        game.air_rot = 0.0
        for _ in range(20):
            game.step(1 / 60, {"right": True})
            if p["grounded"]:
                break
        self.assertFalse(p["grounded"])
        self.assertGreater(game.air_rot, 0.5)
        self.assertGreater(p["angle"], 0.5)

    def test_clean_landing_grants_no_crash_and_flip_bonus(self):
        from moto_engine import MotoGame
        game = MotoGame()
        game.start_level(0)
        p = game.player
        # Drop the last few pixels already mid-flip: three revolutions left.
        gh = 100.0
        p["grounded"] = False
        p["y"] = gh - 12.0
        p["vy"] = 100.0
        p["angle"] = 0.0
        p["av"] = 0.0
        game.air_rot = 3 * 2 * math.pi
        game.air_t = 0.6
        game.elapsed = 10.0
        for _ in range(60):
            game.step(1 / 60, {})
            if p["grounded"] or game.state != "playing":
                break
        self.assertEqual(game.state, "playing")
        self.assertTrue(p["grounded"])
        # 3 flips * 1.0s bonus.
        self.assertAlmostEqual(game.elapsed, 7.0, delta=0.2)
        self.assertIn("flip", game.drain_events())

    def test_hazard_contact_crashes(self):
        from moto_engine import MotoGame
        from levels import get_level
        game = MotoGame()
        game.start_level(1)  # MINEFIELD
        p = game.player
        mine = next(h for h in game.level["hazards"] if h["t"] == "mine")
        p["x"] = float(mine["x"])
        p["y"] = float(mine["y"]) - 4.0
        p["grounded"] = False
        p["vy"] = 40.0
        game.step(1 / 60, {})
        self.assertEqual(game.state, "crashed")

    def test_spike_contact_crashes_at_ground_level(self):
        from moto_engine import MotoGame
        game = MotoGame()
        game.start_level(0)
        p = game.player
        spike = next(h for h in game.level["hazards"] if h["t"] == "spike")
        p["x"] = float(spike["x"])
        p["y"] = float(spike["y"]) - 7.0
        game.step(1 / 60, {})
        self.assertEqual(game.state, "crashed")

    # -------------------------------------------------------------- progress
    def test_finish_records_best_stars_and_unlocks_next(self):
        from moto_engine import MotoGame
        game = MotoGame()
        game.start_level(0)
        game.elapsed = 20.0 - 1.0 / 60.0  # one tick lands exactly on 20.00s
        game.player["x"] = game.level["finish"] + 1.0
        game.step(1 / 60, {})
        self.assertEqual(game.state, "complete")
        self.assertEqual(game.final_stars, 3)
        self.assertEqual(game.stars[0], 3)
        self.assertEqual(game.best[0], 2000)
        self.assertEqual(game.unlocked, 1)
        events = game.drain_events()
        self.assertIn("finish", events)

    def test_worse_time_does_not_overwrite_best_or_stars(self):
        from moto_engine import MotoGame
        from storage import SaveStore
        store = SaveStore()
        store.set("best_00", 1500)
        store.set("stars_00", 2)
        game = MotoGame(store)
        game.start_level(0)
        game.elapsed = 40.0  # slower, 1 star
        game.player["x"] = game.level["finish"] + 1.0
        game.step(1 / 60, {})
        self.assertEqual(game.best[0], 1500)
        self.assertEqual(game.stars[0], 2)

    def test_progress_persists_across_reload(self):
        from moto_engine import MotoGame
        from storage import SaveStore
        store = SaveStore()
        game = MotoGame(store)
        game.start_level(0)
        game.elapsed = 25.0 - 1.0 / 60.0
        game.player["x"] = game.level["finish"] + 1.0
        game.step(1 / 60, {})
        self.assertEqual(game.state, "complete")
        store.save_all()

        reloaded = MotoGame(SaveStore())
        self.assertEqual(reloaded.unlocked, 1)
        self.assertEqual(reloaded.best[0], 2500)
        self.assertGreaterEqual(reloaded.stars[0], 1)

    def test_corrupted_save_values_are_clamped(self):
        from moto_engine import MotoGame
        from storage import SaveStore
        self.emu.saved["unlocked"] = 99
        self.emu.saved["sound_on"] = 5
        self.emu.saved["best_00"] = -3
        self.emu.saved["stars_00"] = 9
        game = MotoGame(SaveStore())
        from levels import LEVEL_COUNT
        self.assertEqual(game.unlocked, LEVEL_COUNT - 1)
        self.assertTrue(game.sound_on)
        self.assertEqual(game.best[0], 0)
        self.assertEqual(game.stars[0], 3)

    def test_next_from_complete_advances_level(self):
        from moto_engine import MotoGame
        game = MotoGame()
        game.start_level(0)
        game.player["x"] = game.level["finish"] + 1.0
        game.step(1 / 60, {})
        self.assertEqual(game.state, "complete")
        game.step(1 / 60, {"a_just": True})
        self.assertEqual(game.state, "playing")
        self.assertEqual(game.level_idx, 1)

    # -------------------------------------------------------------- renderer
    def test_renderer_300_frames_across_all_states(self):
        from moto_engine import MotoGame
        from renderer import Renderer
        game = MotoGame()
        renderer = Renderer()
        frames = 0

        def pump(n, inp=None):
            nonlocal frames
            for i in range(n):
                game.step(1 / 60, inp or {})
                renderer.render(game)
                frames += 1

        pump(20)                                  # title
        game.state = "settings"
        pump(10)
        game.state = "level_select"
        pump(10)
        game.start_level(0)
        pump(120, {"up": True, "right": True})    # riding
        game.state = "paused"
        pump(10)
        game.state = "crashed"
        game.crash_t = 0.0
        pump(10)
        game.state = "complete"
        game.final_stars = 2
        game.final_time = 31.5
        pump(10)
        self.assertEqual(frames, 190)
        self.assertGreater(self.emu.fb.draw_calls, 300)

    def test_renderer_survives_every_level_camera_sweep(self):
        from moto_engine import MotoGame
        from renderer import Renderer
        from levels import LEVEL_COUNT
        game = MotoGame()
        renderer = Renderer()
        for idx in range(LEVEL_COUNT):
            game.start_level(idx)
            p = game.player
            for frac in (0.0, 0.5, 0.95):
                p["x"] = game.level["finish"] * frac
                game.camera = max(0.0, min(game.level["width"] - 128.0,
                                           p["x"] - 44.0))
                p["y"] = 60.0
                p["angle"] = 0.7
                renderer.render(game)
        self.assertGreater(self.emu.fb.draw_calls, 300)


if __name__ == "__main__":
    unittest.main()

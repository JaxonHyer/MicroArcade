"""Headless Thumby Color tests for SpriteBound."""
import os
import struct
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME = os.path.join(ROOT, "game")
TOOLS = os.path.dirname(ROOT)
for path in (GAME, TOOLS):
    if path not in sys.path:
        sys.path.insert(0, path)

from tools.thumby_color import HeadlessThumbyColor


class TestSpriteBound(unittest.TestCase):
    def setUp(self):
        self.emu = HeadlessThumbyColor()
        self.emu.install(sys)
        for mod in ("main", "renderer", "platform_engine"):
            sys.modules.pop(mod, None)

    def test_manifest_and_icon(self):
        manifest = os.path.join(GAME, "manifest.ini")
        with open(manifest, "r") as f:
            text = f.read()
        self.assertIn("name = SpriteBound", text)
        self.assertIn("main = main.py", text)

        icon = os.path.join(GAME, "icon.bmp")
        self.assertTrue(os.path.isfile(icon))
        with open(icon, "rb") as f:
            data = f.read()
        self.assertEqual(data[:2], b"BM")
        bf_size, _, _, off = struct.unpack_from("<IHHI", data, 2)
        self.assertEqual(bf_size, len(data))
        self.assertEqual(off, 66)
        bi_size, width, height, planes, bpp, comp, image_size = struct.unpack_from("<IiiHHII", data, 14)
        self.assertEqual((bi_size, width, height, planes, bpp, comp), (52, 38, 38, 1, 16, 3))
        self.assertEqual(image_size, 38*38*2)

    def test_title_starts_game_on_a(self):
        from platform_engine import SpriteBoundGame
        game = SpriteBoundGame()
        self.assertEqual(game.state, "title")
        game.step(1/60, {"a_just": True})
        self.assertEqual(game.state, "playing")
        self.assertEqual(game.level, 0)

    def test_movement_jump_and_camera(self):
        from platform_engine import SpriteBoundGame
        game = SpriteBoundGame(); game.start()
        p = game.player
        # Stand on the first platform (top y=96) and settle onto it first.
        p["x"] = 20.0
        p["y"] = 84.0
        p["vy"] = 0.0
        game.step(1/60, {})
        self.assertTrue(p["ground"])
        self.assertGreater(game.coyote, 0.0)

        # Now jump while grounded, moving right.
        game.step(1/60, {"right": True, "a_just": True})
        self.assertGreater(p["vx"], 0)
        self.assertLess(p["vy"], 0)
        self.assertEqual(game.coyote, 0.0)

        p["y"] = -20
        game.step(1/60, {"right": True})
        self.assertLess(game.camera, 0)

    def test_no_midair_rejump(self):
        # A jump consumes coyote time; pressing A again while airborne must not hop.
        from platform_engine import SpriteBoundGame
        game = SpriteBoundGame(); game.start()
        p = game.player
        p["x"] = 20.0
        p["y"] = 84.0
        p["vy"] = 0.0
        game.step(1/60, {})  # land -> coyote granted
        game.step(1/60, {"a_just": True})  # first jump, consumes coyote
        self.assertLess(p["vy"], 0)
        vy_after_jump = p["vy"]
        game.step(1/60, {"a_just": True})  # still airborne, no coyote left
        self.assertGreater(p["vy"], vy_after_jump)  # gravity, not a reset to JUMP_VY

    def test_all_three_levels_and_victory(self):
        from platform_engine import SpriteBoundGame
        game = SpriteBoundGame(); game.start()
        for level in range(3):
            self.assertEqual(game.level, level)
            goal = next(p for p in game.platforms if p["kind"] == "goal")
            p = game.player
            p["x"] = goal["x"]
            p["y"] = goal["y"] - p["h"]
            p["vy"] = 0
            game.complete_timer = 0.34
            game.step(1/60, {})
        self.assertEqual(game.level, 2)

    def test_spring_and_disappearing_platforms_exist(self):
        from platform_engine import make_platforms
        for level in range(3):
            platforms = make_platforms(level)
            kinds = {p["kind"] for p in platforms}
            self.assertIn("goal", kinds)
            self.assertIn("spring", kinds)
            self.assertIn("vanish", kinds)

    def test_pause_resume_and_retry(self):
        from platform_engine import SpriteBoundGame
        game = SpriteBoundGame(); game.start()
        game.step(1/60, {"menu_just": True})
        self.assertEqual(game.state, "paused")
        game.step(1/60, {"menu_just": True})
        self.assertEqual(game.state, "playing")
        game.step(1/60, {"menu_just": True})  # pause again
        game.step(1/60, {"a_just": True})      # A retries
        self.assertEqual(game.state, "playing")

    def test_fall_resets_level_and_counts(self):
        from platform_engine import SpriteBoundGame
        game = SpriteBoundGame(); game.start()
        game.level = 1
        game.reset_level()
        game.player["y"] = 200.0
        game.step(1/60, {})
        self.assertGreaterEqual(game.falls, 1)
        self.assertEqual(game.level, 1)
        self.assertEqual(game.camera, 0.0)

    def test_vanish_platform_disappears_when_stood_on(self):
        from platform_engine import SpriteBoundGame
        game = SpriteBoundGame(); game.start()
        vanish = next(p for p in game.platforms if p["kind"] == "vanish")
        p = game.player
        p["x"] = float(vanish["x"])
        p["y"] = float(vanish["y"]) - p["h"]
        p["vy"] = 0.0
        for _ in range(40):  # > 0.55s at 60fps
            game.step(1/60, {})
        self.assertTrue(vanish["gone"])

    def test_spring_launches_and_is_single_use(self):
        from platform_engine import SpriteBoundGame
        game = SpriteBoundGame(); game.start()
        spring = next(p for p in game.platforms if p["kind"] == "spring")
        p = game.player
        p["x"] = float(spring["x"])
        p["y"] = float(spring["y"]) - p["h"]
        p["vy"] = 0.0
        game.step(1/60, {})
        self.assertTrue(spring["used"])
        self.assertLess(p["vy"], 0)

    def test_renderer_three_hundred_frames(self):
        from platform_engine import SpriteBoundGame
        from renderer import Renderer
        game = SpriteBoundGame(); renderer = Renderer(); game.start()
        for i in range(300):
            inp = {"right": i < 100, "left": 150 < i < 210,
                   "a_just": i in (20, 70, 120, 170, 220)}
            game.step(1/60, inp)
            renderer.render(game)
        self.assertGreater(self.emu.fb.draw_calls, 300)


if __name__ == "__main__":
    unittest.main()

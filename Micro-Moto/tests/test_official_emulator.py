"""Integration tests using the Headless Official Thumby Color IDE Emulator.

Executes unmodified /Games/Micro-Moto/main.py and live race scenarios inside the
compiled WebAssembly MicroPython + C Tiny Game Engine runtime from TinyCircuits'
official Thumby Color IDE (TinyCircuits-MicroPython-Editor +
TinyCircuits-Tiny-Game-Engine).
"""

import os
import sys
import tempfile
import unittest

MICROMOTO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO_ROOT = os.path.dirname(MICROMOTO_ROOT)
EMULATOR_DIR = os.path.join(REPO_ROOT, "Dig-Dug", "emulator")
if EMULATOR_DIR not in sys.path:
    sys.path.insert(0, EMULATOR_DIR)

from emulator_client import run_emulator
from setup_emulator import ensure_official_emulator


class TestOfficialHeadlessThumbyColorEmulator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ensure_official_emulator()

    def test_full_execfile_lifecycle_title_race_pause_quit_and_clean_exit(self):
        """Boot /Games/Micro-Moto/main.py via official simulator-worker flow."""
        with tempfile.TemporaryDirectory(prefix="micromoto_emu_") as shot_dir:
            # Timeline:
            # - Frame 12:  animated title screen
            # - Frames 16..18:  A -> level select
            # - Frame 20:  level select grid
            # - Frames 24..26:  A -> start DUSTY TRAIL
            # - Frames 32..90:  hold UP (throttle) racing right
            # - Frame 60:  live race with pixel terrain + bike
            # - Frames 98..100: MENU -> pause overlay
            # - Frame 110: pause overlay captured
            # - Frames 118..119, 124..125: DOWN DOWN -> QUIT
            # - Frames 130..132: A -> back to level select
            # - Frames 138..140: B -> title
            # - Frames 151..153: MENU -> clean exit to Thumby Color OS
            #   (the first frame where MENU is read quits run() after that
            #   frame's display update, so startFrame 151 => 152 frames)
            inputs = [
                {"startFrame": 16, "endFrame": 18, "buttons": ["A"]},
                {"startFrame": 24, "endFrame": 26, "buttons": ["A"]},
                {"startFrame": 32, "endFrame": 90, "buttons": ["UP"]},
                {"startFrame": 98, "endFrame": 100, "buttons": ["MENU"]},
                {"startFrame": 118, "endFrame": 119, "buttons": ["DOWN"]},
                {"startFrame": 124, "endFrame": 125, "buttons": ["DOWN"]},
                {"startFrame": 130, "endFrame": 132, "buttons": ["A"]},
                {"startFrame": 138, "endFrame": 140, "buttons": ["B"]},
                {"startFrame": 151, "endFrame": 153, "buttons": ["MENU"]},
            ]
            capture = [12, 20, 60, 110]
            report = run_emulator(
                max_frames=180,
                inputs=inputs,
                capture_frames=capture,
                screenshot_dir=shot_dir,
                uncap_fps=True,
                png_scale=2,
                game_dir=os.path.join(MICROMOTO_ROOT, "Micro-Moto"),
                game_name="Micro-Moto",
            )

            self.assertTrue(report["ok"], f"Emulator failed: {report}")
            self.assertIsNone(report["pythonError"])
            self.assertEqual(report["stderr"], [])
            # MENU on the title screen exits run() before maxFrames!
            self.assertFalse(
                report["stoppedByMaxFrames"],
                "Game should have exited run() cleanly via MENU before maxFrames=180!",
            )
            self.assertGreaterEqual(report["framesRendered"], 152)

            frames = report["capturedFrames"]
            for cf in capture:
                key = str(cf)
                self.assertIn(key, frames)
                self.assertTrue(os.path.isfile(frames[key]["pngPath"]))
                self.assertGreater(
                    frames[key]["nonBlackPixels"], 8000,
                    f"Frame {cf} looks blank — world/menu failed to draw",
                )

            # Title (12) vs level select (20) vs racing (60) vs pause (110):
            # every state renders differently.
            self.assertNotEqual(frames["12"]["hash"], frames["20"]["hash"])
            self.assertNotEqual(frames["20"]["hash"], frames["60"]["hash"])
            self.assertNotEqual(frames["60"]["hash"], frames["110"]["hash"])

            # Racing frame must evolve over time (bike/terrain/camera move).
            report2 = run_emulator(
                max_frames=70,
                inputs=[
                    {"startFrame": 16, "endFrame": 18, "buttons": ["A"]},
                    {"startFrame": 24, "endFrame": 26, "buttons": ["A"]},
                    {"startFrame": 32, "endFrame": 66, "buttons": ["UP"]},
                ],
                capture_frames=[35, 65],
                uncap_fps=True,
                game_dir=os.path.join(MICROMOTO_ROOT, "Micro-Moto"),
                game_name="Micro-Moto",
            )
            self.assertTrue(report2["ok"], f"Second run failed: {report2}")
            self.assertNotEqual(
                report2["capturedFrames"]["35"]["hash"],
                report2["capturedFrames"]["65"]["hash"],
                "Race frames 35 vs 65 identical — camera/bike animation frozen",
            )

            # C engine_save persisted micromoto.save inside the simulator FS.
            self.assertIn("/Saves/Games/Micro-Moto/micromoto.save",
                          report["savedFiles"])
            self.assertGreater(
                report["savedFiles"]["/Saves/Games/Micro-Moto/micromoto.save"]["size"], 4)

    def test_race_physics_crash_finish_and_save_roundtrip_in_wasm(self):
        """Drive MotoGame directly inside official WASM MicroPython."""
        script = """
import engine_main, sys, os, engine, engine_save
engine_save._init_saves_dir("/Saves/Games/Micro-Moto")
sys.path.append("/Games/Micro-Moto")
os.chdir("/Games/Micro-Moto")

from storage import SaveStore
from moto_engine import MotoGame
from renderer import Renderer
from levels import LEVEL_COUNT, ground_at

engine.disable_fps_limit()
store = SaveStore()
game = MotoGame(store)
renderer = Renderer()

# 1) Title -> level select -> race start
assert game.state == "title"
game.step(1.0 / 60.0, {"a_just": True})
assert game.state == "level_select", game.state
game.step(1.0 / 60.0, {"a_just": True})
assert game.state == "playing", game.state

# 2) Throttle accelerates along flat ground; renderer draws every frame.
#    (The bike crests the first kicker around frame 83, so the grounded
#    check runs at frame 50 while still on the flat start straight.)
for _i in range(90):
    game.step(1.0 / 60.0, {"up": True, "a": True})
    if _i == 49:
        assert game.player["grounded"], "Bike should be planted on flat start straight"
    if engine.tick():
        renderer.render(game)
p = game.player
assert p["vx"] > 60.0, "Bike failed to accelerate in WASM engine"

# 3) Airborne lean rotates the bike
p["grounded"] = False
p["y"] = 40.0
p["av"] = 0.0
a0 = p["angle"]
game.step(1.0 / 60.0, {"right": True})
assert p["angle"] > a0, "Lean right failed to rotate bike"

# 4) Pit fall triggers a crash (L1 pit at x in [525, 575))
game.start_level(0)
p = game.player
p["x"] = 545.0
p["grounded"] = False
p["vy"] = 0.0
for _ in range(180):
    game.step(1.0 / 60.0, {})
    if game.state == "crashed":
        break
assert game.state == "crashed", "Falling in the pit should crash"
assert game.crash_reason == "fell"
if engine.tick():
    renderer.render(game)

# 5) Auto-restart resets the run
game.crash_t = 0.9
game.step(1.0 / 60.0, {})
assert game.state == "playing"
assert game.elapsed == 0.0
assert game.player["x"] < 40.0

# 6) Finish records 3 stars, best time, unlocks next level
game.elapsed = 20.0 - 1.0 / 60.0
game.player["x"] = game.level["finish"] + 1.0
game.step(1.0 / 60.0, {})
assert game.state == "complete", game.state
assert game.final_stars == 3, game.final_stars
assert game.stars[0] == 3
assert game.best[0] == 2000, game.best[0]
assert game.unlocked == 1
if engine.tick():
    renderer.render(game)

# 7) Save round-trip through the C engine_save implementation
store.save_all()
store2 = SaveStore()
assert store2.get("unlocked") == 1, "unlock failed round-trip"
assert store2.get("best_00") == 2000, "best time failed round-trip"
assert store2.get("stars_00") == 3, "stars failed round-trip"

# 8) Flip bonus: three revolutions on landing take 3.0s off the clock
game.start_level(0)
p = game.player
gh = ground_at(game.level, p["x"])
p["grounded"] = False
p["y"] = gh - 12.0
p["vy"] = 100.0
p["angle"] = 0.0
p["av"] = 0.0
game.air_rot = 3 * 6.283185307179586
game.air_t = 0.6
game.elapsed = 10.0
for _ in range(60):
    game.step(1.0 / 60.0, {})
    if p["grounded"] or game.state != "playing":
        break
assert p["grounded"], "flip landing failed"
assert abs(game.elapsed - 7.0) < 0.3, game.elapsed
print("WASM_MICRO_MOTO_VERIFIED=1")
"""
        report = run_emulator(
            max_frames=500,
            python_script=script,
            uncap_fps=True,
            game_dir=os.path.join(MICROMOTO_ROOT, "Micro-Moto"),
            game_name="Micro-Moto",
        )
        self.assertTrue(report["ok"], f"WASM race script failed: {report}")
        joined_out = "\n".join(report["stdout"])
        self.assertIn("WASM_MICRO_MOTO_VERIFIED=1", joined_out)


if __name__ == "__main__":
    unittest.main()

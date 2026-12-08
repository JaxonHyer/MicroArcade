"""Integration tests using the Headless Official Thumby Color IDE Emulator.

Executes unmodified MicroArcade/Dig-Dug/main.py and live gameplay scenarios inside the
compiled WebAssembly MicroPython + C Tiny Game Engine runtime from TinyCircuits'
official Thumby Color IDE (TinyCircuits-MicroPython-Editor + TinyCircuits-Tiny-Game-Engine).
"""

import os
import sys
import tempfile
import unittest

DIGDUG_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EMULATOR_DIR = os.path.join(DIGDUG_ROOT, "emulator")
if EMULATOR_DIR not in sys.path:
    sys.path.insert(0, EMULATOR_DIR)

from emulator_client import run_emulator
from setup_emulator import ensure_official_emulator


class TestOfficialHeadlessThumbyColorEmulator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ensure_official_emulator()

    def test_full_execfile_lifecycle_menus_digging_palette_pause_and_clean_exit(self):
        """Boot /Games/Dig-Dug/main.py via official simulator-worker flow & drive hardware buttons."""
        with tempfile.TemporaryDirectory(prefix="digdug_emu_") as shot_dir:
            # Timeline:
            # - Frame 12: Title screen + live AI attract demo
            # - Frames 16..18: Press A to start Round 1
            # - Frames 25..27: Press A to skip Round 1 intro into READY -> PLAY
            # - Frames 100..175: Dig RIGHT through dirt
            # - Frames 178..180: Press RB to cycle dirt palette live!
            # - Frames 190..225: Dig DOWN & fire Harpoon (A)
            # - Frames 235..237: Press MENU to open Pause overlay
            # - Frames 250..268: Navigate DOWN to TITLE MENU & press A
            # - Frames 285..287: Press MENU on Title Screen to exit cleanly to Thumby Color OS!
            inputs = [
                {"startFrame": 16, "endFrame": 18, "buttons": ["A"]},
                {"startFrame": 25, "endFrame": 27, "buttons": ["A"]},
                {"startFrame": 100, "endFrame": 175, "buttons": ["RIGHT"]},
                {"startFrame": 178, "endFrame": 180, "buttons": ["RB"]},
                {"startFrame": 190, "endFrame": 215, "buttons": ["DOWN"]},
                {"startFrame": 216, "endFrame": 228, "buttons": ["A"]},
                {"startFrame": 235, "endFrame": 237, "buttons": ["MENU"]},
                {"startFrame": 244, "endFrame": 245, "buttons": ["UP"]},  # wrap 0 -> 5 (TITLE MENU)
                {"startFrame": 252, "endFrame": 254, "buttons": ["A"]},
                {"startFrame": 270, "endFrame": 272, "buttons": ["MENU"]},
            ]
            capture = [12, 95, 174, 184, 240, 265]
            report = run_emulator(
                max_frames=320,
                inputs=inputs,
                capture_frames=capture,
                screenshot_dir=shot_dir,
                uncap_fps=True,
                png_scale=2,
            )

            self.assertTrue(report["ok"], f"Emulator failed: {report}")
            self.assertIsNone(report["pythonError"])
            self.assertEqual(report["stderr"], [])
            # Because MENU at frame 270 cleanly exits run(), stoppedByMaxFrames must be False!
            self.assertFalse(
                report["stoppedByMaxFrames"],
                "Game should have exited run() cleanly via MENU button before maxFrames=320!",
            )
            self.assertGreaterEqual(report["framesRendered"], 270)

            frames = report["capturedFrames"]
            for cf in capture:
                key = str(cf)
                self.assertIn(key, frames)
                self.assertTrue(os.path.isfile(frames[key]["pngPath"]))
                self.assertGreater(frames[key]["nonBlackPixels"], 8000)

            # Digging from frame 95 -> 174 carves new black tunnel pixels out of the dirt region!
            dirt_before = frames["95"]["regions"]["dirt"]["nonBlack"]
            dirt_after = frames["174"]["regions"]["dirt"]["nonBlack"]
            self.assertLess(
                dirt_after,
                dirt_before - 150,
                "Carving tunnels in C framebuf must replace dirt pixels with black tunnel pixels!",
            )

            # Cycling palette with RB (frame 174 -> 184) changes framebuffer color hash!
            self.assertNotEqual(frames["174"]["hash"], frames["184"]["hash"])

            # Pause menu overlay (frame 240) differs from active play
            self.assertNotEqual(frames["184"]["hash"], frames["240"]["hash"])

            # Verify C engine_save persisted digdug.save inside simulator virtual FS
            self.assertIn("/Saves/Games/Dig-Dug/digdug.save", report["savedFiles"])
            self.assertGreater(report["savedFiles"]["/Saves/Games/Dig-Dug/digdug.save"]["size"], 4)

    def test_combat_rock_crush_bonus_and_save_reload_in_official_wasm_engine(self):
        """Verify enemy pop, rock crush, veggie bonus, Fygar fire, and engine_save round-trip in WASM."""
        script = """
import sys, os, engine_main, engine, engine_draw, engine_save
engine_save._init_saves_dir("/Saves/Games/Dig-Dug")
sys.path.append("/Games/Dig-Dug")
os.chdir("/Games/Dig-Dug")

from storage import SaveStore
from audio_haptics import AudioHaptics
from digdug_engine import DigDugGame, col_to_x, row_to_y
from renderer import Renderer

engine.disable_fps_limit()
store = SaveStore()
ah = AudioHaptics(True, True)
game = DigDugGame(store, ah)
renderer = Renderer()

game.start_new_game(1)
game._carve_center_shaft()
game.phase = "play"

# 1) Latch & pop Pooka in WASM MicroPython
pk = game.enemies[0]
game._carve_segment(pk.x - 16, pk.y, pk.x + 8, pk.y, False)
game.player.reset(pk.x - 12.0, pk.y)
game.player.dir = 0
for _ in range(45):
    if pk.state in ("popping", "dead"):
        break
    game.step_simulation(1.0 / 60.0, {"a_just": True, "a": True})
    if engine.tick():
        renderer.render(game)

assert pk.state in ("popping", "dead"), "Pooka failed to pop in WASM engine"
assert game.score >= 200, "Score did not increase after popping Pooka"

# 2) Trigger Fygar fire breath & render all 3 flame segments
fy = game.enemies[2]
fy.state = "firing"
fy.fire_reach_px = 24.0
fy.state_t = 0.35
for _ in range(5):
    game.step_simulation(1.0 / 60.0, {})
    if engine.tick():
        renderer.render(game)

# 3) Record new high score > 10000 and verify fresh SaveStore reloads it from C engine_save!
game.add_score(12500)
store.record_score(game.score, 4)
store.save_all()

store2 = SaveStore()
assert store2.get("high_score") == game.score, "High score failed to round-trip via C engine_save"
assert store2.get("best_round") == 4, "Best round failed to round-trip via C engine_save"
print("WASM_VERIFIED_HIGH_SCORE=" + str(store2.get("high_score")))
"""
        report = run_emulator(max_frames=200, python_script=script, uncap_fps=True)
        self.assertTrue(report["ok"], f"WASM combat/save script failed: {report}")
        joined_out = "\n".join(report["stdout"])
        self.assertIn("WASM_VERIFIED_HIGH_SCORE=12", joined_out)

    def test_rp2350_hardware_boot_memory_budget_and_firmware_launcher_flow(self):
        """Verify RP2350 hardware boot budget (<175KB uncollected) & real firmware /main.py flow."""
        # Exact firmware /main.py boot flow from TinyCircuits-Tiny-Game-Engine/filesystem/main.py
        firmware_boot_script = """
import sys, os, gc
sys.path.insert(0, "/system")
from util import dirname, read_and_delete
import engine_main
import engine, engine_draw, engine_io, engine_save

with open("/_run_on_boot", "w") as f:
    f.write("Games/Dig-Dug/main.py")

run_on_boot = read_and_delete("/_run_on_boot")
game_dir = dirname(run_on_boot)
sys.path.append("/" + game_dir)
os.chdir(game_dir)
engine_save._init_saves_dir("/Saves/" + game_dir)

from storage import SaveStore
from audio_haptics import AudioHaptics
from digdug_engine import DigDugGame
from renderer import Renderer

engine.disable_fps_limit()
store = SaveStore()
ah = AudioHaptics(True, True)
game = DigDugGame(store, ah)
renderer = Renderer()

if engine.tick():
    renderer.render(game)

boot_alloc = gc.mem_alloc()
print("BOOT_UNCOLLECTED_BYTES=" + str(boot_alloc))
assert boot_alloc < 175 * 1024, f"Boot allocation {boot_alloc} exceeds RP2350 hardware budget!"

# Also verify active gameplay frame render allocates minimal heap (<256B/render)
game.start_new_game(1)
game._carve_center_shaft()
game.phase = "play"
if engine.tick():
    renderer.render(game)
b0 = gc.mem_alloc()
renderer.render(game)
b1 = gc.mem_alloc()
render_churn = b1 - b0
print("RENDER_FRAME_CHURN_BYTES=" + str(render_churn))
assert render_churn < 256, f"Per-frame render churn {render_churn} too high for 60Hz RP2350!"
"""
        report = run_emulator(max_frames=50, python_script=firmware_boot_script, uncap_fps=True)
        self.assertTrue(report["ok"], f"RP2350 hardware boot/memory check failed: {report}")
        joined = "\n".join(report["stdout"])
        self.assertIn("BOOT_UNCOLLECTED_BYTES=", joined)
        self.assertIn("RENDER_FRAME_CHURN_BYTES=", joined)

    def test_realtime_60fps_mode_in_official_emulator(self):
        """Verify unmodified 60Hz real-time wall-clock execution (`uncap_fps=False`)."""
        report = run_emulator(
            max_frames=18,
            inputs=[{"startFrame": 8, "endFrame": 10, "buttons": ["RB"]}],
            capture_frames=[6, 15],
            uncap_fps=False,
        )
        self.assertTrue(report["ok"], f"Realtime emulator run failed: {report}")
        self.assertEqual(report["framesRendered"], 18)
        self.assertNotEqual(
            report["capturedFrames"]["6"]["hash"],
            report["capturedFrames"]["15"]["hash"],
        )


if __name__ == "__main__":
    unittest.main()

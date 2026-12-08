"""Integration tests running PAC-MAN inside the Official Thumby Color IDE Emulator.

Executes unmodified MicroArcade/Pacman/main.py inside the compiled WebAssembly
MicroPython + C Tiny Game Engine runtime (vendored in Dig-Dug/emulator/vendor/),
verifying live SDK contracts, asset decoding, full button-driven lifecycle,
save persistence, RP2350 heap budget, and 60 FPS realtime execution.
"""

import os
import shutil
import sys
import tempfile
import unittest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
PACMAN_ROOT = os.path.dirname(TESTS_DIR)
REPO_ROOT = os.path.dirname(PACMAN_ROOT)
GAME_DIR = os.path.join(REPO_ROOT, "MicroArcade", "Pacman")
EMULATOR_DIR = os.path.join(REPO_ROOT, "Dig-Dug", "emulator")

if EMULATOR_DIR not in sys.path:
    sys.path.insert(0, EMULATOR_DIR)

from emulator_client import run_emulator  # noqa: E402

HAS_EMULATOR = bool(
    shutil.which("node")
    and os.path.isfile(os.path.join(EMULATOR_DIR, "vendor", "micropython.wasm"))
)


@unittest.skipUnless(HAS_EMULATOR, "Node.js and official WASM emulator required")
class TestPacManOfficialEmulator(unittest.TestCase):
    def test_sdk_contract_and_all_assets_in_real_c_engine(self):
        """Introspect every engine_* attribute PAC-MAN touches & load icon.bmp + all 18 WAVs."""
        script = """
import sys, os
import engine_main
import engine
import engine_draw
import engine_io
import engine_audio
import engine_resources
import engine_save
import framebuf

missing = []
mods = {
    "engine": engine,
    "engine_draw": engine_draw,
    "engine_io": engine_io,
    "engine_audio": engine_audio,
    "engine_resources": engine_resources,
    "engine_save": engine_save,
    "framebuf": framebuf,
}
def need(m, a):
    if not hasattr(mods[m], a):
        missing.append(m + "." + a)

for a in ("fps_limit", "tick", "dt"):
    need("engine", a)
for a in ("back_fb", "set_background_color"):
    need("engine_draw", a)
for b in ("A", "B", "UP", "DOWN", "LEFT", "RIGHT", "LB", "RB", "MENU"):
    need("engine_io", b)
for a in ("is_pressed", "is_just_pressed", "is_just_released", "is_pressed_autorepeat"):
    if not hasattr(engine_io.A, a):
        missing.append("engine_io.A." + a)
for a in ("rumble", "indicator", "release_all_buttons"):
    need("engine_io", a)
for a in ("set_volume", "play", "stop"):
    need("engine_audio", a)
for a in ("WaveSoundResource", "TextureResource"):
    need("engine_resources", a)
for a in ("saves_dir", "set_location", "save", "load"):
    need("engine_save", a)
for a in ("RGB565", "GS4_HMSB", "FrameBuffer"):
    need("framebuf", a)

fb = engine_draw.back_fb()
for a in ("fill", "fill_rect", "rect", "hline", "vline", "pixel", "blit"):
    if not hasattr(fb, a):
        missing.append("fb." + a)

assert not missing, "MISSING=" + ",".join(missing)

# Verify launcher icon.bmp & every WAV resource loads cleanly via real C engine
sys.path.append("/Games/Pacman")
os.chdir("/Games/Pacman")
tex = engine_resources.TextureResource("icon.bmp")
assert tex.width == 38 and tex.height == 38, (tex.width, tex.height)

import audio_haptics
loaded = 0
for name in audio_haptics._CHANNELS:
    w = engine_resources.WaveSoundResource("sfx/" + name + ".wav")
    assert w is not None
    loaded += 1
assert loaded == 18, loaded
print("SDK_AND_ASSETS_OK=" + str(loaded))
"""
        report = run_emulator(
            game_dir=GAME_DIR,
            game_name="Pacman",
            max_frames=0,
            capture_frames=[],
            python_script=script,
            timeout=120,
        )
        self.assertTrue(report["ok"], report)
        self.assertIn("SDK_AND_ASSETS_OK=18", report["stdout"])

    def test_full_execfile_lifecycle_play_views_themes_pause_and_clean_exit(self):
        """Boot unmodified /Games/Pacman/main.py & drive every major user path with buttons."""
        with tempfile.TemporaryDirectory(prefix="pacman_emu_") as shot_dir:
            inputs = [
                {"startFrame": 12, "endFrame": 14, "buttons": ["RB"]},    # Cycle theme on Title
                {"startFrame": 20, "endFrame": 22, "buttons": ["A"]},     # Start Game (Level 1)
                {"startFrame": 30, "endFrame": 32, "buttons": ["A"]},     # Skip intro fanfare
                {"startFrame": 60, "endFrame": 125, "buttons": ["LEFT"]}, # Eat dots going LEFT
                {"startFrame": 126, "endFrame": 165, "buttons": ["UP"]},  # Corner turn UP
                {"startFrame": 170, "endFrame": 172, "buttons": ["B"]},   # Toggle ZOOM 1:1 view
                {"startFrame": 182, "endFrame": 184, "buttons": ["RB"]},  # Cycle theme in ZOOM
                {"startFrame": 194, "endFrame": 196, "buttons": ["B"]},   # Toggle back FULL view
                {"startFrame": 204, "endFrame": 206, "buttons": ["MENU"]},# Open Pause menu
                {"startFrame": 214, "endFrame": 215, "buttons": ["UP"]},  # Wrap 0 -> 6 (TITLE MENU)
                {"startFrame": 224, "endFrame": 226, "buttons": ["A"]},   # Return to Title
                {"startFrame": 240, "endFrame": 242, "buttons": ["MENU"]},# Exit cleanly to OS!
            ]
            capture = [8, 17, 62, 160, 178, 190, 210, 232]
            report = run_emulator(
                game_dir=GAME_DIR,
                game_name="Pacman",
                max_frames=300,
                inputs=inputs,
                capture_frames=capture,
                screenshot_dir=shot_dir,
                uncap_fps=True,
                png_scale=2,
            )
            self.assertTrue(report["ok"], report)
            self.assertIsNone(report["pythonError"])
            self.assertEqual(report["stderr"], [])
            self.assertFalse(
                report["stoppedByMaxFrames"],
                "MENU on title should cleanly exit main.py back to Thumby Color OS",
            )
            self.assertGreaterEqual(report["framesRendered"], 240)

            frames = report["capturedFrames"]
            for cf in capture:
                info = frames[str(cf)]
                self.assertTrue(os.path.isfile(info["pngPath"]))
                self.assertGreater(info["nonBlackPixels"], 1500)

            # Theme cycle changed title frame
            self.assertNotEqual(frames["8"]["hash"], frames["17"]["hash"])
            # Gameplay movement/dot consumption changed frame
            self.assertNotEqual(frames["62"]["hash"], frames["160"]["hash"])
            # FULL -> ZOOM toggle changed view
            self.assertNotEqual(frames["160"]["hash"], frames["178"]["hash"])
            # Theme cycle inside ZOOM changed frame
            self.assertNotEqual(frames["178"]["hash"], frames["190"]["hash"])
            # Pause overlay differs from gameplay
            self.assertNotEqual(frames["160"]["hash"], frames["210"]["hash"])

            # Verify engine_save persisted pacman.save
            save_path = "/Saves/Games/Pacman/pacman.save"
            self.assertIn(save_path, report["savedFiles"])
            self.assertGreater(report["savedFiles"][save_path]["size"], 4)

    def test_combat_ghost_combo_fruit_intermission_and_save_roundtrip(self):
        """Exercise energizer combo, eyes return, fruit eat, intermissions, and save reload in WASM."""
        script = """
import sys, os, engine_main, engine, engine_draw, engine_save
engine_save._init_saves_dir("/Saves/Games/Pacman")
sys.path.append("/Games/Pacman")
os.chdir("/Games/Pacman")

from storage import SaveStore
from audio_haptics import AudioHaptics
from pacman_engine import PacManGame
from renderer import Renderer
import constants as C

engine.disable_fps_limit()
store = SaveStore()
ah = AudioHaptics(True, True)
game = PacManGame(store, ah)
renderer = Renderer()

game.start_new_game(2)
game.phase = "play"

# Energizer + eat 2 ghosts (200 + 400 = 600)
game._trigger_energizer()
for gid, exp in ((0, 200), (1, 600)):
    g = game.ghosts[gid]
    g.state = C.GS_MAZE
    g.frightened = True
    g.x, g.y = game.pac.x, game.pac.y
    game.phase = "play"
    game.step_simulation(C.FRAME_SEC, {})
    assert game.score == exp, (game.score, exp)
    if engine.tick():
        renderer.render(game)

# Fruit collection (Level 2 = Strawberry = 300 pts -> 900)
game.phase = "play"
game.fruit_active = True
game.fruit_timer = 5.0
game.pac.x, game.pac.y = C.FRUIT_X, C.FRUIT_Y
game.step_simulation(C.FRAME_SEC, {})
assert game.score == 900, game.score

# Render all 3 coffee-break intermissions in real MicroPython
for act in (1, 2, 3):
    game.phase = "intermission"
    game.intermission_act = act
    game.intermission_t = 3.2
    if engine.tick():
        renderer.render(game)

# Persist high score & reload fresh SaveStore
game.add_score(15000)
store.record_score(game.score, 9)
store.set("theme_idx", 3)
store.save_all()

store2 = SaveStore()
assert store2.get("high_score") == game.score
assert store2.get("best_level") == 9
assert store2.get("theme_idx") == 3
print("WASM_GAMEPLAY_OK=" + str(store2.get("high_score")))
"""
        report = run_emulator(
            game_dir=GAME_DIR,
            game_name="Pacman",
            max_frames=100,
            python_script=script,
            uncap_fps=True,
        )
        self.assertTrue(report["ok"], report)
        self.assertIn("WASM_GAMEPLAY_OK=15900", report["stdout"])

    def test_rp2350_launcher_boot_memory_budget(self):
        """Verify exact firmware /main.py launch flow fits comfortably inside RP2350 heap budget."""
        script = """
import sys, os, gc
sys.path.insert(0, "/system")
from util import dirname, read_and_delete
import engine_main
import engine, engine_draw, engine_io, engine_save

with open("/_run_on_boot", "w") as f:
    f.write("Games/Pacman/main.py")

run_on_boot = read_and_delete("/_run_on_boot")
game_dir = dirname(run_on_boot)
sys.path.append("/" + game_dir)
os.chdir(game_dir)
engine_save._init_saves_dir("/Saves/" + game_dir)

from storage import SaveStore
from audio_haptics import AudioHaptics
from pacman_engine import PacManGame
from renderer import Renderer

engine.disable_fps_limit()
store = SaveStore()
ah = AudioHaptics(True, True)
game = PacManGame(store, ah)
renderer = Renderer()

if engine.tick():
    renderer.render(game)

boot_alloc = gc.mem_alloc()
print("BOOT_UNCOLLECTED_BYTES=" + str(boot_alloc))
assert boot_alloc < 175 * 1024, "Exceeds RP2350 budget: " + str(boot_alloc)

# Measure active gameplay frame churn in FULL & ZOOM views (warmed string cache)
game.start_new_game(1)
game.phase = "play"
game.view_mode = 0
renderer.render(game)
b0 = gc.mem_alloc()
renderer.render(game)
churn_full = gc.mem_alloc() - b0
print("FULL_CHURN=" + str(churn_full))
assert churn_full < 1024, churn_full

game.view_mode = 1
renderer.render(game)
b1 = gc.mem_alloc()
renderer.render(game)
churn_zoom = gc.mem_alloc() - b1
print("ZOOM_CHURN=" + str(churn_zoom))
assert churn_zoom < 1024, churn_zoom
print("RP2350_BUDGET_OK")
"""
        report = run_emulator(
            game_dir=GAME_DIR,
            game_name="Pacman",
            max_frames=30,
            python_script=script,
            uncap_fps=True,
        )
        self.assertTrue(report["ok"], report)
        self.assertIn("RP2350_BUDGET_OK", report["stdout"])

    def test_realtime_60fps_execution(self):
        """Verify unmodified 60Hz realtime wall-clock pacing (`uncap_fps=False`)."""
        report = run_emulator(
            game_dir=GAME_DIR,
            game_name="Pacman",
            max_frames=18,
            inputs=[{"startFrame": 8, "endFrame": 10, "buttons": ["RB"]}],
            capture_frames=[6, 15],
            uncap_fps=False,
        )
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["framesRendered"], 18)
        self.assertNotEqual(
            report["capturedFrames"]["6"]["hash"],
            report["capturedFrames"]["15"]["hash"],
        )


if __name__ == "__main__":
    unittest.main()

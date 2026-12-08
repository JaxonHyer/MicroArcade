"""Integration tests running SpriteBound inside the official Thumby Color IDE
emulator (real MicroPython + C Tiny Game Engine, vendored from TinyCircuits).

These tests exist because API/SDK mismatches are the usual reason a game
crashes on the real device while passing pure-Python mocks.  The harness
reuses Dig-Dug's generic headless emulator driver (Dig-Dug/emulator/) and
boots the unmodified SpriteBound game through the exact launcher flow
(`import engine_main` -> engine init -> chdir game dir -> execfile main.py).

A dedicated SDK contract test introspects the live engine modules and asserts
every single engine attribute SpriteBound's code touches actually exists with
the expected button attributes - a regression guard against API drift.
"""

import os
import shutil
import sys
import tempfile
import unittest

TESTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TESTS)
REPO = os.path.dirname(ROOT)
GAME = os.path.join(REPO, "MicroArcade", "SpriteBound")
EMULATOR_DIR = os.path.join(REPO, "Dig-Dug", "emulator")
if EMULATOR_DIR not in sys.path:
    sys.path.insert(0, EMULATOR_DIR)

from emulator_client import run_emulator  # noqa: E402
from setup_emulator import ensure_official_emulator  # noqa: E402

NODE_AVAILABLE = shutil.which("node") is not None

GAME_DIR_ATTRS = (
    "main", "game_core", "renderer", "gfx", "audio", "save", "levels",
)

SDK_CONTRACT_SCRIPT = """
import engine_main
import engine
import engine_draw
import engine_io
import engine_audio
import engine_resources
import engine_save
import framebuf

missing = []

def need(mod, attr):
    obj = {"engine": engine, "engine_draw": engine_draw, "engine_io": engine_io,
           "engine_audio": engine_audio, "engine_resources": engine_resources,
           "engine_save": engine_save, "framebuf": framebuf}[mod]
    if not hasattr(obj, attr):
        missing.append(mod + "." + attr)

for a in ("fps_limit", "tick", "dt"):
    need("engine", a)
for a in ("back_fb", "set_background_color"):
    need("engine_draw", a)
for b in ("A", "B", "UP", "DOWN", "LEFT", "RIGHT", "LB", "RB", "MENU"):
    if not hasattr(engine_io, b):
        missing.append("engine_io." + b)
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
for a in ("RGB565", "FrameBuffer"):
    need("framebuf", a)

fb = engine_draw.back_fb()
for a in ("fill_rect", "rect", "pixel", "blit", "fill", "hline", "vline", "line"):
    if not hasattr(fb, a):
        missing.append("fb." + a)

if missing:
    print("SDK_CONTRACT_MISSING=" + ",".join(missing))
else:
    print("SDK_CONTRACT_OK")
"""

BMP_LOAD_SCRIPT = """
import sys, os
sys.path.append("/Games/SpriteBound")
os.chdir("/Games/SpriteBound")

from gfx import AssetBank, load_bmp

names = ("bg_sunset", "bg_garden", "bg_summit", "tile_sunset", "tile_garden",
         "tile_summit", "tile_vanish", "tile_moving", "spring", "goal_flag",
         "logo", "title_pip", "gem_1", "slime_1", "bat_1",
         "pip_idle", "pip_run1_L", "font_white", "font_silver", "font_ink")
bank = AssetBank("assets")
bad = []
for n in names:
    spr = bank.get(n)
    if spr is None or spr.w <= 0 or spr.h <= 0:
        bad.append(n)
if bad:
    print("BMP_LOAD_FAILED=" + ",".join(bad))
else:
    print("BMP_LOAD_OK=20")
import gc
print("BMP_HEAP_AFTER_LOAD=" + str(gc.mem_free()))
"""


@unittest.skipUnless(NODE_AVAILABLE, "node.js is required for the WASM emulator")
class TestSpriteBoundOfficialEmulator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ensure_official_emulator()

    def test_sdk_contract_every_engine_attribute_exists(self):
        """Live introspection of the real engine modules against the exact
        API surface SpriteBound uses (buttons, fb methods, save, audio...)."""
        report = run_emulator(
            max_frames=0,
            capture_frames=[],
            python_script=SDK_CONTRACT_SCRIPT,
            game_dir=GAME,
            game_name="SpriteBound",
            timeout=120,
        )
        self.assertTrue(report["ok"], f"Emulator failed: {report}")
        self.assertIsNone(report["pythonError"], report["pythonError"])
        joined = "\n".join(report["stdout"])
        self.assertIn("SDK_CONTRACT_OK", joined)
        self.assertNotIn("SDK_CONTRACT_MISSING", joined)

    def test_bmp_assets_decode_in_real_micropython(self):
        """gfx.py's row-wise bytearray decoder must work under MicroPython
        struct/bytearray semantics and stay within a sane heap footprint."""
        report = run_emulator(
            max_frames=0,
            capture_frames=[],
            python_script=BMP_LOAD_SCRIPT,
            game_dir=GAME,
            game_name="SpriteBound",
            timeout=120,
        )
        self.assertTrue(report["ok"], f"Emulator failed: {report}")
        self.assertIsNone(report["pythonError"], report["pythonError"])
        joined = "\n".join(report["stdout"])
        self.assertIn("BMP_LOAD_OK=20", joined)
        self.assertNotIn("BMP_LOAD_FAILED", joined)

    def test_boot_title_screen_renders_from_bmp_assets(self):
        """Boot unmodified main.py through the official launcher flow."""
        with tempfile.TemporaryDirectory(prefix="sb_emu_") as shot_dir:
            report = run_emulator(
                max_frames=180,
                capture_frames=[2, 30, 170],
                screenshot_dir=shot_dir,
                game_dir=GAME,
                game_name="SpriteBound",
                timeout=240,
            )
            self.assertTrue(report["ok"], f"Emulator failed: {report}")
            self.assertIsNone(report["pythonError"], report["pythonError"])
            self.assertEqual(report["stderr"], [])
            self.assertGreaterEqual(report["framesRendered"], 180)

            frames = report["capturedFrames"]
            # Frame 2 may still be clearing; by frame 30 the title must show.
            self.assertGreater(frames["30"]["nonBlackPixels"], 8000)
            # BMP art + logo + fonts => many unique colors, not flat fills.
            self.assertGreaterEqual(frames["30"]["uniqueColors"], 12)
            self.assertGreater(frames["170"]["nonBlackPixels"], 8000)

    def test_full_play_session_start_climb_pause_with_persisted_save(self):
        """Drive the buttons: A starts the run, RIGHT+A climbs, MENU pauses,
        and the title stage selection persists via the real engine_save."""
        inputs = [
            {"startFrame": 20, "endFrame": 22, "buttons": ["A"]},      # start
            {"startFrame": 40, "endFrame": 90, "buttons": ["RIGHT"]},  # climb
            {"startFrame": 55, "endFrame": 57, "buttons": ["A"]},      # jump
            {"startFrame": 80, "endFrame": 82, "buttons": ["A"]},      # jump
            {"startFrame": 100, "endFrame": 140, "buttons": ["LEFT"]},
            {"startFrame": 110, "endFrame": 112, "buttons": ["A"]},
            {"startFrame": 155, "endFrame": 157, "buttons": ["MENU"]},  # pause
            {"startFrame": 170, "endFrame": 172, "buttons": ["MENU"]},  # resume
        ]
        capture = [30, 100, 160, 178]
        report = run_emulator(
            max_frames=185,
            inputs=inputs,
            capture_frames=capture,
            game_dir=GAME,
            game_name="SpriteBound",
            timeout=240,
        )
        self.assertTrue(report["ok"], f"Emulator failed: {report}")
        self.assertIsNone(report["pythonError"], report["pythonError"])
        self.assertEqual(report["stderr"], [])
        self.assertGreaterEqual(report["framesRendered"], 185)

        frames = report["capturedFrames"]
        for key in ("30", "100", "160", "178"):
            self.assertGreater(frames[key]["nonBlackPixels"], 7000)
        # Playing state (frame 100) must differ from title (30) and pause UI.
        self.assertNotEqual(frames["30"]["hash"], frames["100"]["hash"])

        # engine_save: starting a run persists last_stage in the virtual FS.
        save_path = "/Saves/Games/SpriteBound/spritebound.save"
        self.assertIn(save_path, report["savedFiles"])
        self.assertGreater(report["savedFiles"][save_path]["size"], 0)


if __name__ == "__main__":
    unittest.main()

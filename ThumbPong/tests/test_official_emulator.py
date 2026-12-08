"""Collision regressions against the official Thumby Color MicroPython runtime."""
import os
import shutil
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO_ROOT = os.path.dirname(ROOT)
GAME_DIR = os.path.join(REPO_ROOT, "MicroArcade", "ThumbPong")
EMULATOR = os.path.abspath(os.path.join(ROOT, "..", "Dig-Dug", "emulator"))
sys.path.insert(0, EMULATOR)
from emulator_client import run_emulator


@unittest.skipUnless(
    shutil.which("node") and os.path.isfile(os.path.join(EMULATOR, "vendor", "micropython.wasm")),
    "Official emulator and Node.js required",
)
class TestOfficialEmulator(unittest.TestCase):
    def test_collisions_and_fast_powerup(self):
        # Unlike CPython, the actual device runtime has no math.hypot. Exercise
        # the physics and renderer in that runtime, with deterministic hits.
        script = """
import sys, os, engine_main, engine, engine_save
engine_save._init_saves_dir('/Saves/Games/ThumbPong')
sys.path.append('/Games/ThumbPong')
os.chdir('/Games/ThumbPong')
from storage import SaveStore
from audio_haptics import AudioHaptics
from pong_engine import PongGame, Ball, PowerUpOrb, COURT_TOP, COURT_BOTTOM, COURT_LEFT, BALL_RADIUS
from themes import get_theme
from renderer import Renderer

engine.disable_fps_limit()
game = PongGame(SaveStore(), AudioHaptics(True, True))
game.start_match('2p')
game.serve_timer = 0.0
theme = get_theme(0)
renderer = Renderer()

def step_and_render():
    game.step_simulation(1.0 / 60.0, {}, theme)
    if engine.tick():
        renderer.render(game)

# Both paddles, including the smash path.
for left in (True, False):
    paddle = game.p1 if left else game.p2
    paddle.smash_window = 0.1 if not left else 0.0
    ball = Ball(13.5 if left else 114.5, paddle.y, -100 if left else 100, 0, 100)
    game.balls = [ball]
    step_and_render()
    assert ball.vx > 0 if left else ball.vx < 0
    assert ball.last_hitter == (1 if left else 2)
    assert ball.is_smash == (not left)

# Top and bottom wall sparks, shield collision, then a goal.
for top in (True, False):
    ball = Ball(64, COURT_TOP + 4 if top else COURT_BOTTOM - 4, 0, -100 if top else 100, 100)
    game.balls = [ball]
    step_and_render()
    assert ball.vy > 0 if top else ball.vy < 0
    assert game.particles

game.p1.shield = True
ball = Ball(COURT_LEFT + BALL_RADIUS + 1, COURT_TOP + 5, -100, 0, 100)
game.balls = [ball]
step_and_render()
assert not game.p1.shield and ball.vx > 0
ball = Ball(COURT_LEFT + BALL_RADIUS + 1, COURT_TOP + 5, -100, 0, 100)
game.balls = [ball]
step_and_render()
assert game.score2 == 1

# Fast orb normalizes velocity too, including the zero-velocity fallback.
game.start_match('arcade')
game.serve_timer = 0.0
ball = Ball(64, 70, 60, 80, 100)
game.balls = [ball]
game.powerups = [PowerUpOrb(64, 70, 'fast')]
step_and_render()
assert ball.is_smash and ball.speed > 100 and ball.vx > 0 and ball.vy > 0
ball.vx = ball.vy = 0
game._apply_powerup(ball, PowerUpOrb(64, 70, 'fast'), theme)
assert ball.vx == 0 and ball.vy == 0

# Render fading wall sparks and paddle sparks over their lifetimes.
for _ in range(30):
    step_and_render()
print('COLLISIONS_VERIFIED')
"""
        report = run_emulator(
            game_dir=GAME_DIR, game_name="ThumbPong",
            max_frames=200, python_script=script,
        )
        self.assertTrue(report["ok"], report)
        self.assertIn("COLLISIONS_VERIFIED", report["stdout"])

    def test_title_demo_survives_paddle_hits(self):
        report = run_emulator(
            game_dir=GAME_DIR, game_name="ThumbPong",
            max_frames=300,
        )
        self.assertTrue(report["ok"], report)
        self.assertTrue(report["stoppedByMaxFrames"], report)
        self.assertEqual(report["framesRendered"], 300)

"""Headless Thumby Color tests for SpriteBound.

Installs the mocked Thumby Color engine plus a pure-Python framebuf stand-in,
so the game runs its real device code path (BMP assets -> FrameBuffer -> blit)
entirely headless.
"""
import os
import struct
import sys
import unittest

TESTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TESTS)
REPO = os.path.dirname(ROOT)
GAME = os.path.join(REPO, "MicroArcade", "SpriteBound")
for path in (GAME, ROOT, TESTS):
    if path not in sys.path:
        sys.path.insert(0, path)

import fake_framebuf  # noqa: E402

sys.modules.setdefault("framebuf", fake_framebuf)

from tools.thumby_color import HeadlessThumbyColor  # noqa: E402


GAME_MODULES = ("main", "renderer", "game_core", "gfx", "audio", "save",
                "levels")

REQUIRED_ASSETS = {
    # name -> (width, height)
    "bg_sunset": (128, 128), "bg_garden": (128, 128), "bg_summit": (128, 128),
    "tile_sunset": (16, 8), "tile_garden": (16, 8), "tile_summit": (16, 8),
    "tile_vanish": (16, 8), "tile_moving": (16, 8),
    "spring": (16, 10), "goal_flag": (14, 22),
    "logo": (128, 22), "title_pip": (36, 42),
    "gem_1": (8, 8), "gem_2": (8, 8), "gem_3": (8, 8), "gem_4": (8, 8),
    "slime_1": (12, 9), "slime_2": (12, 9), "slime_1_L": (12, 9),
    "slime_2_L": (12, 9), "bat_1": (14, 10), "bat_2": (14, 10),
}
for mode in ("idle", "run1", "run2", "jump", "fall", "hurt"):
    REQUIRED_ASSETS["pip_%s" % mode] = (12, 14)
    REQUIRED_ASSETS["pip_%s_L" % mode] = (12, 14)
for color in ("white", "gold", "cyan", "pink", "silver", "ink"):
    REQUIRED_ASSETS["font_%s" % color] = (276, 7)

REQUIRED_SFX = ("jump", "spring", "gem", "stomp", "crumble", "hurt", "fall",
                "clear", "win", "menu_move", "menu_ok")


def bmp_info(path):
    with open(path, "rb") as f:
        data = f.read(66)
    bf_size = struct.unpack_from("<I", data, 2)[0]
    off_bits = struct.unpack_from("<I", data, 10)[0]
    _hdr, width, height = struct.unpack_from("<Iii", data, 14)
    bpp = struct.unpack_from("<H", data, 28)[0]
    return width, abs(height), bpp, off_bits, bf_size


class SpriteBoundTestCase(unittest.TestCase):
    def setUp(self):
        self.emu = HeadlessThumbyColor()
        self.emu.install(sys)
        for mod in GAME_MODULES:
            sys.modules.pop(mod, None)

    def _game(self, store=True, audio=True):
        from game_core import SpriteBoundGame
        kwargs = {}
        if store:
            from save import SaveStore
            kwargs["store"] = SaveStore()
        if audio:
            from audio import Audio
            kwargs["audio"] = Audio()
        return SpriteBoundGame(**kwargs)

    def _park_on_start(self, game):
        """Place the player standing on the stage start platform."""
        p = game.player
        p["x"] = float(game.spawn[0])
        p["y"] = float(game.spawn[1])
        p["vy"] = 0.0
        game.step(1 / 60, {})
        return p


class TestAssets(SpriteBoundTestCase):
    def test_manifest_and_icon(self):
        with open(os.path.join(GAME, "manifest.ini"), "r") as f:
            text = f.read()
        self.assertIn("name = SpriteBound", text)
        self.assertIn("main = main.py", text)
        self.assertIn("icon = icon.bmp", text)

        icon = os.path.join(GAME, "icon.bmp")
        self.assertTrue(os.path.isfile(icon))
        w, h, bpp, off, bf_size = bmp_info(icon)
        self.assertEqual((w, h, bpp), (38, 38, 16))
        self.assertEqual(off, 66)
        with open(icon, "rb") as f:
            data = f.read()
        self.assertEqual(data[:2], b"BM")
        self.assertEqual(bf_size, len(data))

    def test_every_required_bmp_exists_with_right_dimensions(self):
        assets_dir = os.path.join(GAME, "assets")
        for name, (w, h) in REQUIRED_ASSETS.items():
            path = os.path.join(assets_dir, name + ".bmp")
            self.assertTrue(os.path.isfile(path), "missing asset " + name)
            aw, ah, bpp, _off, bf_size = bmp_info(path)
            self.assertEqual((aw, ah, bpp), (w, h, 16), "bad bmp " + name)
            self.assertEqual(bf_size, os.path.getsize(path))

    def test_every_required_sfx_exists_and_is_pcm(self):
        sfx_dir = os.path.join(GAME, "sfx")
        for name in REQUIRED_SFX:
            path = os.path.join(sfx_dir, name + ".wav")
            self.assertTrue(os.path.isfile(path), "missing sfx " + name)
            with open(path, "rb") as f:
                riff = f.read(12)
                fmt = f.read(24)
            self.assertEqual(riff[0:4], b"RIFF")
            self.assertEqual(riff[8:12], b"WAVE")
            channels, rate = struct.unpack_from("<HI", fmt, 10)
            bits = struct.unpack_from("<H", fmt, 22)[0]
            self.assertEqual((channels, bits), (1, 8), "bad wav " + name)
            self.assertEqual(rate, 22050)

    def test_asset_bank_loads_sprites_with_transparency(self):
        from gfx import AssetBank, KEY_COLOR
        bank = AssetBank(os.path.join(GAME, "assets"))
        spr = bank.get("pip_idle")
        self.assertIsNotNone(spr)
        self.assertEqual((spr.w, spr.h), (12, 14))
        self.assertIn(KEY_COLOR, spr.pixels)        # transparent key present
        self.assertLess(KEY_COLOR, max(spr.pixels))  # but not the whole sprite
        self.assertIs(bank.get("pip_idle"), spr)     # cached
        self.assertIsNone(bank.get("nope"))          # missing -> None

    def test_font_draws_text_pixels(self):
        from gfx import AssetBank, BitmapFont
        bank = AssetBank(os.path.join(GAME, "assets"))
        font = BitmapFont(bank)
        fb = self.emu.fb
        before = sum(1 for c in fb.pixels if c != 0)
        font.draw(fb, "SPRITE", 4, 4, "gold")
        after = sum(1 for c in fb.pixels if c != 0)
        self.assertGreater(after - before, 60)
        self.assertEqual(font.measure("AB"), 11)
        # Unknown glyphs and spaces are safe.
        font.draw(fb, "A ~ Z", 0, 30, "white")
        font.center(fb, "OK", 50, "cyan")

    def test_bmp_loader_rejects_garbage_and_uses_bytearrays(self):
        from gfx import _decode_bmp, load_bmp
        self.assertIsNone(_decode_bmp(b""))
        self.assertIsNone(_decode_bmp(b"XX" * 40))
        self.assertIsNone(_decode_bmp(b"BM" + b"\x00" * 80))
        # Every decoded asset lands in a bytearray exactly sized w*h*2: the
        # device never builds per-pixel Python lists (see memory budget test).
        spr_path = os.path.join(GAME, "assets", "pip_idle.bmp")
        w, h, buf = load_bmp(spr_path)
        self.assertEqual((w, h), (12, 14))
        self.assertIsInstance(buf, bytearray)
        self.assertEqual(len(buf), 12 * 14 * 2)

    def test_memory_budget_fits_device_heap(self):
        """The Thumby Color game heap is ~200-250 KB.  Assert the whole
        working set of decoded assets + in-RAM WAVs stays well inside it."""
        from gfx import load_bmp

        assets_dir = os.path.join(GAME, "assets")
        total_pixels = 0
        worst_single = 0
        for name in REQUIRED_ASSETS:
            w, h, buf = load_bmp(os.path.join(assets_dir, name + ".bmp"))
            self.assertEqual((w, h), REQUIRED_ASSETS[name], name)
            self.assertEqual(len(buf), w * h * 2, name)
            total_pixels += w * h * 2
            # Worst-case single load: buffer + one transient file row read.
            file_bytes = os.path.getsize(os.path.join(assets_dir, name + ".bmp"))
            worst_single = max(worst_single, w * h * 2 + min(file_bytes, 66 + w * 2))
        # A full screen background buffer is the biggest single allocation.
        self.assertLessEqual(worst_single, 34 * 1024)
        # Whole asset cache resident at once (bg + sprites + fonts + glyphs).
        self.assertLessEqual(total_pixels, 170 * 1024)
        # In-RAM WAV budget: everything except the two streamed jingles.
        sfx_dir = os.path.join(GAME, "sfx")
        in_ram = 0
        for name in REQUIRED_SFX:
            if name in ("win", "clear"):
                continue  # streamed from flash
            in_ram += os.path.getsize(os.path.join(sfx_dir, name + ".wav"))
        self.assertLessEqual(in_ram, 50 * 1024)


class TestLevels(SpriteBoundTestCase):
    def test_three_stages_exist(self):
        from levels import STAGES, STAGE_NAMES, STAGE_BGS, STAGE_TILESET
        self.assertEqual(len(STAGES), 23)
        self.assertEqual(len(STAGE_NAMES), 23)
        self.assertEqual(len(STAGE_BGS), 23)
        self.assertEqual(len(STAGE_TILESET), 23)
        for stage in STAGES:
            self.assertIn(stage["bg"], STAGE_BGS)
            self.assertIn(stage["tiles"], STAGE_TILESET)

    def test_platform_kinds_and_content(self):
        from levels import STAGES
        for stage in STAGES:
            kinds = {p[3] for p in stage["plats"]}
            self.assertIn("s", kinds, "stage needs a springboard")
            self.assertIn("v", kinds, "stage needs vanish platforms")
            self.assertIn("m", kinds, "stage needs a glide-plate")
            self.assertGreaterEqual(len(stage["gems"]), 10)
            self.assertGreaterEqual(len(stage["slimes"]), 1)

    def test_geometry_is_inside_screen_and_reachable(self):
        from levels import STAGES
        for stage in STAGES:
            sx, sy = stage["spawn"]
            self.assertTrue(0 <= sx <= 116)
            for x, y, w, _kind, *_extra in stage["plats"]:
                self.assertGreaterEqual(x, 0)
                self.assertLessEqual(x + w, 128)
            # Sorted platform tops give the climb path; each step up must be
            # reachable with a jump (~32 px) or springboard (~68 px).
            tops = sorted((p[1] for p in stage["plats"]), reverse=True)
            for a, b in zip(tops, tops[1:]):
                self.assertLessEqual(
                    a - b, 50, "unreachable gap %d in %s" % (a - b, stage["name"]))
            # Spawn rests exactly on the first platform, fully within its x-range.
            first = max(stage["plats"], key=lambda p: p[1])
            self.assertEqual(first[1], sy + 14)
            self.assertGreaterEqual(sx, first[0], "spawn x off platform in %s" % stage["name"])
            self.assertLessEqual(sx + 12, first[0] + first[2], "spawn x off platform in %s" % stage["name"])
            # Flag stands on some platform top, fully on that platform.
            fx, fy = stage["flag"]
            self.assertTrue(
                any(p[1] == fy and p[0] <= fx and fx + 14 <= p[0] + p[2]
                    for p in stage["plats"]),
                "flag not standing on a platform in %s" % stage["name"])
            # Bats stay inside the stage's vertical span.
            for bx, by in stage["bats"]:
                self.assertTrue(16 <= bx <= 112)
                self.assertGreaterEqual(by, fy)
                self.assertLessEqual(by, sy + 10)

    def test_build_platforms_mutable_defaults(self):
        from levels import build_platforms
        plats = build_platforms(0)
        self.assertGreater(len(plats), 10)
        for plat in plats:
            self.assertEqual(plat["vanish"], 0.0)
            self.assertEqual(plat["base_x"], plat["x"])
            if plat["kind"] == "m":
                self.assertGreater(plat["range"], 0.0)


class TestGameplay(SpriteBoundTestCase):
    def test_title_starts_run_on_a(self):
        game = self._game()
        self.assertEqual(game.state, "title")
        game.step(1 / 60, {"rb_just": True})
        self.assertEqual(game.title_stage, 1)
        game.step(1 / 60, {"lb_just": True})
        self.assertEqual(game.title_stage, 0)
        game.step(1 / 60, {"a_just": True})
        self.assertEqual(game.state, "playing")
        self.assertEqual(game.stage, 0)
        self.assertEqual(game.score, 0)
        self.assertGreater(game.gems_total, 0)

    def test_runtime_tick_runs_1_25x_faster(self):
        """The runtime advances game-time 1.25x per tick (scaled tick interval).

        step() defaults to 1.0 so the pure simulation stays frame-accurate for
        the other tests; the runtime opts into SPEED_SCALE so SpriteBound runs
        1.25x as fast as real-time.
        """
        from game_core import SPEED_SCALE
        self.assertEqual(SPEED_SCALE, 1.25)
        game = self._game()

        # Default speed (1x): one tick advances game-time by exactly dt.
        game.step(1.0 / 60.0, {})
        self.assertAlmostEqual(game.time, 1.0 / 60.0, places=6)

        # Runtime speed (SPEED_SCALE): one tick advances dt * SPEED_SCALE.
        game.time = 0.0
        game.step(1.0 / 60.0, {}, speed=SPEED_SCALE)
        self.assertAlmostEqual(game.time, (1.0 / 60.0) * SPEED_SCALE, places=6)

        # Over several ticks the scale compounds linearly.
        for _ in range(9):
            game.step(1.0 / 60.0, {}, speed=SPEED_SCALE)
        expected = 10 * (1.0 / 60.0) * SPEED_SCALE
        self.assertAlmostEqual(game.time, expected, places=6)

    def test_stage_select_wraps(self):
        game = self._game()
        for _ in range(23):
            game.step(1 / 60, {"rb_just": True})
        self.assertEqual(game.title_stage, 0)

    def test_movement_jump_and_camera(self):
        game = self._game()
        game.start_run(0)
        p = self._park_on_start(game)
        self.assertTrue(p["ground"])
        self.assertGreater(p["coyote"], 0.0)

        game.step(1 / 60, {"right": True, "a_just": True})
        self.assertGreater(p["vx"], 0)
        self.assertLess(p["vy"], 0)
        self.assertEqual(p["face"], 1)

        cam_before = game.camera
        p["y"] -= 40  # teleport upward: camera should follow smoothly
        for _ in range(30):
            game.step(1 / 60, {})
        self.assertLess(game.camera, cam_before)

        # Camera never descends when the player drops.
        cam_high = game.camera
        p["y"] += 20
        game.step(1 / 60, {})
        self.assertEqual(game.camera, cam_high)

    def test_no_midair_rejump_without_coyote(self):
        game = self._game()
        game.start_run(0)
        p = self._park_on_start(game)
        game.step(1 / 60, {"a_just": True})
        vy_after_jump = p["vy"]
        self.assertLess(vy_after_jump, 0)
        game.step(1 / 60, {"a_just": True})
        self.assertGreater(p["vy"], vy_after_jump)  # gravity only, no re-jump

    def test_jump_buffer_executes_on_landing(self):
        game = self._game()
        game.start_run(0)
        p = game.player
        p["x"] = float(game.spawn[0])
        p["y"] = float(game.spawn[1]) - 1
        p["vy"] = 0.0
        game.step(1 / 60, {"a_just": True})  # buffered midair
        self.assertFalse(p["ground"])
        landed_jump = False
        for _ in range(30):
            game.step(1 / 60, {})
            if p["vy"] < 0 and p["buffer"] == 0.0 and p["coyote"] == 0.0:
                landed_jump = True
                break
        self.assertTrue(landed_jump, "buffered jump should fire on landing")

    def test_left_movement_and_face_flip(self):
        game = self._game()
        game.start_run(0)
        p = self._park_on_start(game)
        game.step(1 / 60, {"left": True})
        self.assertEqual(p["face"], -1)
        self.assertLess(p["vx"], 0)

    def test_vanish_platform_full_lifecycle(self):
        game = self._game()
        game.start_run(0)
        vanish = next(pl for pl in game.platforms if pl["kind"] == "v")
        spawn_x, spawn_y = game.spawn
        p = game.player
        p["x"] = vanish["x"] + 6
        p["y"] = vanish["y"] - p["h"]
        p["vy"] = 0.0
        game.step(1 / 60, {})
        self.assertGreater(vanish["vanish"], 0.0)  # wobble started
        for _ in range(45):
            game.step(1 / 60, {})
        self.assertEqual(vanish["vanish"], -1.0)   # crumbled
        self.assertGreater(vanish["respawn"], 0.0)
        # Park the player safely on the start platform while it respawns.
        for _ in range(170):
            p["x"] = float(spawn_x)
            p["y"] = float(spawn_y)
            p["vy"] = 0.0
            game.step(1 / 60, {})
        self.assertEqual(vanish["vanish"], 0.0)    # respawned solid

    def test_spring_launches_player(self):
        game = self._game()
        game.start_run(0)
        spring = next(pl for pl in game.platforms if pl["kind"] == "s")
        p = game.player
        p["x"] = spring["x"] + 2
        p["y"] = spring["y"] - p["h"] - 6
        p["vy"] = 60.0
        for _ in range(12):
            game.step(1 / 60, {})
            if p["vy"] < 0:
                break
        self.assertLessEqual(p["vy"], -190.0)
        self.assertGreater(spring["squash"], 0.0)

    def test_mover_carries_player(self):
        game = self._game()
        game.start_run(0)
        mover = next(pl for pl in game.platforms if pl["kind"] == "m")
        p = game.player
        p["x"] = mover["x"] + 8
        p["y"] = mover["y"] - p["h"]
        p["vy"] = 0.0
        game.step(1 / 60, {})
        self.assertIs(p["riding"], mover)
        self.assertTrue(p["ground"])
        x_before = p["x"]
        mover_x_before = mover["x"]
        for _ in range(40):
            game.step(1 / 60, {})
        player_moved = p["x"] - x_before
        mover_moved = mover["x"] - mover_x_before
        self.assertGreater(abs(mover_moved), 0.5)
        self.assertAlmostEqual(player_moved, mover_moved, delta=0.6)

    def test_slime_patrols_within_bounds(self):
        game = self._game()
        game.start_run(0)
        slime = game.slimes[0]
        x0, x1 = slime["x0"], slime["x1"]
        seen_left = seen_right = False
        for _ in range(300):
            game.step(1 / 60, {})
            self.assertGreaterEqual(slime["x"], x0 - 0.5)
            self.assertLessEqual(slime["x"], x1 - 12 + 0.5)
            if slime["x"] <= x0 + 1:
                seen_left = True
            if slime["x"] >= x1 - 13:
                seen_right = True
            if seen_left and seen_right:
                break
        self.assertTrue(seen_left and seen_right)

    def test_stomp_kills_slime_and_scores(self):
        game = self._game()
        game.start_run(0)
        slime = game.slimes[0]
        p = game.player
        p["x"] = slime["x"]
        p["y"] = slime["y"] - p["h"] - 14
        p["vy"] = 120.0
        score = game.score
        for _ in range(12):
            game.step(1 / 60, {})
            if slime["dead"]:
                break
        self.assertTrue(slime["dead"])
        self.assertLess(p["vy"], 0)  # bounce
        self.assertEqual(game.score, score + 150)

    def test_side_contact_hurts_and_knocks_back(self):
        game = self._game()
        game.start_run(0)
        slime = game.slimes[0]
        p = game.player
        p["x"] = slime["x"] - 10
        p["y"] = slime["y"] - p["h"] + 2  # level with the slime body
        p["vy"] = 0.0
        p["vx"] = 60.0
        score = game.score
        game.step(1 / 60, {})
        self.assertGreater(p["invuln"], 0)
        self.assertEqual(game.score, max(0, score - 50))
        self.assertFalse(slime["dead"])
        self.assertGreater(game.flash_t, 0.0)
        # Invulnerability blocks repeated hits.
        inv = p["invuln"]
        game.step(1 / 60, {})
        self.assertAlmostEqual(p["invuln"], inv - 1 / 60, places=8)

    def test_bat_hovers_around_anchor(self):
        game = self._game()
        game.start_run(1)
        bat = game.bats[0]
        moved = False
        for _ in range(90):
            game.step(1 / 60, {})
            if abs(bat["x"] - bat["ax"]) > 2 or abs(bat["y"] - bat["ay"]) > 2:
                moved = True
                break
        self.assertTrue(moved)

    def test_gem_collection_scoring_and_perfect_bonus(self):
        game = self._game()
        game.start_run(0)
        p = game.player
        score = game.score
        for gem in game.gems:
            p["x"] = gem["x"] - 2
            p["y"] = gem["y"] - p["h"] / 2
            game._collide_gems()
        self.assertEqual(game.gems_got, game.gems_total)
        self.assertEqual(game.score, score + 100 * game.gems_total + 250)
        game._collide_gems()  # nothing extra for already-taken gems
        self.assertEqual(game.score, score + 100 * game.gems_total + 250)

    def test_flag_touch_clears_stage_and_advances(self):
        game = self._game()
        game.start_run(0)
        for gem in game.gems:  # drain gems so the flag bonus is exactly +200
            game.player["x"] = gem["x"] - 2
            game.player["y"] = gem["y"] - game.player["h"] / 2
            game._collide_gems()
        fx, fy = game.flag
        p = game.player
        p["x"] = fx + 2
        p["y"] = fy - p["h"]
        p["vy"] = 0.0
        score = game.score
        game.step(1 / 60, {})
        self.assertEqual(game.state, "clear")
        self.assertEqual(game.score, score + 200)
        for _ in range(130):
            game.step(1 / 60, {})
        self.assertEqual(game.state, "playing")
        self.assertEqual(game.stage, 1)
        self.assertEqual(game.gems_got, 0)
        self.assertGreater(game.gems_run, 0)

    def test_clear_screen_skips_with_a(self):
        game = self._game()
        game.start_run(0)
        fx, fy = game.flag
        p = game.player
        p["x"] = fx + 2
        p["y"] = fy - p["h"]
        game.step(1 / 60, {})
        self.assertEqual(game.state, "clear")
        game.clear_t = 0.7
        game.step(1 / 60, {"a_just": True})
        self.assertEqual(game.state, "playing")
        self.assertEqual(game.stage, 1)

    def test_full_run_reaches_victory_and_persists(self):
        game = self._game()
        store = game.store
        game.start_run(0)
        for stage_i in range(3):
            for gem in game.gems:  # drain gems for a deterministic score
                game.player["x"] = gem["x"] - 2
                game.player["y"] = gem["y"] - game.player["h"] / 2
                game._collide_gems()
            fx, fy = game.flag
            p = game.player
            if stage_i == 2:
                game.score = 1230  # pin before the final flag (+200)
            p["x"] = fx + 2
            p["y"] = fy - p["h"]
            p["vy"] = 0.0
            game.step(1 / 60, {})
            for _ in range(140):
                game.step(1 / 60, {})
        self.assertEqual(game.state, "victory")
        self.assertEqual(game.score, 1230 + 200)
        self.assertEqual(store.get("best_score"), 1430)
        self.assertEqual(store.get("wins"), 1)
        self.assertTrue(game.new_best)
        game.step(1 / 60, {"a_just": True})
        self.assertEqual(game.state, "title")

    def test_fall_counts_and_respawns_at_checkpoint(self):
        game = self._game()
        game.start_run(0)
        p = game.player
        spawn = (p["x"], p["y"])
        vanish = next(pl for pl in game.platforms if pl["kind"] == "v")
        vanish["vanish"] = -1.0  # crumble it to verify respawn restores it
        p["y"] = game.camera + 150
        game.step(1 / 60, {})
        self.assertEqual(game.state, "dying")
        self.assertEqual(game.falls, 1)
        for _ in range(70):
            game.step(1 / 60, {})
        self.assertEqual(game.state, "playing")
        p = game.player  # respawn() replaced the player object
        self.assertEqual((p["x"], p["y"]), spawn)
        self.assertEqual(vanish["vanish"], 0.0)
        self.assertGreater(p["invuln"], 0.0)

    def test_pause_menu_navigate_toggle_quit(self):
        game = self._game()
        game.start_run(0)
        game.step(1 / 60, {"menu_just": True})
        self.assertEqual(game.state, "paused")
        game.step(1 / 60, {"down_nav": True})
        self.assertEqual(game.pause_idx, 1)
        sound_before = game.audio.sound_on
        game.step(1 / 60, {"a_just": True})
        self.assertEqual(game.audio.sound_on, not sound_before)
        self.assertEqual(self.emu.saved.get("sound_on"),
                         1 if not sound_before else 0)
        self.assertIn("SOUND: " + ("OFF" if sound_before else "ON"),
                      game.pause_options[1])
        game.step(1 / 60, {"down_nav": True})
        game.step(1 / 60, {"a_just": True})  # QUIT
        self.assertEqual(game.state, "title")
        self.assertEqual(game.store.get("last_stage"), 0)

    def test_pause_resume_with_menu_and_b(self):
        game = self._game()
        game.start_run(0)
        game.step(1 / 60, {"menu_just": True})
        self.assertEqual(game.state, "paused")
        game.step(1 / 60, {"menu_just": True})
        self.assertEqual(game.state, "playing")
        game.step(1 / 60, {"menu_just": True})
        game.step(1 / 60, {"b_just": True})
        self.assertEqual(game.state, "playing")

    def test_start_run_persists_last_stage(self):
        game = self._game()
        game.step(1 / 60, {"rb_just": True})
        game.step(1 / 60, {"a_just": True})
        self.assertEqual(game.store.get("last_stage"), 1)
        self.assertEqual(game.stage, 1)

    def test_banner_and_hint_flow(self):
        game = self._game()
        game.start_run(0)
        self.assertEqual(game.banner, "REACH THE FLAG!")
        self.assertGreater(game.banner_t, 0)

    def test_audio_rumble_and_led_via_mock(self):
        game = self._game()
        game.start_run(0)
        game.audio.rumble(0.7, 50)
        self.assertAlmostEqual(self.emu.rumble_value, 0.7)
        game.audio.pulse_led(0xFFE0, 50)
        self.assertEqual(self.emu.indicator_value, 0xFFE0)
        for _ in range(8):
            game.audio.update(20.0)
        self.assertEqual(self.emu.rumble_value, 0.0)
        self.assertIsNone(self.emu.indicator_value)

    def test_renderer_long_session_all_states(self):
        from game_core import SpriteBoundGame
        from renderer import Renderer
        game = SpriteBoundGame()
        renderer = Renderer()
        states_seen = set()

        def force_flag():
            fx, fy = game.flag
            game.player["x"] = fx + 2
            game.player["y"] = fy - game.player["h"]
            game.player["vy"] = 0.0

        for i in range(1300):
            inp = {
                "right": i % 120 < 40,
                "left": 60 <= i % 120 < 80,
                "a_just": i % 45 == 10,
                "menu_just": i % 45 == 40,
                "b_just": i % 45 == 44,
                "rb_just": i == 0,
                "down_nav": i % 45 == 42,
                "up_nav": i % 45 == 43,
            }
            game.step(1 / 60, inp)
            renderer.render(game)
            states_seen.add(game.state)
            if game.state == "playing" and i % 200 == 150:
                force_flag()  # teleport onto the flag -> stage clear
            if game.state == "clear":
                for _ in range(140):
                    game.step(1 / 60, inp)
                    renderer.render(game)
                    states_seen.add(game.state)

        self.assertGreater(self.emu.fb.draw_calls, 5000)
        for state in ("playing", "paused", "clear", "victory", "title"):
            self.assertIn(state, states_seen)

    def test_particles_pool_and_lifetime(self):
        game = self._game()
        game.start_run(0)
        for _ in range(60):
            game.spawn_particles(64, 0, 3, (0xFFFF,))
        self.assertLessEqual(len(game.particles), 44)
        for _ in range(150):
            game.step(1 / 60, {})
        self.assertEqual(len(game.particles), 0)

    def test_save_defaults_and_record_run(self):
        from save import SaveStore
        store = SaveStore()
        self.assertEqual(store.get("sound_on"), 1)
        self.assertEqual(store.get("best_score"), 0)
        self.assertTrue(store.record_run(500, 2))
        self.assertEqual(store.get("best_score"), 500)
        self.assertEqual(store.get("best_falls"), 2)
        self.assertEqual(store.get("wins"), 1)
        self.assertFalse(store.record_run(300, 2))
        self.assertEqual(store.get("wins"), 2)

    def test_audio_plays_without_crash(self):
        from audio import Audio
        audio = Audio(sound_on=True)
        for name in ("jump", "gem", "stomp", "clear", "menu_move", "win"):
            audio.play(name)
        audio.sound_on = False
        audio.play("jump")
        audio.cleanup()


if __name__ == "__main__":
    unittest.main()

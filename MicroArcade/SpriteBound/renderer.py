# 128x128 RGB565 renderer for SpriteBound.
#
# Draws every frame exclusively from pre-generated BMP assets (see
# tools/generate_assets.py) plus the 5x7 bitmap-font glyph atlases.
import math

import engine_draw

from gfx import AssetBank, BitmapFont
from game_core import C_GOLD, C_WHITE, C_CYAN, C_GREEN, C_RED, C_PINK
from levels import STAGE_NAMES

INK = 0x1084  # rgb(16, 16, 34) panel ink

# NOTE: this runs on a WASM MicroPython build where gc.collect() is broken, so
# every transient float/string object leaks until the heap dies. Per-frame hot
# paths must stay integer-only. math.sin/cos in per-frame code would leak a
# float each call, so we precompute a 256-step LUT (allocated once at import).
_AI = 40.7436654315256  # 256 / (2*pi): radians -> LUT index
_COS = [0] * 256
_SIN = [0] * 256
for _i in range(256):
    _a = _i * 0.02454369260617026  # 2*pi / 256
    _COS[_i] = int(math.cos(_a) * 256)
    _SIN[_i] = int(math.sin(_a) * 256)
del _i, _a


def _sin1(t):
    """int(math.sin(t)) via the LUT -- one float idx op, no per-frame sin."""
    return _SIN[int(int(t) * _AI) & 255] >> 8


# Precomputed sprite-name lookups so the per-frame hot path never formats a
# string. The % operator allocates a fresh str every frame; on the real
# RP2350 those per-frame string allocations pile up as GC pressure and cause
# stutter (the emulator is fast enough to hide it). Indexed by the integer
# frame/anim values the renderer already computes.
_GEM_NAMES = ("gem_1", "gem_2", "gem_3", "gem_4")
_SLIME_NAMES = ("slime_1", "slime_2")
_SLIME_L_NAMES = ("slime_1_L", "slime_2_L")
_BAT_NAMES = ("bat_1", "bat_2")
# pip sprite name -> keyed by (mode, face). mode in {hurt,jump,fall,idle,
# run1,run2}; face in {"", "_L"}.
_PIP_NAMES = {
    ("hurt", ""): "pip_hurt", ("hurt", "_L"): "pip_hurt_L",
    ("jump", ""): "pip_jump", ("jump", "_L"): "pip_jump_L",
    ("fall", ""): "pip_fall", ("fall", "_L"): "pip_fall_L",
    ("idle", ""): "pip_idle", ("idle", "_L"): "pip_idle_L",
    ("run1", ""): "pip_run1", ("run1", "_L"): "pip_run1_L",
    ("run2", ""): "pip_run2", ("run2", "_L"): "pip_run2_L",
}


class Renderer:
    def __init__(self):
        self.bank = AssetBank("assets")
        self.font = BitmapFont(self.bank)
        self._bg = None
        self._bg_name = None
        # Cached HUD strings: only re-format when the underlying value
        # changes, so steady-state frames allocate no strings at all.
        self._score_str = None
        self._score_val = -1
        self._gems_str = None
        self._gems_val = (-1, -1)
        self._falls_str = None
        self._falls_val = -1
        # Title-screen cached strings (title loops in attract mode).
        self._title_stage_str = None
        self._title_stage_val = -1
        self._title_best_str = None
        self._title_best_val = -1
        # Victory-screen cached strings (built once; values are final on victory).
        self._vic_strs = None

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _background(self, name):
        if self._bg_name != name or self._bg is None:
            # Evict the previous 32 KB background buffer: on-device heap is
            # tight and only one full-screen background is ever drawn.
            if self._bg_name is not None:
                self.bank.drop(self._bg_name)
            self._bg = self.bank.get(name)
            self._bg_name = name
        return self._bg

    def _tile_bg(self, fb, name, offset_y):
        bg = self._background(name)
        if bg is None:
            fb.fill(0x000B)
            return
        off = int(offset_y) % 128
        bg.blit(fb, 0, off - 128)
        bg.blit(fb, 0, off)

    def _center(self, fb, text, y, color="white", shadow=False):
        if shadow:
            self.font.center(fb, text, y + 1, "ink")
        self.font.center(fb, text, y, color)

    def _right(self, fb, text, y, color="white", xr=126):
        self.font.draw(fb, text, xr - self.font.measure(text), y, color)

    def _panel(self, fb, x, y, w, h):
        fb.fill_rect(x, y, w, h, INK)
        fb.rect(x, y, w, h, C_WHITE)

    # ------------------------------------------------------------------
    # Frame entry
    # ------------------------------------------------------------------

    def render(self, game):
        fb = engine_draw.back_fb()
        state = game.state
        if state == "title":
            self._draw_title(fb, game)
            return
        if state == "victory":
            self._draw_victory(fb, game)
            return

        # World scene ------------------------------------------------------
        # Integer time/camera so per-frame arithmetic never creates new floats
        # (the WASM build's broken gc leaks them and stalls the game).
        time_i = int(game.time)
        shake_x = 0
        shake_y = 0
        if game.shake > 0:
            mag = int(game.shake) * 40
            shake_x = ((time_i * 61) % 3) - 1 if mag > 0 else 0
            shake_y = ((time_i * 47) % 3) - 1 if mag > 1 else 0

        cam_i = int(game.camera)
        parallax = ((-cam_i * 35) // 100) % 128
        self._tile_bg(fb, game.stage_bg, parallax + (shake_y // 2))

        sy = cam_i - shake_y
        self._draw_platforms(fb, game, sy, shake_x, time_i)
        self._draw_flag(fb, game, sy, shake_x, time_i)
        self._draw_gems(fb, game, sy, shake_x, time_i)
        self._draw_enemies(fb, game, sy, shake_x, time_i)
        self._draw_particles(fb, game, sy)
        self._draw_pip(fb, game, sy, shake_x, time_i)

        if game.flash_t > 0.02:
            # Damage feedback: pulsing red border instead of a full wash so
            # the player can still read the world behind it.
            fb.fill_rect(0, 0, 128, 3, C_RED)
            fb.fill_rect(0, 125, 128, 3, C_RED)
            fb.fill_rect(0, 3, 3, 122, C_RED)
            fb.fill_rect(125, 3, 3, 122, C_RED)

        self._draw_hud(fb, game)

        if game.banner_t > 0:
            self._center(fb, game.banner, 103, game.banner_color, shadow=True)

        if state == "clear":
            self._draw_clear(fb, game)
        elif state == "paused":
            self._draw_paused(fb, game)
        elif state == "dying":
            self._center(fb, "OUCH!", 52, "pink", shadow=True)

    # ------------------------------------------------------------------
    # World layers
    # ------------------------------------------------------------------

    def _draw_platforms(self, fb, game, sy, shake_x, time_i):
        wobble_tile = self.bank.get("tile_vanish")
        moving_tile = self.bank.get("tile_moving")
        stage_tile = self.bank.get(game.stage_tiles)
        for plat in game.platforms:
            if plat["vanish"] < 0.0:
                # Gone; blink back in just before respawning.
                if plat["respawn"] < 0.6 and (int(game.time * 8) % 2) < 1:
                    self._tile_row(fb, wobble_tile, plat, sy, shake_x)
                continue
            kind = plat["kind"]
            if kind == "s":
                spr = self.bank.get("spring")
                if spr is not None:
                    dy = 3 if plat["squash"] > 0 else 0
                    spr.blit(fb, int(plat["x"]) + shake_x,
                             (int(plat["y"]) - sy) - 1 + dy)
                continue
            if kind == "m":
                self._tile_row(fb, moving_tile, plat, sy, shake_x)
                continue
            if kind == "v" and plat["vanish"] > 0.0:
                self._tile_row(fb, wobble_tile, plat, sy, shake_x, jitter=True)
                continue
            self._tile_row(fb, stage_tile, plat, sy, shake_x)

    def _tile_row(self, fb, tile, plat, sy, shake_x, jitter=False):
        if tile is None:
            x0 = int(plat["x"]) + shake_x
            y0 = int(plat["y"]) - sy
            fb.fill_rect(x0, y0, plat["w"], 6, C_GREEN)
            fb.fill_rect(x0, y0 + 6, plat["w"], 2, 0x2104)
            return
        jx = 0
        if jitter:
            jx = 1 if (int(plat["vanish"]) * 40 % 2) else -1
        x0 = int(plat["x"]) + shake_x + jx
        y0 = int(plat["y"]) - sy
        if y0 > 136 or y0 < -12:
            return
        w = plat["w"]
        x = x0
        while x < x0 + w:
            tile.blit(fb, x, y0)
            x += tile.w

    def _draw_flag(self, fb, game, sy, shake_x, time_i):
        spr = self.bank.get("goal_flag")
        fx, fy = game.flag
        if spr is None:
            fb.fill_rect(int(fx) + 6, (int(fy) - sy) - 20, 2, 20, C_GOLD)
            return
        sway = _sin1(time_i * 3)
        spr.blit(fb, int(fx) + shake_x + sway, (int(fy) - sy) - 21)

    def _draw_gems(self, fb, game, sy, shake_x, time_i):
        frame = (time_i * 5) % 4
        spr = self.bank.get(_GEM_NAMES[frame])
        for gem in game.gems:
            if gem["taken"]:
                continue
            gy = int(gem["y"]) - sy
            if gy < -10 or gy > 136:
                continue
            if spr is not None:
                spr.blit(fb, int(gem["x"]) + shake_x, gy)
            else:
                fb.fill_rect(int(gem["x"]), gy, 8, 8, C_CYAN)

    def _draw_enemies(self, fb, game, sy, shake_x, time_i):
        sframe = (time_i * 5) % 2
        bframe = (time_i * 7) % 2
        slime_a = self.bank.get(_SLIME_NAMES[sframe])
        slime_b = self.bank.get(_SLIME_L_NAMES[sframe])
        squash = self.bank.get("slime_2")
        bat = self.bank.get(_BAT_NAMES[bframe])
        for s in game.slimes:
            y = int(s["y"]) - sy
            if y < -12 or y > 136:
                continue
            if s["dead"]:
                if s["dead_t"] > 0.2 and squash is not None:
                    squash.blit(fb, int(s["x"]) + shake_x, y)
                continue
            spr = slime_b if s["dir"] < 0 else slime_a
            if spr is not None:
                spr.blit(fb, int(s["x"]) + shake_x, y)
        for b in game.bats:
            y = int(b["y"]) - sy
            if y < -14 or y > 136:
                continue
            if b["dead"]:
                if b["dead_t"] > 0.2 and bat is not None:
                    bat.blit(fb, int(b["x"]) + shake_x, y + 4)
                continue
            if bat is not None:
                bat.blit(fb, int(b["x"]) + shake_x, y)

    def _draw_particles(self, fb, game, sy):
        for pt in game.particles:
            fb.fill_rect(int(pt["x"]), int(pt["y"]) - sy,
                         pt["size"], pt["size"], pt["color"])

    def _draw_pip(self, fb, game, sy, shake_x, time_i):
        p = game.player
        if p["invuln"] > 0 and game.state != "dying" \
                and (int(game.time * 12) % 2) < 1:
            return  # invulnerability blink
        if game.state == "dying" or p["invuln"] > 0.9:
            mode = "hurt"
        elif not p["ground"]:
            mode = "jump" if p["vy"] < -40 else "fall"
        elif abs(p["vx"]) > 12:
            mode = ("run1", "run2")[int(p["anim_t"]) * 10 % 2]
        else:
            mode = "idle"
        face = "" if p["face"] >= 0 else "_L"
        spr = self.bank.get(_PIP_NAMES[(mode, face)])
        x = int(p["x"]) + shake_x
        y = int(p["y"]) - sy
        if spr is None:
            fb.fill_rect(x, y, 12, 14, C_WHITE)
            return
        spr.blit(fb, x, y)

    # ------------------------------------------------------------------
    # HUD & overlays
    # ------------------------------------------------------------------

    def _draw_hud(self, fb, game):
        self.font.draw(fb, game.stage_name, 2, 2, "gold")
        # Score: reformat only when it changes.
        if game.score != self._score_val:
            self._score_val = game.score
            self._score_str = "%05d" % game.score
        self._right(fb, self._score_str, 2, "white")
        gem = self.bank.get("gem_1")
        if gem is not None:
            gem.blit(fb, 2, 11)
        # Gem tally: reformat only when the count changes.
        gt = (game.gems_got, game.gems_total)
        if gt != self._gems_val:
            self._gems_val = gt
            self._gems_str = "%d/%d" % gt
        self.font.draw(fb, self._gems_str, 12, 12, "cyan")
        if game.falls > 0:
            if game.falls != self._falls_val:
                self._falls_val = game.falls
                self._falls_str = "FALLS %d" % game.falls
            self._right(fb, self._falls_str, 12, "silver")

    def _draw_clear(self, fb, game):
        self._panel(fb, 14, 38, 100, 34)
        self._center(fb, "STAGE CLEAR!", 44, "gold")
        self._center(fb, "+200", 58, "cyan")
        if game.gems_got == game.gems_total:
            self.font.center(fb, "PERFECT GEMS!", 70, "pink")

    def _draw_paused(self, fb, game):
        self._panel(fb, 14, 28, 100, 68)
        self._center(fb, "PAUSED", 34, "gold")
        y = 50
        for i, opt in enumerate(game.pause_options):
            color = "cyan" if i == game.pause_idx else "white"
            prefix = "> " if i == game.pause_idx else "  "
            self.font.center(fb, prefix + opt, y, color)
            y += 12
        self._center(fb, "A SELECT", 88, "silver")

    def _draw_title(self, fb, game):
        t = int(game.time)
        self._tile_bg(fb, "bg_sunset", t * 7)
        logo = self.bank.get("logo")
        if logo is not None:
            logo.blit(fb, 0, 9)
        pip = self.bank.get("title_pip")
        if pip is not None:
            bob = (_SIN[int(int(game.time * 2.2) * _AI) & 255] * 3) >> 8
            pip.blit(fb, 46, 34 + bob)
        stage = game.title_stage
        if stage != self._title_stage_val:
            self._title_stage_val = stage
            self._title_stage_str = "< STAGE %d/23 >" % (stage + 1)
        self._center(fb, self._title_stage_str, 78, "cyan")
        self._center(fb, STAGE_NAMES[stage], 88, "gold")
        if (int(game.time * 8) % 10) < 6:
            self._center(fb, "PRESS A TO CLIMB", 100, "white")
        best = game.best_score
        if best > 0:
            if best != self._title_best_val:
                self._title_best_val = best
                self._title_best_str = "BEST %05d" % best
            self._center(fb, self._title_best_str, 112, "silver")
        else:
            self._title_best_val = -1
            self._center(fb, "LB/RB STAGE - A JUMP", 112, "silver")

    def _draw_victory(self, fb, game):
        self._tile_bg(fb, "bg_summit", int(game.time) * 5)
        self._draw_particles(fb, game, int(game.camera))
        self._panel(fb, 12, 22, 104, 74)
        self._center(fb, "SUMMIT REACHED!", 28, "gold")
        if self._vic_strs is None:
            self._vic_strs = (
                "%05d" % game.score,
                "GEMS %d/%d" % (game.gems_run, game.gems_possible_run),
                "FALLS %d" % game.falls,
                "%05d" % game.best_score,
            )
        self._center(fb, self._vic_strs[0], 44, "white")
        self._center(fb, self._vic_strs[1], 56, "cyan")
        self._center(fb, self._vic_strs[2], 68, "silver")
        if game.new_best:
            if (int(game.time * 30) % 20) < 14:
                self._center(fb, "NEW BEST!", 80, "pink")
        else:
            self._center(fb, "BEST " + self._vic_strs[3], 80, "gold")
        self._center(fb, "PRESS A", 90, "white")

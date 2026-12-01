# 128x128 RGB565 Renderer for Dig-Dug on Thumby Color

import random
import engine_draw

try:
    import framebuf
except ImportError:
    framebuf = None

from constants import (
    SCREEN_W,
    SCREEN_H,
    HUD_H,
    SKY_Y,
    SKY_H,
    SURFACE_Y,
    DIRT_Y,
    DIRT_H,
    STRATA_H,
    SUB_W,
    SUB_H,
    DIR_RIGHT,
    DIR_DOWN,
    DIR_LEFT,
    DIR_UP,
    DIR_DX,
    DIR_DY,
    BLACK,
    WHITE,
    RED,
    ORANGE,
    YELLOW,
    GOLD,
    GREEN,
    CYAN,
    BLUE,
    GREY,
    PALETTE_MODE_NAMES,
    get_strata_scheme,
)
from sprites import SpriteBank, draw_mini_text, mini_text_width

# Pixel-art block logo for "DIG DUG" on the Title Marquee (37x7 bitmap)
LOGO_BITMAP = (
    "DDD..III..GGG....DDD..U..U..GGG.",
    "D..D..I..G.......D..D.U..U.G....",
    "D..D..I..G.GG....D..D.U..U.G.GG.",
    "D..D..I..G..G....D..D.U..U.G..G.",
    "DDD..III..GGG....DDD...UU...GGG.",
)


class Renderer:
    def __init__(self):
        self.sprites = SpriteBank()
        self._last_palette_key = None
        self._terrain_buf = None
        self._terrain_fb = None
        if framebuf is not None:
            self._terrain_buf = bytearray(SCREEN_W * DIRT_H * 2)
            self._terrain_fb = framebuf.FrameBuffer(
                self._terrain_buf, SCREEN_W, DIRT_H, framebuf.RGB565
            )

    def _text_w(self, s, spacing=1.0):
        if not s:
            return 0
        return int(len(s) * 5 + max(0, len(s) - 1) * spacing)

    def _draw_text(self, s, x, y, color, spacing=1.0, opacity=1.0):
        engine_draw.text(
            None, s, color, float(x), float(y), float(spacing), 1.0, float(opacity)
        )

    def _draw_centered_text(self, s, y, color, spacing=1.0, opacity=1.0):
        w = self._text_w(s, spacing)
        x = (SCREEN_W - w) * 0.5
        self._draw_text(s, x, y, color, spacing, opacity)

    # ------------------------------------------------------------------
    # Offscreen Progressive Tunnel & 4-Layer Dirt Terrain Buffer
    # ------------------------------------------------------------------
    def _rebuild_terrain_fb(self, game, scheme):
        tfb = self._terrain_fb
        if tfb is None:
            return
        layers = scheme["layers"]
        specks = scheme["specks"]

        # Paint 4 strata (28px each) + wavy strata boundary & deterministic arcade dirt speckles
        for i in range(4):
            y0 = i * STRATA_H
            tfb.fill_rect(0, y0, SCREEN_W, STRATA_H, layers[i])
            if i > 0:
                # Subtle organic 1px wave along stratum border
                prev_col = layers[i - 1]
                cur_col = layers[i]
                for x in range(0, SCREEN_W, 4):
                    if ((x >> 2) & 1) == 0:
                        tfb.hline(x, y0 - 1, 3, cur_col)
                    else:
                        tfb.hline(x, y0, 3, prev_col)

        # Deterministic dirt texture speckles
        for i in range(4):
            y0 = i * STRATA_H
            sp = specks[i]
            for ry in range(1, STRATA_H - 1, 3):
                py = y0 + ry
                off = (py * 7) % 11
                for px in range(off, SCREEN_W, 11):
                    tfb.pixel(px, py, sp)
                    if px + 5 < SCREEN_W and py + 1 < DIRT_H:
                        tfb.pixel(px + 5, py + 1, sp)

        # Re-carve all open sub_dirt regions (preserves tunnels across live palette switches!)
        sub = game.sub_dirt
        for sy in range(SUB_H):
            rbase = sy * SUB_W
            py = sy * 2
            for sx in range(SUB_W):
                if sub[rbase + sx] == 0:
                    px = sx * 2
                    tfb.fill_rect(px, py, 2, 2, BLACK)
                    # Rounded tunnel shoulder trim
                    if px > 0 and py > 0 and px < SCREEN_W - 2 and py < DIRT_H - 2:
                        tfb.fill_rect(px - 1, py, 4, 2, BLACK)
                        tfb.fill_rect(px, py - 1, 2, 4, BLACK)

    def _apply_carve_punch(self, cx, cy):
        """Punch a smooth 9x9 rounded octagonal tunnel section into _terrain_fb."""
        tfb = self._terrain_fb
        if tfb is None:
            return
        ty = cy - DIRT_Y
        if ty < -5 or ty >= DIRT_H + 5:
            return

        x1 = max(0, cx - 3)
        x2 = min(SCREEN_W, cx + 4)
        y1 = max(0, ty - 4)
        y2 = min(DIRT_H, ty + 5)
        if x2 > x1 and y2 > y1:
            tfb.fill_rect(x1, y1, x2 - x1, y2 - y1, BLACK)

        xa1 = max(0, cx - 4)
        xa2 = min(SCREEN_W, cx + 5)
        ya1 = max(0, ty - 3)
        ya2 = min(DIRT_H, ty + 4)
        if xa2 > xa1 and ya2 > ya1:
            tfb.fill_rect(xa1, ya1, xa2 - xa1, ya2 - ya1, BLACK)

    def _draw_terrain(self, fb, game, scheme, sx, sy):
        pal_key = (game.round_num, game.palette_mode)
        if game.terrain_DirtyFull or pal_key != self._last_palette_key:
            self._rebuild_terrain_fb(game, scheme)
            game.terrain_DirtyFull = False
            game.carve_events = []
            self._last_palette_key = pal_key
        elif game.carve_events:
            for cx, cy in game.carve_events:
                self._apply_carve_punch(cx, cy)
            game.carve_events = []

        # Sky background + sunlit surface grass line (broken where vertical shafts open!)
        fb.fill_rect(0, SKY_Y, SCREEN_W, SKY_H, scheme["sky"])
        grass_col = scheme["grass"]
        sub = game.sub_dirt
        for sx_tile in range(SUB_W):
            if sub[sx_tile] != 0:
                fb.hline(sx_tile * 2, DIRT_Y - 1, 2, grass_col)

        if self._terrain_fb is not None and hasattr(fb, "blit"):
            fb.blit(self._terrain_fb, sx, DIRT_Y + sy)
        else:
            # Pure-Python mock fallback
            layers = scheme["layers"]
            for i in range(4):
                fb.fill_rect(0, DIRT_Y + i * STRATA_H, SCREEN_W, STRATA_H, layers[i])
            for row_s in range(SUB_H):
                rbase = row_s * SUB_W
                py = DIRT_Y + row_s * 2
                for col_s in range(SUB_W):
                    if not sub[rbase + col_s]:
                        fb.fill_rect(col_s * 2, py, 2, 2, BLACK)

    # ------------------------------------------------------------------
    # HUD, Flowers, Harpoon, Entities & Effects
    # ------------------------------------------------------------------
    def _draw_hud_and_sky_decor(self, fb, game):
        # Top 7px black arcade score bar
        fb.fill_rect(0, 0, SCREEN_W, HUD_H, BLACK)
        draw_mini_text(fb, "1UP", 2, 1, RED)
        s_str = "%06d" % min(999999, game.score)
        draw_mini_text(fb, s_str, 17, 1, WHITE)

        draw_mini_text(fb, "HI", 74, 1, RED)
        hi_str = "%06d" % min(999999, game.high_score)
        draw_mini_text(fb, hi_str, 85, 1, GOLD)

        # Extra life helmet icons on left side of sky (show remaining extra lives)
        if not game.demo_mode:
            extra_icons = max(0, min(5, game.lives - 1))
            for i in range(extra_icons):
                self.sprites.life_icon.draw(fb, 2 + i * 7, SKY_Y + 2)

        # Authentic Namco Round Flowers on right side of sky (Big=10, Small=1)
        r = max(1, game.round_num)
        big_cnt = min(5, r // 10)
        small_cnt = r % 10
        fx = SCREEN_W - 3
        for _ in range(small_cnt):
            fx -= 5
            if fx < 44:
                break
            self.sprites.flower_small.draw(fb, fx, SKY_Y + 1)
            fx -= 1
        for _ in range(big_cnt):
            fx -= 7
            if fx < 40:
                break
            self.sprites.flower_big.draw(fb, fx, SKY_Y)
            fx -= 1

    def _draw_harpoon(self, fb, game, sx, sy):
        dd = game.player
        if not dd.alive:
            return

        if dd.latched_enemy is not None:
            tx = int(dd.latched_enemy.x) + sx
            ty = int(dd.latched_enemy.y) + sy
        elif dd.harpoon_active and dd.harpoon_len > 1.0:
            tx = int(dd.x + DIR_DX[dd.harpoon_dir] * dd.harpoon_len) + sx
            ty = int(dd.y + DIR_DY[dd.harpoon_dir] * dd.harpoon_len) + sy
        else:
            return

        ox = int(dd.x) + sx
        oy = int(dd.y) + sy
        dx = tx - ox
        dy = ty - oy
        steps = max(1, max(abs(dx), abs(dy)))

        # Striped red/white air hose
        for i in range(2, steps + 1):
            px = ox + int((dx * i) / steps)
            py = oy + int((dy * i) / steps)
            col = RED if ((i >> 1) & 1) == 0 else WHITE
            fb.pixel(px, py, col)

        # Barbed yellow harpoon head
        fb.pixel(tx, ty, YELLOW)
        if abs(dx) >= abs(dy):
            sgn = 1 if dx >= 0 else -1
            fb.pixel(tx - sgn, ty - 1, YELLOW)
            fb.pixel(tx - sgn, ty + 1, YELLOW)
        else:
            sgn = 1 if dy >= 0 else -1
            fb.pixel(tx - 1, ty - sgn, YELLOW)
            fb.pixel(tx + 1, ty - sgn, YELLOW)

    def _draw_vegetable(self, fb, game, sx, sy):
        veg = game.veggie
        if veg is None:
            return
        if veg.ttl < 2.0 and (int(veg.ttl * 10.0) % 2 == 0):
            return
        spr = self.sprites.veggies.get(veg.kind)
        if spr is not None:
            spr.draw(fb, int(veg.x) - spr.w // 2 + sx, int(veg.y) - spr.h // 2 + sy)

    def _draw_rocks(self, fb, game, sx, sy):
        for r in game.rocks:
            if r.state == "done":
                continue
            wx = 0
            if r.state == "wobble":
                wx = 1 if (int(r.timer * 24.0) % 2 == 0) else -1
            rx = int(r.x) - 5 + wx + sx
            ry = int(r.y) - 5 + sy
            if r.state in ("idle", "wobble", "falling"):
                self.sprites.rock_idle.draw(fb, rx, ry)
            elif r.state == "cracked":
                if r.timer > 0.18:
                    self.sprites.rock_crack.draw(fb, rx, ry)
                else:
                    self.sprites.rock_rubble.draw(fb, rx, ry + 1)

    def _draw_enemies(self, fb, game, sx, sy):
        for e in game.enemies:
            if e.state == "dead":
                continue

            ex = int(e.x) + sx
            ey = int(e.y) + sy

            if e.state == "crushed_by_rock":
                spr = self.sprites.pooka_squish if e.kind == "pooka" else self.sprites.fygar_squish
                spr.draw(fb, ex - spr.w // 2, ey - spr.h // 2)
                continue

            if e.state == "popping":
                spr = self.sprites.pooka_inf[3] if e.kind == "pooka" else self.sprites.fygar_inf[3]
                spr.draw(fb, ex - spr.w // 2, ey - spr.h // 2)
                continue

            if e.inflate > 0:
                idx = min(2, e.inflate - 1)
                spr = self.sprites.pooka_inf[idx] if e.kind == "pooka" else self.sprites.fygar_inf[idx]
                spr.draw(fb, ex - spr.w // 2, ey - spr.h // 2)
                continue

            frame = int(e.anim_t) & 1

            if e.state == "ghost":
                spr = self.sprites.pooka_ghost[frame] if e.kind == "pooka" else self.sprites.fygar_ghost[frame]
                spr.draw(fb, ex - spr.w // 2, ey - spr.h // 2)
                continue

            if e.kind == "fygar":
                if e.state == "fire_warn":
                    if int(game.elapsed * 20.0) & 1:
                        spr = self.sprites.fygar_warn_r if e.facing_lr == DIR_RIGHT else self.sprites.fygar_warn_l
                    else:
                        spr = (
                            self.sprites.fygar_walk_r[0]
                            if e.facing_lr == DIR_RIGHT
                            else self.sprites.fygar_walk_l[0]
                        )
                    spr.draw(fb, ex - 5, ey - 5)
                    continue

                if e.state == "firing":
                    # Draw flame segments first, then Fygar
                    reach = e.fire_reach_px
                    segs = self.sprites.fire_r if e.facing_lr == DIR_RIGHT else self.sprites.fire_l
                    sgn = 1 if e.facing_lr == DIR_RIGHT else -1
                    n_segs = 1 if reach <= 8.5 else (2 if reach <= 16.5 else 3)
                    for si in range(n_segs):
                        seg_spr = segs[2] if si == n_segs - 1 else segs[min(1, si)]
                        fx = (ex + 4 + si * 8) if sgn > 0 else (ex - 12 - si * 8)
                        fy = ey - 4 + ((int(game.elapsed * 30.0) + si) % 2)
                        seg_spr.draw(fb, fx, fy)
                    spr = self.sprites.fygar_warn_r if e.facing_lr == DIR_RIGHT else self.sprites.fygar_warn_l
                    spr.draw(fb, ex - 5, ey - 5)
                    continue

                spr = (
                    self.sprites.fygar_walk_r[frame]
                    if e.facing_lr == DIR_RIGHT
                    else self.sprites.fygar_walk_l[frame]
                )
                spr.draw(fb, ex - 5, ey - 5)
            else:
                spr = (
                    self.sprites.pooka_walk_r[frame]
                    if e.facing_lr == DIR_RIGHT
                    else self.sprites.pooka_walk_l[frame]
                )
                spr.draw(fb, ex - 5, ey - 5)

    def _draw_player(self, fb, game, sx, sy):
        dd = game.player
        px = int(dd.x) + sx
        py = int(dd.y) + sy

        if not dd.alive:
            if dd.crushed:
                self.sprites.dd_squish.draw(fb, px - 5, py - 2)
            else:
                idx = min(2, int(dd.death_t * 3.2))
                if dd.death_t < 0.98 or (int(dd.death_t * 16.0) & 1):
                    self.sprites.dd_hit[idx].draw(fb, px - 5, py - 5)
            return

        if dd.latched_enemy is not None:
            pframe = 1 if dd.pump_anim_t > 0.0 else 0
            spr = self.sprites.dd_pump[dd.dir][pframe]
        elif dd.is_digging:
            frame = int(dd.anim_t) & 1
            spr = self.sprites.dd_dig[dd.dir][frame]
        else:
            frame = (int(dd.anim_t) & 1) if dd.is_moving else 0
            spr = self.sprites.dd_walk[dd.dir][frame]

        spr.draw(fb, px - 5, py - 5)

    def _draw_effects(self, fb, game, sx, sy):
        for pt in game.particles:
            px = int(pt.x) + sx
            py = int(pt.y) + sy
            if 0 <= px < SCREEN_W - pt.size and 0 <= py < SCREEN_H - pt.size:
                fb.fill_rect(px, py, pt.size, pt.size, pt.color)

        for pop in game.popups:
            tw = mini_text_width(pop.text)
            tx = max(1, min(SCREEN_W - tw - 1, int(pop.x - tw * 0.5) + sx))
            ty = max(SKY_Y + 1, min(SCREEN_H - 6, int(pop.y) + sy))
            draw_mini_text(fb, pop.text, tx, ty, pop.color, BLACK)

    def _draw_phase_banners(self, fb, game):
        if game.demo_mode or game.state != "playing":
            return

        if game.phase == "ready":
            engine_draw.rect(BLACK, 24, 50, 80, 26, False, 0.85)
            fb.rect(24, 50, 80, 26, GOLD)
            self._draw_centered_text("PLAYER 1", 54, CYAN, 1.0, 1.0)
            self._draw_centered_text("ROUND " + str(game.round_num), 65, YELLOW, 1.0, 1.0)
        elif game.phase == "round_clear":
            engine_draw.rect(BLACK, 16, 52, 96, 22, False, 0.85)
            fb.rect(16, 52, 96, 22, GREEN)
            self._draw_centered_text("ROUND CLEAR!", 60, GOLD, 1.0, 1.0)
        elif game.hurry_banner_t > 0.0 and (int(game.hurry_banner_t * 10.0) & 1):
            engine_draw.rect(BLACK, 28, 22, 72, 13, False, 0.82)
            fb.rect(28, 22, 72, 13, RED)
            self._draw_centered_text("HURRY UP!", 25, YELLOW, 1.0, 1.0)

    # ------------------------------------------------------------------
    # Title Marquee, Options, Pause & Game Over Overlays
    # ------------------------------------------------------------------
    def _draw_logo(self, fb, top_y):
        # Scale 32x5 pixel logo 3x wide x 2x tall -> 96x10 centered!
        rows = LOGO_BITMAP
        w_cells = len(rows[0])
        sx_scale = 3
        sy_scale = 2
        total_w = w_cells * sx_scale
        x0 = (SCREEN_W - total_w) // 2

        # Crisp drop shadow + orange/blue/white classic Dig Dug logo colors
        for ry, row in enumerate(rows):
            py = top_y + ry * sy_scale
            for rx, ch in enumerate(row):
                if ch == ".":
                    continue
                px = x0 + rx * sx_scale
                fb.fill_rect(px + 1, py + 1, sx_scale, sy_scale, RED)
                col = WHITE if ry < 2 else CYAN
                if ch in ("D", "G") and ry >= 3:
                    col = GOLD
                fb.fill_rect(px, py, sx_scale, sy_scale, col)

    def _draw_title_overlay(self, fb, game):
        engine_draw.rect(BLACK, 6, 12, 116, 108, False, 0.76)
        fb.rect(6, 12, 116, 108, GOLD)
        fb.rect(8, 14, 112, 104, RED)

        self._draw_logo(fb, 20)
        draw_mini_text(fb, "THUMBY COLOR EDITION", 24, 33, ORANGE)
        fb.hline(14, 40, 100, RED)

        items = (
            "START 1P GAME",
            "ROUND: " + str(game.selected_start_round),
            "OPTIONS",
            "EXIT TO OS",
        )
        y0 = 45
        for i, label in enumerate(items):
            ry = y0 + i * 14
            sel = (i == game.title_idx)
            if sel:
                fb.fill_rect(14, ry - 1, 100, 11, BLUE)
                fb.rect(14, ry - 1, 100, 11, YELLOW)
                self._draw_text(">", 17, ry + 1, YELLOW, 0.0, 1.0)
                self._draw_text(label, 25, ry + 1, WHITE, 1.0, 1.0)
            else:
                self._draw_text(label, 25, ry + 1, GREY, 1.0, 1.0)

        # Footer pill: palette switcher + best round
        fb.fill_rect(12, 104, 104, 11, BLACK)
        fb.rect(12, 104, 104, 11, ORANGE)
        pal_name = PALETTE_MODE_NAMES[game.palette_mode]
        footer = "LB/RB:" + pal_name + "  BEST:R" + str(game.best_round)
        tw = mini_text_width(footer)
        draw_mini_text(fb, footer, (SCREEN_W - tw) // 2, 107, GOLD)

    def _draw_options_overlay(self, fb, game):
        engine_draw.rect(BLACK, 5, 10, 118, 110, False, 0.86)
        fb.rect(5, 10, 118, 110, GOLD)
        self._draw_centered_text("OPTIONS", 15, YELLOW, 1.0, 1.0)
        fb.hline(13, 24, 102, RED)

        snd = "ON" if game.ah.sound_on else "OFF"
        rmb = "ON" if game.ah.rumble_on else "OFF"
        diff = "HARD" if game.difficulty >= 1 else "NORM"
        pal = PALETTE_MODE_NAMES[game.palette_mode]
        rows = (
            ("PALETTE", pal),
            ("DIFFICULTY", diff),
            ("LIVES", str(game.start_lives)),
            ("SOUND", snd),
            ("RUMBLE", rmb),
            ("BACK", ""),
        )
        y0 = 29
        for i, (k, v) in enumerate(rows):
            ry = y0 + i * 13
            sel = (i == game.opt_idx)
            if sel:
                fb.fill_rect(10, ry - 1, 108, 11, BLUE)
                fb.rect(10, ry - 1, 108, 11, YELLOW)
            self._draw_text(k, 14, ry + 1, WHITE if sel else GREY, 1.0, 1.0)
            if v:
                vw = self._text_w(v, 1.0)
                self._draw_text(v, 114 - vw, ry + 1, GOLD if sel else CYAN, 1.0, 1.0)

        hi_line = "HI SCORE: " + str(game.high_score)
        tw = mini_text_width(hi_line)
        draw_mini_text(fb, hi_line, (SCREEN_W - tw) // 2, 110, GOLD)

    def _draw_pause_overlay(self, fb, game):
        engine_draw.rect(BLACK, 12, 18, 104, 94, False, 0.85)
        fb.rect(12, 18, 104, 94, GOLD)
        self._draw_centered_text("PAUSED", 23, YELLOW, 1.0, 1.0)
        fb.hline(20, 32, 88, RED)

        snd = "ON" if game.ah.sound_on else "OFF"
        rmb = "ON" if game.ah.rumble_on else "OFF"
        pal = PALETTE_MODE_NAMES[game.palette_mode]
        items = (
            "RESUME",
            "RESTART",
            "PAL:" + pal,
            "SOUND:" + snd,
            "RUMBLE:" + rmb,
            "TITLE MENU",
        )
        y0 = 36
        for i, label in enumerate(items):
            ry = y0 + i * 12
            sel = (i == game.pause_idx)
            if sel:
                fb.fill_rect(17, ry - 1, 94, 10, BLUE)
                fb.rect(17, ry - 1, 94, 10, YELLOW)
                self._draw_text(">", 19, ry + 1, YELLOW, 0.0, 1.0)
                self._draw_text(label, 26, ry + 1, WHITE, 1.0, 1.0)
            else:
                self._draw_text(label, 26, ry + 1, GREY, 1.0, 1.0)

    def _draw_gameover_overlay(self, fb, game):
        engine_draw.rect(BLACK, 10, 24, 108, 82, False, 0.86)
        fb.rect(10, 24, 108, 82, RED)
        fb.rect(12, 26, 104, 78, GOLD)

        self._draw_centered_text("GAME OVER", 32, RED, 1.0, 1.0)
        self._draw_centered_text("SCORE " + str(game.score), 46, WHITE, 1.0, 1.0)
        self._draw_centered_text("ROUND " + str(game.round_num), 58, CYAN, 1.0, 1.0)

        if game.score >= game.high_score and game.score > 0:
            self._draw_centered_text("NEW HI SCORE!", 70, GOLD, 1.0, 1.0)
        else:
            self._draw_centered_text("HI " + str(game.high_score), 70, GOLD, 1.0, 1.0)

        fb.hline(20, 81, 88, RED)
        self._draw_centered_text("A: PLAY AGAIN", 85, YELLOW, 1.0, 1.0)
        self._draw_centered_text("B: TITLE MENU", 95, GREY, 1.0, 1.0)

    # ------------------------------------------------------------------
    # Top-Level Frame Render
    # ------------------------------------------------------------------
    def render(self, game):
        fb = engine_draw.back_fb()
        scheme = get_strata_scheme(game.round_num, game.palette_mode)

        sx = 0
        sy = 0
        if game.shake_t > 0.0:
            mag = max(1, int(game.shake_mag))
            sx = random.randint(-mag, mag)
            sy = random.randint(-mag, mag)

        fb.fill(BLACK)
        self._draw_terrain(fb, game, scheme, sx, sy)
        self._draw_hud_and_sky_decor(fb, game)
        self._draw_vegetable(fb, game, sx, sy)
        self._draw_harpoon(fb, game, sx, sy)
        self._draw_enemies(fb, game, sx, sy)
        self._draw_player(fb, game, sx, sy)
        self._draw_rocks(fb, game, sx, sy)
        self._draw_effects(fb, game, sx, sy)
        self._draw_phase_banners(fb, game)

        if game.state == "title":
            self._draw_title_overlay(fb, game)
        elif game.state == "options":
            self._draw_options_overlay(fb, game)
        elif game.state == "paused":
            self._draw_pause_overlay(fb, game)
        elif game.state == "gameover":
            self._draw_gameover_overlay(fb, game)

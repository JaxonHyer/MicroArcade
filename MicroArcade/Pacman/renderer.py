# 128x128 RGB565 Renderer for PAC-MAN on Thumby Color
# Uses pure engine_draw.back_fb() + framebuf for 100% factory & current firmware compatibility.
# Features:
#   - FULL view: entire 28x31 arcade maze at 4x4 px/tile cached in 4-bit GS4_HMSB (6.7 KB!)
#   - ZOOM view: exact 1:1 8x8 px/tile arcade camera follow + smart-quadrant 28x31 mini-radar
#   - Classic Cast Card, Live Attract Demo, 3 Coffee-Break Intermissions, Menus & Pause

import math
import engine_draw

try:
    import framebuf
except ImportError:
    framebuf = None

from constants import (
    SCREEN_W,
    SCREEN_H,
    HUD_H,
    MAZE_COLS,
    MAZE_ROWS,
    FULL_TILE,
    FULL_OX,
    FULL_OY,
    FULL_W,
    FULL_H,
    ZOOM_TILE,
    VIEW_FULL,
    VIEW_NAMES,
    SPEED_MODES,
    THEMES,
    DIR_LEFT,
    DIR_RIGHT,
    GHOST_BLINKY,
    GHOST_NAMES,
    GHOST_NICKNAMES,
    GHOST_COLORS,
    GS_EYES_MAZE,
    GS_EYES_ENTER,
    FRUIT_X,
    FRUIT_Y,
    TUNNEL_ROW,
    DEATH_FREEZE_SEC,
    BLACK,
    WHITE,
    OFF_WHITE,
    GREY,
    DARK_GREY,
    PAC_YELLOW,
    PAC_GOLD,
    BLINKY_RED,
    PINKY_PINK,
    INKY_CYAN,
    CLYDE_ORANGE,
    FRIGHT_BLUE,
    DOT_PEACH,
    RED,
    DARK_RED,
    GREEN,
    GOLD,
    SKY_BLUE,
)
from maze import (
    TILE_WALL,
    TILE_DOOR,
    TILE_EMPTY,
    PELLET_DOT,
    PELLET_ENERGIZER,
    STATIC_TILES,
    tile_at,
)
from sprites import (
    SpriteBank,
    draw_mini_text,
    draw_centered_text,
    mini_text_width,
)

# Optional translucent rect helper (added in Jan 2025 firmware; safe pure-framebuf fallback)
_ED_RECT = getattr(engine_draw, "rect", None)


def _is_wall_like(c, r):
    t = tile_at(c, r)
    return t == TILE_WALL or t == TILE_DOOR


def _is_outer_frame(c, r):
    if r == 0 or r == MAZE_ROWS - 1:
        return True
    if c == 0 or c == MAZE_COLS - 1:
        return r not in (9, 13, 14, 15, 19)
    return False


class Renderer:
    def __init__(self):
        self.sprites = SpriteBank()
        self._last_theme = -1
        self._last_flash = -1
        self._sc_val = -1
        self._sc_str = "000000"
        self._hi_val = -1
        self._hi_str = "000000"
        self._lv_val = -1
        self._lv_str = "L1"
        self._maze_buf = None
        self._maze_fb = None
        self._maze_pal_buf = None
        self._maze_pal_fb = None

        # Zoom-view caches: pre-rendered static wall-tile surfaces + radar wall
        # layer. Without these, the zoom render redraws every wall tile with ~15
        # individual framebuf calls per tile every frame, which inflates frame
        # wall-time past 50ms and triggers the dt clamp -> slow motion.
        self._zoom_tiles = {}
        self._zoom_tile_keys = None
        self._zoom_tiles_key = None
        self._zoom_radar_fb = None
        self._zoom_radar_key = None

        if framebuf is not None and hasattr(framebuf, "GS4_HMSB"):
            # 4-bit indexed 112x120 cached maze surface = only 6,720 bytes!
            self._maze_buf = bytearray((FULL_W * FULL_H) // 2)
            self._maze_fb = framebuf.FrameBuffer(
                self._maze_buf, FULL_W, FULL_H, framebuf.GS4_HMSB
            )
            self._maze_pal_buf = bytearray(16 * 2)
            self._maze_pal_fb = framebuf.FrameBuffer(
                self._maze_pal_buf, 16, 1, framebuf.RGB565
            )
            self._build_full_maze_cache()

    def _build_full_maze_cache(self):
        """Bake rounded double-feel 1980 arcade walls into 4-bit indexed GS4_HMSB surface."""
        mfb = self._maze_fb
        if mfb is None:
            return
        mfb.fill(0)

        # Palette indices:
        #   0 = bg black
        #   1 = primary neon wall stroke
        #   2 = deep inner wall fill
        #   3 = ghost house pink door
        #   4 = bright outer cabinet border accent
        grid = [0] * 16  # 4x4 local scratch reused for every tile

        for r in range(MAZE_ROWS):
            base_y = r * FULL_TILE - 2  # crops top 2px of row 0 & bottom 2px of row 30
            for c in range(MAZE_COLS):
                t = STATIC_TILES[r * MAZE_COLS + c]
                base_x = c * FULL_TILE
                if t == TILE_DOOR:
                    for ly in (1, 2):
                        py = base_y + ly
                        if 0 <= py < FULL_H:
                            mfb.hline(base_x, py, 4, 3)
                    continue
                if t != TILE_WALL:
                    continue

                n = _is_wall_like(c, r - 1)
                s = _is_wall_like(c, r + 1)
                w = _is_wall_like(c - 1, r)
                e = _is_wall_like(c + 1, r)
                nw = _is_wall_like(c - 1, r - 1)
                ne = _is_wall_like(c + 1, r - 1)
                sw = _is_wall_like(c - 1, r + 1)
                se = _is_wall_like(c + 1, r + 1)

                # Fill interior 4x4 with deep fill (2), leave 1px black breathing cushion next to open lanes
                for i in range(16):
                    grid[i] = 2

                if not n:
                    grid[0] = grid[1] = grid[2] = grid[3] = 0
                if not s:
                    grid[12] = grid[13] = grid[14] = grid[15] = 0
                if not w:
                    grid[0] = grid[4] = grid[8] = grid[12] = 0
                if not e:
                    grid[3] = grid[7] = grid[11] = grid[15] = 0

                # Concave corner cushion
                if n and w and not nw:
                    grid[0] = 0
                if n and e and not ne:
                    grid[3] = 0
                if s and w and not sw:
                    grid[12] = 0
                if s and e and not se:
                    grid[15] = 0

                # Round convex corners nicely
                if not n and not w and (s or e):
                    grid[5] = 0
                if not n and not e and (s or w):
                    grid[6] = 0
                if not s and not w and (n or e):
                    grid[9] = 0
                if not s and not e and (n or w):
                    grid[10] = 0

                stroke = 4 if _is_outer_frame(c, r) else 1

                # Crisp outer frame line on top row 0 & bottom row 30 (respect corner cushion)
                if r == 0:
                    for lx in range(4):
                        if grid[8 + lx]:
                            grid[8 + lx] = 4
                elif r == MAZE_ROWS - 1:
                    for lx in range(4):
                        if grid[4 + lx]:
                            grid[4 + lx] = 4

                # Stroke every occupied pixel touching any empty 0 pixel
                for ly in range(4):
                    py = base_y + ly
                    if py < 0 or py >= FULL_H:
                        continue
                    row_off = ly * 4
                    for lx in range(4):
                        val = grid[row_off + lx]
                        if val == 0:
                            continue
                        is_edge = False
                        if ly > 0 and grid[row_off - 4 + lx] == 0:
                            is_edge = True
                        elif ly < 3 and grid[row_off + 4 + lx] == 0:
                            is_edge = True
                        elif lx > 0 and grid[row_off + lx - 1] == 0:
                            is_edge = True
                        elif lx < 3 and grid[row_off + lx + 1] == 0:
                            is_edge = True
                        elif ly == 1 and lx == 1 and (not nw) and (n and w):
                            is_edge = True
                        elif ly == 1 and lx == 2 and (not ne) and (n and e):
                            is_edge = True
                        elif ly == 2 and lx == 1 and (not sw) and (s and w):
                            is_edge = True
                        elif ly == 2 and lx == 2 and (not se) and (s and e):
                            is_edge = True
                        mfb.pixel(base_x + lx, py, stroke if is_edge else val)

    def _sync_palette(self, theme, flash_white):
        pfb = self._maze_pal_fb
        if pfb is None:
            return
        pfb.pixel(0, 0, theme["bg"])
        if flash_white:
            pfb.pixel(1, 0, theme["flash"])
            pfb.pixel(2, 0, theme["flash_in"])
            pfb.pixel(3, 0, WHITE)
            pfb.pixel(4, 0, WHITE)
        else:
            pfb.pixel(1, 0, theme["wall"])
            pfb.pixel(2, 0, theme["wall_in"])
            pfb.pixel(3, 0, theme["door"])
            pfb.pixel(4, 0, theme["wall_hi"])

    # --- Zoom-view static caches -------------------------------------------------
    def _zoom_shape_key(self, c, r):
        """Shape signature for a wall tile: 8 neighbours + outer-frame flag.

        Two wall tiles with the same key render identically, so we can bake each
        unique shape into a single 8x8 surface and blit it instead of redrawing
        ~15 framebuf primitives per tile every frame.
        """
        return (
            _is_wall_like(c, r - 1),
            _is_wall_like(c, r + 1),
            _is_wall_like(c - 1, r),
            _is_wall_like(c + 1, r),
            _is_wall_like(c - 1, r - 1),
            _is_wall_like(c + 1, r - 1),
            _is_wall_like(c - 1, r + 1),
            _is_wall_like(c + 1, r + 1),
            _is_outer_frame(c, r),
        )

    def _build_zoom_tile_cache(self, theme, flash_white):
        """Pre-render every unique zoom wall-tile shape into an 8x8 RGB565 surface.

        Returns (tiles_dict, key_array) where key_array[r*MAZE_COLS+c] is the
        shape key for static wall tiles (None for non-wall cells) so the per-frame
        render loop can blit in one call instead of redrawing each tile.
        """
        if flash_white:
            wcol = theme["flash"]
            wfill = theme["flash_in"]
            whicol = WHITE
        else:
            wcol = theme["wall"]
            wfill = theme["wall_in"]
            whicol = theme["wall_hi"]

        tiles = {}
        key_array = [None] * (MAZE_ROWS * MAZE_COLS)
        for r in range(MAZE_ROWS):
            rbase = r * MAZE_COLS
            for c in range(MAZE_COLS):
                if STATIC_TILES[rbase + c] != TILE_WALL:
                    continue
                key = self._zoom_shape_key(c, r)
                key_array[rbase + c] = key
                if key in tiles:
                    continue
                buf = bytearray(ZOOM_TILE * ZOOM_TILE * 2)
                tfb = framebuf.FrameBuffer(buf, ZOOM_TILE, ZOOM_TILE, framebuf.RGB565)
                self._draw_zoom_wall_tile(tfb, c, r, 0, 0, wcol, wfill, whicol)
                tiles[key] = tfb
        return tiles, key_array

    def _build_zoom_radar_cache(self, theme, flash_white):
        """Pre-render the static 28x31 radar wall layer into one RGB565 surface."""
        r_wall = theme["flash_in"] if flash_white else theme["wall_in"]
        buf = bytearray(MAZE_COLS * MAZE_ROWS * 2)
        rfb = framebuf.FrameBuffer(buf, MAZE_COLS, MAZE_ROWS, framebuf.RGB565)
        rfb.fill(BLACK)
        for r in range(MAZE_ROWS):
            rb = r * MAZE_COLS
            for c in range(MAZE_COLS):
                if STATIC_TILES[rb + c] == TILE_WALL:
                    rfb.pixel(c, r, r_wall)
        return rfb

    def _ensure_zoom_caches(self, theme, flash_white):
        """Rebuild zoom caches only when theme or flash state changes."""
        if framebuf is None:
            return
        key = (id(theme), flash_white)
        if self._zoom_tiles_key == key and self._zoom_radar_key == key:
            return
        tiles, key_array = self._build_zoom_tile_cache(theme, flash_white)
        self._zoom_tiles = tiles
        self._zoom_tile_keys = key_array
        self._zoom_tiles_key = key
        self._zoom_radar_fb = self._build_zoom_radar_cache(theme, flash_white)
        self._zoom_radar_key = key

    def _draw_panel(self, fb, x, y, w, h, border_col, alpha=0.84):
        if _ED_RECT is not None:
            try:
                _ED_RECT(BLACK, x, y, w, h, False, alpha)
            except Exception:
                fb.fill_rect(x, y, w, h, BLACK)
        else:
            fb.fill_rect(x, y, w, h, BLACK)
        fb.rect(x, y, w, h, border_col)

    def _draw_hud(self, fb, game, theme):
        fb.fill_rect(0, 0, SCREEN_W, HUD_H, BLACK)
        # Blink '1UP' gently during active gameplay like the 1980 cabinet!
        show_1up = (
            game.state != "playing"
            or game.phase != "play"
            or (int(game.blink_t * 3.8) & 1) == 0
        )
        if show_1up:
            draw_mini_text(fb, "1UP", 2, 0, theme["hud_accent"])
        sc = game.score if game.score <= 999999 else 999999
        if sc != self._sc_val:
            self._sc_val = sc
            self._sc_str = "%06d" % sc
        draw_mini_text(fb, self._sc_str, 16, 0, WHITE)

        draw_mini_text(fb, "HI", 76, 0, theme["hud_accent"])
        hi = game.high_score if game.high_score <= 999999 else 999999
        if hi != self._hi_val:
            self._hi_val = hi
            self._hi_str = "%06d" % hi
        draw_mini_text(fb, self._hi_str, 86, 0, GOLD)

        lv = game.level if game.level <= 99 else 99
        if lv != self._lv_val:
            self._lv_val = lv
            self._lv_str = "L%d" % lv
        if game.state == "playing" and game.view_mode == VIEW_FULL:
            draw_mini_text(fb, self._lv_str, 50, 0, SKY_BLUE)

    # --- FULL VIEW (Entire 28x31 arcade maze at 4x4 px/tile) ---
    def _render_full_maze(self, fb, game, theme, sx, sy):
        fl = 1 if game.level_flash_white else 0
        if game.theme_idx != self._last_theme or fl != self._last_flash:
            self._sync_palette(theme, game.level_flash_white)
            self._last_theme = game.theme_idx
            self._last_flash = fl

        bg = theme["bg"]
        fb.fill_rect(0, HUD_H, SCREEN_W, SCREEN_H - HUD_H, bg)

        if self._maze_fb is not None and hasattr(fb, "blit"):
            fb.blit(self._maze_fb, FULL_OX + sx, FULL_OY + sy, -1, self._maze_pal_fb)
        else:
            # Pure-Python desktop mock fallback (tools/thumby_color.py)
            wcol = theme["flash"] if game.level_flash_white else theme["wall"]
            dcol = WHITE if game.level_flash_white else theme["door"]
            for r in range(MAZE_ROWS):
                py = FULL_OY - 2 + r * FULL_TILE + sy
                for c in range(MAZE_COLS):
                    t = STATIC_TILES[r * MAZE_COLS + c]
                    px = FULL_OX + c * FULL_TILE + sx
                    if t == TILE_WALL:
                        fb.fill_rect(px + 1, py + 1, 2, 2, wcol)
                    elif t == TILE_DOOR:
                        fb.fill_rect(px, py + 1, 4, 2, dcol)

        # Draw remaining dots & symmetric blinking power pellets (energizers)
        pellets = game.maze.pellets
        dot_col = theme["dot"]
        show_energizer = (
            game.phase in ("intro", "ready")
            or (int(game.blink_t * 6.5) & 1) == 0
        )
        base_ox = FULL_OX + sx
        base_oy = FULL_OY - 2 + sy

        for r in range(1, MAZE_ROWS - 1):
            rbase = r * MAZE_COLS
            cy = base_oy + r * 4 + 2
            for c in range(1, MAZE_COLS - 1):
                pk = pellets[rbase + c]
                if pk == PELLET_DOT:
                    cx = base_ox + c * 4 + 1
                    fb.pixel(cx, cy, dot_col)
                    fb.pixel(cx + 1, cy, dot_col)
                elif pk == PELLET_ENERGIZER and show_energizer:
                    cx = base_ox + c * 4
                    ey = base_oy + r * 4
                    fb.fill_rect(cx + 1, ey, 2, 4, dot_col)
                    fb.fill_rect(cx, ey + 1, 4, 2, dot_col)

        # Subtle warp tunnel entry arrows in margins
        if (int(game.blink_t * 2.5) & 1) == 0:
            ty = base_oy + TUNNEL_ROW * 4 + 1
            fb.pixel(2, ty, DARK_GREY)
            fb.pixel(3, ty - 1, DARK_GREY)
            fb.pixel(3, ty + 1, DARK_GREY)
            fb.pixel(125, ty, DARK_GREY)
            fb.pixel(124, ty - 1, DARK_GREY)
            fb.pixel(124, ty + 1, DARK_GREY)

        # Bonus Fruit beneath ghost house
        if game.fruit_active:
            fsurf = self.sprites.fruits7.get(game.fruit_key)
            if fsurf is not None:
                fx = int(base_ox + FRUIT_X * 4.0 - 0.5) - 3
                fy = int(base_oy + FRUIT_Y * 4.0 - 0.5) - 3
                fsurf.draw(fb, fx, fy)

        # In-maze arcade banners: PLAYER ONE / READY!
        if game.state == "playing":
            if game.phase == "intro":
                if not game.actors_visible_in_intro:
                    draw_centered_text(fb, "PLAYER ONE", base_oy + 11 * 4, INKY_CYAN)
                draw_centered_text(fb, "READY!", base_oy + 17 * 4, PAC_YELLOW)
            elif game.phase == "ready":
                draw_centered_text(fb, "READY!", base_oy + 17 * 4, PAC_YELLOW)

        # Actors (Pac-Man + 4 Ghosts) centered cleanly inside 6px black lanes
        if game.actors_visible_in_intro:
            hide_pac = game.phase == "eat_freeze"
            px = int(base_ox + game.pac.x * 4.0 - 0.5)
            py = int(base_oy + game.pac.y * 4.0 - 0.5)
            if game.phase == "dying":
                if game.phase_t < DEATH_FREEZE_SEC:
                    self.sprites.draw_pacman_7(fb, px, py, game.pac.dir, game.pac.mouth_phase)
                else:
                    frames = self.sprites.pac7_death
                    fi = int(game.death_progress * len(frames))
                    if fi >= len(frames):
                        fi = len(frames) - 1
                    frames[fi].draw(fb, px - 3, py - 3)
            elif game.phase == "level_clear":
                self.sprites.pac7_closed.draw(fb, px - 3, py - 3)
            elif not hide_pac:
                self.sprites.draw_pacman_7(fb, px, py, game.pac.dir, game.pac.mouth_phase)

            show_ghosts = not (
                (game.phase == "dying" and game.phase_t >= DEATH_FREEZE_SEC)
                or game.phase == "level_clear"
            )
            if show_ghosts:
                flash_w = game.is_fright_flashing_white()
                for g in game.ghosts:
                    if game.phase == "eat_freeze" and g.gid == game.eaten_ghost_id:
                        continue
                    gx = int(base_ox + g.x * 4.0 - 0.5)
                    gy = int(base_oy + g.y * 4.0 - 0.5)
                    eyes_only = (g.state == GS_EYES_MAZE or g.state == GS_EYES_ENTER)
                    self.sprites.draw_ghost_7(
                        fb, gx, gy, g.gid, g.dir, g.anim_t, g.frightened, flash_w, eyes_only
                    )

        # Floating score popups (200/400/800/1600 & fruit points)
        for p in game.popups:
            tw = mini_text_width(p.text)
            px = int(base_ox + p.x * 4.0) - tw // 2
            py = int(base_oy + p.y * 4.0) - 2
            if px < 1:
                px = 1
            elif px + tw > SCREEN_W - 1:
                px = SCREEN_W - 1 - tw
            draw_mini_text(fb, p.text, px, py, p.color)

        # Side trays (masked slightly so tunnel wrap stays crisp!)
        self._draw_side_trays(fb, game, theme)

    def _draw_side_trays(self, fb, game, theme):
        # Left margin (x=0..7): stacked Pac-Man lives at bottom-left
        extra_lives = max(0, game.lives - 1) if game.state == "playing" else 0
        shown = extra_lives if extra_lives <= 6 else 6
        for i in range(shown):
            ly = 119 - i * 7
            self.sprites.life5.draw(fb, 1, ly)
        if extra_lives > 6:
            draw_mini_text(fb, "+", 2, 119 - 6 * 7, PAC_YELLOW)

        # Left-top (y=12..46): vertical Frightened countdown bar when active!
        if game.fright_timer > 0.0 and game.fright_duration > 0.0:
            ratio = game.fright_timer / game.fright_duration
            bar_h = max(1, int(ratio * 34.0))
            bcol = WHITE if game.is_fright_flashing_white() else FRIGHT_BLUE
            fb.rect(2, 12, 4, 36, DARK_GREY)
            fb.fill_rect(3, 13 + (34 - bar_h), 2, bar_h, bcol)
        elif game.elroy_stage > 0 and game.state == "playing":
            # Subtle pulsing red Cruise Elroy indicator pip!
            if (int(game.blink_t * (8.0 if game.elroy_stage == 2 else 4.0)) & 1) == 0:
                fb.fill_rect(2, 14, 4, 4, BLINKY_RED)
                if game.elroy_stage == 2:
                    fb.fill_rect(2, 20, 4, 4, PAC_YELLOW)

        # Right margin (x=120..127): up to 7 bonus fruit history icons!
        hist = game.get_fruit_history()
        for i, fkey in enumerate(hist):
            surf = self.sprites.fruits7.get(fkey)
            if surf is not None:
                fy = 118 - i * 8
                surf.draw(fb, 121, fy)

        # Right-top: tiny badge indicating full view & live level fruit highlight
        if game.fruit_active and (int(game.blink_t * 6.0) & 1) == 0:
            fb.fill_rect(122, 14, 4, 4, GOLD)

    # --- ZOOM VIEW (Exact 1:1 8x8 px/tile arcade scale + smart mini-radar!) ---
    def _draw_zoom_wall_tile(self, fb, c, r, px, py, wcol, wfill, whicol):
        n = _is_wall_like(c, r - 1)
        s = _is_wall_like(c, r + 1)
        w = _is_wall_like(c - 1, r)
        e = _is_wall_like(c + 1, r)
        nw = _is_wall_like(c - 1, r - 1)
        ne = _is_wall_like(c + 1, r - 1)
        sw = _is_wall_like(c - 1, r + 1)
        se = _is_wall_like(c + 1, r + 1)

        # 2px breathing cushion next to open lanes -> 12px wide crisp black corridors for 13x13 sprites!
        x0 = 0 if w else 2
        x1 = 8 if e else 6
        y0 = 0 if n else 2
        y1 = 8 if s else 6
        if x1 > x0 and y1 > y0:
            fb.fill_rect(px + x0, py + y0, x1 - x0, y1 - y0, wfill)

        col = whicol if _is_outer_frame(c, r) else wcol
        if not n:
            fb.hline(px + x0, py + y0, x1 - x0, col)
            if y1 - y0 >= 3 and _is_outer_frame(c, r):
                fb.hline(px + x0, py + y0 + 2, x1 - x0, wcol)
        if not s:
            fb.hline(px + x0, py + y1 - 1, x1 - x0, col)
            if y1 - y0 >= 3 and _is_outer_frame(c, r):
                fb.hline(px + x0, py + y1 - 3, x1 - x0, wcol)
        if not w:
            fb.vline(px + x0, py + y0, y1 - y0, col)
            if x1 - x0 >= 3 and _is_outer_frame(c, r):
                fb.vline(px + x0 + 2, py + y0, y1 - y0, wcol)
        if not e:
            fb.vline(px + x1 - 1, py + y0, y1 - y0, col)
            if x1 - x0 >= 3 and _is_outer_frame(c, r):
                fb.vline(px + x1 - 3, py + y0, y1 - y0, wcol)

        # Round convex corners
        bg = BLACK
        if not n and not w:
            fb.pixel(px + x0, py + y0, bg)
            fb.pixel(px + x0 + 1, py + y0 + 1, col)
        if not n and not e:
            fb.pixel(px + x1 - 1, py + y0, bg)
            fb.pixel(px + x1 - 2, py + y0 + 1, col)
        if not s and not w:
            fb.pixel(px + x0, py + y1 - 1, bg)
            fb.pixel(px + x0 + 1, py + y1 - 2, col)
        if not s and not e:
            fb.pixel(px + x1 - 1, py + y1 - 1, bg)
            fb.pixel(px + x1 - 2, py + y1 - 2, col)

        # Concave corner inner notch
        if n and w and not nw:
            fb.fill_rect(px, py, 2, 2, bg)
            fb.pixel(px + 2, py + 1, col)
            fb.pixel(px + 1, py + 2, col)
            fb.pixel(px + 2, py + 2, col)
        if n and e and not ne:
            fb.fill_rect(px + 6, py, 2, 2, bg)
            fb.pixel(px + 5, py + 1, col)
            fb.pixel(px + 6, py + 2, col)
            fb.pixel(px + 5, py + 2, col)
        if s and w and not sw:
            fb.fill_rect(px, py + 6, 2, 2, bg)
            fb.pixel(px + 2, py + 6, col)
            fb.pixel(px + 1, py + 5, col)
            fb.pixel(px + 2, py + 5, col)
        if s and e and not se:
            fb.fill_rect(px + 6, py + 6, 2, 2, bg)
            fb.pixel(px + 5, py + 6, col)
            fb.pixel(px + 6, py + 5, col)
            fb.pixel(px + 5, py + 5, col)

    def _render_zoom_maze(self, fb, game, theme, sx, sy):
        vp_y = HUD_H
        vp_h = SCREEN_H - HUD_H - 7  # 115 px viewport + 7 px classic bottom arcade bar
        fb.fill_rect(0, vp_y, SCREEN_W, SCREEN_H - vp_y, theme["bg"])

        # Clamp camera cleanly inside maze bounds while keeping generous framing
        world_w = MAZE_COLS * ZOOM_TILE  # 224
        world_h = MAZE_ROWS * ZOOM_TILE  # 248
        cam_px = int(game.cam_x * ZOOM_TILE) - SCREEN_W // 2
        cam_py = int(game.cam_y * ZOOM_TILE) - vp_h // 2
        if cam_px < 0:
            cam_px = 0
        elif cam_px > world_w - SCREEN_W:
            cam_px = world_w - SCREEN_W
        if cam_py < 0:
            cam_py = 0
        elif cam_py > world_h - vp_h:
            cam_py = world_h - vp_h

        ox = -cam_px + sx
        oy = vp_y - cam_py + sy

        c0 = max(0, (cam_px // ZOOM_TILE) - 1)
        c1 = min(MAZE_COLS - 1, ((cam_px + SCREEN_W) // ZOOM_TILE) + 1)
        r0 = max(0, (cam_py // ZOOM_TILE) - 1)
        r1 = min(MAZE_ROWS - 1, ((cam_py + vp_h) // ZOOM_TILE) + 1)

        if game.level_flash_white:
            wcol = theme["flash"]
            wfill = theme["flash_in"]
            whicol = WHITE
            dcol = WHITE
        else:
            wcol = theme["wall"]
            wfill = theme["wall_in"]
            whicol = theme["wall_hi"]
            dcol = theme["door"]

        dot_col = theme["dot"]
        show_en = game.phase in ("intro", "ready") or (int(game.blink_t * 6.5) & 1) == 0
        pellets = game.maze.pellets

        # Use the pre-rendered wall-tile cache (one blit per tile) instead of
        # redrawing ~15 framebuf primitives per wall tile every frame.
        self._ensure_zoom_caches(theme, game.level_flash_white)
        zoom_tiles = self._zoom_tiles
        zoom_keys = self._zoom_tile_keys
        use_cache = zoom_keys is not None

        for r in range(r0, r1 + 1):
            py = oy + r * ZOOM_TILE
            rbase = r * MAZE_COLS
            for c in range(c0, c1 + 1):
                px = ox + c * ZOOM_TILE
                t = STATIC_TILES[rbase + c]
                if t == TILE_WALL:
                    if use_cache:
                        tkey = zoom_keys[rbase + c]
                        tsf = zoom_tiles.get(tkey)
                        if tsf is not None and hasattr(fb, "blit"):
                            fb.blit(tsf, px, py, -1)
                            continue
                    self._draw_zoom_wall_tile(fb, c, r, px, py, wcol, wfill, whicol)
                elif t == TILE_DOOR:
                    fb.fill_rect(px, py + 3, 8, 2, dcol)
                else:
                    pk = pellets[rbase + c]
                    if pk == PELLET_DOT:
                        fb.fill_rect(px + 3, py + 3, 2, 2, dot_col)
                    elif pk == PELLET_ENERGIZER and show_en:
                        fb.fill_rect(px + 2, py + 1, 4, 6, dot_col)
                        fb.fill_rect(px + 1, py + 2, 6, 4, dot_col)

        # Bonus Fruit (chunky 2x = 14x14!)
        if game.fruit_active:
            fsurf = self.sprites.fruits7.get(game.fruit_key)
            if fsurf is not None:
                fx = int(ox + FRUIT_X * ZOOM_TILE) - 7
                fy = int(oy + FRUIT_Y * ZOOM_TILE) - 7
                fsurf.draw_scaled_2x(fb, fx, fy)

        # In-maze banners
        if game.state == "playing":
            if game.phase == "intro":
                if not game.actors_visible_in_intro:
                    draw_mini_text(fb, "PLAYER ONE", ox + 9 * 8 + 4, oy + 11 * 8 + 1, INKY_CYAN)
                draw_mini_text(fb, "READY!", ox + 11 * 8 + 12, oy + 17 * 8 + 1, PAC_YELLOW)
            elif game.phase == "ready":
                draw_mini_text(fb, "READY!", ox + 11 * 8 + 12, oy + 17 * 8 + 1, PAC_YELLOW)

        # 13x13 Actors
        if game.actors_visible_in_intro:
            px = int(ox + game.pac.x * ZOOM_TILE)
            py = int(oy + game.pac.y * ZOOM_TILE)
            if game.phase == "dying":
                if game.phase_t < DEATH_FREEZE_SEC:
                    self.sprites.draw_pacman_13(fb, px, py, game.pac.dir, game.pac.mouth_phase)
                else:
                    frames = self.sprites.pac7_death
                    fi = int(game.death_progress * len(frames))
                    if fi >= len(frames):
                        fi = len(frames) - 1
                    frames[fi].draw_scaled_2x(fb, px - 7, py - 7)
            elif game.phase == "level_clear":
                self.sprites.pac13_closed.draw(fb, px - 6, py - 6)
            elif game.phase != "eat_freeze":
                self.sprites.draw_pacman_13(fb, px, py, game.pac.dir, game.pac.mouth_phase)

            show_ghosts = not (
                (game.phase == "dying" and game.phase_t >= DEATH_FREEZE_SEC)
                or game.phase == "level_clear"
            )
            if show_ghosts:
                flash_w = game.is_fright_flashing_white()
                for g in game.ghosts:
                    if game.phase == "eat_freeze" and g.gid == game.eaten_ghost_id:
                        continue
                    gx = int(ox + g.x * ZOOM_TILE)
                    gy = int(oy + g.y * ZOOM_TILE)
                    eyes_only = (g.state == GS_EYES_MAZE or g.state == GS_EYES_ENTER)
                    self.sprites.draw_ghost_13(
                        fb, gx, gy, g.gid, g.dir, g.anim_t, g.frightened, flash_w, eyes_only
                    )

        for p in game.popups:
            tw = mini_text_width(p.text)
            draw_mini_text(fb, p.text, int(ox + p.x * ZOOM_TILE) - tw // 2, int(oy + p.y * ZOOM_TILE) - 2, p.color)

        # Smart-quadrant 28x31 mini-radar (flips left/right opposite Pac-Man's view!)
        if game.state == "playing":
            rx = 2 if game.pac.x > 14.0 else (SCREEN_W - MAZE_COLS - 3)
            ry = HUD_H + 2
            fb.fill_rect(rx - 1, ry - 1, MAZE_COLS + 2, MAZE_ROWS + 2, BLACK)
            fb.rect(rx - 1, ry - 1, MAZE_COLS + 2, MAZE_ROWS + 2, DARK_GREY)
            # Blit the pre-rendered static wall layer (one call vs ~868 pixels)
            radar_fb = self._zoom_radar_fb
            if radar_fb is not None and hasattr(fb, "blit"):
                fb.blit(radar_fb, rx, ry, -1)
            for r in range(MAZE_ROWS):
                rb = r * MAZE_COLS
                py_m = ry + r
                for c in range(MAZE_COLS):
                    if STATIC_TILES[rb + c] == TILE_WALL:
                        continue
                    if pellets[rb + c] == PELLET_ENERGIZER and show_en:
                        fb.pixel(rx + c, py_m, WHITE)
                    elif pellets[rb + c] == PELLET_DOT:
                        fb.pixel(rx + c, py_m, GREY)
            if game.fruit_active:
                fb.pixel(rx + 13, ry + 17, GOLD)
            for g in game.ghosts:
                gc = max(0, min(MAZE_COLS - 1, int(g.x)))
                gr = max(0, min(MAZE_ROWS - 1, int(g.y)))
                if g.state == GS_EYES_MAZE or g.state == GS_EYES_ENTER:
                    gcol = WHITE
                elif g.frightened:
                    gcol = WHITE if game.is_fright_flashing_white() else FRIGHT_BLUE
                else:
                    gcol = GHOST_COLORS[g.gid]
                fb.pixel(rx + gc, ry + gr, gcol)
            pc, pr = game.pac.tile()
            fb.pixel(rx + pc, ry + pr, PAC_YELLOW)

        # Classic arcade bottom strip (y=121..127): Lives on left, Fruits on right!
        fb.fill_rect(0, 121, SCREEN_W, 7, BLACK)
        extra_lives = max(0, game.lives - 1)
        for i in range(min(5, extra_lives)):
            self.sprites.life5.draw(fb, 2 + i * 7, 122)
        if game.fright_timer > 0.0 and game.fright_duration > 0.0:
            bw = max(1, int((game.fright_timer / game.fright_duration) * 28.0))
            bcol = WHITE if game.is_fright_flashing_white() else FRIGHT_BLUE
            fb.fill_rect(44, 123, bw, 3, bcol)
        else:
            lv = game.level if game.level <= 99 else 99
            if lv != self._lv_val:
                self._lv_val = lv
                self._lv_str = "L%d" % lv
            draw_mini_text(fb, self._lv_str, 46, 122, SKY_BLUE)
        hist = game.get_fruit_history()
        for i, fkey in enumerate(hist):
            surf = self.sprites.fruits7.get(fkey)
            if surf is not None:
                surf.draw(fb, SCREEN_W - 8 - i * 8, 121)

    # --- Classic Coffee-Break Intermissions (After Levels 2, 5, 9, 13, 17!) ---
    def _render_intermission(self, fb, game):
        fb.fill(BLACK)
        t = game.intermission_t
        act = game.intermission_act
        cy = 68

        # Subtle stage marquee rails
        fb.hline(6, 20, 116, FRIGHT_BLUE)
        fb.hline(6, 108, 116, FRIGHT_BLUE)
        draw_centered_text(fb, "INTERMISSION %d" % act, 10, PAC_GOLD)
        draw_centered_text(fb, "A: SKIP", 116, DARK_GREY)

        mouth = (t * 6.0) % 1.0

        if act == 1:
            # Act 1: Blinky chases Pac-Man R->L, then GIANT Pac-Man chases blue Blinky L->R!
            if t < 2.5:
                u = t / 2.5
                px = int(136 - u * 160)
                gx = px + 22
                self.sprites.draw_pacman_13(fb, px, cy, DIR_LEFT, mouth)
                self.sprites.draw_ghost_13(fb, gx, cy, GHOST_BLINKY, DIR_LEFT, t, False, False, False)
            else:
                u = (t - 2.5) / 2.7
                gx = int(-14 + u * 170)
                px = gx - 34
                self.sprites.draw_ghost_13(fb, gx, cy, GHOST_BLINKY, DIR_RIGHT, t, True, False, False)
                # Giant 31x31 Pac-Man!
                self._draw_giant_pacman(fb, px, cy - 2, 15, mouth)
        elif act == 2:
            # Act 2: Blinky snags his red sheet on a floor nail!
            nail_x = 64
            # Draw tiny gleaming nail sticking out of floor
            fb.fill_rect(nail_x - 1, cy + 5, 3, 2, WHITE)
            fb.pixel(nail_x, cy + 4, SKY_BLUE)

            px = int(136 - (t / 3.0) * 165)
            if px > -14:
                self.sprites.draw_pacman_13(fb, px, cy, DIR_LEFT, mouth)

            if t < 1.9:
                gx = int(158 - (t / 1.9) * 86)
                self.sprites.draw_ghost_13(fb, gx, cy, GHOST_BLINKY, DIR_LEFT, t, False, False, False)
            elif t < 3.4:
                # Snagged! Sheet stretches back to nail!
                stretch = int(((t - 1.9) / 1.5) * 14)
                gx = nail_x - 3 - stretch
                self.sprites.draw_ghost_13(fb, gx, cy, GHOST_BLINKY, DIR_LEFT, t * 2.0, False, False, False)
                fb.hline(gx + 5, cy + 4, nail_x - (gx + 5), BLINKY_RED)
                fb.hline(gx + 5, cy + 5, nail_x - (gx + 5), BLINKY_RED)
            else:
                # Ripped! Blinky pauses staring back at his torn cloth on the nail!
                gx = 46
                self.sprites.draw_ghost_13(fb, gx, cy, GHOST_BLINKY, DIR_RIGHT, 0.0, False, False, False)
                fb.fill_rect(gx + 4, cy + 3, 3, 4, BLACK)
                fb.fill_rect(nail_x - 1, cy + 2, 3, 4, BLINKY_RED)
                draw_centered_text(fb, "RIP!", cy - 20, PINKY_PINK)
        else:
            # Act 3: Patched Blinky chases Pac-Man R->L, returns trailing tattered sheet L->R!
            if t < 2.4:
                u = t / 2.4
                px = int(136 - u * 165)
                gx = px + 24
                self.sprites.draw_pacman_13(fb, px, cy, DIR_LEFT, mouth)
                self.sprites.draw_ghost_13(fb, gx, cy, GHOST_BLINKY, DIR_LEFT, t, False, False, False)
                # Cute stitched pink patch on Blinky's robe
                fb.fill_rect(gx + 1, cy + 1, 4, 3, PINKY_PINK)
                fb.pixel(gx + 2, cy + 2, WHITE)
            else:
                u = (t - 2.4) / 2.6
                gx = int(-18 + u * 170)
                # Bare ghost body dragging his red cape behind him!
                fb.fill_rect(gx - 5, cy - 2, 10, 7, WHITE)
                fb.fill_rect(gx - 3, cy - 4, 6, 2, WHITE)
                self.sprites.draw_ghost_eyes_13(fb, gx, cy, DIR_RIGHT)
                wave = int(math.sin(t * 18.0) * 1.5)
                fb.fill_rect(gx - 15, cy + 1 + wave, 10, 4, BLINKY_RED)
                fb.fill_rect(gx - 12, cy + 2 + wave, 3, 2, PINKY_PINK)

    def _draw_giant_pacman(self, fb, cx, cy, r, mouth_phase):
        open_ang = 0.05 if mouth_phase < 0.2 else (0.58 if mouth_phase < 0.72 else 0.30)
        slope = math.tan(open_ang)
        r_eff = r - 0.15
        r2 = r_eff * r_eff
        hl = fb.hline
        for dy in range(-r, r + 1):
            py = cy + dy
            if py < 0 or py >= SCREEN_H:
                continue
            rem = r2 - dy * dy
            if rem <= 0.0:
                continue
            hw = int(math.sqrt(rem) + 0.35)
            x_left = cx - hw
            x_right = cx + hw
            if abs(dy) <= hw * slope:
                cut = int(abs(dy) / slope) if slope > 0.01 else 0
                if cx + cut < x_right:
                    x_right = cx + cut
            if x_left < 0:
                x_left = 0
            if x_right >= SCREEN_W:
                x_right = SCREEN_W - 1
            if x_right >= x_left:
                hl(x_left, py, x_right - x_left + 1, PAC_YELLOW)

    # --- Classic Arcade Character / Nickname Cast Card (during Title attract cycle) ---
    def _render_cast_card(self, fb, game, theme):
        fb.fill(BLACK)
        self._draw_hud(fb, game, theme)
        draw_centered_text(fb, "CHARACTER / NICKNAME", 12, WHITE)
        fb.hline(12, 19, 104, theme["wall"])

        t = game.blink_t
        for gid in range(4):
            ry = 28 + gid * 16
            col = GHOST_COLORS[gid]
            self.sprites.draw_ghost_13(fb, 18, ry + 2, gid, DIR_RIGHT, t, False, False, False)
            line = "-%-7s" % GHOST_NICKNAMES[gid]
            draw_mini_text(fb, line, 31, ry, col)
            draw_mini_text(fb, '"%s"' % GHOST_NAMES[gid], 72, ry, col)

        # Animated mini chase parade & point legend
        fb.hline(12, 92, 104, DARK_GREY)
        cycle = (t * 28.0) % 168.0
        px = int(140 - cycle)
        self.sprites.draw_pacman_7(fb, px, 101, DIR_LEFT, (t * 5.0) % 1.0)
        for gid in range(4):
            self.sprites.draw_ghost_7(fb, px + 14 + gid * 10, 101, gid, DIR_LEFT, t, True, False, False)

        # Dot / Energizer legend
        fb.fill_rect(20, 111, 2, 2, DOT_PEACH)
        draw_mini_text(fb, "10 PTS", 26, 110, OFF_WHITE)
        if (int(t * 6.0) & 1) == 0:
            fb.fill_rect(70, 110, 4, 4, DOT_PEACH)
        draw_mini_text(fb, "50 PTS", 78, 110, OFF_WHITE)
        draw_centered_text(fb, "A: PLAY  MENU: EXIT", 120, GOLD)

    # --- Title, Options, Pause, Game Over Overlays ---
    def _render_title_overlay(self, fb, game, theme):
        # Clean marquee banner at top
        self._draw_panel(fb, 6, 11, 116, 32, theme["wall_hi"], 0.88)
        self.sprites.draw_logo(fb, 15, scale=3)
        draw_centered_text(fb, "1980 ARCADE EDITION", 37, INKY_CYAN)

        # Animated tiny Pac-Man & 4 ghosts parade under marquee
        t = game.blink_t
        px = 18 + int(((t * 24.0) % 92.0))
        self.sprites.draw_pacman_7(fb, px, 50, DIR_RIGHT, (t * 5.0) % 1.0)
        for i in range(4):
            gx = px - 12 - i * 9
            if 10 <= gx <= 118:
                self.sprites.draw_ghost_7(fb, gx, 50, i, DIR_RIGHT, t, False, False, False)

        # Menu panel
        self._draw_panel(fb, 16, 58, 96, 56, theme["wall"], 0.90)
        items = (
            "START GAME",
            "LEVEL: %02d" % game.selected_start_level,
            "VIEW: %s" % VIEW_NAMES[game.view_mode],
            "OPTIONS",
            "EXIT",
        )
        for i, label in enumerate(items):
            iy = 64 + i * 9
            sel = (i == game.title_idx)
            if sel:
                fb.fill_rect(19, iy - 1, 90, 7, theme["wall_in"])
                self.sprites.draw_pacman_7(fb, 25, iy + 2, DIR_RIGHT, (t * 6.0) % 1.0)
                col = PAC_YELLOW
            else:
                col = OFF_WHITE
            draw_mini_text(fb, label, 33, iy, col)

        # Bottom hint bar
        fb.fill_rect(0, 118, SCREEN_W, 10, BLACK)
        draw_centered_text(fb, "LB/RB:%s" % theme["name"], 120, theme["wall_hi"])

    def _render_options_overlay(self, fb, game, theme):
        self._draw_panel(fb, 8, 14, 112, 102, theme["wall_hi"], 0.92)
        draw_centered_text(fb, "OPTIONS", 20, PAC_YELLOW)
        fb.hline(14, 27, 100, theme["wall"])

        rows = (
            "VIEW:   %s" % VIEW_NAMES[game.view_mode],
            "THEME:  %s" % theme["name"],
            "LIVES:  %d" % game.start_lives,
            "SPEED:  %s" % SPEED_MODES[game.speed_mode][0],
            "UP BUG: %s" % ("ON" if game.up_bug else "OFF"),
            "SOUND:  %s" % ("ON" if game.ah.sound_on else "OFF"),
            "RUMBLE: %s" % ("ON" if game.ah.rumble_on else "OFF"),
            "BACK",
        )
        for i, txt in enumerate(rows):
            ry = 32 + i * 9
            sel = (i == game.opt_idx)
            if sel:
                fb.fill_rect(11, ry - 1, 106, 7, theme["wall_in"])
                draw_mini_text(fb, ">", 13, ry, PAC_YELLOW)
                col = PAC_YELLOW
            else:
                col = OFF_WHITE
            draw_mini_text(fb, txt, 20, ry, col)

        draw_centered_text(fb, "B: BACK   A/LR: SET", 108, GREY)

    def _render_pause_overlay(self, fb, game, theme):
        self._draw_panel(fb, 14, 22, 100, 86, theme["wall_hi"], 0.90)
        draw_centered_text(fb, "PAUSED", 28, PAC_YELLOW)
        fb.hline(20, 35, 88, theme["wall"])

        rows = (
            "RESUME",
            "RESTART",
            "VIEW:   %s" % VIEW_NAMES[game.view_mode],
            "THEME:  %s" % theme["name"],
            "SOUND:  %s" % ("ON" if game.ah.sound_on else "OFF"),
            "RUMBLE: %s" % ("ON" if game.ah.rumble_on else "OFF"),
            "TITLE MENU",
        )
        for i, txt in enumerate(rows):
            ry = 40 + i * 9
            sel = (i == game.pause_idx)
            if sel:
                fb.fill_rect(17, ry - 1, 94, 7, theme["wall_in"])
                draw_mini_text(fb, ">", 19, ry, PAC_YELLOW)
                col = PAC_YELLOW
            else:
                col = OFF_WHITE
            draw_mini_text(fb, txt, 26, ry, col)

    def _render_gameover_overlay(self, fb, game, theme):
        self._draw_panel(fb, 14, 30, 100, 68, BLINKY_RED, 0.90)
        draw_centered_text(fb, "GAME  OVER", 37, BLINKY_RED)
        fb.hline(20, 44, 88, DARK_RED)
        draw_centered_text(fb, "SCORE  %06d" % min(999999, game.score), 51, WHITE)
        draw_centered_text(fb, "BEST   %06d" % min(999999, game.high_score), 60, GOLD)
        draw_centered_text(fb, "LEVEL  %02d" % game.level, 69, INKY_CYAN)
        if game.last_new_hi and (int(game.blink_t * 5.0) & 1) == 0:
            draw_centered_text(fb, "NEW HIGH SCORE!", 78, GREEN)
        draw_centered_text(fb, "A:RETRY  B:TITLE", 89, PAC_YELLOW)

    # --- Top-level render entry point ---
    def render(self, game):
        fb = engine_draw.back_fb()
        theme = THEMES[game.theme_idx]

        # Coffee-break intermission takes over entire display
        if game.state == "playing" and game.phase == "intermission":
            self._render_intermission(fb, game)
            return

        # Periodic classic character cast screen during title attract cycle
        if game.state == "title" and game.show_cast_card:
            self._render_cast_card(fb, game, theme)
            return

        # Micro-shake on ghost gulp / death hit
        sx = 0
        sy = 0
        if game.shake_t > 0.0 and game.state == "playing":
            tick = game.power_ticks
            sx = 1 if (tick & 1) == 0 else -1
            sy = 1 if (tick & 2) == 0 else -1

        if game.view_mode == VIEW_FULL or game.state in ("title", "options"):
            self._render_full_maze(fb, game, theme, sx, sy)
        else:
            self._render_zoom_maze(fb, game, theme, sx, sy)

        self._draw_hud(fb, game, theme)

        if game.state == "title":
            self._render_title_overlay(fb, game, theme)
        elif game.state == "options":
            self._render_options_overlay(fb, game, theme)
        elif game.state == "paused":
            self._render_pause_overlay(fb, game, theme)
        elif game.state == "gameover":
            self._render_gameover_overlay(fb, game, theme)

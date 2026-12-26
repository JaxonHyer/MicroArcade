# 128x128 RGB565 renderer for Micro Moto -- chunky 2px pixel-art style.
# NOTE: this runs on a WASM MicroPython build where gc.collect() is broken, so
# every transient object leaks until the heap dies. Keep hot paths integer-only:
# floats/strings/range() objects in per-frame code kill the game at ~frame 98.
import math
import engine_draw
from levels import ground_at, slope_at, saw_y

W = 128
H = 128

# --- one-time lookup tables (allocated at import, never per frame) -----------
_HLEN = 1024          # covers parallax offset for any current course width
_LUT_N = 256          # circle LUT resolution
_AI = 40.7436654315256  # 256 / (2*pi): radians -> LUT index

_COS = [0] * _LUT_N
_SIN = [0] * _LUT_N
for _i in range(_LUT_N):
    _a = _i * 0.02454369260617026  # 2*pi / 256
    _COS[_i] = int(math.cos(_a) * 256)
    _SIN[_i] = int(math.sin(_a) * 256)
del _i, _a


def _hill_tbl(amp, base, phase_steps):
    """Blocky hill silhouette (top y per parallax x), integer-only."""
    tbl = [0] * _HLEN
    for wx in range(_HLEN):
        # sin(wx*0.045 + phase) and sin(wx*0.013) via the 256-step LUT
        s1 = _SIN[(wx * 18335 // 10000 + phase_steps) & 255]
        s2 = _SIN[(wx * 5297 // 10000) & 255]
        tbl[wx] = (base - amp + (s1 + s2) * amp // 512) & ~1
    return tbl


_HILL0 = _hill_tbl(14, 84, 0)
_HILL1 = _hill_tbl(10, 94, 85)   # 2.1 rad in LUT steps

_SAW_HALF = (0, 6, 6, 8, 8, 8, 6, 6, 0)  # r=8 disc, dy=-8..8 step 2

_G_PAD_LO = 16        # ground table covers x in [-16, width+208)
_G_PAD_HI = 208


def rgb(r, g, b):
    return ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)


def snap(v):
    """Snap a coordinate to the 2px pixel grid for a blocky look."""
    return int(v) & ~1


def px2(x, y, c):
    x = snap(x)
    y = snap(y)
    if 0 <= x < W - 1 and 0 <= y < H - 1:
        return x, y
    return None


# Palettes: (sky_top, sky_mid, sky_low, sun, hill_far, hill_near, dirt, dirt_dark, grass)
SKIES = [
    (rgb(40, 24, 78), rgb(120, 48, 96), rgb(236, 110, 70), rgb(255, 214, 92),
     rgb(58, 34, 84), rgb(38, 24, 60), rgb(122, 74, 48), rgb(94, 56, 38),
     rgb(96, 190, 92)),
    (rgb(52, 120, 214), rgb(108, 178, 236), rgb(176, 224, 246), rgb(255, 246, 200),
     rgb(74, 132, 96), rgb(48, 96, 74), rgb(134, 86, 54), rgb(104, 66, 42),
     rgb(104, 200, 100)),
    (rgb(10, 10, 34), rgb(26, 26, 64), rgb(52, 44, 96), rgb(226, 232, 246),
     rgb(26, 24, 52), rgb(16, 14, 38), rgb(96, 62, 44), rgb(72, 46, 34),
     rgb(72, 150, 96)),
]

WHITE = rgb(255, 255, 255)
BLACK = rgb(8, 8, 14)
INK = rgb(18, 14, 30)
GOLD = rgb(255, 210, 70)
RED = rgb(240, 70, 60)
ORANGE = rgb(255, 140, 50)
CYAN = rgb(90, 230, 255)
GREY = rgb(150, 150, 160)
STEEL = rgb(196, 200, 210)
DARKSTEEL = rgb(110, 114, 128)
# Rider palette cached once -- rgb(...) returns a non-small int, and this
# WASM build's broken gc leaks every int created per frame.
RIDER_LEG = rgb(40, 60, 140)
RIDER_BODY = rgb(60, 110, 220)
RIDER_SKIN = rgb(255, 214, 170)
SKY_CLOUD_NIGHT = rgb(90, 96, 140)


class Renderer:
    def __init__(self):
        self._gt_src = None   # level object the ground table was built from
        self._gt_tab = None   # list[int|None]: ground top y for x in [-16, ...)
        self._tkey = -1       # cached timer tenth-second tick
        self._tstr = ""       # cached timer string (avoid per-frame str alloc)

    def _ground_table(self, level):
        """Integer ground-top row per world x, built once per level object.

        Reuses the float ground table (level["_gt"]) built at level load,
        snapping each entry to the 2px pixel grid on access. This avoids
        building a second, duplicate table in the renderer.
        """
        gt = level.get("_gt")
        if gt is not None:
            # _gt is stored as a (start, tab) tuple; return just the tab list.
            return gt[1]
        # Fallback for levels lacking a prebuilt table (defensive; get_level
        # always builds one, but tests/headless may build levels directly).
        if level is self._gt_src and self._gt_tab is not None:
            return self._gt_tab
        pts = level["points"]
        gaps = level["gaps"]
        npts = len(pts)
        ng = len(gaps)
        start = -_G_PAD_LO
        end = int(level["width"]) + _G_PAD_HI
        tab = [None] * (end - start)
        # Fixed-point (1/256) point coords -- converted once, not per column.
        fx = [0] * npts
        fy = [0] * npts
        for i in range(npts):
            p = pts[i]
            fx[i] = int(p[0])
            fy[i] = int(p[1] * 256)
        x_first = fx[0]
        x_last = fx[-1]
        y_first = (fy[0] >> 8) & ~1
        y_last = (fy[-1] >> 8) & ~1
        seg = 0
        for x in range(start, end):
            # gaps first, matching _ground_at_raw ordering
            g = 0
            while g < ng:
                gp = gaps[g]
                if gp[0] <= x < gp[1]:
                    g = -1
                    break
                g += 1
            if g < 0:
                continue          # pit: leave None
            if x <= x_first:
                tab[x - start] = y_first
            elif x >= x_last:
                tab[x - start] = y_last
            else:
                while seg < npts - 2 and x > fx[seg + 1]:
                    seg += 1
                x0 = fx[seg]
                x1 = fx[seg + 1]
                if x1 == x0:
                    y = fy[seg]
                else:
                    y = fy[seg] + (fy[seg + 1] - fy[seg]) * (x - x0) // (x1 - x0)
                tab[x - start] = (y >> 8) & ~1
        self._gt_src = level
        self._gt_tab = tab
        return tab

    # ------------------------------------------------------------- text utils
    def text(self, s, x, y, c=WHITE, spacing=1.0, opacity=1.0):
        # ints pass through the JS proxy fine -- avoid float() allocations.
        engine_draw.text(None, str(s), c, x, y, spacing, 1.0, opacity)

    def centered(self, s, y, c=WHITE, spacing=1.0, opacity=1.0):
        n = len(s) if isinstance(s, str) else len(str(s))
        # spacing is always 1.0 at call sites: width = n*6-1 (integer, no floats)
        w = n * 6 - 1 if spacing == 1.0 else n * (5 + spacing) - spacing
        self.text(s, (W - w) // 2, y, c, spacing, opacity)

    # ------------------------------------------------------------- world draw
    def _sky(self, fb, pal, cam, clock):
        top, mid, low = pal[0], pal[1], pal[2]
        cam_i = int(cam)
        fb.fill_rect(0, 0, W, 40, top)
        fb.fill_rect(0, 40, W, 44, mid)
        fb.fill_rect(0, 84, W, 44, low)
        # Dithered band edges (2px checker) for pixel-art gradient.
        # int(clock) converts the existing float (no new float object); the
        # *6 stays integer so the WASM heap doesn't leak a float per frame.
        d = int(clock) * 6
        for x in range(0, W, 4):
            if ((x >> 2) + d) & 1:
                fb.fill_rect(x, 38, 2, 2, mid)
                fb.fill_rect(x, 82, 2, 2, low)
        # Blocky sun / moon.
        sx = (96 - (cam_i // 20) % 40) & ~1
        sy = 18
        c = pal[3]
        for row, half in ((0, 4), (2, 6), (4, 8), (6, 6), (8, 4)):
            fb.fill_rect(sx - half, sy + row, half * 2, 2, c)
        # Pixel clouds drifting (integer drift, quantized to 1/4 unit).
        ct = int(clock) * 4
        cc = WHITE if pal is not SKIES[2] else SKY_CLOUD_NIGHT
        for i in range(4):
            cx = (((i * 61 - (cam_i >> 2) + ct * (4 + i) // 4) % 168) - 20) & ~1
            cy = 14 + (i % 3) * 16
            fb.fill_rect(cx, cy, 14, 4, cc)
            fb.fill_rect(cx + 4, cy - 4, 8, 4, cc)
            fb.fill_rect(cx + 2, cy + 4, 10, 2, cc)
        # Parallax blocky hills from precomputed integer silhouette tables.
        h0 = _HILL0
        h1 = _HILL1
        c0 = pal[4]
        c1 = pal[5]
        o0 = (cam_i * 35) // 100
        o1 = (cam_i * 3) // 5
        i = 0
        while i <= W:
            j = i + o0
            if j < 0:
                j = 0
            elif j >= _HLEN:
                j = _HLEN - 1
            ty = h0[j]
            fb.fill_rect(i, ty, 8, H - ty, c0)
            j = i + o1
            if j < 0:
                j = 0
            elif j >= _HLEN:
                j = _HLEN - 1
            ty = h1[j]
            fb.fill_rect(i, ty, 8, H - ty, c1)
            i += 8

    def _terrain(self, fb, game, pal, cam):
        dirt, dirt_d, grass = pal[6], pal[7], pal[8]
        tab = self._ground_table(game.level)
        n = len(tab)
        cam_i = int(cam)
        col = 0
        while col < W:
            gi = cam_i + col + 1 + _G_PAD_LO
            top = tab[gi] if 0 <= gi < n else None
            if top is None or top >= H:
                # pit: keep background; out-of-range: same treatment
                col += 2
                continue
            top = snap(top)  # float table -> 2px pixel grid int
            # Dirt body with 2px checker speckle.
            fb.fill_rect(col, top, 2, H - top, dirt)
            y = top + 4
            while y < H:
                if ((col >> 2) + (y >> 3)) & 1:
                    fb.fill_rect(col, y, 2, 4, dirt_d)
                y += 8
            # Grass cap with alternating highlight pixel rows.
            fb.fill_rect(col, top, 2, 4, grass)
            if ((col >> 1) + cam_i) & 1:
                fb.fill_rect(col, top + 4, 2, 2, dirt_d)
            col += 2

    def _hazards(self, fb, game, cam, clock):
        lvl = game.level
        cam_i = int(cam)
        clk = int(clock)
        for h in lvl["hazards"]:
            hx = snap(int(h["x"]) - cam_i)
            if h["t"] == "spike":
                hy = h.get("y")
                if hy is None:
                    continue
                y = snap(hy)
                w = int(h["w"])
                if hx < -w or hx > W:
                    continue
                # Chunky triangular teeth, 4px wide each.
                for tx in range(0, w, 4):
                    bx = hx - w // 2 + tx
                    fb.fill_rect(bx, y - 2, 4, 2, STEEL)
                    fb.fill_rect(bx + 1, y - 4, 2, 2, STEEL)
                    fb.fill_rect(bx + 1, y - 6, 2, 2, WHITE)
            elif h["t"] == "mine":
                hy = h.get("y")
                if hy is None:
                    continue
                if hx < -12 or hx > W + 12:
                    continue
                cy = snap(int(hy) - 4)
                blink = (clk * 4 + (int(h["x"]) >> 3)) & 1
                fb.fill_rect(hx - 6, cy, 12, 6, INK)
                fb.fill_rect(hx - 4, cy - 4, 8, 4, INK)
                fb.fill_rect(hx - 8, cy + 2, 16, 2, INK)
                fb.fill_rect(hx - 2, cy - 6, 4, 2, DARKSTEEL)
                dot = RED if blink else ORANGE
                fb.fill_rect(hx - 2, cy - 2, 4, 4, dot)
                fb.fill_rect(hx, cy - 2, 2, 2, WHITE)
            elif h["t"] == "saw":
                # Cull off-screen before computing the bob, so saw_y (and the
                # teeth phase) only run for visible saws.
                if hx < -14 or hx > W + 14:
                    continue
                sy = saw_y(h, clock)
                cy = snap(sy)
                # Pixel disc: precomputed half-widths (no per-frame math.sqrt).
                halfs = _SAW_HALF
                for idx in range(9):
                    half = halfs[idx]
                    if half > 0:
                        fb.fill_rect(hx - half, cy - 8 + idx * 2, half * 2, 2, STEEL)
                # Teeth ring: rotate 8 teeth via the 256-step cos/sin LUT so no
                # per-frame math.cos/sin/pi floats leak the WASM heap.
                ai = int(clock * h["sp"] * 2.0 * _AI) & 255
                for k in range(8):
                    aik = (ai + k * 32) & 255
                    tx = snap(hx + (_COS[aik] * 10 >> 8))
                    ty = snap(cy + (_SIN[aik] * 10 >> 8))
                    if 0 <= tx < W - 1 and 0 <= ty < H - 1:
                        fb.fill_rect(tx, ty, 2, 2, WHITE)
                # Hub.
                fb.fill_rect(hx - 2, cy - 2, 4, 4, DARKSTEEL)
                fb.fill_rect(hx, cy - 2, 2, 2, RED)

    def _finish(self, fb, game, cam):
        fx = snap(game.level["finish"] - cam)
        if fx < -8 or fx > W + 8:
            return
        gh = ground_at(game.level, game.level["finish"])
        base = snap(gh if gh is not None else 100)
        # Checkered flag pole.
        fb.fill_rect(fx, base - 34, 2, 34, WHITE)
        for row in range(0, 16, 4):
            for col in range(0, 12, 4):
                c = BLACK if ((row + col) >> 2) & 1 else WHITE
                fb.fill_rect(fx + 2 + col, base - 34 + row, 4, 4, c)

    def _bike(self, fb, game, cam, clock):
        p = game.player
        x = snap(p["x"] - cam)
        y = snap(p["y"])
        if x < -20 or x > W + 20:
            return
        # Fixed-point rotation: ca/sa scaled by 256 from the integer LUTs.
        ai = int(p["angle"] * _AI) & 255
        ca = _COS[ai]
        sa = _SIN[ai]
        si = int(p["spin"] * _AI)

        # Inline rotation (no tuple allocation -- this broken-gc WASM build
        # leaks every transient tuple; the old rot() helper made ~10 tuples
        # per frame). rotx/roty are plain locals.
        def rotx(lx, ly):
            return x + ((lx * ca - ly * sa) >> 8)

        def roty(lx, ly):
            return y + ((lx * sa + ly * ca) >> 8)

        # Wheels (blocky rings).
        for lx in (-6, 6):
            wx = snap(rotx(lx, 3))
            wy = snap(roty(lx, 3))
            if not (0 <= wx < W - 5 and 0 <= wy < H - 5):
                continue
            fb.fill_rect(wx - 4, wy - 4, 8, 8, INK)
            fb.fill_rect(wx - 2, wy - 2, 4, 4, DARKSTEEL)
            # spokes
            s = si if lx < 0 else si + 48  # 1.2 rad ~= 48 LUT steps
            for k in range(4):
                idx = (s + k * 64) & 255  # k * pi/2 == 64 LUT steps
                sx = snap(wx + ((_COS[idx] * 2) >> 8))
                sy = snap(wy + ((_SIN[idx] * 2) >> 8))
                fb.fill_rect(sx, sy, 2, 2, STEEL)
            fb.fill_rect(wx - 1, wy - 1, 2, 2, WHITE)

        # Frame: rear wheel -> seat -> front wheel.
        rwx = rotx(-6, 3)
        rwy = roty(-6, 3)
        fwx = rotx(6, 3)
        fwy = roty(6, 3)
        ctx = rotx(0, -2)
        cty = roty(0, -2)
        self._thick_line(fb, rwx, rwy, ctx, cty, ORANGE)
        self._thick_line(fb, ctx, cty, fwx, fwy, ORANGE)
        # Engine block.
        ex = rotx(0, 2)
        ey = roty(0, 2)
        fb.fill_rect(snap(ex) - 3, snap(ey) - 2, 6, 5, DARKSTEEL)
        fb.fill_rect(snap(ex) - 1, snap(ey) - 2, 2, 2, RED)

        # Rider: legs, torso, head, helmet.
        hip_x = rotx(-1, -4)
        hip_y = roty(-1, -4)
        sh_x = rotx(1, -9)
        sh_y = roty(1, -9)
        self._thick_line(fb, hip_x, hip_y, ctx, cty, RIDER_LEG)
        self._thick_line(fb, hip_x, hip_y, sh_x, sh_y, RIDER_BODY)
        # arm to bars
        hbx = rotx(5, -5)
        hby = roty(5, -5)
        self._thick_line(fb, sh_x, sh_y, hbx, hby, RIDER_BODY)
        hd_x = rotx(2, -12)
        hd_y = roty(2, -12)
        hx0 = snap(hd_x) - 2
        hy0 = snap(hd_y) - 2
        fb.fill_rect(hx0, hy0, 6, 6, RIDER_SKIN)
        # helmet + visor
        fb.fill_rect(hx0 - 1, hy0 - 2, 8, 4, RED)
        fb.fill_rect(hx0 + 2, hy0 + 1, 4, 2, INK)

    def _thick_line(self, fb, x0, y0, x1, y1, c):
        # Integer endpoint lerp (coords arrive fixed-point/already snapped).
        x0, y0, x1, y1 = int(x0), int(y0), int(x1), int(y1)
        dx = x1 - x0
        dy = y1 - y0
        adx = -dx if dx < 0 else dx
        ady = -dy if dy < 0 else dy
        steps = (adx if adx > ady else ady) // 2 + 1
        i = 0
        while i <= steps:
            bx = snap(x0 + dx * i // steps)
            by = snap(y0 + dy * i // steps)
            if 0 <= bx < W - 1 and 0 <= by < H - 1:
                fb.fill_rect(bx, by, 2, 2, c)
            i += 1

    def _particles(self, fb, game, cam):
        for p in game.particles:
            bx = snap(p[0] - cam)
            by = snap(p[1])
            if 0 <= bx < W - 1 and 0 <= by < H - 1:
                fb.fill_rect(bx, by, 2, 2, p[5])

    def _hud(self, fb, game):
        fb.fill_rect(0, 0, W, 11, INK)
        t = game.elapsed
        # Cache the timer string: the "%d:%04.1f" format creates a new str
        # every frame and this broken-gc WASM build leaks each one. Re-format
        # only when the tenth-second tick changes.
        key = int(t * 10)
        if key != self._tkey:
            self._tkey = key
            self._tstr = "%d:%04.1f" % (key // 600, (key % 600) / 10.0)
        self.text(self._tstr, 3, 2, GOLD)
        name = game.level["name"]
        self.text(name, W - len(name) * 6 - 3, 2, WHITE)
        # star row for level select preview during race: show unlocked progress
        if game.popup:
            txt, pt = game.popup
            c = GOLD if pt > 0.4 else WHITE
            self.centered(txt, 20 if game.state != "crashed" else 40, c, 1.0,
                          min(1.0, pt * 2.5))

    def _panel(self, fb, x, y, w, h):
        fb.fill_rect(x, y, w, h, INK)
        fb.rect(x, y, w, h, GOLD)
        fb.rect(x + 2, y + 2, w - 4, h - 4, DARKSTEEL)

    # ------------------------------------------------------------- overlays
    def _title(self, fb, game, clock):
        self._sky(fb, SKIES[0], 0, clock)
        # Ground strip.
        fb.fill_rect(0, 104, W, 24, SKIES[0][6])
        fb.fill_rect(0, 104, W, 4, SKIES[0][8])
        # Logo.
        self.centered("MICRO", 14, BLACK, 1.0)
        self.centered("MICRO", 12, GOLD, 1.0)
        self.centered("MOTO", 30, BLACK, 1.0)
        self.centered("MOTO", 28, ORANGE, 1.0)
        self.centered("PIXEL STUNT RACER", 46, WHITE, 1.0)
        # Animated demo bike doing a wheelie.
        demo = {"x": 64 + int(math.sin(clock * 0.9) * 30), "y": 96,
                "angle": -0.5 + math.sin(clock * 2.2) * 0.35, "spin": clock * 8}
        real = game.player
        game.player = demo
        try:
            self._bike(fb, game, 0, clock)
        finally:
            game.player = real
        opts = ["RIDE", "SETTINGS"]
        for i, o in enumerate(opts):
            y = 66 + i * 14
            c = GOLD if i == game.title_idx else WHITE
            if i == game.title_idx:
                self.text(">", 34, y, c)
            self.centered(o, y, c, 1.0)
        self.centered("A: SELECT  MENU: QUIT", 118, GREY, 1.0)

    def _level_select(self, fb, game, clock):
        self._sky(fb, SKIES[1], 10, clock)
        fb.fill_rect(0, 0, W, 13, INK)
        self.centered("SELECT LEVEL", 3, GOLD, 1.0)
        # 5 x 2 grid of chunky tiles.
        from levels import LEVEL_COUNT
        for i in range(LEVEL_COUNT):
            col = i % 5
            row = i // 5
            x = 6 + col * 24
            y = 20 + row * 34
            locked = i > game.unlocked
            sel = i == game.level_idx
            tile = DARKSTEEL if locked else (GOLD if sel else WHITE)
            fb.fill_rect(x, y, 20, 20, INK)
            fb.rect(x, y, 20, 20, tile)
            num = str(i + 1)
            self.text(num, x + (20 - len(num) * 6) * 0.5, y + 3,
                      GREY if locked else tile, 1.0)
            # stars earned
            st = game.stars[i]
            for s in range(3):
                c = GOLD if s < st else rgb(60, 60, 70)
                fb.fill_rect(x + 3 + s * 6, y + 14, 4, 3, c)
        lvl = game.level
        self.centered(lvl["name"], 92, WHITE, 1.0)
        par = lvl["par"]
        self.centered("PAR %d.%02d / %d.%02d" % (int(par[0]), int(par[0] * 100) % 100,
                                                 int(par[1]), int(par[1] * 100) % 100),
                      104, CYAN, 1.0)
        b = game.best[game.level_idx]
        if b:
            self.centered("BEST %d.%02d" % (b // 100, b % 100), 114, GOLD, 1.0)
        else:
            self.centered("A: RIDE   B: BACK", 114, GREY, 1.0)
        if game.popup:
            self.centered(game.popup[0], 78, RED, 1.0, min(1.0, game.popup[1] * 2.5))

    def _settings(self, fb, game, clock):
        self._sky(fb, SKIES[2], 0, clock)
        self._panel(fb, 12, 20, 104, 88)
        self.centered("SETTINGS", 28, GOLD, 1.0)
        rows = [("SOUND", "ON" if game.sound_on else "OFF"),
                ("RUMBLE", "ON" if game.rumble_on else "OFF"),
                ("BACK", "")]
        for i, (label, val) in enumerate(rows):
            y = 48 + i * 16
            sel = i == game.setting_idx
            c = GOLD if sel else WHITE
            if sel:
                self.text(">", 24, y, c)
            self.text(label, 34, y, c)
            if val:
                self.text(val, 84, y, CYAN if val == "ON" else GREY)
        self.centered("A / LEFT-RIGHT: TOGGLE", 108, GREY, 1.0)

    def _pause(self, fb, game):
        # Dim the world with crosshatched INK stripes.
        for y in range(0, H, 4):
            fb.fill_rect(0, y, W, 2, INK)
        self._panel(fb, 20, 30, 88, 68)
        self.centered("PAUSED", 38, GOLD, 1.0)
        for i, o in enumerate(("RESUME", "RESTART", "QUIT")):
            y = 56 + i * 12
            c = GOLD if i == game.pause_idx else WHITE
            if i == game.pause_idx:
                self.text(">", 32, y, c)
            self.centered(o, y, c, 1.0)

    def _crash_overlay(self, fb, game):
        self.centered("WRECKED!", 52, RED, 1.0)
        why = {"hit": "WATCH THE HAZARDS", "fell": "MIND THE GAP",
               "wiped out": "STICK THE LANDING"}.get(game.crash_reason, "OOPS")
        self.centered(why, 66, WHITE, 1.0)
        if game.crash_t > 0.35:
            self.centered("A: RETRY", 82, GREY, 1.0)

    def _complete(self, fb, game):
        self._panel(fb, 10, 22, 108, 84)
        self.centered("FINISH!", 30, GOLD, 1.0)
        t = game.final_time
        self.centered("TIME %d.%02d" % (int(t), int(t * 100) % 100), 46, WHITE, 1.0)
        par = game.level["par"]
        self.centered("PAR %d.%02d" % (int(par[0]), int(par[0] * 100) % 100),
                      58, CYAN, 1.0)
        # Chunky stars.
        n = game.final_stars
        for s in range(3):
            cx = 44 + s * 20
            c = GOLD if s < n else rgb(50, 50, 60)
            fb.fill_rect(cx - 2, 68, 4, 10, c)
            fb.fill_rect(cx - 6, 70, 12, 4, c)
            fb.fill_rect(cx - 4, 66, 8, 2, c)
            fb.fill_rect(cx - 4, 78, 8, 2, c)
        b = game.best[game.level_idx]
        self.centered("BEST %d.%02d" % (b // 100, b % 100), 88, GOLD, 1.0)
        self.centered("A: NEXT   B: LEVELS", 104, GREY, 1.0)

    # ------------------------------------------------------------- top level
    def render(self, game):
        fb = engine_draw.back_fb()
        clock = game.clock
        st = game.state

        if st == "title":
            self._title(fb, game, clock)
            return
        if st == "settings":
            self._settings(fb, game, clock)
            return
        if st == "level_select":
            self._level_select(fb, game, clock)
            return

        # World states share the race view.
        pal = SKIES[game.level_idx % len(SKIES)]
        cam = int(game.camera)
        self._sky(fb, pal, cam, clock)
        self._terrain(fb, game, pal, cam)
        self._finish(fb, game, cam)
        self._hazards(fb, game, cam, clock)
        if st != "crashed":
            self._bike(fb, game, cam, clock)
        self._particles(fb, game, cam)
        self._hud(fb, game)

        if st == "paused":
            self._pause(fb, game)
        elif st == "crashed":
            self._crash_overlay(fb, game)
        elif st == "complete":
            self._complete(fb, game)

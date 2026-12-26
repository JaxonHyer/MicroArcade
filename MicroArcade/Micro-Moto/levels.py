# Hand-authored Moto X3M-style stunt courses for Micro Moto.
# Terrain is a polyline of (x, y) points in screen-space (y grows downward).
# Gaps are x-ranges with no ground (pits). Hazards:
#   {"t": "spike", "x", "w", "y"}  -- ground strip, y resolved at load
#   {"t": "mine", "x", "y"}        -- sits on ground, y resolved at load
#   {"t": "saw", "x", "y0", "y1", "sp"} -- oscillating blade (absolute y)

import array
import math

LEVEL_COUNT = 20

# 256-step sin LUT (allocated once at import) so hazard oscillation avoids the
# per-frame math.sin transcendental. This WASM build's gc.collect() is broken,
# so every transient float leaks; math.sin in a per-frame hazard loop is what
# made saws stall the renderer. _SIN[i] is sin(i*2pi/256) scaled by 256.
_SIN_AI = 40.7436654315256  # 256 / (2*pi): radians -> LUT index
_SIN = [0] * 256
for _i in range(256):
    _SIN[_i] = int(math.sin(_i * 0.02454369260617026) * 256)
del _i

# Sentinel stored in the flat hazard array for an unresolved (None) hazard y.
# Real ground y values are >= 0, so anything below -1e8 marks "no ground".
_HZ_NONE = -1.0e9


def _ground_at_raw(points, gaps, x):
    for g0, g1 in gaps:
        if g0 <= x < g1:
            return None
    if x <= points[0][0]:
        return points[0][1]
    if x >= points[-1][0]:
        return points[-1][1]
    for i in range(len(points) - 1):
        x0, y0 = points[i]
        x1, y1 = points[i + 1]
        if x0 <= x <= x1:
            if x1 == x0:
                return y0
            t = (x - x0) / (x1 - x0)
            return y0 + (y1 - y0) * t
    return points[-1][1]


def _build_ground_table(points, gaps, width):
    """Precompute a float ground-top table indexed by integer world x.

    Returns (start, tab) where start is the lowest x the table covers and
    tab[i] is the ground y at x = start + i (None for a gap). Building this
    once per level turns the per-frame physics calls to ground_at()/slope_at()
    into O(1) table lookups instead of an O(points+gaps) linear scan every
    call -- the dominant cost in the physics hot path.
    """
    start = -16
    end = int(width) + 208
    n = end - start
    tab = [None] * n
    npts = len(points)
    ng = len(gaps)
    x_first = points[0][0]
    x_last = points[-1][0]
    y_first = points[0][1]
    y_last = points[-1][1]
    seg = 0
    xi = 0
    for x in range(start, end):
        # gaps first (matches _ground_at_raw ordering)
        g = 0
        while g < ng:
            gp = gaps[g]
            if gp[0] <= x < gp[1]:
                g = -1
                break
            g += 1
        if g < 0:
            xi += 1
            continue
        if x <= x_first:
            tab[xi] = y_first
        elif x >= x_last:
            tab[xi] = y_last
        else:
            while seg < npts - 2 and x > points[seg + 1][0]:
                seg += 1
            x0, y0 = points[seg]
            x1, y1 = points[seg + 1]
            if x1 == x0:
                tab[xi] = y0
            else:
                tab[xi] = y0 + (y1 - y0) * (x - x0) / (x1 - x0)
        xi += 1
    return start, tab


def ground_at(level, x):
    gt = level.get("_gt")
    if gt is not None:
        start, tab = gt
        i = int(x) - start
        if 0 <= i < len(tab) - 1:
            y0 = tab[i]
            y1 = tab[i + 1]
            if y0 is None:
                return None
            if y1 is None:
                return y0
            frac = x - (start + i)
            return y0 + (y1 - y0) * frac
        elif 0 <= i < len(tab):
            return tab[i]
        # Outside the cached range: clamp to the ends like the raw scan.
        pts = level["points"]
        return pts[-1][1] if x >= pts[-1][0] else pts[0][1]
    return _ground_at_raw(level["points"], level["gaps"], x)


def slope_at(level, x):
    # ground_at() is O(1) via the cached table, so two calls are cheap and
    # keep the slope interpolation identical to the original implementation.
    a = ground_at(level, x - 4.0)
    b = ground_at(level, x + 4.0)
    if a is None and b is None:
        return None
    if a is None:
        a = b
    if b is None:
        b = a
    return (b - a) / 8.0


def _lvl_of(points, gaps):
    return {"points": points, "gaps": gaps}


def _has_launch(points, gaps, hx):
    """True if a convex crest within [hx-70, hx-14] can launch the bike."""
    lvl = _lvl_of(points, gaps)
    x = hx - 14.0
    while x >= hx - 70.0:
        s_behind = slope_at(lvl, x - 8.0)
        s_ahead = slope_at(lvl, x)
        if (s_behind is not None and s_ahead is not None
                and s_behind < -0.05 and s_ahead > 0.05
                and (s_ahead - s_behind) > 0.35):
            return True
        x -= 2.0
    return False


def _in_gap(gaps, x):
    return any(g0 <= x < g1 for g0, g1 in gaps)


def _insert_kicker(points, gaps, hx):
    """Insert a ramp (up 15px over 20px, down over 18px) before hx.

    Returns True on success; points is mutated in sorted order.
    """
    a_x, b_x, c_x = hx - 42.0, hx - 22.0, hx - 4.0
    lvl = _lvl_of(points, gaps)
    if _in_gap(gaps, a_x) or _in_gap(gaps, b_x) or _in_gap(gaps, c_x):
        return False
    # Find surrounding existing points with room for all three.
    idx = None
    for i in range(len(points) - 1):
        if points[i][0] < a_x and points[i + 1][0] > c_x:
            idx = i + 1
            break
    if idx is None:
        return False
    y0 = ground_at(lvl, hx)
    if y0 is None:
        y0 = ground_at(lvl, hx - 6.0)
    if y0 is None:
        return False
    # Don't build into an already-steep face (natural ramp covers it).
    y_prev = ground_at(lvl, a_x - 6.0)
    if y_prev is not None and (y0 - y_prev) > 12.0:
        return False
    points[idx:idx] = [(a_x, y0), (b_x, y0 - 15.0), (c_x, y0)]
    return True


def _ensure_gap_kickers(points, gaps):
    """Shrink over-wide gaps and give every flat gap edge a launch ramp."""
    for i, (g0, g1) in enumerate(gaps):
        if g1 - g0 > 70.0:
            gaps[i] = (g0, g0 + 70.0)
    for g0, _g1 in list(gaps):
        lvl = _lvl_of(points, gaps)
        s = slope_at(lvl, g0 - 6.0)
        if s is not None and s < -0.15:
            continue  # already an uphill approach
        _insert_kicker(points, gaps, g0)


def _ensure_kickers(points, gaps, hazards, finish):
    """Guarantee every ground hazard is jumpable: shift hazards out of gap
    landing zones and insert a kicker ramp when no crest is in range."""
    _ensure_gap_kickers(points, gaps)
    for h in hazards:
        if h["t"] not in ("spike", "mine"):
            continue
        hx = float(h["x"])
        # Landing zone right after a gap: bike touches down well past the
        # edge, so push the hazard clear of it before adding a kicker.
        for g0, g1 in gaps:
            if g1 < hx <= g1 + 55.0:
                hx = g1 + 63.0
        if hx >= finish - 30.0:
            hx = finish - 30.0
        # Nudge forward until a kicker fits (or a launch already exists).
        for _ in range(8):
            if _has_launch(points, gaps, hx):
                break
            if _insert_kicker(points, gaps, hx):
                break
            hx += 10.0
        h["x"] = hx


def _pack(level):
    """Pack a built level dict into a compact tuple for resident storage.

    The WASM heap is tight (520 KB SRAM, ~200-250 KB MicroPython heap) and
    gc.collect() is broken, so every transient object leaks. Holding 20 full
    level dicts -- each with a list of float-tuples for points/gaps and a
    list of hazard dicts -- uses too much resident memory and starves the
    per-call get_level() allocations during long sessions. This stores points,
    gaps AND hazards as flat array('f') (4 bytes/float) and the level as one
    tuple; get_level() rebuilds the dicts/lists on demand (they are transient).

    Hazards are stored flat: [count, then per hazard (type,x,a,b,c) ...] where
    type 0=spike (a=w, b=y), 1=mine (a=y), 2=saw (a=y0, b=y1, c=sp). A None
    hazard y is stored as the _HZ_NONE sentinel (ground-mounted hazards over a
    gap resolve to None at build time).
    """
    hz = array.array("f")
    hz.append(float(len(level["hazards"])))
    for h in level["hazards"]:
        t = h["t"]
        if t == "spike":
            y = h["y"]
            hz.append(0.0)
            hz.append(float(h["x"]))
            hz.append(float(h["w"]))
            hz.append(float(y) if y is not None else _HZ_NONE)
            hz.append(0.0)
        elif t == "mine":
            y = h["y"]
            hz.append(1.0)
            hz.append(float(h["x"]))
            hz.append(float(y) if y is not None else _HZ_NONE)
            hz.append(0.0)
            hz.append(0.0)
        else:  # saw
            hz.append(2.0)
            hz.append(float(h["x"]))
            hz.append(float(h["y0"]))
            hz.append(float(h["y1"]))
            hz.append(float(h["sp"]))
    pts = array.array("f")
    for px, py in level["points"]:
        pts.append(float(px))
        pts.append(float(py))
    gaps = array.array("f")
    for a, b in level["gaps"]:
        gaps.append(float(a))
        gaps.append(float(b))
    return (
        level["name"], pts, gaps, hz,
        level["finish"], level["par"], level["width"], level["spawn_x"],
    )


def _hazards_from_flat(hz):
    """Rebuild a list of hazard dicts from a packed flat hazard array."""
    nh = int(hz[0])
    out = []
    for i in range(nh):
        base = 1 + i * 5
        t = int(hz[base])
        x = hz[base + 1]
        a = hz[base + 2]
        b = hz[base + 3]
        c = hz[base + 4]
        if t == 0:  # spike
            y = None if b < -1.0e8 else b
            out.append({"t": "spike", "x": x, "w": int(a), "y": y})
        elif t == 1:  # mine
            y = None if a < -1.0e8 else a
            out.append({"t": "mine", "x": x, "y": y})
        else:  # saw
            out.append({"t": "saw", "x": x, "y0": a, "y1": b, "sp": c})
    return out


def _mk(name, points, gaps, hazards, finish, par):
    points = [(float(px), float(py)) for px, py in points]
    gaps = [(float(a), float(b)) for a, b in gaps]
    hazards = [dict(h) for h in hazards]
    _ensure_kickers(points, gaps, hazards, float(finish))
    last_x = points[-1][0]
    width = max(finish + 48.0, last_x)
    level = {
        "name": name,
        "points": points,
        "gaps": gaps,
        "hazards": hazards,
        "finish": float(finish),
        "par": (float(par[0]), float(par[1])),
        "width": float(width),
        "spawn_x": 16.0,
    }
    # Resolve ground-mounted hazard heights now that the polyline exists.
    for h in level["hazards"]:
        if h["t"] in ("spike", "mine"):
            gy = ground_at(level, h["x"])
            h["y"] = float(gy) if gy is not None else None
    return _pack(level)


_LEVELS = [
    _mk(
        "DUSTY TRAIL",
        [(0, 100), (130, 100), (170, 86), (210, 100), (240, 84), (258, 100),
         (330, 100), (360, 94), (395, 100), (415, 88), (435, 100), (460, 100),
         (490, 78), (525, 78), (575, 98), (640, 100), (700, 94), (760, 100),
         (860, 100)],
        [(525, 575)],
        [
            {"t": "spike", "x": 250, "w": 12},
            {"t": "mine", "x": 423},
            {"t": "spike", "x": 600, "w": 12},
        ],
        830,
        (26, 36),
    ),
    _mk(
        "MINEFIELD",
        [(0, 100), (140, 100), (180, 80), (220, 100), (300, 100), (340, 78),
         (380, 100), (540, 100), (585, 76), (615, 76), (665, 96), (720, 100),
         (790, 100), (830, 82), (870, 100), (960, 100)],
        [(615, 665)],
        [
            {"t": "mine", "x": 195},
            {"t": "spike", "x": 355, "w": 12},
            {"t": "mine", "x": 690},
            {"t": "mine", "x": 845},
        ],
        930,
        (30, 42),
    ),
    _mk(
        "SAW ALLEY",
        [(0, 100), (140, 100), (180, 90), (220, 100), (350, 100), (405, 80),
         (445, 100), (560, 100), (600, 94), (640, 100), (770, 100), (805, 80),
         (845, 100), (980, 100)],
        [],
        [
            {"t": "saw", "x": 260, "y0": 62, "y1": 96, "sp": 2.4},
            {"t": "spike", "x": 418, "w": 12},
            {"t": "saw", "x": 680, "y0": 58, "y1": 94, "sp": 1.8},
            {"t": "mine", "x": 818},
            {"t": "saw", "x": 755, "y0": 64, "y1": 96, "sp": 2.8},
        ],
        950,
        (32, 44),
    ),
    _mk(
        "RAMP RIDGE",
        [(0, 100), (120, 100), (165, 74), (200, 74), (255, 98), (330, 100),
         (375, 76), (405, 76), (420, 66), (485, 96), (560, 100), (615, 74),
         (650, 66), (720, 98), (800, 100), (845, 80), (885, 76), (890, 70),
         (950, 100), (1080, 100)],
        [(200, 255), (420, 485), (650, 720), (890, 950)],
        [
            {"t": "spike", "x": 290, "w": 12},
            {"t": "mine", "x": 530},
            {"t": "saw", "x": 770, "y0": 60, "y1": 94, "sp": 2.2},
            {"t": "spike", "x": 985, "w": 12},
        ],
        1040,
        (34, 46),
    ),
    _mk(
        "SPIKE RIDGE",
        [(0, 100), (110, 100), (155, 72), (195, 100), (255, 100), (295, 72),
         (325, 72), (340, 66), (395, 96), (450, 100), (490, 80), (530, 100),
         (580, 76), (615, 66), (665, 96), (720, 100), (765, 80), (810, 100),
         (920, 100), (965, 84), (1005, 100), (1120, 100)],
        [(340, 395), (615, 665)],
        [
            {"t": "spike", "x": 180, "w": 12},
            {"t": "mine", "x": 460},
            {"t": "saw", "x": 740, "y0": 70, "y1": 97, "sp": 2.6},
            {"t": "mine", "x": 785},
            {"t": "mine", "x": 978},
        ],
        1090,
        (36, 48),
    ),
    _mk(
        "GAP VALLEY",
        [(0, 100), (120, 100), (160, 76), (195, 76), (245, 98), (320, 100),
         (360, 74), (395, 74), (455, 98), (530, 100), (575, 72), (610, 72),
         (675, 98), (750, 100), (795, 78), (830, 78), (895, 100), (980, 100),
         (1020, 80), (1055, 80), (1120, 100), (1240, 100)],
        [(195, 245), (395, 455), (610, 675), (830, 895), (1055, 1120)],
        [
            {"t": "spike", "x": 275, "w": 12},
            {"t": "mine", "x": 490},
            {"t": "spike", "x": 710, "w": 12},
            {"t": "mine", "x": 935},
            {"t": "saw", "x": 1170, "y0": 64, "y1": 96, "sp": 2.4},
        ],
        1200,
        (38, 52),
    ),
    _mk(
        "THE WALL",
        [(0, 100), (100, 100), (160, 56), (220, 100), (300, 100), (350, 60),
         (400, 100), (440, 82), (470, 78), (525, 98), (575, 100), (640, 100),
         (690, 58), (735, 100), (840, 100), (885, 74), (925, 100),
         (1040, 100), (1090, 82), (1130, 100), (1260, 100)],
        [(470, 525)],
        [
            {"t": "spike", "x": 195, "w": 12},
            {"t": "mine", "x": 560},
            {"t": "saw", "x": 850, "y0": 66, "y1": 96, "sp": 2.8},
            {"t": "mine", "x": 905},
            {"t": "saw", "x": 1200, "y0": 62, "y1": 96, "sp": 2.2},
        ],
        1220,
        (40, 54),
    ),
    _mk(
        "NIGHT RIDE",
        [(0, 100), (130, 100), (175, 72), (215, 72), (270, 98), (350, 100),
         (395, 76), (435, 76), (500, 98), (580, 100), (625, 70), (665, 70),
         (730, 98), (820, 100), (865, 80), (905, 80), (970, 100),
         (1060, 100), (1105, 74), (1145, 74), (1210, 98), (1330, 100)],
        [(215, 270), (435, 500), (665, 730), (905, 970), (1145, 1210)],
        [
            {"t": "spike", "x": 300, "w": 12},
            {"t": "mine", "x": 545},
            {"t": "saw", "x": 775, "y0": 62, "y1": 96, "sp": 3.0},
            {"t": "mine", "x": 1010},
            {"t": "saw", "x": 1265, "y0": 66, "y1": 96, "sp": 2.2},
        ],
        1290,
        (42, 56),
    ),
    _mk(
        "CANYON LEAP",
        [(0, 100), (140, 100), (190, 70), (240, 70), (320, 100), (420, 100),
         (470, 64), (530, 64), (640, 100), (740, 100), (790, 68), (850, 68),
         (960, 100), (1080, 100), (1130, 72), (1190, 72), (1300, 100),
         (1450, 100)],
        [(240, 320), (530, 640), (850, 960), (1190, 1300)],
        [
            {"t": "spike", "x": 345, "w": 12},
            {"t": "mine", "x": 680},
            {"t": "saw", "x": 1000, "y0": 60, "y1": 96, "sp": 2.6},
            {"t": "mine", "x": 1330},
        ],
        1410,
        (44, 58),
    ),
    _mk(
        "PIXEL HELL",
        [(0, 100), (120, 100), (165, 74), (200, 74), (255, 98), (330, 100),
         (375, 74), (410, 74), (470, 98), (550, 100), (595, 70), (635, 70),
         (700, 98), (780, 100), (825, 76), (865, 76), (930, 98), (1010, 100),
         (1055, 72), (1095, 72), (1160, 98), (1250, 100), (1295, 78),
         (1335, 78), (1400, 100), (1540, 100)],
        [(200, 255), (410, 470), (635, 700), (865, 930), (1095, 1160),
         (1335, 1400)],
        [
            {"t": "spike", "x": 290, "w": 12},
            {"t": "mine", "x": 515},
            {"t": "saw", "x": 745, "y0": 60, "y1": 96, "sp": 3.2},
            {"t": "mine", "x": 975},
            {"t": "saw", "x": 1205, "y0": 64, "y1": 96, "sp": 2.8},
            {"t": "spike", "x": 1440, "w": 12},
        ],
        1500,
        (48, 64),
    ),
    _mk(
        "CANYON RUN",
        [(0, 100), (140, 100), (185, 72), (225, 72), (285, 98), (360, 100),
         (405, 76), (445, 76), (515, 98), (590, 100), (635, 70), (675, 70),
         (745, 98), (830, 100), (875, 80), (915, 80), (985, 100),
         (1080, 100), (1125, 74), (1165, 74), (1235, 98), (1340, 100),
         (1450, 100), (1520, 100)],
        [(225, 285), (445, 515), (675, 745), (915, 985), (1165, 1235)],
        [
            {"t": "spike", "x": 300, "w": 12},
            {"t": "mine", "x": 545},
            {"t": "saw", "x": 790, "y0": 62, "y1": 96, "sp": 2.4},
            {"t": "mine", "x": 1010},
            {"t": "saw", "x": 1290, "y0": 64, "y1": 96, "sp": 2.6},
        ],
        1480,
        (50, 66),
    ),
    _mk(
        "SPIKE CANYON",
        [(0, 100), (130, 100), (175, 70), (215, 70), (275, 98), (350, 100),
         (390, 74), (435, 74), (505, 98), (580, 100), (620, 72), (665, 72),
         (735, 98), (820, 100), (860, 78), (905, 78), (975, 100),
         (1070, 100), (1110, 76), (1155, 76), (1225, 98), (1330, 100),
         (1400, 100), (1470, 100)],
        [(215, 275), (435, 505), (665, 735), (905, 975), (1155, 1225)],
        [
            {"t": "spike", "x": 290, "w": 12},
            {"t": "mine", "x": 545},
            {"t": "saw", "x": 790, "y0": 60, "y1": 96, "sp": 2.6},
            {"t": "mine", "x": 1010},
            {"t": "saw", "x": 1290, "y0": 62, "y1": 96, "sp": 2.8},
        ],
        1470,
        (52, 68),
    ),
    _mk(
        "SAW MINES",
        [(0, 100), (130, 100), (175, 72), (215, 72), (275, 98), (350, 100),
         (390, 76), (435, 76), (505, 98), (580, 100), (620, 70), (665, 70),
         (735, 98), (820, 100), (860, 80), (905, 80), (975, 100),
         (1070, 100), (1110, 74), (1155, 74), (1225, 98), (1330, 100),
         (1400, 100), (1470, 100)],
        [(215, 275), (435, 505), (665, 735), (905, 975), (1155, 1225)],
        [
            {"t": "mine", "x": 300},
            {"t": "saw", "x": 545, "y0": 58, "y1": 96, "sp": 2.8},
            {"t": "mine", "x": 790},
            {"t": "saw", "x": 1010, "y0": 60, "y1": 96, "sp": 3.0},
            {"t": "mine", "x": 1290},
            {"t": "saw", "x": 1400, "y0": 62, "y1": 96, "sp": 3.2},
        ],
        1470,
        (54, 70),
    ),
    _mk(
        "DUSK DRIFT",
        [(0, 100), (130, 100), (175, 74), (215, 74), (275, 98), (350, 100),
         (390, 78), (435, 78), (505, 98), (580, 100), (620, 72), (665, 72),
         (735, 98), (820, 100), (860, 76), (905, 76), (975, 100),
         (1070, 100), (1110, 78), (1155, 78), (1225, 98), (1330, 100),
         (1400, 100), (1470, 100), (1500, 100)],
        [(215, 275), (435, 505), (665, 735), (905, 975), (1155, 1225)],
        [
            {"t": "spike", "x": 290, "w": 12},
            {"t": "mine", "x": 545},
            {"t": "saw", "x": 790, "y0": 62, "y1": 96, "sp": 2.6},
            {"t": "mine", "x": 1010},
            {"t": "saw", "x": 1290, "y0": 64, "y1": 96, "sp": 3.0},
        ],
        1500,
        (56, 72),
    ),
    _mk(
        "RIDGE RUNNER",
        [(0, 100), (130, 100), (175, 72), (215, 72), (275, 98), (350, 100),
         (390, 76), (435, 76), (505, 98), (580, 100), (620, 70), (665, 70),
         (735, 98), (820, 100), (860, 80), (905, 80), (975, 100),
         (1070, 100), (1110, 74), (1155, 74), (1225, 98), (1330, 100),
         (1400, 100), (1470, 100), (1540, 100)],
        [(215, 275), (435, 505), (665, 735), (905, 975), (1155, 1225)],
        [
            {"t": "spike", "x": 290, "w": 12},
            {"t": "mine", "x": 545},
            {"t": "saw", "x": 790, "y0": 60, "y1": 96, "sp": 2.8},
            {"t": "mine", "x": 1010},
            {"t": "saw", "x": 1290, "y0": 62, "y1": 96, "sp": 3.0},
        ],
        1540,
        (58, 74),
    ),
    _mk(
        "GAP GRIND",
        [(0, 100), (120, 100), (165, 74), (205, 74), (265, 98), (340, 100),
         (385, 76), (425, 76), (495, 98), (570, 100), (615, 70), (655, 70),
         (725, 98), (810, 100), (855, 80), (895, 80), (965, 100),
         (1060, 100), (1105, 72), (1145, 72), (1215, 98), (1320, 100),
         (1430, 100), (1540, 100), (1620, 100)],
        [(205, 265), (425, 495), (655, 725), (895, 965), (1145, 1215)],
        [
            {"t": "spike", "x": 300, "w": 12},
            {"t": "mine", "x": 545},
            {"t": "saw", "x": 790, "y0": 60, "y1": 96, "sp": 3.0},
            {"t": "mine", "x": 1010},
            {"t": "saw", "x": 1290, "y0": 64, "y1": 96, "sp": 3.2},
            {"t": "spike", "x": 1460, "w": 12},
        ],
        1590,
        (60, 76),
    ),
    _mk(
        "NIGHT CHASE",
        [(0, 100), (130, 100), (175, 72), (215, 72), (275, 98), (350, 100),
         (390, 76), (435, 76), (505, 98), (580, 100), (620, 70), (665, 70),
         (735, 98), (820, 100), (860, 78), (905, 78), (975, 100),
         (1070, 100), (1110, 74), (1155, 74), (1225, 98), (1330, 100),
         (1400, 100), (1470, 100), (1540, 100), (1600, 100)],
        [(215, 275), (435, 505), (665, 735), (905, 975), (1155, 1225)],
        [
            {"t": "spike", "x": 290, "w": 12},
            {"t": "mine", "x": 545},
            {"t": "saw", "x": 790, "y0": 62, "y1": 96, "sp": 3.0},
            {"t": "mine", "x": 1010},
            {"t": "saw", "x": 1290, "y0": 64, "y1": 96, "sp": 3.2},
            {"t": "spike", "x": 1460, "w": 12},
        ],
        1600,
        (62, 78),
    ),
    _mk(
        "STORM SPRINT",
        [(0, 100), (130, 100), (175, 74), (215, 74), (275, 98), (350, 100),
         (390, 78), (435, 78), (505, 98), (580, 100), (620, 72), (665, 72),
         (735, 98), (820, 100), (860, 80), (905, 80), (975, 100),
         (1070, 100), (1110, 76), (1155, 76), (1225, 98), (1330, 100),
         (1400, 100), (1470, 100), (1540, 100), (1600, 100), (1640, 100)],
        [(215, 275), (435, 505), (665, 735), (905, 975), (1155, 1225)],
        [
            {"t": "spike", "x": 290, "w": 12},
            {"t": "mine", "x": 545},
            {"t": "saw", "x": 790, "y0": 62, "y1": 96, "sp": 3.2},
            {"t": "mine", "x": 1010},
            {"t": "saw", "x": 1290, "y0": 66, "y1": 96, "sp": 3.4},
            {"t": "spike", "x": 1460, "w": 12},
        ],
        1640,
        (64, 80),
    ),
    _mk(
        "FINAL FURY",
        [(0, 100), (130, 100), (175, 72), (215, 72), (275, 98), (350, 100),
         (390, 76), (435, 76), (505, 98), (580, 100), (620, 70), (665, 70),
         (735, 98), (820, 100), (860, 78), (905, 78), (975, 100),
         (1070, 100), (1110, 74), (1155, 74), (1225, 98), (1330, 100),
         (1400, 100), (1470, 100), (1540, 100), (1600, 100),
         (1650, 100), (1700, 100)],
        [(215, 275), (435, 505), (665, 735), (905, 975), (1155, 1225)],
        [
            {"t": "spike", "x": 290, "w": 12},
            {"t": "mine", "x": 545},
            {"t": "saw", "x": 790, "y0": 64, "y1": 96, "sp": 3.4},
            {"t": "mine", "x": 1010},
            {"t": "saw", "x": 1290, "y0": 66, "y1": 96, "sp": 3.6},
            {"t": "spike", "x": 1460, "w": 12},
            {"t": "mine", "x": 1600},
        ],
        1700,
        (66, 82),
    ),
    _mk(
        "BY THE SEAT",
        [(0, 100), (130, 100), (175, 74), (215, 74), (275, 98), (350, 100),
         (390, 78), (435, 78), (505, 98), (580, 100), (620, 72), (665, 72),
         (735, 98), (820, 100), (860, 80), (905, 80), (975, 100),
         (1070, 100), (1110, 76), (1155, 76), (1225, 98), (1330, 100),
         (1400, 100), (1470, 100), (1540, 100), (1600, 100),
         (1650, 100), (1700, 100), (1760, 100)],
        [(215, 275), (435, 505), (665, 735), (905, 975), (1155, 1225)],
        [
            {"t": "spike", "x": 290, "w": 12},
            {"t": "mine", "x": 545},
            {"t": "saw", "x": 790, "y0": 64, "y1": 96, "sp": 3.6},
            {"t": "mine", "x": 1010},
            {"t": "saw", "x": 1290, "y0": 68, "y1": 96, "sp": 3.8},
            {"t": "spike", "x": 1460, "w": 12},
            {"t": "mine", "x": 1620},
        ],
        1760,
        (68, 84),
    ),
]


# Flatten the 20 packed level tuples into three shared flat arrays plus a
# compact index, then drop the per-level tuples/arrays. This minimizes
# resident object overhead (3 arrays + one index list instead of 20 tuples +
# 60 arrays) so all 20 levels fit in the tight WASM heap alongside the
# per-frame render allocations. gc.collect() is broken, but del drops the
# refcounts so the per-level objects are reclaimed.
def _flatten_levels():
    pt = array.array("f")
    gp = array.array("f")
    hz = array.array("f")
    idx = []
    for (name, pts, gaps, h, finish, par, width, spawn_x) in _LEVELS:
        poff = len(pt) // 2
        pt.extend(pts)
        goff = len(gp) // 2
        gp.extend(gaps)
        hoff = len(hz)
        nh = int(h[0])
        hz.extend(h)
        idx.append((name, poff, len(pts) // 2, goff, len(gaps) // 2,
                    hoff, nh, finish, par, width, spawn_x))
    return pt, gp, hz, idx


_PT_ALL, _GP_ALL, _HZ_ALL, _LEVEL_INDEX = _flatten_levels()
del _LEVELS


def get_level(index):
    index = max(0, min(LEVEL_COUNT - 1, int(index)))
    # Read this level's slice of the shared flat arrays and rebuild the
    # dicts/lists the physics/render code expects. Fresh objects every call
    # so runtime tweaks never leak across reloads.
    (name, poff, pcnt, goff, gcnt, hoff, nh,
     finish, par, width, spawn_x) = _LEVEL_INDEX[index]
    sp = _PT_ALL[poff:poff + pcnt * 2]
    sg = _GP_ALL[goff:goff + gcnt * 2]
    sh = _HZ_ALL[hoff:hoff + 1 + nh * 5]
    points = [(sp[i], sp[i + 1]) for i in range(0, len(sp), 2)]
    gaplist = [(sg[i], sg[i + 1]) for i in range(0, len(sg), 2)]
    lvl = {
        "index": index,
        "name": name,
        "points": points,
        "gaps": gaplist,
        "hazards": _hazards_from_flat(sh),
        "finish": finish,
        "par": par,
        "width": width,
        "spawn_x": spawn_x,
    }
    # Precompute the integer-x ground-top table so per-frame physics lookups
    # are O(1) instead of an O(points+gaps) scan.
    lvl["_gt"] = _build_ground_table(lvl["points"], lvl["gaps"], lvl["width"])
    return lvl


def saw_y(hazard, clock):
    # Integer mid/amp + 256-step sin LUT: no math.sin transcendental and no
    # per-frame float objects (the WASM build leaks them). Equivalent to the
    # old mid + amp * math.sin(clock * sp), quantized to whole pixels (the
    # renderer snaps to a 2px grid and the sim only uses this for collision).
    mid = (int(hazard["y0"]) + int(hazard["y1"])) >> 1
    amp = (int(hazard["y1"]) - int(hazard["y0"])) >> 1
    idx = int(clock * hazard["sp"] * _SIN_AI) & 255
    return mid + (amp * _SIN[idx]) // 256

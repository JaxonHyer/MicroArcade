# SpriteBound stage data - three hand-authored vertical climbs.
#
# Geometry conventions:
#   - Platform tuples are (x, y_top, width, kind, extra) with y increasing
#     DOWNWARD; the climb goes toward negative y.
#   - Kinds: "n" normal, "v" vanishing crystal, "m" moving glide-plate,
#     "s" springboard, "g" flag platform.
#   - Mover extra = (range_px, period_s, phase_s) for a sine glide.
#   - Jump reach with the tuned physics: ~32 px straight up, ~46 px after a
#     springboard, ~90 px of horizontal range - every gap below respects that.

STAGE_NAMES = ("SUNSET STEPS", "GLASS GARDEN", "STAR SUMMIT")
STAGE_BGS = ("bg_sunset", "bg_garden", "bg_summit")
STAGE_TILESET = ("tile_sunset", "tile_garden", "tile_summit")

STAGES = (
    {
        "name": STAGE_NAMES[0],
        "bg": STAGE_BGS[0],
        "tiles": STAGE_TILESET[0],
        "hint": "REACH THE FLAG!",
        "spawn": (58, 96),
        "plats": (
            (36, 110, 56, "n"),
            (4, 86, 32, "n"),
            (64, 62, 36, "n"),
            (28, 40, 24, "v"),
            (84, 22, 44, "n"),
            (32, 0, 16, "s"),
            (72, -48, 40, "n"),
            (8, -70, 28, "n"),
            (52, -92, 36, "n"),
            (96, -112, 24, "v"),
            (40, -132, 48, "n"),
            (84, -154, 32, "m", (18, 3.2, 0.0)),
            (12, -176, 36, "n"),
            (68, -198, 40, "n"),
        ),
        "flag": (92, -198),
        "gems": (
            (20, 76), (80, 52), (38, 30), (102, 12), (40, -20),
            (88, -58), (18, -80), (66, -102), (56, -142), (100, -208),
        ),
        "slimes": ((86, 13, 86, 116), (56, -101, 56, 82)),
        "bats": (),
    },
    {
        "name": STAGE_NAMES[1],
        "bg": STAGE_BGS[1],
        "tiles": STAGE_TILESET[1],
        "hint": "CRYSTALS CRUMBLE!",
        "spawn": (36, 96),
        "plats": (
            (20, 110, 44, "n"),
            (76, 88, 32, "n"),
            (28, 68, 28, "n"),
            (76, 46, 32, "m", (16, 2.8, 0.0)),
            (12, 24, 28, "v"),
            (52, 2, 16, "s"),
            (84, -44, 44, "n"),
            (44, -66, 24, "v"),
            (8, -88, 32, "n"),
            (60, -108, 32, "m", (20, 3.4, 1.2)),
            (96, -130, 24, "v"),
            (48, -152, 36, "n"),
            (4, -174, 40, "n"),
            (72, -196, 44, "n"),
        ),
        "flag": (98, -196),
        "gems": (
            (90, 78), (38, 58), (84, 36), (20, 14), (60, -26),
            (104, -54), (52, -76), (20, -98), (66, -118), (104, -140),
            (56, -162), (14, -184),
        ),
        "slimes": ((30, 59, 28, 44), (94, -53, 94, 120), (50, -161, 50, 72)),
        "bats": ((64, -20), (30, -130)),
    },
    {
        "name": STAGE_NAMES[2],
        "bg": STAGE_BGS[2],
        "tiles": STAGE_TILESET[2],
        "hint": "STOMP OR DODGE!",
        "spawn": (60, 96),
        "plats": (
            (44, 110, 40, "n"),
            (88, 86, 24, "n"),
            (44, 64, 20, "n"),
            (8, 44, 24, "v"),
            (52, 24, 16, "s"),
            (96, -22, 28, "n"),
            (52, -44, 20, "n"),
            (14, -64, 28, "n"),
            (56, -86, 28, "m", (22, 3.0, 0.0)),
            (100, -106, 20, "n"),
            (56, -128, 24, "v"),
            (12, -148, 32, "n"),
            (64, -168, 36, "n"),
            (20, -190, 28, "m", (14, 2.6, 0.5)),
            (72, -212, 48, "n"),
        ),
        "flag": (100, -212),
        "gems": (
            (96, 76), (52, 54), (16, 34), (58, 4), (102, -32),
            (58, -54), (22, -74), (62, -96), (106, -116), (62, -138),
            (18, -158), (70, -178), (26, -200), (84, -222),
        ),
        "slimes": ((66, -177, 66, 92), (74, -221, 74, 112)),
        "bats": ((80, -58), (40, -140), (100, -92)),
    },
)


def build_platforms(stage_index):
    """Instantiate mutable platform dicts from a stage definition."""
    plats = []
    for entry in STAGES[stage_index]["plats"]:
        x, y, w, kind = entry[0], entry[1], entry[2], entry[3]
        plat = {
            "x": float(x),
            "y": float(y),
            "base_x": float(x),
            "w": w,
            "kind": kind,
            # vanish state: 0 solid, >0 wobbling, -1 gone (respawn timer)
            "vanish": 0.0,
            "respawn": 0.0,
            # mover params + cached position delta for carrying the player
            "range": 0.0,
            "period": 1.0,
            "phase": 0.0,
            "dx": 0.0,
            # spring squash animation timer
            "squash": 0.0,
        }
        if kind == "m":
            plat["range"] = float(entry[4][0])
            plat["period"] = float(entry[4][1])
            plat["phase"] = float(entry[4][2])
        plats.append(plat)
    return plats

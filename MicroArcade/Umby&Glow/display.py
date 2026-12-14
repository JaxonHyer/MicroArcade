## Color display for the Umby&Glow -> Thumby Color port.
##
## The original targeted the Thumby's 1-bit 72x40 panel through raw SPI writes
## in a viper ``display_update``. The Thumby Color engine exposes a 128x128
## RGB565 framebuffer via ``engine_draw.back_fb()``; the engine presents that
## buffer automatically after each ``engine.tick()``, so ``display_update`` is a
## no-op here. The 72x40 game world is rendered centered on the 128x128 panel.

import engine_draw

WORLD_W = 72
WORLD_H = 40
SCREEN_W = 128
SCREEN_H = 128
# Scale the 72x40 game world to fill the screen width while keeping the
# Thumby's native 72:40 aspect ratio. The content is 128x71, letterboxed
# with ~28px margins top and bottom - matching the original display shape.
SCALE_W = 128
SCALE_H = WORLD_H * SCALE_W // WORLD_W  # 71
OFF_X = 0
OFF_Y = (SCREEN_H - SCALE_H) // 2       # 28

# Target->source pixel index maps for nearest-neighbour scaling.
_SX = [x * WORLD_W // SCALE_W for x in range(SCALE_W)]
_SY = [y * WORLD_H // SCALE_H for y in range(SCALE_H)]

# RGB565 greyscale palette. Every value expands to an exact R==G==B 8-bit
# grey (verified: 0x0841->8, 0x1082->16, 0x18C3->24, 0xE73C->231,
# 0xEF7D->239, 0xF7BE->247, 0xFFFF->255). The original 1-bit composite is
# remapped to depth-coded grey terrain, brighter grey sprites, and dark text.
SKY = 0xF7BE            # sky (light grey)
BACK_TERR = 0x0841      # back-layer terrain (near-black)
MID_TERR = 0x18C3       # mid-layer terrain (dark grey)
FORE_TERR = 0xE73C      # fore-layer terrain (light grey)
SPRITE_BACK = 0x1082    # back-stage sprites / shadows (dark grey)
SPRITE_MID = 0xEF7D     # mid-stage sprites (light grey)
SPRITE_FORE = 0xFFFF    # fore-stage sprites (players, monsters - white)
HUD = 0x0841            # overlay / dialog text (near-black, readable on light)

_fb = None


def get_fb():
    """Return the engine's back framebuffer, creating it on first use."""
    global _fb
    if _fb is None:
        _fb = engine_draw.back_fb()
    return _fb


def display_update():
    """No-op: the engine flushes ``back_fb`` after every tick."""
    return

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
OFF_X = (SCREEN_W - WORLD_W) // 2  # 28
OFF_Y = (SCREEN_H - WORLD_H) // 2  # 44

# RGB565 palette. The original 1-bit composite is remapped to depth-coded
# terrain colors, bright sprites, and a yellow HUD.
SKY = 0x0591            # sky
BACK_TERR = 0x1A4D      # back-layer terrain (darkest)
MID_TERR = 0x7B29       # mid-layer terrain
FORE_TERR = 0xE9C5      # fore-layer terrain (lightest)
SPRITE_BACK = 0x9C7E    # back-stage sprites / shadows
SPRITE_MID = 0xBFBF     # mid-stage sprites
SPRITE_FORE = 0xFFFF    # fore-stage sprites (players, monsters)
HUD = 0xFFE0            # overlay / dialog text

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

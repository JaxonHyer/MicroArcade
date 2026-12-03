# BMP asset loading, blitting, and bitmap-font text for Thumby Color.
#
# Every visual in SpriteBound is a pre-generated 16bpp RGB565 BMP in assets/
# (built by tools/generate_assets.py).  This module parses those BMPs at
# runtime, wraps them as framebuf.FrameBuffers for fast hardware blitting, and
# falls back to per-pixel drawing when framebuf is unavailable (headless tests).
import struct

try:
    import framebuf
except ImportError:
    framebuf = None

KEY_COLOR = 0xF81F  # pure magenta = transparent

# Base directory of this file, when the host exposes it (CPython + CPython-
# based MicroPython builds do).  Used to make asset paths independent of the
# process working directory.  On bare MicroPython builds __file__ may be a
# bare name, in which case the launcher's CWD (the game folder) is used.
_GAME_DIR = ""
try:
    _here = __file__
    if _here and "/" in _here:
        _GAME_DIR = _here.rsplit("/", 1)[0]
except (NameError, OSError):
    _GAME_DIR = ""


def _load_bmp_pixels(data):
    """Parse a 16bpp BI_BITFIELDS BMP into (width, height, [rgb565])."""
    if len(data) < 66 or data[0:2] != b"BM":
        return None
    off = struct.unpack_from("<I", data, 10)[0]
    hdr_size, width, height = struct.unpack_from("<Iii", data, 14)
    bpp, compression = struct.unpack_from("<HH", data, 28)
    if hdr_size not in (40, 52, 108, 124) or bpp != 16 or compression != 3:
        return None
    bottom_up = height > 0
    height = abs(height)
    stride = ((width * 2 + 3) // 4) * 4
    pixels = []
    if stride == width * 2 and not bottom_up:
        # No padding, rows already top-to-bottom: bulk-unpack in one shot.
        pixels.extend(struct.unpack_from("<%dH" % (width * height), data, off))
        return width, height, pixels
    for row in range(height):
        src = height - 1 - row if bottom_up else row
        base = off + src * stride
        pixels.extend(struct.unpack_from("%dH" % width, data, base))
    return width, height, pixels


class GfxSprite:
    """A loaded BMP image that can blit itself with magenta transparency."""

    __slots__ = ("w", "h", "pixels", "fb", "_buf")

    def __init__(self, width, height, pixels):
        self.w = width
        self.h = height
        self.pixels = pixels
        self.fb = None
        self._buf = None
        if framebuf is not None:
            buf = bytearray(width * height * 2)
            mv = memoryview(buf)
            i = 0
            for c in pixels:
                mv[i] = c & 0xFF
                mv[i + 1] = (c >> 8) & 0xFF
                i += 2
            self._buf = buf
            self.fb = framebuf.FrameBuffer(buf, width, height, framebuf.RGB565)

    def blit(self, dst, x, y):
        ix = int(x)
        iy = int(y)
        if ix <= -self.w or ix >= 128 or iy <= -self.h or iy >= 128:
            return
        if self.fb is not None and hasattr(dst, "blit"):
            dst.blit(self.fb, ix, iy, KEY_COLOR)
            return
        px = self.pixels
        w = self.w
        y0 = max(0, iy)
        y1 = min(128, iy + self.h)
        x0 = max(0, ix)
        x1 = min(128, ix + w)
        for ry in range(y0 - iy, y1 - iy):
            row = ry * w
            dy = iy + ry
            for rx in range(x0 - ix, x1 - ix):
                c = px[row + rx]
                if c != KEY_COLOR:
                    dst.pixel(x0 + rx, dy, c)


class AssetBank:
    """Lazily loads and caches BMP sprites from the assets/ directory."""

    def __init__(self, base_dir="assets"):
        if base_dir.startswith("/") or _GAME_DIR == "":
            self.base = base_dir
        else:
            self.base = _GAME_DIR + "/" + base_dir
        self._cache = {}

    def get(self, name):
        spr = self._cache.get(name, False)
        if spr is False:
            spr = None
            try:
                with open(self.base + "/" + name + ".bmp", "rb") as f:
                    data = f.read()
                parsed = _load_bmp_pixels(data)
                if parsed is not None:
                    spr = GfxSprite(parsed[0], parsed[1], parsed[2])
            except OSError:
                spr = None
            self._cache[name] = spr
        return spr

    def drop(self, name):
        """Release a cached sprite (frees its pixel buffer + FrameBuffer)."""
        self._cache.pop(name, None)


class BitmapFont:
    """5x7 pixel font rendered from pre-generated per-color glyph atlases.

    Each glyph is a standalone 6x7 sprite (5 art pixels + 1 spacing column),
    so text drawing is a run of fast transparent blits.
    """

    ORDER = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!.,:-'?/+>"
    COLORS = ("white", "gold", "cyan", "pink", "silver", "ink")

    def __init__(self, bank):
        self.bank = bank
        self._glyphs = {}

    def _glyph(self, ch, color):
        key = (ch, color)
        spr = self._glyphs.get(key, False)
        if spr is False:
            spr = None
            atlas = self.bank.get("font_" + color)
            idx = self.ORDER.find(ch)
            if atlas is not None and idx >= 0:
                sx = idx * 6
                sy = 0
                sw = 5
                sh = 7
                px = []
                for ry in range(sh):
                    row = sy + ry
                    base = row * atlas.w + sx
                    px.extend(atlas.pixels[base:base + sw])
                spr = GfxSprite(sw, sh, px)
            self._glyphs[key] = spr
        return spr

    def measure(self, text):
        return len(str(text)) * 6 - 1

    def draw(self, dst, text, x, y, color="white"):
        cx = int(x)
        cy = int(y)
        for ch in str(text):
            if ch != " ":
                spr = self._glyph(ch, color)
                if spr is not None:
                    spr.blit(dst, cx, cy)
            cx += 6

    def center(self, dst, text, y, color="white", x0=0, w=128):
        cx = x0 + max(1, (w - self.measure(text)) // 2)
        self.draw(dst, text, cx, y, color)

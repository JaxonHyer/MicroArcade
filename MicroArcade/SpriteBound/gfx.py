# BMP asset loading, blitting, and bitmap-font text for Thumby Color.
#
# MEMORY DESIGN (matters on the real device: 520 KB SRAM total, roughly
# 200-250 KB of MicroPython heap after the engine's display buffers):
#
# BMP files are decoded straight into the bytearray that backs each
# framebuf.FrameBuffer using row-level slice assignment (C-level copies).
# No per-pixel Python lists or tuples are ever built on device: a 128x128
# image held as a Python int list alone costs ~96 KB, which is exactly the
# kind of allocation that crashes the game at boot.  Rows are also seek+read
# one at a time so even the compressed file bytes never fully materialize.
#
# The decoded pixel list exists only as a lazy fallback for headless test
# environments where framebuf is unavailable; the device blit path never
# touches it.
import struct

try:
    import framebuf
except ImportError:
    framebuf = None

KEY_COLOR = 0xF81F  # pure magenta = transparent

# Directory containing this module, when the host exposes it (CPython and
# CPython-derived MicroPython builds do).  Used so asset paths resolve no
# matter the process working directory.  On builds without __file__ the
# launcher's CWD (the game folder) is used - the Tiny Game Engine chdirs
# into /Games/<name> before execfile'ing main.py.
_GAME_DIR = ""
try:
    _here = __file__
    if _here and "/" in _here:
        _GAME_DIR = _here[:_here.rfind("/")]
except (NameError, OSError):
    _GAME_DIR = ""


def _decode_bmp(data):
    """Parse a 16bpp BI_BITFIELDS BMP from a small header buffer's metadata.

    Returns (width, height, layout) describing the pixel stream; rows are
    read from the file handle by the caller to keep peak RAM at one row.
    """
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
    return width, height, off, stride, bottom_up


def load_bmp(path):
    """Load a 16bpp RGB565 BMP into (width, height, bytearray).

    The bytearray is top-down, unpadded RGB565 - the exact layout a
    framebuf.RGB565 FrameBuffer expects.  Reads happen one row at a time
    (seek + read), so peak memory is the pixel buffer plus ~one row.
    """
    try:
        f = open(path, "rb")
    except OSError:
        return None
    try:
        header = f.read(66)
        parsed = _decode_bmp(header)
        if parsed is None:
            return None
        width, height, off, stride, bottom_up = parsed
        row_bytes = width * 2
        buf = bytearray(row_bytes * height)
        for row in range(height):
            src_row = height - 1 - row if bottom_up else row
            f.seek(off + src_row * stride)
            chunk = f.read(row_bytes)
            if len(chunk) != row_bytes:
                return None
            dst = row * row_bytes
            buf[dst:dst + row_bytes] = chunk
        return width, height, buf
    except (OSError, MemoryError):
        return None
    finally:
        f.close()


class GfxSprite:
    """A loaded BMP image that can blit itself with magenta transparency."""

    def __init__(self, width, height, buf):
        self.w = width
        self.h = height
        self._buf = buf          # bytearray: top-down unpadded RGB565 LE
        self._pixels = None      # lazy decoded list (headless fallback only)
        self.fb = None
        if framebuf is not None:
            self.fb = framebuf.FrameBuffer(buf, width, height, framebuf.RGB565)

    @property
    def pixels(self):
        """Decoded RGB565 int list (cached).  Device code must not use this;
        it exists for headless blits and tests where framebuf is absent."""
        if self._pixels is None:
            buf = self._buf
            px = []
            i = 0
            n = len(buf)
            while i < n:
                px.append(buf[i] | (buf[i + 1] << 8))
                i += 2
            self._pixels = px
        return self._pixels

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
            loaded = load_bmp(self.base + "/" + name + ".bmp")
            if loaded is not None:
                try:
                    spr = GfxSprite(loaded[0], loaded[1], loaded[2])
                except MemoryError:
                    spr = None  # graceful degradation, never crash the game
            self._cache[name] = spr
        return spr

    def drop(self, name):
        """Release a cached sprite (frees its pixel buffer + FrameBuffer)."""
        self._cache.pop(name, None)


class BitmapFont:
    """5x7 pixel font rendered from pre-generated per-color glyph atlases.

    Each glyph is a standalone 5x7 sprite copied out of its atlas at the
    byte level (70 bytes), so text drawing is a run of fast transparent
    blits with negligible RAM cost.
    """

    ORDER = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!.,:-'?/+>"
    COLORS = ("white", "gold", "cyan", "pink", "silver", "ink")

    def __init__(self, bank):
        self.bank = bank
        self._glyphs = {}
        # Color name -> small index, so glyph cache keys can be a single int
        # (ord(ch) * 8 + color_idx) instead of a freshly-allocated (ch, color)
        # tuple on every draw call -- tuple keys allocate per character per
        # frame and add GC pressure on the real device.
        self._color_idx = {}
        for _i, _name in enumerate(self.COLORS):
            self._color_idx[_name] = _i
        del _i, _name

    def _glyph(self, ch, color):
        key = ord(ch) * 8 + self._color_idx.get(color, 0)
        spr = self._glyphs.get(key, False)
        if spr is False:
            spr = None
            atlas = self.bank.get("font_" + color)
            idx = self.ORDER.find(ch)
            if atlas is not None and idx >= 0:
                sx = idx * 6
                row_bytes = atlas.w * 2
                gbuf = bytearray(10 * 7)
                for ry in range(7):
                    src = ry * row_bytes + sx * 2
                    dst = ry * 10
                    gbuf[dst:dst + 10] = atlas._buf[src:src + 10]
                spr = GfxSprite(5, 7, gbuf)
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

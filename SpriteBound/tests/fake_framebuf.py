"""Minimal pure-Python stand-in for MicroPython's framebuf module.

Installed into sys.modules by the SpriteBound test suite before the game
modules are imported, so gfx.py takes the exact same FrameBuffer + blit code
path it uses on the Thumby Color device (with magenta-key transparency).
"""
import struct


RGB565 = 1  # matches MicroPython's framebuf.RGB565 constant


class FrameBuffer:
    def __init__(self, buffer, width, height, fmt, stride=None):
        if not isinstance(buffer, memoryview):
            buffer = memoryview(buffer)
        self._buf = buffer
        self.width = width
        self.height = height
        self.fmt = fmt
        self.stride = width if stride is None else stride

    @property
    def pixels565(self):
        out = []
        for row in range(self.height):
            base = row * self.stride * 2
            out.extend(struct.unpack_from("%dH" % self.width, self._buf, base))
        return out

    def pixel(self, x, y, color):
        if 0 <= x < self.width and 0 <= y < self.height:
            idx = (y * self.stride + x) * 2
            self._buf[idx] = color & 0xFF
            self._buf[idx + 1] = (color >> 8) & 0xFF

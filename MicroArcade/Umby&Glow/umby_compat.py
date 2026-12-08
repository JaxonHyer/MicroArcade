# Compatibility shims for the Umby&Glow -> Thumby Color port.
#
# The original Umby&Glow targets the Thumby (1-bit) RP2350 firmware and leans
# heavily on MicroPython's `@micropython.viper`/`@micropython.native` decorators
# plus the viper-only `ptr8`/`ptr32`/`uint` types. The Thumby Color's vendored
# MicroPython build has no viper/native support (the parser rejects those
# decorators at import time) and no ptr8/ptr32/uint types, but it does expose
# `micropython.const`.
#
# The port keeps the original bit-twiddling logic intact by:
#   * dropping the viper/native decorators (plain Python),
#   * replacing ptr8/ptr32 with identity pass-throughs (array/bytearray
#     indexing already gives the same per-element access),
#   * replacing uint(x) with a 32-bit unsigned mask so signed array reads
#     reinterpret as unsigned exactly like viper's uint().
#
# `const` is imported from micropython when available.
try:
    from micropython import const
except ImportError:  # pragma: no cover - fallback for non-MicroPython hosts
    def const(x):
        return x


def ptr8(x):
    return x


def ptr32(x):
    return x


def uint(x):
    return x & 0xFFFFFFFF


class GameOver(Exception):
    """Raised by ``reset()`` when a game wants to restart from the title."""


def reset():
    raise GameOver()

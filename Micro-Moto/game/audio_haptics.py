# Lightweight optional haptics wrapper for Micro Moto.
#
# Micro Moto currently has no audio assets, so this is a haptics-only helper.
# It mirrors ThumbPong's AudioHaptics API (rumble + cleanup) so it can be wired
# into the render/input loop later without changing call sites.

try:
    import engine_io
except ImportError:
    engine_io = None


class AudioHaptics:
    def __init__(self, rumble=True):
        self.rumble = bool(rumble)

    def rumble_pulse(self, intensity=0.7):
        if self.rumble and engine_io is not None:
            try:
                engine_io.rumble(max(0.0, min(1.0, float(intensity))))
            except Exception:
                pass

    def cleanup(self):
        if engine_io is not None:
            try:
                engine_io.rumble(0.0)
            except Exception:
                pass

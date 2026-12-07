# 4-channel WAV SFX (Flash Scratch backed), Ambient Siren, Rumble & RGB LED

import sys

try:
    import gc
except ImportError:
    gc = None

try:
    import engine_audio
    from engine_resources import WaveSoundResource
except ImportError:
    engine_audio = None
    WaveSoundResource = None

try:
    import engine_io
except ImportError:
    engine_io = None


# Channel mapping (Tiny Game Engine provides exactly 4 mixer channels: 0..3)
_CHANNELS = {
    "waka1": 0,
    "waka2": 0,
    "pellet": 0,
    "fruit": 0,
    "siren1": 1,
    "siren2": 1,
    "siren3": 1,
    "siren4": 1,
    "fright": 1,
    "eyes": 1,
    "eat_ghost": 2,
    "menu_move": 2,
    "menu_ok": 2,
    "intro": 3,
    "death": 3,
    "extra_life": 3,
    "clear": 3,
    "intermission": 3,
}

# Retrigger period (seconds) for timer-driven ambient loop on channel 1
_AMBIENT_PERIODS = {
    "siren1": 0.46,
    "siren2": 0.37,
    "siren3": 0.29,
    "siren4": 0.22,
    "fright": 0.21,
    "eyes": 0.16,
}


class AudioHaptics:
    AMBIENT_CHANNEL = 1

    def __init__(self, sound_on=True, rumble_on=True):
        self.sound_on = bool(sound_on)
        self.rumble_on = bool(rumble_on)
        self._rumble_ms = 0.0
        self._led_ms = 0.0
        self._waka_toggle = 0
        self._ambient_kind = None
        self._ambient_timer = 0.0
        self._sfx = {}
        self._load_sfx()

    def _load_sfx(self):
        if engine_audio is None or WaveSoundResource is None:
            return
        try:
            engine_audio.set_volume(0.85)
        except Exception:
            pass
        # Default in_ram=False keeps PCM samples inside RP2350's 2 MB Flash Scratch area
        # so zero audio sample bytes consume MicroPython's constrained ~200 KB GC heap.
        for name in _CHANNELS:
            path = "sfx/" + name + ".wav"
            try:
                self._sfx[name] = WaveSoundResource(path)
            except Exception:
                try:
                    self._sfx[name] = WaveSoundResource(path, True)
                except Exception:
                    pass
        if gc is not None and sys.platform == "rp2":
            gc.collect()

    def play(self, name):
        if not self.sound_on or engine_audio is None:
            return
        res = self._sfx.get(name)
        if res is None:
            return
        ch = _CHANNELS.get(name, 0)
        try:
            engine_audio.play(res, ch, False)
        except Exception:
            pass

    def play_waka(self):
        name = "waka1" if self._waka_toggle == 0 else "waka2"
        self._waka_toggle ^= 1
        self.play(name)

    def reset_waka(self):
        self._waka_toggle = 0

    def stop_channel(self, ch):
        if engine_audio is None:
            return
        try:
            engine_audio.stop(int(ch))
        except Exception:
            pass

    def stop_ambient(self):
        if self._ambient_kind is not None:
            self._ambient_kind = None
            self._ambient_timer = 0.0
            self.stop_channel(self.AMBIENT_CHANNEL)

    def update_ambient(self, dt_s, kind):
        """Play timer-retriggered one-shot ambient loop ('siren1'..'siren4', 'fright', 'eyes', or None)."""
        if not self.sound_on or kind is None or engine_audio is None:
            self.stop_ambient()
            return
        if kind != self._ambient_kind:
            self._ambient_kind = kind
            self._ambient_timer = 0.0
        self._ambient_timer -= dt_s
        if self._ambient_timer <= 0.0:
            period = _AMBIENT_PERIODS.get(kind, 0.35)
            self._ambient_timer = period
            res = self._sfx.get(kind)
            if res is not None:
                try:
                    engine_audio.play(res, self.AMBIENT_CHANNEL, False)
                except Exception:
                    pass

    def stop_all_audio(self):
        self._ambient_kind = None
        self._ambient_timer = 0.0
        if engine_audio is not None:
            for ch in range(4):
                try:
                    engine_audio.stop(ch)
                except Exception:
                    pass

    def rumble(self, intensity, duration_ms):
        if not self.rumble_on or engine_io is None:
            return
        try:
            v = float(intensity)
            if v < 0.0:
                v = 0.0
            elif v > 1.0:
                v = 1.0
            engine_io.rumble(v)
            self._rumble_ms = float(duration_ms)
        except Exception:
            pass

    def pulse_led(self, rgb565_color, duration_ms):
        if engine_io is None:
            return
        try:
            engine_io.indicator(int(rgb565_color))
            self._led_ms = float(duration_ms)
        except Exception:
            pass

    def update(self, dt_ms):
        if self._rumble_ms > 0.0:
            self._rumble_ms -= dt_ms
            if self._rumble_ms <= 0.0:
                self._rumble_ms = 0.0
                if engine_io is not None:
                    try:
                        engine_io.rumble(0.0)
                    except Exception:
                        pass

        if self._led_ms > 0.0:
            self._led_ms -= dt_ms
            if self._led_ms <= 0.0:
                self._led_ms = 0.0
                self.restore_led()

    def stop_rumble(self):
        self._rumble_ms = 0.0
        if engine_io is not None:
            try:
                engine_io.rumble(0.0)
            except Exception:
                pass

    def restore_led(self):
        self._led_ms = 0.0
        if engine_io is not None:
            try:
                engine_io.indicator(None)
            except Exception:
                pass

    def cleanup(self):
        self.stop_all_audio()
        self.stop_rumble()
        self.restore_led()

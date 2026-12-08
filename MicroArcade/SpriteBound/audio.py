# WAV sound effects, haptic rumble, and front RGB LED for Thumby Color.
#
# All samples are pre-generated 8-bit PCM mono WAVs in sfx/ (see
# tools/generate_assets.py), played through the engine's 4 audio channels.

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


# Long jingles stream from flash instead of occupying game heap RAM; every
# other sample (~44 KB total) stays in RAM for low-latency one-shot playback.
STREAM_FROM_FLASH = ("win", "clear")

# name -> audio channel (0 = UI ticks, 1 = gameplay one-shots, 2 = jingles)
CHANNELS = {
    "menu_move": 0,
    "menu_ok": 0,
    "gem": 0,
    "crumble": 0,
    "jump": 1,
    "spring": 1,
    "stomp": 1,
    "hurt": 1,
    "fall": 1,
    "clear": 2,
    "win": 2,
}


class Audio:
    def __init__(self, sound_on=True):
        self.sound_on = bool(sound_on)
        self._rumble_ms = 0.0
        self._led_ms = 0.0
        self._sfx = {}
        self._load_sfx()

    def _load_sfx(self):
        if engine_audio is None or WaveSoundResource is None:
            return
        try:
            engine_audio.set_volume(0.85)
        except Exception:
            pass
        for name in CHANNELS:
            path = "sfx/" + name + ".wav"
            in_ram = name not in STREAM_FROM_FLASH
            try:
                self._sfx[name] = WaveSoundResource(path, in_ram)
            except Exception:
                try:
                    self._sfx[name] = WaveSoundResource(path)
                except Exception:
                    pass

    def play(self, name):
        if not self.sound_on or engine_audio is None:
            return
        res = self._sfx.get(name)
        if res is None:
            return
        try:
            engine_audio.play(res, CHANNELS.get(name, 1), False)
        except Exception:
            pass

    def rumble(self, intensity, duration_ms):
        if not self.rumble_on() or engine_io is None:
            return
        try:
            engine_io.rumble(max(0.0, min(1.0, float(intensity))))
            self._rumble_ms = float(duration_ms)
        except Exception:
            pass

    def rumble_on(self):
        return True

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

    def restore_led(self):
        self._led_ms = 0.0
        if engine_io is not None:
            try:
                engine_io.indicator(None)
            except Exception:
                pass

    def cleanup(self):
        self._rumble_ms = 0.0
        self._led_ms = 0.0
        if engine_io is not None:
            try:
                engine_io.rumble(0.0)
                engine_io.indicator(None)
            except Exception:
                pass
        if engine_audio is not None:
            for ch in range(4):
                try:
                    engine_audio.stop(ch)
                except Exception:
                    pass

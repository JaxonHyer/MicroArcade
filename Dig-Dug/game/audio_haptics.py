# 4-channel WAV SFX, Step-Synced Dig Dug Walking Melody, Haptic Rumble, and Front RGB LED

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


# Iconic bouncy Dig Dug step-synced walking riff (None = brief rhythmic rest)
WALK_RIFF_NORMAL = (
    "walk_g5", "walk_g5", "walk_g5", "walk_g5",
    "walk_g5", "walk_g5", "walk_ds5", "walk_e5",
    "walk_g5", None, "walk_g5", "walk_e5",
    "walk_d5", "walk_c5", "walk_d5", "walk_e5",
    "walk_g5", "walk_g5", "walk_g5", "walk_a5",
    "walk_g5", "walk_f5", "walk_e5", "walk_d5",
    "walk_c5", "walk_d5", "walk_e5", "walk_g5",
    "walk_a5", "walk_g5", "walk_e5", None,
)

# Transposed urgent Hurry-Up / Last-Enemy-Escape walking riff
WALK_RIFF_FAST = (
    "walk_c6", "walk_c6", "walk_c6", "walk_c6",
    "walk_c6", "walk_a5", "walk_g5", "walk_a5",
    "walk_c6", "walk_a5", "walk_g5", "walk_f5",
    "walk_e5", "walk_f5", "walk_g5", "walk_a5",
)


class AudioHaptics:
    WALK_CHANNEL = 2

    def __init__(self, sound_on=True, rumble_on=True):
        self.sound_on = bool(sound_on)
        self.rumble_on = bool(rumble_on)
        self._rumble_ms = 0.0
        self._led_ms = 0.0
        self._walk_idx = 0
        self._walk_timer = 0.0
        self._was_walking = False
        self._jingle_lock_ms = 0.0
        self._sfx = {}
        self._channels = {
            "harpoon": 0,
            "pump1": 0,
            "pump2": 0,
            "pump3": 0,
            "pop": 0,
            "rock_wobble": 1,
            "rock_crush": 1,
            "fire": 1,
            "menu_move": 1,
            "menu_ok": 1,
            "walk_c5": 2,
            "walk_d5": 2,
            "walk_ds5": 2,
            "walk_e5": 2,
            "walk_f5": 2,
            "walk_g5": 2,
            "walk_a5": 2,
            "walk_c6": 2,
            "round_start": 3,
            "round_clear": 3,
            "bonus": 3,
            "hurry": 3,
            "death": 3,
            "extra_life": 3,
        }
        self._load_sfx()

    def _load_sfx(self):
        if engine_audio is None or WaveSoundResource is None:
            return
        try:
            engine_audio.set_volume(0.85)
        except Exception:
            pass
        for name in self._channels:
            path = "sfx/" + name + ".wav"
            try:
                self._sfx[name] = WaveSoundResource(path, True)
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
        ch = self._channels.get(name, 0)
        if ch == 3:
            # Pause walking channel briefly during fanfare/jingle
            self._jingle_lock_ms = 420.0
            self.stop_walk()
        try:
            engine_audio.play(res, ch, False)
        except Exception:
            pass

    def reset_walk_phrase(self):
        self._walk_idx = 0
        self._walk_timer = 0.0
        self.stop_walk()

    def stop_walk(self):
        if self._was_walking:
            self._was_walking = False
            if engine_audio is not None:
                try:
                    engine_audio.stop(self.WALK_CHANNEL)
                except Exception:
                    pass

    def update_walk_music(self, dt_s, is_walking, fast_mode=False):
        """Play iconic Dig Dug melody ONLY while Dig Dug is actively moving; pause in place on stop."""
        if not self.sound_on or not is_walking or self._jingle_lock_ms > 0.0:
            self.stop_walk()
            return

        step_period = 0.072 if fast_mode else 0.106
        riff = WALK_RIFF_FAST if fast_mode else WALK_RIFF_NORMAL

        if not self._was_walking:
            self._was_walking = True
            # Play next note immediately on movement resume!
            self._walk_timer = 0.0

        self._walk_timer -= dt_s
        if self._walk_timer <= 0.0:
            self._walk_timer += step_period
            if self._walk_timer < 0.0:
                self._walk_timer = step_period
            note = riff[self._walk_idx % len(riff)]
            self._walk_idx = (self._walk_idx + 1) % len(riff)
            if note is not None and engine_audio is not None:
                res = self._sfx.get(note)
                if res is not None:
                    try:
                        engine_audio.play(res, self.WALK_CHANNEL, False)
                    except Exception:
                        pass

    def rumble(self, intensity, duration_ms):
        if not self.rumble_on or engine_io is None:
            return
        try:
            engine_io.rumble(max(0.0, min(1.0, float(intensity))))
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
        if self._jingle_lock_ms > 0.0:
            self._jingle_lock_ms = max(0.0, self._jingle_lock_ms - dt_ms)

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
        self.stop_walk()
        self.stop_rumble()
        self.restore_led()
        if engine_audio is not None:
            for ch in range(4):
                try:
                    engine_audio.stop(ch)
                except Exception:
                    pass

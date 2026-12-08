# Persistent save/preferences wrapper using Thumby Color's engine_save module

try:
    import engine_save
except ImportError:
    engine_save = None


DEFAULTS = {
    "high_score": 10000,  # Classic arcade default high score target (matches 1UP)
    "best_level": 1,
    "sound_on": 1,
    "rumble_on": 1,
    "view_mode": 0,       # 0: FULL (28x31), 1: ZOOM (1:1 8x8 + mini-radar)
    "theme_idx": 0,       # 0..4 arcade maze palette
    "start_lives": 3,     # 3 or 5
    "speed_mode": 0,      # 0: ARCADE (100%), 1: TURBO (122%)
    "up_bug": 1,          # 1: Authentic 1980 Pinky/Inky UP-overflow quirk ON
}


class SaveStore:
    def __init__(self):
        self.data = dict(DEFAULTS)
        self.enabled = False
        self._init_storage()

    def _init_storage(self):
        if engine_save is None:
            return
        try:
            if engine_save.saves_dir() is None:
                return
            engine_save.set_location("pacman.save")
            self.enabled = True
            for k, default_val in DEFAULTS.items():
                loaded = engine_save.load(k, default_val)
                if isinstance(loaded, int):
                    self.data[k] = loaded
        except Exception:
            self.enabled = False

    def get(self, key):
        return self.data.get(key, DEFAULTS.get(key, 0))

    def set(self, key, value, persist=True):
        ival = int(value)
        self.data[key] = ival
        if persist and self.enabled and engine_save is not None:
            try:
                engine_save.save(key, ival)
            except Exception:
                pass

    def record_score(self, score, level):
        changed = False
        iscore = int(score)
        ilevel = int(level)
        if iscore > self.data["high_score"]:
            self.data["high_score"] = iscore
            changed = True
            if self.enabled and engine_save is not None:
                try:
                    engine_save.save("high_score", iscore)
                except Exception:
                    pass
        if ilevel > self.data["best_level"]:
            self.data["best_level"] = ilevel
            changed = True
            if self.enabled and engine_save is not None:
                try:
                    engine_save.save("best_level", ilevel)
                except Exception:
                    pass
        return changed

    def save_all(self):
        if not self.enabled or engine_save is None:
            return
        try:
            for k, v in self.data.items():
                engine_save.save(k, int(v))
        except Exception:
            pass

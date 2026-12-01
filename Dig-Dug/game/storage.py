# Persistent save/preferences wrapper using Thumby Color's engine_save module

try:
    import engine_save
except ImportError:
    engine_save = None


DEFAULTS = {
    "high_score": 10000,   # Classic Namco Dig Dug default high score
    "best_round": 1,
    "sound_on": 1,
    "rumble_on": 1,
    "start_lives": 3,      # 3 or 5
    "difficulty": 0,       # 0: Normal, 1: Hard
    "palette_mode": 0,     # 0: Arcade Auto, 1..4: Fixed strata palette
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
            engine_save.set_location("digdug.save")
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

    def record_score(self, score, round_num):
        changed = False
        if int(score) > self.data["high_score"]:
            self.data["high_score"] = int(score)
            changed = True
            if self.enabled and engine_save is not None:
                try:
                    engine_save.save("high_score", self.data["high_score"])
                except Exception:
                    pass
        if int(round_num) > self.data["best_round"]:
            self.data["best_round"] = int(round_num)
            changed = True
            if self.enabled and engine_save is not None:
                try:
                    engine_save.save("best_round", self.data["best_round"])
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

# Persistent save/preferences wrapper using Thumby Color's engine_save module.

try:
    import engine_save
except ImportError:
    engine_save = None


DEFAULTS = {
    "best_score": 0,      # highest total score reached on a completed run
    "best_falls": -1,     # fewest falls on a completed run (-1 = none yet)
    "wins": 0,            # completed runs (all three stages)
    "last_stage": 0,      # stage selected on the title screen
    "sound_on": 1,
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
            engine_save.set_location("spritebound.save")
            self.enabled = True
            for key, default in DEFAULTS.items():
                loaded = engine_save.load(key, default)
                if isinstance(loaded, int):
                    self.data[key] = loaded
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

    def record_run(self, score, falls):
        """Update bests after a finished run.  Returns True if a best changed."""
        changed = False
        if score > self.data["best_score"]:
            self.data["best_score"] = score
            changed = True
        if self.data["best_falls"] < 0 or falls < self.data["best_falls"]:
            self.data["best_falls"] = falls
            changed = True
        self.data["wins"] += 1
        if self.enabled and engine_save is not None:
            try:
                engine_save.save("best_score", self.data["best_score"])
                engine_save.save("best_falls", self.data["best_falls"])
                engine_save.save("wins", self.data["wins"])
            except Exception:
                pass
        return changed

# Persistent best times, stars and settings for Micro Moto.
try:
    import engine_save
except ImportError:
    engine_save = None

from levels import LEVEL_COUNT


DEFAULTS = {
    "sound_on": 1,
    "rumble_on": 1,
    "unlocked": 0,
}
for _i in range(LEVEL_COUNT):
    DEFAULTS["best_%02d" % _i] = 0
    DEFAULTS["stars_%02d" % _i] = 0


class SaveStore:
    def __init__(self):
        self.data = dict(DEFAULTS)
        self.enabled = False
        self._init()

    def _init(self):
        if engine_save is None:
            return
        try:
            if engine_save.saves_dir() is None:
                return
            engine_save.set_location("micromoto.save")
            self.enabled = True
            for key, default in DEFAULTS.items():
                value = engine_save.load(key, default)
                if isinstance(value, int):
                    self.data[key] = value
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

    def save_all(self):
        if not self.enabled or engine_save is None:
            return
        try:
            for key, value in self.data.items():
                engine_save.save(key, int(value))
        except Exception:
            pass

"""LED settings from the dashboard, saved in settings.json."""
import json
import re

from config import BASE_DIR

FILE = BASE_DIR / "settings.json"
DEFAULTS = {
    "standby": "#0000ff",        # idle
    "listening": "#00ff00",
    "processing": "#ff7300",     # thinking
    "speaking": "#ff0000",       # answering
    "brightness": 100,           # percent
    "breathing": 6,              # seconds per breath when idle
    "fade": 0.6,                 # seconds to change colour
}
LIMITS = {"brightness": (5, 100), "breathing": (2, 15), "fade": (0.1, 3)}


class Settings:
    def __init__(self):
        self.values = dict(DEFAULTS)
        try:
            self.values.update(self.check(json.loads(FILE.read_text())))
        except FileNotFoundError:
            pass
        except (OSError, ValueError) as e:
            print(f"Could not read settings.json, using defaults: {e}")

    @staticmethod
    def check(new):
        """Returns only the valid settings."""
        good = {}
        for key, value in new.items() if isinstance(new, dict) else ():
            if key in LIMITS:
                low, high = LIMITS[key]
                if type(value) in (int, float) and low <= value <= high:
                    good[key] = value
            elif key in DEFAULTS and re.fullmatch(r"#[0-9a-fA-F]{6}", str(value)):
                good[key] = value
        return good

    def update(self, new):
        self._save({**self.values, **self.check(new)})

    def reset(self):
        self._save(dict(DEFAULTS))

    def _save(self, values):
        self.values = values
        temp = FILE.with_suffix(".tmp")
        temp.write_text(json.dumps(values, indent=2))
        temp.replace(FILE)                       # never leaves a half-written file

    def color(self, name):
        text = self.values[name]
        return tuple(int(text[i:i + 2], 16) / 255 for i in (1, 3, 5))

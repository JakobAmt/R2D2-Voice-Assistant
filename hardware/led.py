"""One thread runs the LED and follows the robot's state."""
import colorsys
import math
import os
import threading
import time

os.environ.setdefault("GPIOZERO_PIN_FACTORY", "lgpio")
from gpiozero import RGBLED

from config import LED_BLUE, LED_GREEN, LED_RED

RED, GREEN = (1, 0, 0), (0, 1, 0)
RAINBOW_TIME = 2
PREVIEW_TIME = 4


def breathe(color, t, period, low=0.05, high=1.0):
    level = low + (high - low) * (1 - math.cos(2 * math.pi * t / period)) / 2
    return tuple(c * level for c in color)


def blink(color, t):
    return color if t % 0.6 < 0.3 else (0, 0, 0)


PATTERNS = {                     # t = seconds since this state began, s = settings
    "starting": lambda t, s: RED,
    "rainbow": lambda t, s: colorsys.hsv_to_rgb(min(t / RAINBOW_TIME, 1), 1, 1),
    "standby": lambda t, s: breathe(s.color("standby"), t, s.values["breathing"], 0.02, 0.4),
    "listening": lambda t, s: s.color("listening"),
    "processing": lambda t, s: breathe(s.color("processing"), t, 1.5),
    "speaking": lambda t, s: s.color("speaking"),
    "error": lambda t, s: blink(RED, t),
    "alarm": lambda t, s: blink(GREEN, t),
}


class Led(threading.Thread):
    def __init__(self, state, settings):
        super().__init__(daemon=True)
        self.state = state
        self.settings = settings
        self.led = RGBLED(red=LED_RED, green=LED_GREEN, blue=LED_BLUE)
        self.preview_of, self.preview_end = None, 0.0
        self.running = True

    def preview(self, name):
        """Shows one state for a few seconds, if the robot is idle."""
        if name in PATTERNS:
            self.preview_of, self.preview_end = name, time.monotonic() + PREVIEW_TIME

    def run(self):
        pattern, began = "starting", time.monotonic()
        color = old_color = (0, 0, 0)
        while self.running:
            now = time.monotonic()
            wanted = self.state.status
            if wanted == "standby":
                if pattern == "starting" or pattern == "rainbow" and now - began < RAINBOW_TIME:
                    wanted = "rainbow"           # say hello once after starting
                elif now < self.preview_end:
                    wanted = self.preview_of
            if wanted != pattern:
                pattern, began, old_color = wanted, now, color

            # Fade the old colour out, then the new one in
            t = now - began
            half = self.settings.values["fade"] / 2
            if t < half:
                base, level = old_color, 1 - t / half
            else:
                base = PATTERNS[pattern](t - half, self.settings)
                base = tuple(c * self.settings.values["brightness"] / 100 for c in base)
                level = min((t - half) / half, 1)
            color = tuple(c * level ** 2 for c in base)
            self.led.color = color
            time.sleep(0.02)

    def close(self):
        self.running = False
        self.join(timeout=1)
        self.led.close()

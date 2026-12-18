"""One thread runs the LED and follows the robot's state."""
import colorsys
import math
import os
import threading
import time

os.environ.setdefault("GPIOZERO_PIN_FACTORY", "lgpio")
from gpiozero import RGBLED

from config import LED_BLUE, LED_GREEN, LED_RED

RED, GREEN, BLUE, YELLOW = (1, 0, 0), (0, 1, 0), (0, 0, 1), (1, 0.45, 0)
RAINBOW_TIME = 2


def breathe(color, t, period, low=0.05, high=1.0):
    level = low + (high - low) * (1 - math.cos(2 * math.pi * t / period)) / 2
    return tuple(c * level for c in color)


def blink(color, t):
    return color if t % 0.6 < 0.3 else (0, 0, 0)


PATTERNS = {                     # t = seconds since this state began
    "starting": lambda t: RED,
    "standby": lambda t: breathe(BLUE, t, 6, 0.02, 0.4),
    "listening": lambda t: GREEN,
    "processing": lambda t: breathe(YELLOW, t, 1.5),
    "speaking": lambda t: RED,
    "error": lambda t: blink(RED, t),
    "alarm": lambda t: blink(GREEN, t),
}


class Led(threading.Thread):
    def __init__(self, state):
        super().__init__(daemon=True)
        self.state = state
        self.led = RGBLED(red=LED_RED, green=LED_GREEN, blue=LED_BLUE)
        self.running = True

    def run(self):
        status, began, hello = None, 0.0, False
        while self.running:
            now = time.monotonic()
            if self.state.status != status:
                hello = status == "starting" and self.state.status == "standby"
                status, began = self.state.status, now
            t = now - began
            if hello and t < RAINBOW_TIME:
                self.led.color = colorsys.hsv_to_rgb(t / RAINBOW_TIME, 1, 1)
            else:
                self.led.color = PATTERNS[status](t)
            time.sleep(0.02)

    def close(self):
        self.running = False
        self.join(timeout=1)
        self.led.close()

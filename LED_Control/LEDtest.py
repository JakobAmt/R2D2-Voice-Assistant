#!/usr/bin/env python3
"""LED test: RGB (R=12, G=19, B=13) + standalone red (16). Ctrl+C to quit."""
import os
os.environ["GPIOZERO_PIN_FACTORY"] = "lgpio"

import time
import colorsys
from gpiozero import RGBLED, PWMLED

COMMON_ANODE = False  # True if the long leg goes to 3.3V

rgb = RGBLED(red=12, green=26, blue=13, active_high=not COMMON_ANODE)
red_alone = PWMLED(16)

def step(name, color, hold=1.0):
    print(f"  {name:<8} {color}")
    rgb.color = color
    time.sleep(hold)

try:
    print("1) Primaries — check wiring (each should match its name)")
    step("RED",   (1, 0, 0))
    step("GREEN", (0, 1, 0))
    step("BLUE",  (0, 0, 1))
    rgb.off()

    print("2) Mixes — confirms PWM channels combine")
    step("YELLOW",  (1, 1, 0))
    step("CYAN",    (0, 1, 1))
    step("MAGENTA", (1, 0, 1))
    step("WHITE",   (1, 1, 1))
    step("ORANGE",  (1, 0.3, 0))
    step("DIM BLU", (0, 0, 0.1))
    rgb.off()

    print("3) Standalone red: on/off, then fade")
    red_alone.on();  time.sleep(0.8)
    red_alone.off(); time.sleep(0.4)
    for i in range(101):          # fade up
        red_alone.value = i / 100; time.sleep(0.01)
    for i in range(100, -1, -1):  # fade down
        red_alone.value = i / 100; time.sleep(0.01)

    print("4) Rainbow cycle + red_alone pulsing (loops forever)")
    red_alone.pulse(fade_in_time=1, fade_out_time=1)  # runs in background
    hue = 0.0
    while True:
        rgb.color = colorsys.hsv_to_rgb(hue, 1.0, 1.0)
        hue = (hue + 0.005) % 1.0
        time.sleep(0.02)

except KeyboardInterrupt:
    print("\nStopping")
finally:
    rgb.off(); red_alone.off()
    rgb.close(); red_alone.close()
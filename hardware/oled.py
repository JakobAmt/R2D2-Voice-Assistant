"""One thread runs the OLED and follows the robot's state."""
import threading
import time
from datetime import datetime

from PIL import Image, ImageDraw, ImageFont

from config import BASE_DIR, WEB_PORT
from skills import system

WIDTH, HEIGHT = 128, 64
SCREEN_TIME = 10                 # seconds per idle screen
FRAME_SIZE = WIDTH * HEIGHT // 8
LINES, LINE_HEIGHT = 4, 16

FONTS = "/usr/share/fonts/truetype/dejavu/"
try:
    BIG = ImageFont.truetype(FONTS + "DejaVuSans-Bold.ttf", 26)
    SMALL = ImageFont.truetype(FONTS + "DejaVuSans.ttf", 12)
except OSError:
    BIG = SMALL = ImageFont.load_default()


def blank():
    image = Image.new("1", (WIDTH, HEIGHT))
    return image, ImageDraw.Draw(image)


def make_pages(text):
    """Splits text into pages that fit the screen."""
    lines, line = [], ""
    for word in text.split():
        while SMALL.getlength(word) > WIDTH:          # chop very long words
            cut = len(word)
            while SMALL.getlength(word[:cut]) > WIDTH:
                cut -= 1
            lines += [line] if line else []
            lines.append(word[:cut])
            line, word = "", word[cut:]
        longer = f"{line} {word}".strip()
        if SMALL.getlength(longer) <= WIDTH:
            line = longer
        else:
            lines.append(line)
            line = word
    lines += [line] if line else []
    return ["\n".join(lines[i:i + LINES]) for i in range(0, len(lines), LINES)]


def draw_text(text):
    image, draw = blank()
    for i, line in enumerate(text.split("\n")):
        draw.text((0, i * LINE_HEIGHT), line, font=SMALL, fill=255)
    return image


def draw_title(text, dots=0):
    image, draw = blank()
    draw.text((WIDTH // 2, 26), text, font=SMALL, fill=255, anchor="mm")
    for i in range(dots):
        draw.ellipse((46 + i * 14, 44, 52 + i * 14, 50), fill=255)
    return image


def draw_clock():
    now = datetime.now()
    image, draw = blank()
    draw.text((WIDTH // 2, 18), f"{now:%H:%M:%S}", font=BIG, fill=255, anchor="mm")
    draw.line((0, 36, WIDTH, 36), fill=255)
    draw.text((WIDTH // 2, 51), f"{now:%a} {now.day} {now:%b %Y}", font=SMALL, fill=255, anchor="mm")
    return image


def draw_info():
    s = system.stats()
    ip = system.ip_address()
    address = f"{ip}:{WEB_PORT}" if ip else "No network"
    if SMALL.getlength(address) > WIDTH:
        address = ip
    return draw_text(f"{address}\nTemp: {s['cpu_temp']} C\nUptime: {s['uptime']}\n"
                     f"CPU {min(s['cpu_usage'], 99):.0f}% RAM {s['memory_usage']:.0f}%")


def load_animations():
    animations = []
    for path in sorted((BASE_DIR / "oled_animations").glob("anim*.bin")):
        data = path.read_bytes()
        frames = [Image.frombytes("1", (WIDTH, HEIGHT), data[i:i + FRAME_SIZE])
                  for i in range(0, len(data) - FRAME_SIZE + 1, FRAME_SIZE)]
        if frames:
            animations.append(frames)
    return animations


class Oled(threading.Thread):
    def __init__(self, state):
        super().__init__(daemon=True)
        self.state = state
        self.running = True
        self.display = None
        self.animations = load_animations()
        try:
            import adafruit_ssd1306
            import board
            import busio
            i2c = busio.I2C(board.SCL, board.SDA)
            self.display = adafruit_ssd1306.SSD1306_I2C(WIDTH, HEIGHT, i2c, addr=0x3C)
        except Exception as e:
            print(f"OLED not found, continuing without it: {e}")

    def idle_image(self, t):
        """Clock, info, animation 1, clock, info, animation 2, ..."""
        number = int(t // SCREEN_TIME)
        kind = number % 3 if self.animations else number % 2
        if kind == 0:
            return draw_clock(), 0.5
        if kind == 1:
            return draw_info(), 1
        frames = self.animations[number // 3 % len(self.animations)]
        return frames[int(t % SCREEN_TIME * 10) % len(frames)], 0.1

    def image(self, status, text, t):
        if status == "standby":
            return self.idle_image(t)
        if status == "listening":
            return draw_title(text or "Listening..."), 0.2
        if status == "processing":
            return draw_title("Thinking", dots=int(t * 3) % 4), 0.1
        return draw_text(text), 0.2

    def run(self):
        before, began = None, 0.0
        while self.running and self.display:
            now = time.monotonic()
            status, text = self.state.screen()
            if status != before:
                before, began = status, now
            try:
                image, wait = self.image(status, text, now - began)
                self.display.image(image)
                self.display.show()
            except Exception as e:
                print(f"OLED error: {e}")
                wait = 5
            # Wake up early if the state changes
            end = time.monotonic() + wait
            while self.running and time.monotonic() < end and self.state.screen() == (status, text):
                time.sleep(0.05)

    def close(self):
        self.running = False
        if self.is_alive():
            self.join(timeout=2)
        if self.display:
            try:
                self.display.fill(0)
                self.display.show()
            except Exception:
                pass

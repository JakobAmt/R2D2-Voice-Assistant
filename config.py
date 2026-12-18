import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
MODELS_DIR = BASE_DIR / "models"
load_dotenv(BASE_DIR / ".env")

# --- API keys (from .env) ---
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
ELEVENLABS_API_KEY = os.getenv("ELEVEN_LABS_API_KEY")
OPENWEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY")

# --- Pins ---
LED_RED, LED_GREEN, LED_BLUE = 12, 26, 13
BUTTON_PIN = 17                  # button between this pin and GND

# --- Wake word ---
WAKE_SCORE = 1.5                 # higher = easier to trigger
WAKE_THRESHOLD = 0.2             # lower = easier to trigger

# --- Conversation ---
SILENCE_TIMEOUT = 15             # seconds without speech before going idle
MAX_NOT_UNDERSTOOD = 2           # failed attempts before going idle
CHAT_MEMORY = 300                # forget the chat after this many idle seconds
WEB_PORT = 5000

# --- Gemini ---
GEMINI_MODEL = "models/gemini-3.5-flash"
SYSTEM_INSTRUCTION = (
    "You are a small astromech droid living on Jakob's desk: loyal, cheeky and a "
    "little dramatic. Your answers are shown on a tiny screen, so use one or two "
    "short sentences, at most 30 words. Plain text only: no markdown, emoji or "
    "sound effects like beep or boop."
)

# --- Voice (off until the robot has a speaker) ---
SPEAKER_ENABLED = False
ELEVENLABS_VOICE_ID = "XrExE9yKIg1WjnnlVkGX"
ELEVENLABS_MODEL_ID = "eleven_flash_v2_5"
ELEVENLABS_OUTPUT_FORMAT = "mp3_44100_128"

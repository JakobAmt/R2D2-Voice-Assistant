# R2D2 Voice Assistant

An R2D2-inspired AI voice assistant running on a Raspberry Pi 5, housed inside a 22cm tall 3D-printed miniature R2D2 model. Combines hardware (GPIO, OLED, LEDs, servo) with software (voice recognition, AI integration, text-to-speech, and a web dashboard) to create a functional, characterful desk companion.

## Features

- **Voice interaction** — speech recognition and natural language responses powered by Google Gemini
- **Text-to-speech** — ElevenLabs voice, off until the robot has a speaker
- **OLED display** — 0.96" SSD1306 (I2C) showing clock, animations, and status
- **LED indicators** — GPIO-driven lighting for visual feedback
- **Skills** — modular add-ons including weather (OpenWeatherMap) and timers
- **Web dashboard** — Flask app on port 5000 showing system stats, clock, weather, chat and LED settings
- **Standby/idle mode** with looping animations

## Hardware

- Raspberry Pi 5 (4GB)
- SSD1306 OLED display (I2C, address `0x3C`)
- GPIO-connected LEDs
- Servo motor
- Adafruit HUSB238 USB-C PD board (product 5991) for power delivery to the Pi + servo


## Setup

### Prerequisites

```bash
sudo apt-get install portaudio19-dev
```

### Installation

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Key dependencies:
- `google-genai` — Gemini API client
- `gpiozero` + `lgpio` — GPIO control (required for Pi 5; `RPi.GPIO` is not supported)
- `adafruit-blinka` — for the `board` module used by the OLED
- `pyaudio` — audio I/O

### Configuration

Copy `.env.example` to `.env` and add your API keys there. Never put keys in `config.py`:
- Google Gemini API key
- ElevenLabs API key
- OpenWeatherMap API key

### Speech models

```bash
mkdir -p models && cd models
wget https://github.com/k2-fsa/sherpa-onnx/releases/download/kws-models/sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01.tar.bz2
tar xjf sherpa-onnx-kws-*.tar.bz2
wget https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/silero_vad.onnx
```

### Running

```bash
python main.py
```

This starts everything: LED, OLED, button, voice and the dashboard at `http://<pi-ip>:5000`.
Say "Hey R2-D2" or press the button (GPIO17 to GND). Say "thanks R2" to end the chat.

## Notes

- Pi 5 requires the `lgpio` pin factory for `gpiozero`. `main.py` sets it.
- Run the scripts in `tools/` only while `main.py` is stopped, since they use the same pins.

## Roadmap

- [ ] Implement HUSB238 power delivery solution for stable power to Pi + servo


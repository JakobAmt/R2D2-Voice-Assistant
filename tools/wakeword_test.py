"""Offline wake-word test: say "Hey R2-D2". Ctrl+C to quit."""
import os
os.environ.setdefault("GPIOZERO_PIN_FACTORY", "lgpio")

import tempfile
import time
from pathlib import Path

import numpy as np
import pyaudio
import sherpa_onnx
from gpiozero import RGBLED

SCORE = 1.5        # higher = easier to trigger
THRESHOLD = 0.2    # lower = easier to trigger

MODEL = (Path(__file__).resolve().parent.parent / "models"
         / "sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01")
PART = "epoch-12-avg-2-chunk-16-left-64"

# Different ways the model may hear "Hey R2-D2", split into its word pieces
KEYWORDS = """\
▁HE Y ▁ R ▁TWO ▁ D ▁TWO @R2D2
▁HE Y ▁ARE ▁TWO ▁ D ▁TWO @R2D2
▁HE Y ▁OUR ▁TWO ▁ D ▁TWO @R2D2
▁HE Y ▁ARE ▁TWO ▁DE ▁TWO @R2D2
▁HE Y ▁A R T O O ▁DE T O O @R2D2
▁ R ▁TWO ▁ D ▁TWO @R2D2
▁ARE ▁TWO ▁ D ▁TWO @R2D2
"""


def load_spotter():
    with tempfile.NamedTemporaryFile("w", suffix=".txt", encoding="utf-8") as f:
        f.write(KEYWORDS)
        f.flush()
        return sherpa_onnx.KeywordSpotter(
            tokens=str(MODEL / "tokens.txt"),
            encoder=str(MODEL / f"encoder-{PART}.int8.onnx"),
            decoder=str(MODEL / f"decoder-{PART}.onnx"),
            joiner=str(MODEL / f"joiner-{PART}.int8.onnx"),
            keywords_file=f.name,
            num_threads=1,
            keywords_score=SCORE,
            keywords_threshold=THRESHOLD,
        )


def find_mic(pa):
    for i in range(pa.get_device_count()):
        info = pa.get_device_info_by_index(i)
        if info["maxInputChannels"] > 0 and "USB" in info["name"]:
            return info
    return pa.get_default_input_device_info()


led = RGBLED(red=12, green=26, blue=13)
led.color = (1, 0, 0)                       # red: loading
pa = pyaudio.PyAudio()
mic = None
try:
    spotter = load_spotter()
    stream = spotter.create_stream()
    info = find_mic(pa)
    rate = int(info["defaultSampleRate"])
    chunk = rate // 10                      # 0.1 seconds of sound
    mic = pa.open(format=pyaudio.paInt16, channels=1, rate=rate, input=True,
                  input_device_index=info["index"], frames_per_buffer=chunk)

    print(f"\nMic: {info['name']} at {rate} Hz")
    print('Ready. Say "Hey R2-D2".')
    count, peak, green_until, next_level = 0, 0.0, 0.0, time.monotonic() + 5

    while True:
        data = mic.read(chunk, exception_on_overflow=False)
        samples = np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768
        peak = max(peak, float(np.abs(samples).max()))

        stream.accept_waveform(rate, samples)
        while spotter.is_ready(stream):
            spotter.decode_stream(stream)
            if spotter.get_result(stream):
                spotter.reset_stream(stream)
                count += 1
                green_until = time.monotonic() + 1
                print(f"{time.strftime('%H:%M:%S')}  WAKE WORD #{count}")

        now = time.monotonic()
        led.color = (0, 1, 0) if now < green_until else (0, 0, 0.1)
        if now >= next_level:
            print(f"          loudest sound last 5 s: {peak:.0%}")
            peak, next_level = 0.0, now + 5
except KeyboardInterrupt:
    print(f"\nStopped after {count} detections." if mic else "\nStopped.")
finally:
    if mic:
        mic.close()
    pa.terminate()
    led.close()